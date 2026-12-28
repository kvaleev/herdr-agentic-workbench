#!/usr/bin/env python3
"""Prints, for every live Claude Code and Codex terminal, what the agent board shows.

Output: {"agents": {address: {kind, session, title, ask, said, doing, pr, at, status_ms, cwd}}}
  title  the session's title (Claude's ai-title, Codex's thread title)
  ask    the last thing the person asked
  said   the start of the agent's last message
  doing  the tool it is running now ("editing main.js"), if its last step is a tool call
  pr     {number, url} of a pull request the session linked, if any
Transcripts are read from the end only, and results are cached by file size and time.
"""
import glob
import json
import os
import re
import sqlite3
import subprocess
import sys
import time

HOME = os.path.expanduser("~")
CACHE = os.path.join(HOME, ".cache", "herdr-board", "cache.json")
TAIL = 400_000
VERSION = 3
SUB_RUNNING_S = 15 * 60   # an unfinished sub-agent silent this long is taken as gone
SUB_RECENT_S = 30 * 60    # finished sub-agents counted as "recent"
# Herdr may start this script with a short PATH; look for hc where it is usually installed.
os.environ["PATH"] = os.pathsep.join([os.path.join(HOME, ".local/bin"), "/opt/homebrew/bin", "/usr/local/bin",
                                      os.environ.get("PATH", "/usr/bin:/bin")])


def load_agent_profiles():
    """The agent-profiles mod's script, if that mod is installed next to this one or in the
    Herdr home. Without it, every agent is read from the default folders."""
    here = os.path.dirname(os.path.realpath(__file__))
    app = os.environ.get("HERDR_APP_HOME", os.path.join(HOME, ".config", "herdr-app"))
    for mods in (os.path.dirname(here), os.path.join(app, "mods")):
        folder = os.path.join(mods, "agent-profiles")
        if os.path.isfile(os.path.join(folder, "agent_profile.py")):
            sys.dont_write_bytecode = True  # Herdr reloads a mod when a file in its folder changes
            sys.path.insert(0, folder)
            try:
                import agent_profile
                return agent_profile
            except (ImportError, SyntaxError):
                sys.path.remove(folder)
    return None


AP = load_agent_profiles()


def config_folder(kind, fg):
    """The configuration folder that a running agent uses."""
    default = os.path.join(HOME, "." + kind)
    if not AP or not (fg or {}).get("pid"):
        return default
    return AP.config_dir(kind, AP.process(fg["pid"])[1])


def core_terminals():
    req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "terminal.list", "params": {}})
    p = subprocess.run(["hc", "connect", "--json"], input=req + "\n", capture_output=True,
                       text=True, timeout=20)
    for line in p.stdout.splitlines():
        line = line.strip()
        if line.startswith("{"):
            msg = json.loads(line)
            if msg.get("id") == 1 and "result" in msg:
                r = msg["result"]
                return r if isinstance(r, list) else r.get("terminals", [])
    return []


def one_line(text, n=260):
    text = re.sub(r"\s+", " ", text or "").strip()
    return text if len(text) <= n else text[: n - 1].rstrip() + "…"


def short_path(p):
    return os.path.basename(str(p).rstrip("/")) or str(p)


def tail_lines(path, tail=TAIL):
    with open(path, "rb") as f:
        f.seek(0, 2)
        size = f.tell()
        f.seek(max(0, size - tail))
        data = f.read().decode("utf-8", "replace")
    lines = data.splitlines()
    if size > tail:
        lines = lines[1:]  # the first one is cut
    for line in lines:
        try:
            yield json.loads(line)
        except ValueError:
            pass


def describe_tool(name, inp):
    inp = inp if isinstance(inp, dict) else {}
    f = inp.get("file_path") or inp.get("path") or inp.get("notebook_path")
    if name in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        return "editing " + short_path(f) if f else "editing"
    if name == "Read":
        return "reading " + short_path(f) if f else "reading"
    if name == "Bash":
        # Claude Code's description is already a verb phrase ("Run the theme tests").
        desc = one_line(inp.get("description") or "", 90)
        if desc:
            return desc[:1].lower() + desc[1:]
        return "running " + one_line(inp.get("command") or "", 90)
    if name in ("Grep", "Glob"):
        return "searching " + one_line(inp.get("pattern") or "", 60)
    if name in ("Task", "Agent"):
        return "sub-agent: " + one_line(inp.get("description") or inp.get("prompt") or "", 80)
    if name == "WebFetch":
        return "fetching " + re.sub(r"^https?://", "", str(inp.get("url", "")))[:70]
    if name == "WebSearch":
        return "searching the web: " + one_line(inp.get("query") or "", 60)
    if name == "AskUserQuestion":
        qs = inp.get("questions") or []
        return "asking: " + one_line(qs[0].get("question", "") if qs else "", 90)
    if name == "TodoWrite":
        todos = inp.get("todos") or []
        now = next((t for t in todos if t.get("status") == "in_progress"), None)
        return "plan: " + one_line(now.get("activeForm") or now.get("content") or "", 80) if now else "updating the plan"
    if name == "SubagentHandback":
        return "reporting back"
    return name.replace("mcp__", "").replace("__", ": ")


def user_text(content):
    if isinstance(content, str):
        text = content
    elif isinstance(content, list):
        text = " ".join(c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text")
    else:
        return ""
    text = text.strip()
    if not text or text.startswith("<") or text.startswith("[Request interrupted"):
        return ""
    return text


def claude_info(path):
    title = ai_title = ask = said = doing = None
    pr = None
    at = None
    step = 0
    last_text_step = last_tool_step = -1
    last_tool = None
    plan = None
    for d in tail_lines(path):
        t = d.get("type")
        # The topic Claude gave the conversation beats a custom name: custom names are now
        # usually the tab name (herdr-name-sessions), which the card already shows.
        if t == "ai-title":
            ai_title = d.get("aiTitle") or ai_title
        elif t == "custom-title":
            title = d.get("customTitle") or title
        elif t == "last-prompt":
            ask = d.get("lastPrompt") or ask
        elif t == "pr-link" and d.get("prNumber"):
            pr = {"number": d.get("prNumber"), "url": d.get("prUrl")}
        elif t in ("assistant", "user") and not d.get("isSidechain"):
            at = d.get("timestamp") or at
            m = d.get("message") or {}
            content = m.get("content")
            if t == "user":
                u = user_text(content)
                if u:
                    ask = u
                    step += 1
                    last_text_step = last_tool_step = -1
                    last_tool = None
                continue
            for c in content if isinstance(content, list) else []:
                step += 1
                if c.get("type") == "text" and c.get("text", "").strip():
                    said = c["text"]
                    last_text_step = step
                elif c.get("type") == "tool_use":
                    last_tool = (c.get("name", ""), c.get("input"))
                    last_tool_step = step
                    if c.get("name") == "TodoWrite":
                        plan = (c.get("input") or {}).get("todos")
    if last_tool and last_tool_step > last_text_step:
        doing = describe_tool(*last_tool)
    done = total = None
    if plan:
        total = len(plan)
        done = sum(1 for p in plan if p.get("status") == "completed")
    return {"title": ai_title or title, "ask": one_line(ask, 200) if ask else None,
            "said": one_line(said) if said else None, "doing": doing, "pr": pr, "at": at,
            "steps": [done, total] if total else None}


def codex_info(path):
    said = doing = ask = None
    at = None
    last_text = last_tool = -1
    tool = None
    i = 0
    for d in tail_lines(path):
        i += 1
        pl = d.get("payload") or {}
        pt = pl.get("type")
        if d.get("type") == "response_item":
            at = d.get("timestamp") or at
            if pt == "message" and pl.get("role") == "assistant":
                text = " ".join(c.get("text", "") for c in pl.get("content") or [] if isinstance(c, dict))
                if text.strip():
                    said = text
                    last_text = i
            elif pt in ("function_call", "custom_tool_call", "local_shell_call"):
                tool = pl
                last_tool = i
        elif d.get("type") == "event_msg" and pt == "user_message":
            u = str(pl.get("message") or "").strip()
            if u and not u.startswith("<"):
                ask = u
                last_text = last_tool = -1
                tool = None
    if tool and last_tool > last_text:
        name = tool.get("name") or "shell"
        args = tool.get("arguments") or tool.get("input") or ""
        try:
            a = json.loads(args) if isinstance(args, str) else args
        except ValueError:
            a = {}
        cmd = a.get("cmd") or a.get("command") if isinstance(a, dict) else None
        if isinstance(cmd, list):
            cmd = " ".join(cmd)
        if name in ("apply_patch",):
            m = re.search(r"\*\*\* (?:Update|Add) File: (\S+)", str(args))
            doing = "editing " + short_path(m.group(1)) if m else "editing"
        else:
            doing = "running " + one_line(cmd, 90) if cmd else name
    return {"ask": one_line(ask, 200) if ask else None, "said": one_line(said) if said else None,
            "doing": doing, "at": at}


def last_tool(path):
    """What a sub-agent's transcript says it is doing now, from its end."""
    tool = None
    text_after = False
    for d in tail_lines(path, 80_000):
        m = d.get("message") or {}
        for c in m.get("content") if isinstance(m.get("content"), list) else []:
            if c.get("type") == "tool_use":
                tool, text_after = (c.get("name", ""), c.get("input")), False
            elif c.get("type") == "text" and c.get("text", "").strip() and d.get("type") == "assistant":
                text_after = True
    return describe_tool(*tool) if tool and not text_after else None


def claude_subagents(transcript, now):
    """Sub-agents (Task/Agent tool) of a Claude Code session: the ones running, and how many
    finished lately. Claude Code keeps them in <session>/subagents/agent-*.jsonl + .meta.json."""
    folder = transcript[: -len(".jsonl")] + os.sep + "subagents"
    if not os.path.isdir(folder):
        return None
    running, done = [], 0
    for meta_path in glob.glob(os.path.join(folder, "agent-*.meta.json")):
        log = meta_path[: -len(".meta.json")] + ".jsonl"
        try:
            with open(meta_path) as f:
                meta = json.load(f)
            age = now - os.path.getmtime(log if os.path.exists(log) else meta_path)
        except (OSError, ValueError):
            continue
        if meta.get("finished"):
            if age < SUB_RECENT_S:
                done += 1
        elif age < SUB_RUNNING_S:
            running.append({"desc": one_line(meta.get("description") or meta.get("agentType") or "sub-agent", 70),
                            "type": meta.get("agentType"), "background": meta.get("requestShape") == "background",
                            "doing": last_tool(log) if os.path.exists(log) else None, "age": int(age)})
    running.sort(key=lambda r: r["age"])
    return {"running": running, "done": done} if running or done else None


def claude_session(fg, folder):
    try:
        with open(os.path.join(folder, "sessions", "%s.json" % fg.get("pid"))) as f:
            rec = json.load(f)
    except (OSError, ValueError):
        rec = {}
    sid = rec.get("sessionId")
    # A forked session has a new ID: the one on the command line is the old conversation's.
    if not sid and "--fork-session" not in fg.get("argv", []):
        argv = fg.get("argv", [])
        for i, a in enumerate(argv):
            if a in ("--resume", "-r") and i + 1 < len(argv):
                sid = argv[i + 1]
            elif a.startswith("--resume="):
                sid = a.split("=", 1)[1]
    return sid, rec.get("name")


def codex_threads(folder):
    try:
        con = sqlite3.connect("file:%s?mode=ro" % os.path.join(folder, "state_5.sqlite"), uri=True, timeout=2)
        rows = con.execute("select id, cwd, updated_at_ms, rollout_path, title, first_user_message, git_branch"
                           " from threads where archived = 0 order by updated_at_ms desc").fetchall()
        con.close()
        return rows
    except sqlite3.Error:
        return []


def kind_of(fg):
    argv = fg.get("argv") or []
    names = [os.path.basename(a) for a in argv[:2]] + [fg.get("name") or ""]
    if any(n == "claude" for n in names) or re.match(r"^\d+\.\d+\.\d+$", fg.get("name") or ""):
        return "claude"
    if any(n == "codex" or n.startswith("codex-") for n in names):
        return "codex"
    return None


def main():
    try:
        with open(CACHE) as f:
            cache = json.load(f)
        if cache.get("version") != VERSION:
            cache = {}
    except (OSError, ValueError):
        cache = {}
    files = cache.get("files", {})
    fresh = {}

    def cached(path, fn):
        try:
            st = os.stat(path)
        except OSError:
            return {}
        key = "%d:%d" % (st.st_size, int(st.st_mtime))
        hit = files.get(path)
        if hit and hit.get("key") == key:
            fresh[path] = hit
            return hit["info"]
        info = fn(path)
        fresh[path] = {"key": key, "info": info}
        return info

    threads = {}  # Codex folder -> its conversations
    claimed = set()
    now = time.time()
    out = {}
    terms = [t for t in core_terminals() if t.get("state") == "live" and t.get("foreground")]
    if AP:
        for t in terms:
            t["foreground"] = AP.resolve(t["foreground"])
    # Codex terminals with an explicit thread go first, so guesses skip those threads.
    terms.sort(key=lambda t: "resume" not in (t["foreground"].get("argv") or []))
    for t in terms:
        fg = t["foreground"]
        kind = kind_of(fg)
        if not kind:
            continue
        rec = {"kind": kind, "status_ms": t.get("status_ms"), "cwd": fg.get("cwd") or t.get("cwd"),
               "turn": t.get("turn")}
        if kind == "claude":
            folder = config_folder(kind, fg)
            sid, name = claude_session(fg, folder)
            rec["session"] = sid
            if sid:
                paths = glob.glob(os.path.join(folder, "projects", "*", sid + ".jsonl"))
                if paths:
                    transcript = max(paths, key=os.path.getmtime)
                    rec.update(cached(transcript, claude_info))
                    rec["subagents"] = claude_subagents(transcript, now)
        else:
            folder = config_folder(kind, fg)
            if folder not in threads:
                threads[folder] = codex_threads(folder)
            argv = fg.get("argv") or []
            sid = None
            if "resume" in argv:
                sid = next((a for a in argv[argv.index("resume") + 1:] if not a.startswith("-")), None)
            row = next((r for r in threads[folder] if r[0] == sid), None) if sid else None
            if not row:
                row = next((r for r in threads[folder] if r[1] == rec["cwd"] and r[0] not in claimed), None)
            if row:
                claimed.add(row[0])
                rec.update({"session": row[0], "title": one_line(row[4], 120) or None,
                            "ask": one_line(row[5], 200) or None})
                if row[3] and os.path.exists(row[3]):
                    info = cached(row[3], codex_info)
                    rec.update({k: v for k, v in info.items() if v})
        out[t["address"]] = rec
    try:
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        tmp = CACHE + ".tmp"
        with open(tmp, "w") as f:
            json.dump({"version": VERSION, "files": fresh}, f)
        os.replace(tmp, CACHE)
    except OSError:
        pass
    json.dump({"agents": out}, sys.stdout)


if __name__ == "__main__":
    main()
