# Demo for the preview screenshots

`setup.py` makes a separate Herdr window with made-up spaces and agents. Everything is under
`/tmp/herdr-demo`: its own `HOME`, its own Herdr home and its own herdr-core session
(`HC_SESSION=herdr-demo`). The demo never reads or changes the real Herdr, its terminals, its
snapshots or the real Claude Code files.

- `demo.json` lists the spaces, the agents (tab name, branch, state, title, the last prompt
  and message, the current tool, the task list, sub-agents, a pull request) and a note.
- `claude` is a made-up agent. It is not Claude Code. It prints a short made-up conversation,
  reports its title and state to Herdr, and writes a session record under the demo `HOME`, so
  that the agent board and the snapshots find a transcript. It refuses to run if `HOME` is not
  under `/tmp/herdr-demo`.

## Steps

```sh
python3 tools/demo/setup.py prepare     # make /tmp/herdr-demo
python3 tools/demo/setup.py launch      # prints the command that opens the demo window; run it
python3 tools/demo/setup.py populate    # make the spaces, tabs and agents in that window
# quit the demo window, then:
python3 tools/demo/setup.py finish      # skip the welcome screen, write the note
# open the demo window again with the command from `launch`
```

Then use `HERDR_APP_HOME=/tmp/herdr-demo/app herdr-app shot <file>` for the screenshots.
`python3 tools/demo/setup.py stop` prints the commands that close the demo and its core.

## Notes from the first run

- Herdr shows an agent as done only after a finished turn. The made-up agent reports
  `working` and then `done`, so the turn counter goes up.
- After a restart of the demo window, an agent that the window showed is marked as seen.
  `hc label <t> herdr.seen=<turn - 1>` (with the demo `HOME` and `HC_SESSION`) marks it
  unread again.
- For the snapshots preview, the made-up agents in three tabs were ended with `kill`, which
  leaves their shells as after a reboot. The demo copy of the dialog was changed to select the
  newest snapshot by itself, because a screenshot cannot click.
