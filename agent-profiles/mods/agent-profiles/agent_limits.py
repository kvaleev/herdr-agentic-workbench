"""The usage limits of the logins, for agent_profile.py.

  save-limits.sh   saves what Claude Code gives its status line, one file for each session
  fetch()          asks Air and Codex for their limits, and saves the numbers
  of_agent()       reads the saved numbers for the login of one agent

The saved Air and Codex files contain only numbers and times. Nothing here reads a key or a token.
"""
import glob
import json
import os
import shutil
import subprocess
import threading
import time

STATE = os.environ.get("AGENT_PROFILES_STATE", os.path.expanduser("~/.local/state/agent-profiles"))
OLD_FILES = 8 * 86400  # longer than the weekly limit
OLD_ANSWER = 3600      # an Air or Codex answer after that is not shown
TOGETHER = 600         # Claude Code readings this close in time are compared with each other
WARN, ALERT = 80, 95   # percent


def load(path):
    try:
        with open(path) as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save(name, data):
    os.makedirs(STATE, mode=0o700, exist_ok=True)
    path = os.path.join(STATE, name)
    tmp = "%s.%d" % (path, os.getpid())
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w") as f:
        json.dump(data, f)
    os.replace(tmp, path)


def level(percent):
    return 2 if percent >= ALERT else 1 if percent >= WARN else 0


def clock(seconds, now):
    """"15:40" today, or "Mon 4 Jan 09:00"."""
    t = time.localtime(seconds)
    if time.strftime("%F", t) == time.strftime("%F", time.localtime(now)):
        return time.strftime("%H:%M", t)
    return time.strftime("%a ", t) + str(t.tm_mday) + time.strftime(" %b %H:%M", t)


def window(label, percent, resets, now):
    value = "%d%%" % round(percent)
    return {"label": label, "value": value, "level": level(percent),
            "tip": "%s %s%s" % (label, value, " (resets %s)" % clock(resets, now) if resets else "")}


# ---------------------------------------------------------------- saved numbers

def claude_readings(folder):
    """[(time, session)] of the sessions with this configuration folder that sent a request."""
    out = []
    for path in glob.glob(os.path.join(glob.escape(STATE), "sessions", "*.json")):
        s = load(path)
        # Before its first request, a session can have older numbers.
        if s.get("rate_limits") and (s.get("cost") or {}).get("total_api_duration_ms") \
                and str(s.get("transcript_path", "")).startswith(os.path.join(folder, "")):
            try:
                out.append((os.path.getmtime(path), s))
            except OSError:
                pass
    return out


def claude_limits(folder, now):
    """(parts, time of the numbers) of a Claude Code subscription."""
    parts, newest = [], None
    readings = claude_readings(folder)
    for key, label in (("five_hour", "5h"), ("seven_day", "week")):
        found = []
        for at, s in readings:
            w = s["rate_limits"].get(key) or {}
            if isinstance(w.get("used_percentage"), (int, float)) and (w.get("resets_at") or 0) > now:
                found.append((at, w["used_percentage"], w["resets_at"]))
        if not found:
            continue
        # All sessions of a login share the limit. An idle session can write its old, lower number
        # again, so the highest one of the latest readings is right.
        last = max(at for at, _, _ in found)
        percent, resets = max((p, r) for at, p, r in found if last - at <= TOGETHER)
        parts.append(window(label, percent, resets, now))
        newest = max(newest or 0, last)
    return parts, newest


def has_limits(session_id, since):
    """True if Claude Code gave the limits of a subscription to this session after `since`."""
    path = os.path.join(STATE, "sessions", "%s.json" % session_id)
    try:
        return bool(session_id and os.path.getmtime(path) >= since and load(path).get("rate_limits"))
    except OSError:
        return False


def session_cost(session_id):
    path = os.path.join(STATE, "sessions", "%s.json" % session_id)
    cost = (load(path).get("cost") or {}).get("total_cost_usd")
    if not session_id or not isinstance(cost, (int, float)):
        return []
    value = "≈ $%.2f this session" % cost
    return [{"label": "", "value": value, "level": 0,
             "tip": "%s, estimated by Claude Code from list prices" % value}]


def air_limits(now):
    a = load(os.path.join(STATE, "air.json"))
    if not a or now - a["at"] > OLD_ANSWER or a["resets"] <= now:
        return [], None
    value = "%d / %d credits" % (a["used"], a["max"])
    tip = "%s (resets %s)" % (value, clock(a["resets"], now))
    if a["extra"]:
        tip += ", and %d extra credits" % a["extra"]
    percent = 100 * a["used"] / a["max"]
    return [{"label": "", "value": value, "level": 0 if a["extra"] else level(percent), "tip": tip}], a["at"]


def codex_limits(name, now):
    c = load(os.path.join(STATE, "codex-%s.json" % name))
    if not c or now - c["at"] > OLD_ANSWER:
        return [], None
    return [window(w["label"], w["used"], w["resets"], now) for w in c["windows"]
            if not w["resets"] or w["resets"] > now], c["at"]


def of_login(p, now):
    """(parts, time) of a profile whose limits do not depend on a session."""
    kind = p.get("type", "subscription")
    if kind == "air":
        return air_limits(now)
    if kind == "subscription":
        return claude_limits(p["dir"], now) if p["tool"] == "claude" else codex_limits(p["name"], now)
    return [], None


def line(name, parts, at, now):
    return "%s: %s%s" % (name, " · ".join(x["tip"] for x in parts), " · as of %s" % clock(at, now) if at else "")


def of_agents(agents, profiles, now=None):
    """{address: {"parts": [...], "tip": text}} for the agents whose login has numbers.
    `agents` is {address: (tool, type, profile folder, session ID)}."""
    now = now or time.time()
    logins = {}  # one entry for each login; all Air profiles share one
    for p in profiles:
        key = "air" if p.get("type") == "air" else (p["tool"], p["dir"])
        if key not in logins:
            name = "JetBrains Air" if key == "air" else "%s %s" % (p["tool"], p["name"])
            logins[key] = (name,) + of_login(p, now)
    out = {}
    for address, (tool, kind, folder, sid) in agents.items():
        key = "air" if kind == "air" else (tool, folder)
        if kind == "api":
            name, parts, at = "This session", session_cost(sid), None
        else:
            name, parts, at = logins.get(key, ("", [], None))
        if not parts:
            continue
        others = [line(n, ps, t, now) for k, (n, ps, t) in logins.items() if ps and (kind == "api" or k != key)]
        out[address] = {"parts": [{k: x[k] for k in ("label", "value", "level")} for x in parts],
                        "tip": "\n".join([line(name, parts, at, now)] + others)}
    return out


# ---------------------------------------------------------------- questions to Air and Codex

def parse_air(text, now):
    """The numbers from `air limit --json`, without the address and the organization."""
    d = json.loads(text)
    q = d["tariff_quota"]
    if float(q["maximum"]) <= 0:
        raise ValueError("no credit limit")
    return {"at": now, "used": float(q["current"]), "max": float(q["maximum"]), "resets": d["refill_next"] / 1000,
            "extra": float((d.get("top_up_quota") or {}).get("available") or 0)}


def parse_codex(result, now):
    limits = result.get("rateLimits") or {}
    windows = []
    for key in ("primary", "secondary"):
        w = limits.get(key)
        if w:
            minutes = w.get("windowDurationMins") or 0
            label = ("week" if minutes == 10080 else "%dd" % round(minutes / 1440) if minutes >= 1440
                     else "%dh" % round(minutes / 60) if minutes >= 60 else "limit")
            windows.append({"label": label, "used": w["usedPercent"], "resets": w.get("resetsAt")})
    return {"at": now, "windows": windows}


def ask_codex(env, timeout=20):
    """The answer of Codex to account/rateLimits/read. Codex does the request with its own login."""
    p = subprocess.Popen(["codex", "app-server"], env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True)
    timer = threading.Timer(timeout, p.kill)
    timer.start()
    try:
        for m in ({"id": 0, "method": "initialize", "params": {"clientInfo": {"name": "agent-profiles", "version": "1"}}},
                  {"method": "initialized"}, {"id": 1, "method": "account/rateLimits/read"}):
            p.stdin.write(json.dumps(m) + "\n")
        p.stdin.flush()
        for text in p.stdout:
            m = json.loads(text)
            if m.get("id") == 1 and "method" not in m:
                if "result" not in m:
                    raise ValueError((m.get("error") or {}).get("message", "no limits"))
                return m["result"]
        raise ValueError("no answer")
    finally:
        timer.cancel()
        p.kill()
        p.wait()
        p.stdout.close()
        try:
            p.stdin.close()
        except OSError:
            pass


def fetch(profiles, login_env):
    """Ask Air and each Codex subscription once. Returns the problems, for the log. After a
    problem the last numbers stay until they are an hour old."""
    problems = []
    ready = [p for p in profiles if os.path.isdir(p["dir"])]
    if any(p.get("type") == "air" for p in ready) and shutil.which("air"):
        try:
            r = subprocess.run(["air", "limit", "--json"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20)
            save("air.json", parse_air(r.stdout, time.time()))
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as e:
            problems.append("Air: %s" % type(e).__name__)
    for p in ready:
        if p["tool"] == "codex" and p.get("type", "subscription") == "subscription" and shutil.which("codex"):
            try:
                save("codex-%s.json" % p["name"], parse_codex(ask_codex(login_env(p, os.environ)), time.time()))
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
                problems.append("codex %s: %s" % (p["name"], e))
    for path in glob.glob(os.path.join(glob.escape(STATE), "sessions", "*")):
        try:
            if time.time() - os.path.getmtime(path) > OLD_FILES:
                os.remove(path)
        except OSError:
            pass
    return problems
