#!/usr/bin/env python3
"""Builds a separate Herdr with made-up agents, for the preview screenshots.

usage: setup.py prepare     make /tmp/herdr-demo (fake home, projects, transcripts, Herdr home)
       setup.py launch      print the command that opens the demo window
       setup.py populate    make the spaces and tabs in the open demo window
       setup.py finish      with the demo window closed: skip the welcome screen, write the notes
       setup.py stop        print the commands that close the demo and its core

The demo has its own HOME (/tmp/herdr-demo/home), its own Herdr home (/tmp/herdr-demo/app)
and its own herdr-core session (HC_SESSION=herdr-demo). It never reads or changes the real
Herdr, its terminals, snapshots or Claude Code files.
"""
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
ROOT = "/tmp/herdr-demo"
HOME = os.path.join(ROOT, "home")
APP = os.path.join(ROOT, "app")
PROJECTS = os.path.join(ROOT, "projects")
REAL_HOME = os.path.expanduser("~")
DEMO = json.load(open(os.path.join(HERE, "demo.json")))
FAKE_CLAUDE = os.path.join(HERE, "claude")
STAMP = "2026-12-11T10:00:00.000Z"

ENV = {
    "HOME": HOME,
    "HERDR_APP_HOME": APP,
    "HC_SESSION": "herdr-demo",
    "HERDR_APP_ID": "dev.herdr.demo",
    "HERDR_APP_NO_UPDATE": "1",
    "HERDR_TELEMETRY": "0",
    "HERDR_SNAPSHOT_DIR": os.path.join(HOME, ".local/share/herdr-snapshots"),
    "PATH": ":".join([os.path.join(REAL_HOME, ".local/bin"), "/opt/homebrew/bin", "/usr/local/bin",
                      "/usr/bin", "/bin"]),
}


def agents():
    for s in DEMO["spaces"]:
        for a in s["agents"]:
            yield s, a


def folder(space, agent):
    return os.path.join(PROJECTS, space["name"], agent["id"])


def jl(f, obj):
    f.write(json.dumps(obj) + "\n")


def transcript(space, agent):
    """A Claude Code transcript with only the entries that the agent board reads."""
    slug = folder(space, agent).replace("/", "-")
    d = os.path.join(HOME, ".claude", "projects", slug)
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, agent["session"] + ".jsonl")
    with open(path, "w") as f:
        jl(f, {"type": "ai-title", "aiTitle": agent["title"]})
        jl(f, {"type": "user", "timestamp": STAMP, "message": {"role": "user", "content": agent["ask"]}})
        if agent.get("todos"):
            todos = [{"content": "Step %d" % (i + 1), "activeForm": "Step %d" % (i + 1), "status": st}
                     for i, st in enumerate(agent["todos"])]
            jl(f, {"type": "assistant", "timestamp": STAMP, "message": {"role": "assistant", "content": [
                {"type": "tool_use", "name": "TodoWrite", "input": {"todos": todos}}]}})
        jl(f, {"type": "assistant", "timestamp": STAMP, "message": {"role": "assistant", "content": [
            {"type": "text", "text": agent["said"]}]}})
        if agent.get("tool"):
            name, inp = agent["tool"]
            jl(f, {"type": "assistant", "timestamp": STAMP, "message": {"role": "assistant", "content": [
                {"type": "tool_use", "name": name, "input": inp}]}})
        if agent.get("pr"):
            jl(f, {"type": "pr-link", "prNumber": agent["pr"],
                   "prUrl": "https://github.com/example/%s/pull/%d" % (space["name"], agent["pr"])})
    for n, (desc, name, inp) in enumerate(agent.get("subagents") or [], 1):
        sub = os.path.join(d, agent["session"], "subagents")
        os.makedirs(sub, exist_ok=True)
        json.dump({"description": desc, "agentType": "general-purpose"},
                  open(os.path.join(sub, "agent-%d.meta.json" % n), "w"))
        with open(os.path.join(sub, "agent-%d.jsonl" % n), "w") as f:
            jl(f, {"type": "assistant", "message": {"role": "assistant", "content": [
                {"type": "tool_use", "name": name, "input": inp}]}})


def prepare():
    if os.path.exists(ROOT):
        sys.exit("%s exists: run `setup.py stop` and remove it first" % ROOT)
    git = ["git", "-c", "user.name=Demo", "-c", "user.email=demo@example.com"]
    for space, agent in agents():
        p = folder(space, agent)
        os.makedirs(p)
        subprocess.run(["git", "init", "-q", "-b", agent["branch"], p], check=True)
        open(os.path.join(p, "README.md"), "w").write("# %s\n" % agent["title"])
        subprocess.run(git + ["-C", p, "add", "README.md"], check=True)
        subprocess.run(git + ["-C", p, "commit", "-q", "-m", "Start"], check=True)
        transcript(space, agent)
    # The demo's Herdr home: the Plex layout and its mods, from this repo.
    src = os.path.join(REPO, "plex-layout")
    for sub in ("layouts", "themes", "mods"):
        shutil.copytree(os.path.join(src, sub), os.path.join(APP, sub))
    shutil.copy(os.path.join(src, "keys.json"), os.path.join(APP, "keys.json"))
    json.dump({"telemetry": False, "updates": "off", "appearance": "dark",
               "core": os.path.join(REAL_HOME, ".local/bin/herdr-core")},
              open(os.path.join(APP, "settings.json"), "w"), indent=2)
    print("prepared", ROOT)


def launch():
    env = " ".join("%s=%s" % (k, v) for k, v in ENV.items())
    print("env -i %s /Applications/Herdr.app/Contents/MacOS/Herdr" % env)


def do(command, args):
    env = dict(os.environ, **ENV)
    p = subprocess.run(["herdr-app", "do", command, json.dumps(args)], capture_output=True, text=True, env=env)
    out = json.loads(p.stdout or "{}")
    if p.returncode or "error" in out:
        sys.exit("%s failed: %s %s" % (command, p.stdout, p.stderr))
    return out


def populate():
    import time
    argv = lambda a: [FAKE_CLAUDE, "--demo", a["id"]]
    env = dict(os.environ, **ENV)
    have = {s["name"] for s in json.loads(subprocess.run(["herdr-app", "ls"], capture_output=True, text=True,
                                                          env=env).stdout or "{}").get("spaces", [])}
    pins = []
    for space in DEMO["spaces"]:
        if space["name"] in have:
            continue
        first, rest = space["agents"][0], space["agents"][1:]
        made = do("space.new", {"name": space["name"], "folder": folder(space, first), "argv": argv(first)})
        do("tab.rename", {"id": made["tab"], "name": first["tab"]})
        terms = {first["id"]: made["terminal"]}
        for a in rest:
            t = do("tab.new", {"space": made["space"], "name": a["tab"], "folder": folder(space, a),
                               "argv": argv(a), "focus": False})
            terms[a["id"]] = t["terminal"]
        for name in space.get("extra_tabs", []):
            do("tab.new", {"space": made["space"], "name": name, "folder": folder(space, first), "focus": False})
        pins += [terms[a["id"]] for a in space["agents"] if a.get("pinned")]
    # The window registers a new terminal a moment after the core starts it.
    for t in pins:
        for _ in range(20):
            p = subprocess.run(["herdr-app", "do", "terminal.pin", json.dumps({"terminal": t, "pinned": True})],
                               capture_output=True, text=True, env=env)
            if p.returncode == 0:
                break
            time.sleep(0.5)
        else:
            print("could not pin", t)
    do("layout.switch", {"name": "plex"})
    print("populated")


def finish():
    """Marks the welcome screen as seen and writes each agent's "note" into the notes panel's
    storage. Run it while the demo app is closed: the app writes these files while it runs."""
    env = dict(os.environ, **ENV)
    req = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "doc.get", "params": {"name": "herdr-app"}})
    out = subprocess.run(["hc", "connect", "--json"], input=req + "\n", capture_output=True, text=True, env=env).stdout
    doc = next(json.loads(l)["result"] for l in out.splitlines() if l.startswith("{") and '"id":1' in l.replace(" ", ""))
    tabs = {(sp.get("name"), tb.get("name")): (sp["id"], tb["id"])
            for sp in (doc.get("value") or {}).get("spaces", []) for tb in sp.get("tabs", [])}
    shared_path = os.path.join(APP, "shared.json")
    shared = json.load(open(shared_path)) if os.path.exists(shared_path) else {}
    shared["frame.welcomed"] = "finished"
    shared.setdefault("workspace.panels", ["changes", "files"])
    json.dump(shared, open(shared_path, "w"))
    store_dir = os.path.join(APP, "data", "plex-notes")
    os.makedirs(store_dir, exist_ok=True)
    store_path = os.path.join(store_dir, "store.json")
    store = json.load(open(store_path)) if os.path.exists(store_path) else {}
    for space, agent in agents():
        if agent.get("note") and (space["name"], agent["tab"]) in tabs:
            store["note:" + json.dumps(list(tabs[(space["name"], agent["tab"])]), separators=(",", ":"))] = agent["note"]
    json.dump(store, open(store_path, "w"))
    print("finished")


def stop():
    print("HERDR_APP_HOME=%s herdr-app do window.close" % APP)
    print("HOME=%s HC_SESSION=herdr-demo hc server stop" % HOME)


if __name__ == "__main__":
    cmds = {"prepare": prepare, "launch": launch, "populate": populate, "finish": finish, "stop": stop}
    if len(sys.argv) != 2 or sys.argv[1] not in cmds:
        sys.exit(__doc__)
    cmds[sys.argv[1]]()
