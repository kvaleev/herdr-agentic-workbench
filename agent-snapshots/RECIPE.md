# Agent snapshots

Agent snapshots saves Herdr's spaces, tabs, splits and agent sessions a few seconds after each
change. After a reboot, a crash of herdr-core or a logout, Herdr keeps the tabs but shows a
plain shell where each agent ran. A restore types the resume command for each Claude Code and
Codex session into the shell in its tab, and creates the tabs and spaces that are gone. A
dialog lists the snapshots and shows what a restore will do before the restore changes
anything.

The mod also has an archive for tabs that the person does not use now. Archiving a tab records
it and closes it, so that its agent and its terminals stop. The Archived tabs dialog lists the
archived tabs. A restore from the archive opens the tab again in the same folder and resumes
the same conversation.

![Agent snapshots](preview.png)

## What you see

- **No visible part**: most of the time, the mod has no visible part. A 0px block in the
  layout (`props: {role: "watcher"}`) saves the snapshots and draws nothing.
- **The Snapshots dialog**: 640×520px, with a `popover` background and 16px padding. The
  dialog contains:
  - The title "Snapshots". At the right, "Esc". While the script runs, "Loading…",
    "Checking…", "Saving…" or "Restoring…" replaces "Esc".
  - The snapshot folder path, 11px, `dim` color.
  - The buttons "Save now" (`solid` colors), "Show in Finder" ("Show folder" on Linux and
    Windows) and, at the right, "Restore". "Restore" is dim until the person selects a
    snapshot with work to do.
  - At the left, 230px wide: the snapshots, newest first. Each snapshot shows as
    "2026-12-11  13:59:28", with "8 spaces · 44 tabs · 42 agents" below.
  - At the right: the restore plan in the terminal font, or "Pick a snapshot to see what
    restoring it would do. Nothing changes until you press Restore."
- **The Archived tabs dialog**: 720×560px, with a `popover` background and 16px padding. The
  dialog contains:
  - The title "Archived tabs" and the number of archived tabs. At the right, "Esc", or
    "Loading…" or "Restoring <tab>…" while the script runs.
  - A search box, 28px high, with the text "Type to search".
  - The archived tabs, newest first, in groups by space. Each group starts with the space
    name. Each tab shows its name (13px semibold), the agent's title if it differs from the
    name, the start of the agent's last message (at most 2 lines), and a line with the folder,
    the age ("3 d ago"), the number of panes (if more than 1), the agents ("claude", "codex"
    or "shell") and "note" if the tab had a note. At the right of each tab: "Restore" (`solid`
    colors) and "Delete".
  - If the archive is empty: "No archived tabs. ⌘⌥W archives the shown tab." (with the key
    that the person bound).

## How it behaves

- On each render, the watcher compares the spaces, tabs, panes, mod panes and the program of
  each terminal. 3 seconds after the last change, it runs `herdr-snapshot save --quiet`. The
  watcher also saves every 10 minutes. This save records a new session that starts inside an
  agent that already runs.
- If the snapshot is the same as the newest one, `save` writes nothing. `save` keeps the
  newest 200 snapshots (`HERDR_SNAPSHOT_KEEP`) in `~/.local/share/herdr-snapshots/`
  (`HERDR_SNAPSHOT_DIR`).
- A click on a snapshot runs `herdr-snapshot restore <file>`. This command prints the plan and
  changes nothing. The dialog shows the plan. The last line of the script output is for the
  command line, so the dialog replaces it with "Nothing has changed yet. Press Restore to do
  this." A click on "Restore" runs `restore <file> --apply` and posts a toast "Snapshot
  restored" or "Restore had errors".
- The restore plan:
  - If a tab still exists and shows a plain shell where an agent ran, the restore types
    `cd <folder> && claude --resume <id>` (or `codex resume <id>`) into that shell.
  - If a tab or space is gone, the restore creates it again with its name, its splits and its
    mod panes, and resumes its agents. The restore does not restore the split sizes.
  - The restore does not change a terminal that already runs an agent or another program. The
    plan lists the other programs that ran as notes, so that the person can start them again.
  - The restore resumes one session in one terminal only. If a session already runs
    somewhere, or an earlier tab in the plan resumes it, the plan leaves the terminal as a
    shell and adds a note with the command for a second copy.
  - If a snapshot is from after the crash (with shells where agents ran), the restore finds
    each lost agent in an older snapshot of the same terminal and tab.
- Before `--apply` changes anything, the script saves one more snapshot. This snapshot records
  the state before the restore.
- Esc closes the dialog.
- **Archive**: `cmd-alt-w` or "Archive this tab" in the command palette sends the command
  `agent-snapshots.archive` to the watcher. The watcher runs `herdr-snapshot archive <tab>`
  for the shown tab. The script records in `~/.local/share/herdr-archive/archive.json`
  (`HERDR_ARCHIVE_FILE`): the tab name, its space, its splits, the folder and the agent session
  of each pane, the agent's title and the start of its last message, and the tab's note from
  the Plex notes panel (`plex-notes`). Then the script closes the tab (`tab.close` with
  `confirmed: true`), which ends its terminals and its agents. A toast "Tab archived" shows
  the tab name and the key for the archived tabs.
- If the archived tab was the last tab of its space, closing it also closes the space.
- `cmd-alt-r` or "Archived tabs" in the command palette sends `agent-snapshots.archived` to
  the watcher, which opens the Archived tabs dialog (`openOverlay` with
  `props: {view: "archive"}`).
- In the Archived tabs dialog, typing searches the tab name, the title, the last message, the
  folder and the space name. Backspace removes a letter. Esc clears the search, and a second
  Esc closes the dialog.
- A click on "Restore" runs `herdr-snapshot unarchive <id>`. The script creates the tab again
  at the end of its space, with its name and its splits. If the space is gone, the script
  creates a space with the same name. In each pane, the script types `cd <folder> && claude
  --resume <id>` (or `codex resume <id>`), or `cd <folder>` for a plain shell. The one-session
  rule above applies. Then the script removes the entry from the archive. The dialog selects
  the new tab, posts a toast "Tab restored" and closes.
- If the archived tab had a note, the dialog puts it in the shared key `notes.carry`
  (`{"note:[<space id>,<tab id>]": text}`). The Plex notes panel moves it into its storage for
  the new tab and clears the key.
- A click on "Delete" changes the button to "Delete?". A second click runs
  `herdr-snapshot unarchive <id> --forget`, which removes the entry without opening the tab.

## Built from

- `mods/agent-snapshots/main.js`: three roles. Without props, it is the Snapshots dialog.
  With `props: {role: "watcher"}`, it is the watcher. With `props: {view: "archive"}`, it is
  the Archived tabs dialog. The watcher reads the commands `archive` and `archived` with
  `nextCommand()`. `mod.json` sets `place: "none"`, a dialog overlay of 640×520 and three
  palette entries: "Snapshots" (`mod.open`), "Archive this tab" (`agent-snapshots.archive`)
  and "Archived tabs" (`agent-snapshots.archived`).
- `keys.json`: `cmd-alt-s` runs `mod.open:agent-snapshots`, `cmd-alt-w` runs
  `agent-snapshots.archive` and `cmd-alt-r` runs `agent-snapshots.archived`.
- `mods/agent-snapshots/herdr-snapshot` (Python 3.9 or later, standard library only). The mod
  runs it as `python3 <appHome>/mods/agent-snapshots/herdr-snapshot`. A person can also run it
  from a shell: `save [--quiet]`, `list [--json]`, `show [FILE]`, `restore [FILE] [--apply]`,
  `archive TAB [--meta JSON]`, `archived [--json]` and `unarchive ID [--forget]`. FILE is a
  path, a file name or a number from `list` (1 is the newest).
- The script reads Herdr's layout document from herdr-core (`hc connect --json`, method
  `doc.get` with name `herdr-app`) and the terminals (`terminal.list`). It recognizes Claude
  Code as `claude ...` and as `node .../claude ...` (an installation with npm). For each
  Claude Code terminal, it takes the session ID from `~/.claude/sessions/<pid>.json`.
  Otherwise, it takes the session ID from a `--resume` argument ("guessed"). For Codex, it
  uses the ID after `codex resume`. Otherwise, if the previous snapshot has a thread for that
  terminal and that thread is still in the same folder, it keeps that thread. Otherwise, it
  takes the newest thread for that folder in `~/.codex/state_5.sqlite` that no other terminal
  claimed ("guessed").
- A restore runs `herdr-app do space.new`, `tab.new`, `tab.rename`, `tab.move`, `pane.split`
  and `terminal.pin`, and types text with `hc send`.
- The watcher saves snapshots only if the layout contains the watcher block. An example of
  this block:
  `{"id": "snapshot-watcher", "type": "block", "size": {"px": 0}, "resizable": false,
  "content": {"mod": "agent-snapshots", "props": {"role": "watcher"}}}`.

## Watch out

- If the shown layout has no watcher block, no part of the mod saves snapshots automatically.
  "Save now" and `herdr-snapshot save` still work.
- The archive keys and palette entries also need the watcher block: Herdr delivers a
  `<mod>.<command>` only to a shown copy of the mod, and the watcher is that copy.
- The archive works for tabs on this computer only. For a tab on another machine, the
  watcher shows a toast "Not archived".
- A restored Claude Code session continues the same conversation with a new session ID
  (Claude Code 2.1). A tab that ran another program (nvim, a server) comes back as a shell in
  the same folder.
- Claude Code 2.1 gives a resumed session a new session ID. The restore counts both the new
  ID and the `--resume` ID of a running agent as in use.
- A resumed Claude Code session can stop and wait for an answer to its own questions, for
  example about a new MCP server in the folder, or "This session belongs to another account".
  The person answers these questions in each tab.
- The session files of Claude Code and Codex have no documented format. A new version of
  Claude Code or Codex can change them.
- The script adds `~/.local/bin`, `/opt/homebrew/bin` and `/usr/local/bin` to PATH to find
  `hc` and `herdr-app`.
- The watcher does nothing during `herdr-app check` (`checking()`).
- The author tested the mod on macOS only.

## Done when

- `herdr-app check mods/agent-snapshots` passes.
- After the person opens a new tab, a new file appears in `~/.local/share/herdr-snapshots/`
  within about 5 seconds.
- `cmd-alt-s` opens the dialog, and the dialog lists the snapshots, newest first.
- A click on a snapshot shows the plan, and nothing changes until the person clicks "Restore".
- If Claude Code exits in a test tab (Ctrl+C twice) and the tab shows a plain shell, a restore
  of the newest snapshot types `claude --resume <id>` with the same session ID into that tab.
- `cmd-alt-w` on a test tab with Claude Code closes the tab, and the Claude Code process ends.
  `herdr-snapshot archived` lists the tab.
- "Restore" in the Archived tabs dialog opens the tab at the end of its space, and the
  conversation shows its earlier messages. The tab's note shows in the notes panel again.
