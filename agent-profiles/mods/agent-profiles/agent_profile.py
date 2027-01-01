#!/usr/bin/env python3
"""Named logins ("profiles") for Claude Code and Codex.

  agent_profile.py init                  write the profiles file, if there is none
  agent_profile.py list                  list the profiles and whether each folder exists
  agent_profile.py setup <command>       make a profile's folder (claude-work, codex-api ...)
  agent_profile.py install [folder]      write the start commands (default: ~/.local/bin)
  agent_profile.py run <command> [args]  start the agent with that profile
                                         claude only: --from <session-id> as the first argument
                                         continues a copy of a conversation of any profile
  agent_profile.py detect                print the profile of each live agent in Herdr, and the
                                         saved usage limits of its login, as JSON
  agent_profile.py fetch                 ask Air and Codex for their usage limits and save them

A profile is a tool, a name and a configuration folder. Its command is "<tool>-<name>".
The profile of a running agent comes from the logins that Claude Code recorded in the
conversation, or else from the environment of its process. This script never
prints, saves or logs the values of keys and tokens.

Other mods import this file for resolve(), config_dir() and identify().
"""
import ctypes
import datetime
import glob
import json
import os
import re
import shlex
import shutil
import struct
import subprocess
import sys

HOME = os.path.expanduser("~")
PROFILES = os.environ.get("AGENT_PROFILES_FILE", os.path.join(HOME, ".config", "agent-profiles", "profiles.json"))
KEYCHAIN_SERVICE = "agent-profiles"
DIR_VAR = {"claude": "CLAUDE_CONFIG_DIR", "codex": "CODEX_HOME"}
DEFAULT_DIR = {"claude": os.path.join(HOME, ".claude"), "codex": os.path.join(HOME, ".codex")}
AIR_AGENT = {"claude": "claude-code", "codex": "codex"}
AIR_NAMES = {"claude": "claude", "claude-code": "claude", "claude-agent": "claude",
             "codex": "codex", "openai-codex": "codex"}
# Variables that select a login. A start command removes all of them first.
LOGIN_VARS = ["ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "CLAUDE_CODE_OAUTH_TOKEN",
              "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY",
              "OPENAI_API_KEY", "OPENAI_BASE_URL", "CODEX_API_KEY", "CODEX_ACCESS_TOKEN"]
# Variables that make Claude Code use another login than the one in its folder.
OVERRIDES = ["ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "CLAUDE_CODE_OAUTH_TOKEN",
             "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY"]
LINKED = ["settings.json", "CLAUDE.md", "skills", "plugins", "agents", "commands"]
DEFAULTS = [
    {"tool": "claude", "name": "personal", "dir": "~/.claude", "type": "subscription"},
    {"tool": "claude", "name": "work", "dir": "~/.claude-work", "type": "subscription"},
    {"tool": "claude", "name": "air", "dir": "~/.claude-air", "type": "air"},
    {"tool": "claude", "name": "api", "dir": "~/.claude-api", "type": "api"},
    {"tool": "codex", "name": "personal", "dir": "~/.codex-personal", "type": "subscription"},
    {"tool": "codex", "name": "work", "dir": "~/.codex-work", "type": "subscription"},
    {"tool": "codex", "name": "air", "dir": "~/.codex", "type": "air"},
    {"tool": "codex", "name": "api", "dir": "~/.codex-api", "type": "api"},
]
TYPES = {"subscription": "Subscription", "air": "JetBrains Air", "api": "API key"}


# ---------------------------------------------------------------- profiles

def norm(path):
    return os.path.normpath(os.path.expanduser(path))


def command_of(p):
    return "%s-%s" % (p["tool"], p["name"])


def read_profiles():
    """The profiles in the file, or [] without a (valid) file."""
    try:
        with open(PROFILES) as f:
            items = json.load(f)["profiles"]
    except (OSError, ValueError, KeyError, TypeError):
        return []
    return [dict(p, dir=norm(p["dir"])) for p in items
            if isinstance(p, dict) and p.get("tool") in DIR_VAR and p.get("dir")
            and re.match(r"^[A-Za-z0-9_-]+$", str(p.get("name", "")))]


def find(command, profiles=None):
    return next((p for p in (read_profiles() if profiles is None else profiles) if command_of(p) == command), None)


# ---------------------------------------------------------------- processes

def parse_procargs(buf):
    """argv and environment from a macOS KERN_PROCARGS2 buffer: argc, the program's path,
    padding, then the arguments and the environment, each ended by a zero byte."""
    argc = struct.unpack("i", buf[:4])[0]
    rest = buf[4:]
    rest = rest[rest.index(b"\0"):].lstrip(b"\0")
    parts = rest.split(b"\0")
    argv = [a.decode("utf-8", "replace") for a in parts[:argc]]
    env = {}
    for item in parts[argc:]:
        if not item:
            break
        k, eq, v = item.decode("utf-8", "replace").partition("=")
        if eq:
            env[k] = v
    return argv, env


def process(pid):
    """(argv, environment) of a process of this user, or (None, None) if it is unreadable."""
    try:
        pid = int(pid)
        if sys.platform == "darwin":
            libc = ctypes.CDLL(None, use_errno=True)
            mib = (ctypes.c_int * 3)(1, 49, pid)  # CTL_KERN, KERN_PROCARGS2
            size = ctypes.c_size_t(0)
            if libc.sysctl(mib, 3, None, ctypes.byref(size), None, 0) != 0 or not size.value:
                return None, None
            buf = ctypes.create_string_buffer(size.value)
            if libc.sysctl(mib, 3, buf, ctypes.byref(size), None, 0) != 0:
                return None, None
            argv, env = parse_procargs(buf.raw[:size.value])
        else:
            with open("/proc/%d/cmdline" % pid, "rb") as f:
                argv = [a.decode("utf-8", "replace") for a in f.read().split(b"\0")[:-1]]
            with open("/proc/%d/environ" % pid, "rb") as f:
                env = dict(i.decode("utf-8", "replace").split("=", 1) for i in f.read().split(b"\0") if b"=" in i)
    except (OSError, ValueError, TypeError, struct.error, AttributeError):
        return None, None
    # The system can hide the environment. An empty one says nothing about the login.
    return argv, env or None


def children(pid):
    p = subprocess.run(["ps", "-axo", "pid=,ppid="], capture_output=True, text=True, timeout=10)
    pairs = [line.split() for line in p.stdout.splitlines()]
    return [int(c[0]) for c in pairs if len(c) == 2 and c[1] == str(pid)]


def tool_of(argv):
    """"claude" or "codex" if the command line starts that agent, also through node."""
    for a in (argv or [])[:2]:
        name = os.path.basename(a)
        if name in DIR_VAR:
            return name
        if name.startswith("codex-"):
            return "codex"
    return None


def air_tool(argv):
    """The agent that `air agents run <agent>` starts, or None."""
    argv = argv or []
    if len(argv) > 3 and os.path.basename(argv[0]) == "air" and argv[1:3] == ["agents", "run"]:
        return AIR_NAMES.get(argv[3])
    return None


def strip_air(argv):
    """The command line without what Air adds, and whether Air added anything. Air passes its
    token in --settings, so this part must never reach a file."""
    out, found, i = [], False, 0
    while i < len(argv):
        a = argv[i]
        nxt = argv[i + 1] if i + 1 < len(argv) else ""
        if a == "--settings" and nxt.lstrip().startswith("{") and "ANTHROPIC_" in nxt:
            found, i = True, i + 2
        elif a.startswith("--settings={") and "ANTHROPIC_" in a:
            found, i = True, i + 1
        elif a == "--plugin-dir" and "/.jetbrains-central/" in nxt:
            found, i = True, i + 2
        elif a == "--profile" and nxt.startswith("air-run-"):
            found, i = True, i + 2
        elif a == "-c" and re.match(r"model_providers?(\.|=)", nxt):
            # Without the air-run profile these are the person's own settings.
            if any(x.startswith("air-run-") for x in argv):
                found, i = True, i + 2
            else:
                out, i = out + [a], i + 1
        else:
            out, i = out + [a], i + 1
    return out, found


def resolve(fg):
    """The agent behind a terminal's foreground program. `air agents run` stays in front of
    the agent it starts: then this gives the agent's own pid and command line. The result has
    no Air arguments, and "air": True if the agent runs through Air."""
    if not fg or not fg.get("argv"):
        return fg
    argv = fg["argv"]
    tool = air_tool(argv)
    if tool:
        for pid in children(fg.get("pid")) if fg.get("pid") else []:
            child, _env = process(pid)
            if child and tool_of(child) == tool:
                return dict(fg, pid=pid, argv=strip_air(child)[0], name=tool, air=True)
        # The agent is not up yet (or already gone): its command line follows the "--".
        extra = argv[argv.index("--") + 1:] if "--" in argv else []
        return dict(fg, pid=None, argv=[tool] + extra, name=tool, air=True)
    clean, found = strip_air(argv)
    return dict(fg, argv=clean, air=True) if found else fg


def config_dir(tool, env):
    """The configuration folder of an agent with this environment."""
    value = (env or {}).get(DIR_VAR[tool])
    return norm(value) if value else DEFAULT_DIR[tool]


def state_file(folder):
    # Claude Code keeps .claude.json next to its default folder, and inside any other folder.
    return os.path.join(HOME, ".claude.json") if folder == DEFAULT_DIR["claude"] else os.path.join(folder, ".claude.json")


def key_approved(folder, key):
    """True if the person let Claude Code use this API key (it keeps the key's last part)."""
    try:
        with open(state_file(folder)) as f:
            approved = (json.load(f).get("customApiKeyResponses") or {}).get("approved") or []
    except (OSError, ValueError, AttributeError):
        return False
    return any(part and key.endswith(part) for part in approved)


def identify(tool, env, air=False, profiles=None):
    """(profile, reason): the profile an agent uses, or None and why it is unknown."""
    if env is None:
        return None, "The environment of the process is not readable"
    folder = config_dir(tool, env)
    p = next((p for p in (read_profiles() if profiles is None else profiles)
              if p["tool"] == tool and p["dir"] == folder), None)
    short = folder.replace(HOME, "~", 1)
    if not p:
        return None, "No profile has the folder %s" % short
    kind = p.get("type", "subscription")
    if air and kind != "air":
        return None, "The agent uses Air with the folder of the profile %s" % p["name"]
    if tool == "claude" and not air:
        if kind == "air":
            return None, "The agent uses the Air folder without Air"
        if any(env.get(v) for v in OVERRIDES):
            return None, "The environment selects another login than the profile %s" % p["name"]
        key = env.get("ANTHROPIC_API_KEY")
        if kind == "subscription" and key and key_approved(folder, key):
            return None, "The agent uses an API key with the folder of the profile %s" % p["name"]
        if kind == "api" and not key:
            return None, "The agent has no API key"
    return p, None


TAIL = 1 << 20  # Claude Code writes the list again near the end of the file.


def recorded_logins(path, since=0):
    """(logins, requested): the (provider, credential) pairs that a Claude Code conversation used,
    and whether it sent a request after `since` (seconds). Claude Code keeps the logins in the
    order of their first use, so the last one is not always the latest one."""
    logins, requested = [], False
    try:
        with open(path, "rb") as f:
            size = f.seek(0, os.SEEK_END)
            f.seek(max(0, size - TAIL))
            lines = f.read().split(b"\n")
    except OSError:
        return logins, requested
    for line in lines[1:] if size > TAIL else lines:  # the first one can be cut in the middle
        if b'"api-request-route"' not in line and b'"assistant"' not in line:
            continue
        try:
            item = json.loads(line)
            if item.get("type") == "api-request-route":
                login = (item.get("provider"), item.get("credential"))
                if login[1] not in (None, "none", "unrecorded") and login not in logins:
                    logins.append(login)
            elif item.get("type") == "assistant" and not requested:
                # Claude Code also writes messages of its own, without a request.
                sent = item.get("isApiErrorMessage") or item["message"].get("model") != "<synthetic>"
                when = datetime.datetime.fromisoformat(item["timestamp"].replace("Z", "+00:00")).timestamp()
                requested = bool(sent) and when >= since
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
    return logins, requested


def kind_of_login(login):
    """The profile type of a recorded login, or None if it can be more than one."""
    provider, credential = login
    if provider == "anthropic":
        return {"login": "subscription", "key": "api"}.get(credential)
    # Air sends the requests through an address on this computer, with a token.
    return "air" if login == ("customEndpoint", "token") else None


def session_of(folder, pid):
    """(session ID, start time) of a running Claude Code process, or (None, None)."""
    try:
        with open(os.path.join(folder, "sessions", "%d.json" % int(pid))) as f:
            session = json.load(f)
        return str(session["sessionId"]), session["startedAt"] / 1000
    except (OSError, ValueError, KeyError, TypeError):
        return None, None


def session_logins(folder, pid, env):
    """(logins, requested) of a running Claude Code session. If it sent a request since it started,
    these are the logins that it can have used since then. If not, these are all logins of the
    conversation."""
    sid, started = session_of(folder, pid)
    if not sid:
        return [], False
    files = glob.glob(os.path.join(glob.escape(folder), "projects", "*", glob.escape(sid) + ".jsonl"))
    logins, requested = recorded_logins(max(files, key=os.path.getmtime), started) if files else ([], False)
    if not requested or not logins:
        return logins, False
    try:
        with open(os.path.join(folder, "settings.json")) as f:
            settings = json.load(f)
        extra = settings.get("env") or {}
        helper = settings.get("apiKeyHelper")
    except (OSError, ValueError, AttributeError):
        extra, helper = {}, None
    # The list also contains the logins from before the start. Drop what this process cannot use.
    address = env.get("ANTHROPIC_BASE_URL") or extra.get("ANTHROPIC_BASE_URL")
    key = env.get("ANTHROPIC_API_KEY") or extra.get("ANTHROPIC_API_KEY") or helper
    return [l for l in logins if (address or l[0] != "customEndpoint") and (key or l[1] != "key")], True


def badge_of_session(tool, env, pid, profiles):
    """The badge from the recorded logins of a Claude Code session, or None without a record."""
    folder = config_dir(tool, env)
    here = next((p for p in profiles if p["tool"] == tool and p["dir"] == folder), None)
    where = "in the folder %s" % folder.replace(HOME, "~", 1)
    logins, requested = session_logins(folder, pid, env)
    subscription = here and here.get("type", "subscription") == "subscription"
    guess = None
    if not requested:
        import agent_limits
        # Only a subscription login has these limits.
        if subscription and agent_limits.has_limits(*session_of(folder, pid)):
            return badge(here)
        key = env.get("ANTHROPIC_API_KEY")
        if not key or not subscription or key_approved(folder, key):
            return None
        # The person rejected the key, but a session from before that still uses it.
        guess = "it sent no request since it started"
    if subscription and not logins:
        reason = guess or "the process cannot use the recorded logins"
        return dict(badge(here), tip="%s · not certain: %s" % (badge(here)["tip"], reason))
    kinds = [k for k in map(kind_of_login, logins) if k]
    if requested and len({kind_of_login(l) for l in logins}) != 1:
        guess = "the conversation used more than one login"
    # The list has the order of the first use, so the last one is probably the latest one.
    kind = kinds[-1] if kinds else None
    found = None
    if here and kind and here.get("type", "subscription") == kind:
        found = badge(here)
    elif kind in ("api", "air"):
        same = [p for p in profiles if p["tool"] == tool and p.get("type") == kind]
        one = same[0] if len(same) == 1 else {"name": kind}
        found = {"name": one["name"], "color": one.get("color"), "tip": "%s, %s" % (TYPES[kind], where), "type": kind}
    if not found:
        return {"name": "?", "color": None, "tip": "The recorded logins of the conversation fit no profile, %s" % where}
    if guess:
        found["tip"] += " · last used login, not certain: %s" % guess
    return found


def badge(p):
    tip = [command_of(p), TYPES.get(p.get("type"), p.get("type") or ""), organization(p)]
    return {"name": p["name"], "color": p.get("color"), "tip": " · ".join(x for x in tip if x),
            "type": p.get("type", "subscription")}


def organization(p):
    if p["tool"] != "claude" or p.get("type", "subscription") != "subscription":
        return None
    try:
        with open(state_file(p["dir"])) as f:
            return (json.load(f).get("oauthAccount") or {}).get("organizationName")
    except (OSError, ValueError, AttributeError):
        return None


# ---------------------------------------------------------------- commands

def core_terminals():
    req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "terminal.list", "params": {}})
    p = subprocess.run(["hc", "connect", "--json"], input=req + "\n", capture_output=True, text=True, timeout=20)
    for line in p.stdout.splitlines():
        if line.strip().startswith("{"):
            msg = json.loads(line)
            if msg.get("id") == 1 and "result" in msg:
                r = msg["result"]
                return r if isinstance(r, list) else r.get("terminals", [])
    raise RuntimeError("no answer from herdr-core")


def detect(terminals, profiles, logins=None):
    """{address: badge} for each live agent on this computer. For each agent with a known login,
    `logins` gets {address: (tool, type, folder, session ID)}."""
    out = {}
    if not profiles:
        return out
    for t in terminals:
        fg = resolve(t.get("foreground"))
        tool = tool_of((fg or {}).get("argv"))
        if t.get("state") != "live" or not tool or "/" in t["address"]:
            continue
        env = process(fg.get("pid"))[1] if fg.get("pid") else None
        if tool == "claude" and env is not None and not fg.get("air"):
            found = badge_of_session(tool, env, fg["pid"], profiles)
        else:
            found = None
        if not found:
            p, reason = identify(tool, env, bool(fg.get("air")), profiles)
            found = badge(p) if p else {"name": "?", "color": None, "tip": reason}
        out[t["address"]] = found
        if logins is not None and found.get("type"):
            folder = config_dir(tool, env)
            sid = session_of(folder, fg.get("pid"))[0] if tool == "claude" else None
            logins[t["address"]] = (tool, found["type"], folder, sid)
    return out


def login_env(p, environ):
    """The environment for an agent with this profile, without an API key."""
    env = {k: v for k, v in environ.items() if k not in LOGIN_VARS}
    var = DIR_VAR[p["tool"]]
    # A set variable changes where Claude Code looks for its login, even with the default value.
    env.pop(var, None)
    if p["dir"] != DEFAULT_DIR[p["tool"]]:
        env[var] = p["dir"]
    return env


def start(p, args, environ):
    """(argv, environment) that start the agent."""
    env = login_env(p, environ)
    # An Air profile in Codex's default folder: config.toml there selects Air, so start plain codex.
    if p.get("type") == "air" and p["dir"] != DEFAULT_DIR["codex"]:
        return ["air", "agents", "run", AIR_AGENT[p["tool"]], "--"] + args, env
    if p.get("type") == "api" and p["tool"] == "claude":
        r = subprocess.run(["security", "find-generic-password", "-s", KEYCHAIN_SERVICE, "-a", command_of(p), "-w"],
                           capture_output=True, text=True)
        key = r.stdout.strip()
        if r.returncode != 0 or not key:
            fail("no key in the Keychain for %s. This command asks for it and saves it:\n  %s"
                 % (command_of(p), keychain_command(p)))
        env["ANTHROPIC_API_KEY"] = key
    return [p["tool"]] + args, env


def find_conversation(sid, profiles):
    """The newest file of a Claude Code conversation in the folders of all profiles, or None."""
    folders = {DEFAULT_DIR["claude"]} | {p["dir"] for p in profiles if p["tool"] == "claude"}
    files = [f for d in folders for f in glob.glob(os.path.join(glob.escape(d), "projects", "*", sid + ".jsonl"))]
    return max(files, key=os.path.getmtime, default=None)


def login_change(p, path):
    """A warning if the conversation used another login than this profile, or None."""
    target = p.get("type", "subscription")
    names = {"api": "an API key", "air": "JetBrains Air", "subscription": "a subscription login"}
    used = []
    for login in recorded_logins(path)[0]:
        kind = kind_of_login(login)
        if kind == "subscription" and not path.startswith(os.path.join(p["dir"], "")):
            used.append("the login of another profile")
        elif kind != target:
            used.append(names.get(kind, "another login"))
    if not used:
        return None
    return ("this conversation also used %s, and %s uses %s. If they belong to different organizations, Claude can "
            "refuse to continue it (error 403). The old conversation does not change."
            % (" and ".join(dict.fromkeys(used)), command_of(p), names.get(target, target)))


def warn(text):
    print("agent-profile: " + text, file=sys.stderr)
    # Claude Code can clear the screen when it starts, so wait until the person read it.
    if sys.stdin.isatty() and sys.stderr.isatty():
        try:
            print("Press Enter to continue, or Ctrl+C to stop. ", end="", file=sys.stderr, flush=True)
            sys.stdin.readline()
        except KeyboardInterrupt:
            print(file=sys.stderr)
            sys.exit(130)


def expand_from(p, args, profiles):
    """The arguments with `--from <session-id>` replaced. Claude Code then writes a copy of the
    conversation in this profile's folder, and does not change the old file."""
    first = args[0] if args else ""
    if first != "--from" and not first.startswith("--from="):
        return args
    if p["tool"] != "claude":
        fail("--from works only with Claude Code: Codex does not open conversations of another profile")
    if first == "--from":
        sid, rest = (args[1] if len(args) > 1 else ""), args[2:]
    else:
        sid, rest = first.split("=", 1)[1], args[1:]
    if not re.match(r"^[0-9a-fA-F]{8}(-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}$", sid):
        fail("--from needs a session ID. Claude Code prints it when it closes")
    path = find_conversation(sid, profiles)
    if not path:
        fail("no profile has a conversation with the ID %s" % sid)
    change = login_change(p, path)
    if change:
        warn(change)
    return ["--resume", path, "--fork-session"] + rest


def keychain_command(p):
    return "security add-generic-password -U -s %s -a %s -w" % (KEYCHAIN_SERVICE, command_of(p))


def fail(msg):
    print("agent-profile: " + msg, file=sys.stderr)
    sys.exit(1)


def need(command):
    p = find(command)
    if not p:
        fail("no profile %s in %s" % (command, PROFILES))
    return p


def codex_config_without_air(text):
    """config.toml without the provider that sends requests through Air."""
    out, skip = [], False
    for line in text.splitlines():
        table = re.match(r"\s*\[+\s*([^\]]+?)\s*\]+", line)
        if table:
            skip = bool(re.match(r"model_providers\.[\"']?wire\b|marketplaces\.[\"']?air\b|plugins\..*@air[\"']?", table.group(1)))
        if skip or re.match(r"\s*model_provider\s*=\s*[\"']wire[\"']", line):
            continue
        out.append(line)
    return "\n".join(out) + "\n"


def write_private(path, text):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(text)


def cmd_init():
    if os.path.exists(PROFILES):
        print("kept " + PROFILES)
        return
    os.makedirs(os.path.dirname(PROFILES), exist_ok=True)
    write_private(PROFILES, json.dumps({"profiles": DEFAULTS}, indent=2) + "\n")
    print("wrote " + PROFILES)


def cmd_setup(command):
    p = need(command)
    folder, base = p["dir"], DEFAULT_DIR[p["tool"]]
    if folder == base:
        print("%s uses the default folder %s; nothing to set up" % (command, folder))
        return
    os.makedirs(folder, mode=0o700, exist_ok=True)
    if p["tool"] == "claude":
        for name in LINKED:
            src, dst = os.path.join(base, name), os.path.join(folder, name)
            if os.path.exists(src) and not os.path.lexists(dst):
                os.symlink(src, dst)
                print("linked %s" % dst)
        dst = state_file(folder)
        if not os.path.exists(dst):
            try:
                with open(state_file(base)) as f:
                    servers = json.load(f).get("mcpServers") or {}
            except (OSError, ValueError):
                servers = {}
            write_private(dst, json.dumps({"mcpServers": servers}, indent=2) + "\n")
            print("copied %d MCP servers to %s" % (len(servers), dst))
    else:
        dst = os.path.join(folder, "config.toml")
        src = os.path.join(base, "config.toml")
        if os.path.exists(src) and not os.path.exists(dst):
            with open(src) as f:
                write_private(dst, codex_config_without_air(f.read()))
            print("copied the configuration to %s, without the Air provider" % dst)
    if p.get("type") == "api":
        print("next: " + (keychain_command(p) if p["tool"] == "claude" else command + " login --with-api-key"))
    elif p.get("type") != "air":
        print("next: %s, then log in" % (command if p["tool"] == "claude" else command + " login"))


def cmd_install(folder):
    folder = norm(folder)
    os.makedirs(folder, exist_ok=True)
    me = os.path.realpath(__file__)
    for p in read_profiles():
        path = os.path.join(folder, command_of(p))
        mark = "# made by agent-profiles"
        if os.path.lexists(path):
            try:
                with open(path) as f:
                    mine = mark in f.read(200)
            except (OSError, UnicodeDecodeError):
                mine = False
            if not mine:
                print("skipped %s: another program has this name" % path)
                continue
        with open(path, "w") as f:
            f.write('#!/bin/sh\n%s\nexec python3 %s run %s "$@"\n' % (mark, shlex.quote(me), command_of(p)))
        os.chmod(path, 0o755)
        print("wrote " + path)


def cmd_list():
    for p in read_profiles():
        print("%-16s %-13s %s%s" % (command_of(p), TYPES.get(p.get("type"), "?"), p["dir"].replace(HOME, "~", 1),
                                    "" if os.path.isdir(p["dir"]) else "  (not set up)"))


def main(argv):
    cmd, rest = (argv[0], argv[1:]) if argv else ("help", [])
    if cmd == "init":
        cmd_init()
    elif cmd == "list":
        cmd_list()
    elif cmd == "setup" and len(rest) == 1:
        cmd_setup(rest[0])
    elif cmd == "install" and len(rest) < 2:
        cmd_install(rest[0] if rest else os.path.join(HOME, ".local", "bin"))
    elif cmd == "run" and rest:
        p = need(rest[0])
        if not os.path.isdir(p["dir"]):
            fail("the folder %s does not exist. Set it up with: python3 %s setup %s"
                 % (p["dir"], shlex.quote(os.path.realpath(__file__)), rest[0]))
        args, env = start(p, expand_from(p, rest[1:], read_profiles()), os.environ)
        if not shutil.which(args[0]):
            fail("%s is not on the PATH" % args[0])
        os.execvpe(args[0], args, env)
    elif cmd in ("detect", "fetch"):
        import agent_limits
        # Herdr can start this script with a short PATH.
        os.environ["PATH"] = os.pathsep.join([os.path.join(HOME, ".local/bin"), "/opt/homebrew/bin", "/usr/local/bin",
                                              os.environ.get("PATH", "/usr/bin:/bin")])
        profiles = read_profiles()
        if cmd == "fetch":
            for problem in agent_limits.fetch(profiles, login_env):
                print(problem, file=sys.stderr)
            return
        logins = {}
        agents = detect(core_terminals(), profiles, logins) if profiles else {}
        json.dump({"agents": agents, "limits": agent_limits.of_agents(logins, profiles)}, sys.stdout)
    else:
        print(__doc__)
        sys.exit(0 if cmd in ("help", "-h", "--help") else 2)


if __name__ == "__main__":
    main(sys.argv[1:])
