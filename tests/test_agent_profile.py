"""python3 -m unittest discover tests"""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import struct
import subprocess
import sys
import tempfile
import time
import unittest

sys.dont_write_bytecode = True
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOLDER = os.path.join(ROOT, "agent-profiles", "mods", "agent-profiles")
SCRIPT = os.path.join(FOLDER, "agent_profile.py")
sys.path.insert(0, FOLDER)
import agent_profile as ap  # noqa: E402

TOKEN = "made-up-token"
AIR_SETTINGS = json.dumps({"env": {"ANTHROPIC_AUTH_TOKEN": TOKEN, "ANTHROPIC_BASE_URL": "http://127.0.0.1:1"}})
AIR_ARGS = ["--plugin-dir", "/Users/x/.jetbrains-central/provisioned/claude/air", "--settings", AIR_SETTINGS]
PROFILES = [dict(p, dir=ap.norm(p["dir"])) for p in ap.DEFAULTS]


def load_snapshot_script():
    path = os.path.join(ROOT, "agent-snapshots", "mods", "agent-snapshots", "herdr-snapshot")
    loader = importlib.machinery.SourceFileLoader("herdr_snapshot", path)
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("herdr_snapshot", loader))
    loader.exec_module(module)
    return module


class Identify(unittest.TestCase):
    def name(self, tool, env, air=False):
        p, reason = ap.identify(tool, env, air, PROFILES)
        self.assertEqual(p is None, bool(reason))
        return p and p["name"]

    def test_folders(self):
        self.assertEqual(self.name("claude", {"HOME": ap.HOME}), "personal")
        self.assertEqual(self.name("claude", {"CLAUDE_CONFIG_DIR": ap.HOME + "/.claude-work/"}), "work")
        self.assertEqual(self.name("codex", {"HOME": ap.HOME}, True), "air")
        self.assertEqual(self.name("codex", {"CODEX_HOME": ap.HOME + "/.codex-work"}), "work")

    def test_unknown(self):
        self.assertIsNone(self.name("claude", None))
        self.assertIsNone(self.name("claude", {"CLAUDE_CONFIG_DIR": "/elsewhere"}))
        self.assertIsNone(self.name("claude", {"HOME": ap.HOME}, True))
        self.assertIsNone(self.name("claude", {"CLAUDE_CONFIG_DIR": ap.HOME + "/.claude-air"}))
        self.assertIsNone(self.name("claude", {"ANTHROPIC_AUTH_TOKEN": TOKEN}))
        self.assertIsNone(self.name("claude", {"CLAUDE_CONFIG_DIR": ap.HOME + "/.claude-api"}))

    def test_api_key_counts_only_if_approved(self):
        with tempfile.TemporaryDirectory() as d:
            profiles = [{"tool": "claude", "name": "work", "dir": d, "type": "subscription"}]
            env = {"CLAUDE_CONFIG_DIR": d, "ANTHROPIC_API_KEY": "made-up-key-123456"}
            for answers, known in (({"rejected": ["key-123456"]}, True), ({"approved": ["key-123456"]}, False)):
                with open(os.path.join(d, ".claude.json"), "w") as f:
                    json.dump({"customApiKeyResponses": answers}, f)
                self.assertEqual(bool(ap.identify("claude", env, False, profiles)[0]), known)


class Processes(unittest.TestCase):
    def test_procargs_ignores_variables_in_arguments(self):
        buf = struct.pack("i", 2) + b"/bin/claude\0\0\0claude\0CLAUDE_CONFIG_DIR=/wrong\0CLAUDE_CONFIG_DIR=/a b\0X=1\0\0"
        argv, env = ap.parse_procargs(buf)
        self.assertEqual(argv, ["claude", "CLAUDE_CONFIG_DIR=/wrong"])
        self.assertEqual(env, {"CLAUDE_CONFIG_DIR": "/a b", "X": "1"})

    def test_real_process(self):
        p = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(20)"],
                             env=dict(os.environ, CODEX_HOME="/tmp/with space"))
        try:
            time.sleep(0.5)
            self.assertEqual(ap.config_dir("codex", ap.process(p.pid)[1]), "/tmp/with space")
        finally:
            p.kill()
            p.wait()

    def test_strip_air(self):
        self.assertEqual(ap.strip_air(["claude"] + AIR_ARGS + ["--resume", "a"]), (["claude", "--resume", "a"], True))
        codex = ["codex", "--profile", "air-run-1", "-c", "model_provider=wire", "-c", "model_providers.wire.name=x", "resume", "a"]
        self.assertEqual(ap.strip_air(codex), (["codex", "resume", "a"], True))
        own = ["codex", "-c", "model_provider=mine", "--settings", "file.json"]
        self.assertEqual(ap.strip_air(own), (own, False))


class Start(unittest.TestCase):
    ENV = {"PATH": "/bin", "ANTHROPIC_API_KEY": "x", "OPENAI_API_KEY": "x", "CLAUDE_CONFIG_DIR": "/old"}

    def start(self, command, args=()):
        return ap.start(ap.find(command, PROFILES), list(args), self.ENV)

    def test_removes_keys_and_sets_folder(self):
        argv, env = self.start("claude-work", ["-p", "hi"])
        self.assertEqual(argv, ["claude", "-p", "hi"])
        self.assertEqual(env, {"PATH": "/bin", "CLAUDE_CONFIG_DIR": ap.HOME + "/.claude-work"})

    def test_default_folder_leaves_variable_unset(self):
        self.assertNotIn("CLAUDE_CONFIG_DIR", self.start("claude-personal")[1])

    def test_air(self):
        self.assertEqual(self.start("claude-air", ["--resume", "a"])[0],
                         ["air", "agents", "run", "claude-code", "--", "--resume", "a"])
        self.assertEqual(self.start("codex-air")[0], ["codex"])

    def test_codex_config(self):
        text = 'model = "m"\nmodel_provider = \'wire\'\n[model_providers]\n[model_providers.wire]\nname = "x"\n[features]\na = true\n'
        self.assertEqual(ap.codex_config_without_air(text), 'model = "m"\n[model_providers]\n[features]\na = true\n')


class From(unittest.TestCase):
    SID = "00000002-0000-4000-8000-000000000000"

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.profiles = [{"tool": "claude", "name": n, "dir": os.path.join(d.name, n)} for n in ("a", "b")]
        self.files = []
        for i, p in enumerate(self.profiles):
            os.makedirs(os.path.join(p["dir"], "projects", "-x"))
            self.files.append(os.path.join(p["dir"], "projects", "-x", self.SID + ".jsonl"))
        with open(self.files[0], "w"):
            pass
        os.utime(self.files[0], (1, 1))

    def expand(self, *args, tool="claude"):
        return ap.expand_from({"tool": tool, "name": "b"}, list(args), self.profiles)

    def test_finds_conversation(self):
        want = ["--resume", self.files[0], "--fork-session", "--model", "opus"]
        self.assertEqual(self.expand("--from", self.SID, "--model", "opus"), want)
        self.assertEqual(self.expand("--from=" + self.SID, "--model", "opus"), want)

    def test_newest_file(self):
        with open(self.files[1], "w"):
            pass
        self.assertEqual(self.expand("--from", self.SID)[1], self.files[1])

    def test_other_arguments_stay(self):
        for args in ([], ["-p", "hi"], ["--from-pr", "1"], ["-p", "--from"]):
            self.assertEqual(self.expand(*args), args)

    def test_errors(self):
        for args, tool in ((["--from"], "claude"), (["--from", "*"], "claude"),
                           (["--from", self.SID.replace("2", "3")], "claude"), (["--from", self.SID], "codex")):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                self.expand(*args, tool=tool)

    def test_fork_has_no_id_on_command_line(self):
        snap = load_snapshot_script()
        fg = {"pid": 0, "argv": ["claude", "--resume", "/x/%s.jsonl" % self.SID]}
        self.assertIsNotNone(snap.claude_session(fg))
        fg["argv"].append("--fork-session")
        self.assertIsNone(snap.claude_session(fg))


def line(kind=None, at=None, **more):
    return json.dumps(dict({"type": kind}, **({"timestamp": at} if at else {}), **more)) + "\n"


def route(provider, credential):
    return line("api-request-route", provider=provider, credential=credential)


class RecordedLogin(unittest.TestCase):
    START = 1797000000  # 2026-12-11T14:40:00Z
    BEFORE, AFTER = "2026-12-11T14:00:00.000Z", "2026-12-11T15:00:00.000Z"

    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = d.name
        for sub in ("sessions", "projects/-x"):
            os.makedirs(os.path.join(self.dir, sub))
        self.path = os.path.join(self.dir, "projects", "-x", "s1.jsonl")
        with open(os.path.join(self.dir, "sessions", "7.json"), "w") as f:
            json.dump({"pid": 7, "sessionId": "s1", "startedAt": self.START * 1000}, f)
        self.profiles = [{"tool": "claude", "name": "personal", "dir": self.dir, "type": "subscription"}] + PROFILES[1:]

    def write(self, *lines):
        with open(self.path, "w") as f:
            f.writelines(lines)

    def badge(self, **env):
        found = ap.badge_of_session("claude", dict({"CLAUDE_CONFIG_DIR": self.dir}, **env), 7, self.profiles)
        return found and found["name"]

    def reply(self, at, model="claude-x", **more):
        return line("assistant", at, message={"model": model}, **more)

    def test_badges(self):
        key, url = {"ANTHROPIC_API_KEY": "k"}, {"ANTHROPIC_BASE_URL": "http://127.0.0.1:1"}
        for logins, env, name in (
                ([("anthropic", "login")], {}, "personal"), ([("anthropic", "login")], key, "personal"),
                ([("anthropic", "key")], key, "api"), ([("unrecorded", "unrecorded"), ("anthropic", "key")], key, "api"),
                ([("customEndpoint", "token")], url, "air"), ([("customEndpoint", "login")], url, "?"),
                # Used before the start: this process has no key and no custom address.
                ([("anthropic", "key"), ("customEndpoint", "login"), ("anthropic", "login")], {}, "personal"),
                ([("anthropic", "login"), ("anthropic", "key")], {}, "personal"),
                # Both are possible: the last one in the list, with a note in the tooltip.
                ([("anthropic", "login"), ("anthropic", "key")], key, "api"),
                ([("anthropic", "key"), ("anthropic", "login")], key, "personal"),
                ([("anthropic", "key")], {}, "personal")):
            self.write(*[route(*l) for l in logins], self.reply(self.AFTER))
            self.assertEqual(self.badge(**env), name, (logins, env))

    def test_only_a_request_since_the_start_counts(self):
        used = route("anthropic", "key")
        for lines, last in (([], "personal"), ([used], "api"), ([used, self.reply(self.BEFORE)], "api"),
                            ([used, self.reply(self.AFTER, "<synthetic>")], "api"), ([self.reply(self.AFTER)], "personal"),
                            ([used, route("anthropic", "login")], "personal"), ([route("customEndpoint", "token")], "air")):
            self.write(*lines)
            self.assertIsNone(self.badge())
            # With a rejected key: the last used login, and the tooltip says that it is not certain.
            self.assertEqual(self.badge(ANTHROPIC_API_KEY="k"), last)
            tip = ap.badge_of_session("claude", {"CLAUDE_CONFIG_DIR": self.dir, "ANTHROPIC_API_KEY": "k"}, 7, self.profiles)["tip"]
            self.assertIn("not certain", tip)
        self.write(used, self.reply(self.AFTER, "<synthetic>", isApiErrorMessage=True))
        self.assertEqual(self.badge(ANTHROPIC_API_KEY="k"), "api")

    def test_broken_or_missing_files(self):
        self.write(line("user", self.AFTER, text='"api-request-route"'), '{broken "assistant"\n', '["assistant"]\n')
        self.assertIsNone(self.badge())
        self.assertEqual(ap.session_logins(self.dir, 8, {}), ([], False))
        os.remove(self.path)
        self.assertIsNone(self.badge())

    def test_reads_only_the_end_of_a_large_file(self):
        pad = line("user", self.AFTER, text="x" * 1000) * 2000
        self.write(route("anthropic", "login"), pad, self.reply(self.AFTER))
        self.assertIsNone(self.badge())
        self.write(pad, route("anthropic", "login"), self.reply(self.AFTER))
        self.assertEqual(self.badge(), "personal")

    def test_from_warns_about_another_login(self):
        here, work = self.profiles[0], self.profiles[1]
        api = next(p for p in PROFILES if p["name"] == "api" and p["tool"] == "claude")
        self.write(route("anthropic", "key"))
        self.assertIn("an API key", ap.login_change(here, self.path))
        self.assertIsNone(ap.login_change(api, self.path))
        self.write(route("anthropic", "key"), route("anthropic", "login"))
        self.assertIn("an API key", ap.login_change(here, self.path))
        self.write(route("anthropic", "login"))
        self.assertIsNone(ap.login_change(here, self.path))
        self.assertIn("another profile", ap.login_change(work, self.path))
        self.write(line("user", self.AFTER))
        self.assertIsNone(ap.login_change(here, self.path))


class Restore(unittest.TestCase):
    def setUp(self):
        self.snap = load_snapshot_script()
        self.snap.AP = ap  # in a Herdr home, the script finds it in the next mod folder
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        path = os.path.join(self.dir.name, "profiles.json")
        with open(path, "w") as f:
            json.dump({"profiles": ap.DEFAULTS}, f)
        old = self.snap.AP.PROFILES, self.snap.shutil.which
        self.snap.AP.PROFILES = path
        self.snap.shutil.which = lambda name: "/bin/" + name

        def back():
            self.snap.AP.PROFILES, self.snap.shutil.which = old
        self.addCleanup(back)

    def cmd(self, **agent):
        return self.snap.resume_command(dict({"kind": "claude", "session_id": "s1", "flags": []}, **agent))

    def test_commands(self):
        self.assertEqual(self.cmd(), "claude --resume s1")
        self.assertEqual(self.cmd(profile="claude-personal"), "claude --resume s1")
        self.assertEqual(self.cmd(profile="claude-work", flags=["--model", "opus"]), "claude-work --model opus --resume s1")
        self.assertEqual(self.cmd(kind="codex", profile="codex-work"), "codex-work resume s1")
        self.assertEqual(self.cmd(kind="codex", profile="codex-air"), "codex resume s1")

    def test_problems(self):
        self.assertIsNone(self.cmd(profile="claude-gone"))
        self.assertIsNone(self.cmd(config_dir="/elsewhere"))
        self.assertIsNone(self.cmd(unknown_login="x"))
        self.snap.shutil.which = lambda name: None
        self.assertIsNone(self.cmd(profile="claude-work"))


if __name__ == "__main__":
    unittest.main()
