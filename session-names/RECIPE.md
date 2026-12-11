# Session names

This mod gives each Claude Code session the name of its Herdr tab. If a person names a tab
"fix login", the mod types `/rename fix login` into the Claude Code session in that tab. Then
`/resume`, Claude Code's prompt line and other tools that list sessions show the same name as
the tab.

![Session names](preview.png)

## What you see

The mod shows nothing in the window. The mod is a 0px block in the layout. The person sees the
result in the Claude Code session. The session shows a `/rename <tab name>` line and the text
"Session renamed to: <tab name>".

## How it behaves

- If a tab name, a program or an agent state changes, the mod runs the script
  `herdr-name-sessions --apply --quiet` 3 seconds later. The mod also runs the script every
  minute, so that the script renames the sessions that were busy at an earlier run.
- The script renames a session only if all of these conditions are true:
  - A person named the tab of the session. The script skips a tab that Herdr calls by its
    number.
  - The session does not have that name already.
  - The session is idle, and its prompt is empty. The script reads the screen first, and
    `hc send --if idle` checks again, so the script never types the text into a running turn
    or into the person's draft. If the script skips a session, the script tries again on the
    next run.
- If a tab has more than one Claude Code pane, the script names the session in the second pane
  "<tab name> 2", and so on.
- The script also renames a done session that the person already looked at. After the rename,
  the script sets the `herdr.seen` label of the session again. The rename counts as a turn. If
  the script did not set the label again, Herdr would show the agent as unread.
- If the block has `props: {"option": "<key>"}`, the mod runs the script only while that
  switch is on in the layout's options (Settings > Look). The mod checks the switch on each
  run, so the renames stop at once when the person turns the switch off.

## Built from

- `mods/session-names/main.js` is the code of the 0px block. It watches for the changes and
  runs the script. `mod.json` sets `place: "none"`.
- `mods/session-names/herdr-name-sessions` is the script (Python 3, standard library only).
  The mod runs it as `python3 <appHome>/mods/session-names/herdr-name-sessions`. From a
  shell, `herdr-name-sessions` shows the plan, `--apply` renames, and `--only t7` limits the
  run to one terminal.
- The script reads the layout document and the terminals from herdr-core
  (`hc connect --json`), each session's current name from `~/.claude/sessions/<pid>.json`,
  and the prompt line with `hc read`. The script types with `hc send --if idle` and sets
  labels with `hc label <t> herdr.seen=<turn>`.
- The layout block is:
  `{"id": "session-names", "type": "block", "size": {"px": 0}, "resizable": false,
  "content": {"mod": "session-names"}}`.

## Watch out

- The mod types into the person's agent terminals, so the person must know this before the
  installation.
- If `hc send` runs inside an agent's terminal, `hc send` marks the text as a message from
  that agent. Claude Code then sends `/rename` to the model as text. To prevent this, the
  script removes the `HC_*` variables from the environment of `hc`.
- The format of `~/.claude/sessions/<pid>.json` has no documentation. A new Claude Code
  version can change the format.
- The script does not rename Codex sessions.
- The script recognizes Claude Code as `claude ...` and as `node .../claude ...` (an
  installation with npm).
- The author tested the mod only on macOS.

## Done when

- `herdr-app check mods/session-names` passes.
- `python3 mods/session-names/herdr-name-sessions` lists each named tab with a Claude Code
  session and what the script would do. The command types nothing.
- If the person renames a tab to "test name", the idle Claude Code session in that tab shows
  "Session renamed to: test name" within about 5 seconds.
- The script does not rename a session with a draft in its prompt. The script renames the
  session after the prompt is empty again.
