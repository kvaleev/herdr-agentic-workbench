# Agent snapshots

Saves Herdr's spaces, tabs, splits and agent sessions a few seconds after each change. After a
reboot, a crash of herdr-core or a logout, Herdr keeps the tabs but shows a plain shell where
each agent ran. A restore types the resume command for each Claude Code and Codex session into
the shell in its tab, and creates tabs and spaces that are gone. A dialog lists the snapshots
and shows what a restore will do before it does anything.

![Agent snapshots](preview.png)

## What you see

- **No visible part** most of the time. A 0px block in the layout (`props: {role:
  "watcher"}`) saves the snapshots and draws nothing.
- **The Snapshots dialog**, 640×520px, `popover` background, 16px padding:
  - The title "Snapshots", and at the right "Esc", or "Loading…", "Checking…", "Saving…" or
    "Restoring…" while the script runs.
  - The snapshot folder path, 11px, `dim` color.
  - The buttons "Save now" (`solid` colors), "Show in Finder" ("Show folder" on Linux and
    Windows) and, at the right, "Restore". "Restore" is dim until a snapshot with work to do
    is selected.
  - At the left, 230px wide: the snapshots, newest first, as "2026-12-11  13:59:28" with
    "8 spaces · 44 tabs · 42 agents" below.
  - At the right: the restore plan in the terminal font, or "Pick a snapshot to see what
    restoring it would do. Nothing changes until you press Restore."

## How it behaves

- The watcher compares the spaces, tabs, panes, mod panes and the program of each terminal on
  each render. 3 seconds after the last change, it runs `herdr-snapshot save --quiet`. It also
  saves every 10 minutes, to catch a new session inside a running agent.
- `save` writes nothing if the snapshot is the same as the newest one. It keeps the newest 200
  snapshots (`HERDR_SNAPSHOT_KEEP`) in `~/.local/share/herdr-snapshots/`
  (`HERDR_SNAPSHOT_DIR`).
- A click on a snapshot runs `herdr-snapshot restore <file>`. This prints the plan and changes
  nothing. The dialog shows the plan, and replaces the script's last line, which is for the
  command line, with "Nothing has changed yet. Press Restore to do this." "Restore" runs `restore <file> --apply` and posts a toast "Snapshot restored" or
  "Restore had errors".
- The restore plan:
  - A tab that still exists and shows a plain shell where an agent ran gets
    `cd <folder> && claude --resume <id>` (or `codex resume <id>`) typed into that shell.
  - A tab or space that is gone is created again with its name, its splits and its mod panes,
    and its agents are resumed. Split sizes are not restored.
  - A terminal that already runs an agent, or another program, is left alone. Other programs
    that ran are listed as notes, for the person to start again.
  - One conversation is resumed in one terminal only. If a session already runs somewhere, or
    an earlier tab in the plan resumes it, the plan leaves the terminal as a shell and adds a
    note with the command for a second copy.
  - If a snapshot was saved after the crash (with shells where agents ran), the restore takes
    each lost agent from an older snapshot of the same terminal and tab.
- Before `--apply`, the script saves one more snapshot, so the state before the restore is
  kept too.
- Esc closes the dialog.

## Built from

- `mods/agent-snapshots/main.js`: both roles. Without props, it is the dialog. With
  `props: {role: "watcher"}`, it is the watcher. `mod.json` sets `place: "none"`, a dialog
  overlay of 640×520 and a palette entry "Snapshots".
- `keys.json`: `cmd-alt-s` runs `mod.open:agent-snapshots`.
- `mods/agent-snapshots/herdr-snapshot` (Python 3.9 or later, standard library only), run as
  `python3 <appHome>/mods/agent-snapshots/herdr-snapshot`. It also works from a shell:
  `save [--quiet]`, `list [--json]`, `show [FILE]`, `restore [FILE] [--apply]`. FILE is a
  path, a file name or a number from `list` (1 is the newest).
- The script reads Herdr's layout document from herdr-core (`hc connect --json`, method
  `doc.get` with name `herdr-app`) and the terminals (`terminal.list`). It recognizes Claude Code
  as `claude ...` and as `node .../claude ...` (an installation with npm). For each Claude Code
  terminal, it takes the session ID from `~/.claude/sessions/<pid>.json`, else from a
  `--resume` argument ("guessed"). For Codex, it uses the ID after `codex resume`. Else it keeps the
  previous snapshot's thread for that terminal, if that thread is still in the same folder.
  Else it takes the newest thread for that folder in `~/.codex/state_5.sqlite` that no other
  terminal claimed ("guessed").
- A restore runs `herdr-app do space.new`, `tab.new`, `tab.rename`, `tab.move`, `pane.split`
  and `terminal.pin`, and types with `hc send`.
- To save snapshots, a layout needs the watcher block, for example:
  `{"id": "snapshot-watcher", "type": "block", "size": {"px": 0}, "resizable": false,
  "content": {"mod": "agent-snapshots", "props": {"role": "watcher"}}}`.

## Watch out

- Without the watcher block in the shown layout, nothing saves snapshots automatically.
  "Save now" and `herdr-snapshot save` still work.
- Claude Code 2.1 gives a resumed conversation a new session ID. The restore counts both the
  new ID and the `--resume` ID of a running agent as taken.
- A resumed Claude Code session can stop at its own questions, for example a new MCP server
  in the folder, or "This session belongs to another account". The person answers those in
  each tab.
- The session files of Claude Code and Codex have no documented format. A new version can
  change them.
- The script adds `~/.local/bin`, `/opt/homebrew/bin` and `/usr/local/bin` to PATH to find
  `hc` and `herdr-app`.
- The watcher does nothing during `herdr-app check` (`checking()`).
- Tested on macOS only.

## Done when

- `herdr-app check mods/agent-snapshots` passes.
- A new tab makes a new file in `~/.local/share/herdr-snapshots/` within about 5 seconds.
- `cmd-alt-s` opens the dialog, and it lists the snapshots, newest first.
- A click on a snapshot shows the plan, and nothing changes until "Restore".
- In a test tab, Claude Code exits (Ctrl+C twice) and the tab shows a plain shell. A restore
  of the newest snapshot types `claude --resume <id>` with the same session ID into that tab.
