# Session names

Gives each Claude Code session the name of its Herdr tab. When a person names a tab "fix
login", the mod types `/rename fix login` into the Claude Code session in that tab. Then
`/resume`, Claude Code's prompt line and other tools that list sessions show the same name as
the tab.

![Session names](preview.png)

## What you see

Nothing in the window. The mod is a 0px block in the layout. The person sees the result in the
Claude Code session: a `/rename <tab name>` line and "Session renamed to: <tab name>".

## How it behaves

- 3 seconds after a tab name, a program or an agent state changes, the mod runs
  `herdr-name-sessions --apply --quiet`. It also runs every minute, to rename the sessions that
  were busy.
- The script renames only:
  - tabs that a person named. A tab that Herdr calls by its number is skipped.
  - sessions that do not have that name already.
  - idle sessions whose prompt is empty. The script reads the screen first, and
    `hc send --if idle` checks again, so the text never goes into a running turn or into the
    person's draft. A skipped session gets a new try on the next run.
- A second Claude Code pane in the same tab gets "<tab name> 2", and so on.
- A done session that the person already looked at is renamed too. After the rename, the
  script sets its `herdr.seen` label again, because the rename counts as a turn and would
  otherwise show the agent as unread.
- With `props: {"option": "<key>"}`, the mod runs only while that switch is on in the layout's
  options (Settings > Look). The check happens on each run, so turning the switch off stops the
  renames at once.

## Built from

- `mods/session-names/main.js`: the 0px watcher. `mod.json` sets `place: "none"`.
- `mods/session-names/herdr-name-sessions` (Python 3, standard library only), run as
  `python3 <appHome>/mods/session-names/herdr-name-sessions`. From a shell:
  `herdr-name-sessions` shows the plan, `--apply` renames, `--only t7` limits it to one
  terminal.
- The script reads the layout document and the terminals from herdr-core
  (`hc connect --json`), each session's current name from `~/.claude/sessions/<pid>.json`,
  and the prompt line with `hc read`. It types with `hc send --if idle` and labels with
  `hc label <t> herdr.seen=<turn>`.
- The layout block:
  `{"id": "session-names", "type": "block", "size": {"px": 0}, "resizable": false,
  "content": {"mod": "session-names"}}`.

## Watch out

- The mod types into the person's agent terminals. Tell the person before installing it.
- When `hc send` runs inside an agent's terminal, it marks the text as a message from that
  agent, and Claude Code then sends `/rename` to the model as text. The script removes the
  `HC_*` variables from the environment of `hc` to prevent this.
- `~/.claude/sessions/<pid>.json` has no documented format. A new Claude Code version can
  change it.
- Codex sessions are not renamed.
- The script recognizes Claude Code as `claude ...` and as `node .../claude ...` (an
  installation with npm).
- Tested on macOS only.

## Done when

- `herdr-app check mods/session-names` passes.
- `python3 mods/session-names/herdr-name-sessions` lists each named tab with a Claude Code
  session and what it would do, and types nothing.
- A rename of a tab to "test name" shows "Session renamed to: test name" in its idle Claude
  Code session within about 5 seconds.
- A session with a draft in its prompt is not renamed until the draft is gone.
