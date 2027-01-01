"""python3 -m unittest discover tests"""
import json
import os
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDER = os.path.join(ROOT, "agent-profiles", "mods", "agent-profiles")
sys.path.insert(0, FOLDER)
import agent_limits as al  # noqa: E402

NOW = 1_800_000_000
A, B = "aaaaaaaa-0000-0000-0000-000000000001", "aaaaaaaa-0000-0000-0000-000000000002"
FAKE_CODEX = """#!/usr/bin/env python3
import json, sys
for line in sys.stdin:
    m = json.loads(line)
    if m.get("method") == "initialize": print(json.dumps({"id": 0, "result": {}}), flush=True)
    if m.get("method") == "account/rateLimits/read":
        print(json.dumps({"method": "other", "params": {}}), flush=True)
        print(json.dumps(ANSWER), flush=True)
"""


class Limits(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = self.tmp.name
        p = mock.patch.object(al, "STATE", os.path.join(self.dir, "state"))
        p.start()
        self.addCleanup(p.stop)
        os.makedirs(os.path.join(al.STATE, "sessions"))
        self.personal = {"tool": "claude", "name": "personal", "dir": "/h/.claude", "type": "subscription"}

    def session(self, sid, five=None, week=None, age=0, folder="/h/.claude", api_ms=5, cost=1.0, resets=NOW + 3600):
        limits = {k: {"used_percentage": v, "resets_at": resets} for k, v in (("five_hour", five), ("seven_day", week)) if v is not None}
        s = {"session_id": sid, "transcript_path": folder + "/projects/x/%s.jsonl" % sid,
             "cost": {"total_cost_usd": cost, "total_api_duration_ms": api_ms}}
        if limits:
            s["rate_limits"] = limits
        path = os.path.join(al.STATE, "sessions", sid + ".json")
        with open(path, "w") as f:
            json.dump(s, f)
        os.utime(path, (NOW - age, NOW - age))

    def values(self, folder="/h/.claude"):
        return [(p["label"], p["value"], p["level"]) for p in al.claude_limits(folder, NOW)[0]]

    def test_claude(self):
        self.assertEqual(self.values(), [])
        self.session(A, 42, 96)
        self.assertEqual(self.values(), [("5h", "42%", 0), ("week", "96%", 2)])
        self.assertEqual(self.values("/h/.claude-work"), [])
        self.session(B, 80, age=60)           # an idle session with another number of the same time
        self.assertEqual(self.values(), [("5h", "80%", 1), ("week", "96%", 2)])
        self.session(B, 90, age=7200)         # an old number
        self.assertEqual(self.values()[0], ("5h", "42%", 0))
        self.session(B, 99, api_ms=0)         # no request yet
        self.assertEqual(self.values()[0], ("5h", "42%", 0))
        self.session(A, 42, 96, resets=NOW - 1)
        self.session(B, None, None)
        self.assertEqual(self.values(), [])

    def test_similar_folder(self):
        self.session(A, 42, folder="/h/.claude-work")
        self.assertEqual(self.values(), [])

    def test_air(self):
        answer = {"email": "x@example.com", "license_name": "Team", "refill_next": (NOW + 90000) * 1000,
                  "tariff_quota": {"current": "1950.00", "maximum": "2000.00"}, "top_up_quota": {"available": "0.00"}}
        saved = al.parse_air(json.dumps(answer), NOW)
        self.assertNotIn("example", json.dumps(saved))
        al.save("air.json", saved)
        self.assertEqual(stat.S_IMODE(os.stat(os.path.join(al.STATE, "air.json")).st_mode), 0o600)
        part = al.air_limits(NOW)[0][0]
        self.assertEqual((part["value"], part["level"]), ("1950 / 2000 credits", 2))
        self.assertEqual(al.air_limits(NOW + 3601)[0], [])
        al.save("air.json", dict(saved, extra=50.0))
        self.assertEqual(al.air_limits(NOW)[0][0]["level"], 0)
        answer["tariff_quota"]["maximum"] = "0.00"
        self.assertRaises(ValueError, al.parse_air, json.dumps(answer), NOW)

    def codex(self, answer):
        path = os.path.join(self.dir, "codex")
        with open(path, "w") as f:
            f.write(FAKE_CODEX.replace("ANSWER", repr(answer)))
        os.chmod(path, 0o755)
        return {"PATH": self.dir + os.pathsep + os.environ["PATH"]}

    def test_codex(self):
        env = self.codex({"id": 1, "result": {"rateLimits": {
            "primary": {"usedPercent": 12, "windowDurationMins": 300, "resetsAt": NOW + 60},
            "secondary": {"usedPercent": 81, "windowDurationMins": 10080, "resetsAt": NOW + 90000}}}})
        with mock.patch.dict(os.environ, env):
            home = os.path.join(self.dir, "cx")
            os.mkdir(home)
            p = {"tool": "codex", "name": "work", "dir": home, "type": "subscription"}
            missing = dict(p, name="none", dir=home + "-none")
            self.assertEqual(al.fetch([p, missing], lambda p, e: dict(e)), [])
            saved = al.load(os.path.join(al.STATE, "codex-work.json"))
            al.save("codex-work.json", dict(saved, at=NOW))
            self.assertEqual([(x["label"], x["value"], x["level"]) for x in al.codex_limits("work", NOW)[0]],
                             [("5h", "12%", 0), ("week", "81%", 1)])
            self.codex({"id": 1, "error": {"message": "login needed"}})
            self.assertEqual(al.fetch([p], lambda p, e: dict(e)), ["codex work: login needed"])

    def test_agents(self):
        self.session(A, 42, 18, cost=3.1)
        al.save("air.json", {"at": NOW, "used": 340, "max": 2000, "resets": NOW + 90000, "extra": 0})
        air = [{"tool": t, "name": "air", "dir": "/h/.%s-air" % t, "type": "air"} for t in ("claude", "codex")]
        work = {"tool": "claude", "name": "work", "dir": "/h/.claude-work", "type": "subscription"}
        got = al.of_agents({"t1": ("claude", "subscription", "/h/.claude", A), "t2": ("codex", "air", "/h/.codex", None),
                            "t3": ("claude", "api", "/h/.claude", A), "t4": ("claude", "api", "/h/.claude", None),
                            "t5": ("claude", "subscription", "/h/.claude-work", B)}, [self.personal, work] + air, NOW)
        shown = {k: [x["value"] for x in v["parts"]] for k, v in got.items()}
        self.assertEqual(shown, {"t1": ["42%", "18%"], "t2": ["340 / 2000 credits"], "t3": ["≈ $3.10 this session"]})
        self.assertEqual([l.split(":")[0] for l in got["t1"]["tip"].split("\n")], ["claude personal", "JetBrains Air"])
        self.assertEqual([l.split(":")[0] for l in got["t3"]["tip"].split("\n")],
                         ["This session", "claude personal", "JetBrains Air"])

    def test_has_limits(self):
        self.session(A, 42)
        self.session(B)
        self.assertTrue(al.has_limits(A, NOW - 5))
        self.assertFalse(al.has_limits(A, NOW + 5))  # from before the session started again
        self.assertFalse(al.has_limits(B, NOW - 5))
        self.assertFalse(al.has_limits("none", 0))
        self.assertFalse(al.has_limits(None, None))

    def test_old_files(self):
        self.session(A, 1, age=NOW - time.time() + 9 * 86400)
        self.session(B, 1, age=NOW - time.time())
        al.fetch([], None)
        self.assertEqual(os.listdir(os.path.join(al.STATE, "sessions")), [B + ".json"])


class SaveScript(unittest.TestCase):
    def test_save(self):
        with tempfile.TemporaryDirectory() as d:
            def run(text):
                r = subprocess.run(["sh", os.path.join(FOLDER, "save-limits.sh")], input=text, capture_output=True, text=True,
                                   env={"PATH": "/usr/bin:/bin", "AGENT_PROFILES_STATE": d + "/s p"})
                self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))
            text = json.dumps({"session_id": A, "cwd": "/a \\ %s \"é\""}, separators=(",", ":"))
            for bad in ("", "{}", '{"session_id":"../../x"}'):
                run(bad)
            self.assertFalse(os.path.exists(d + "/s p"))
            run(text)
            run(text)
            path = d + "/s p/sessions/" + A + ".json"
            self.assertEqual(os.listdir(os.path.dirname(path)), [A + ".json"])
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
            with open(path) as f:
                self.assertEqual(f.read(), text + "\n")


if __name__ == "__main__":
    unittest.main()
