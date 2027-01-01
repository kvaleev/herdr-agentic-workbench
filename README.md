# herdr-agentic-workbench

Mods and a layout for [Herdr](https://herdr.dev), the desktop app for terminals and coding
agents. They help a person who runs many Claude Code and Codex agents at the same time.

![The Plex layout with the agents list, wrapping tabs, notes and status bar](plex-layout/preview.png)

The repository has six mods and one layout. The Plex layout uses all six. Each mod works
alone, but `agent-profiles` needs the agent board or the Plex layout to show its badges. All screenshots show made-up projects and agents.

## Agent board

![Agent board: a lane for each space and a column for each state](agent-board/preview.png)

This mod shows a full-window board with a card for each agent. `cmd-alt-a` or "Agent board"
in the command palette opens it.

- Lanes: a row for each space, and a column for each state: idle, working, needs you, done.
  A click on a space name folds its lane to a count for each state.
- Columns: the switch at the top changes the board to one column for each space, with the
  most urgent agents first.
- Each card shows the session title, the start of the agent's last message, the tool that it
  runs now, the progress of its task list, a linked pull request and its sub-agents.
- If the person types, the board shows only the cards that contain the text. A click on a
  card closes the board and focuses the pane of that agent.

Folder: [`agent-board/`](agent-board/) · Recipe: [`RECIPE.md`](agent-board/RECIPE.md)

## Agent snapshots

![Snapshots dialog with a restore plan](agent-snapshots/preview.png)

After a reboot or a crash, Herdr keeps the tabs but shows a plain shell where each agent ran.
This mod saves the spaces, tabs, splits and agent sessions a few seconds after each change. A
restore types `claude --resume <id>` (or `codex resume <id>`) into each of those shells, and
creates tabs and spaces that are gone.

- The dialog lists the snapshots and shows the restore plan before anything changes.
  `cmd-alt-s` or "Snapshots" in the command palette opens it.
- A restore resumes each conversation in one tab only.
- Archive: `cmd-alt-w` ("Archive this tab") records the shown tab and closes it, so that its
  agent stops. `cmd-alt-r` ("Archived tabs") lists the archived tabs. "Restore" opens a tab
  again in the same folder, resumes the same conversation and brings back the tab's note.
- The script also works from a shell: `herdr-snapshot list`, `restore`, `restore --apply`.

Folder: [`agent-snapshots/`](agent-snapshots/) · Recipe: [`RECIPE.md`](agent-snapshots/RECIPE.md)

## Wrapping tabs

![Tab bar with tabs on two rows](wrapping-tabs/preview.png)

This mod is Herdr's tab bar, with tabs that wrap onto more rows when they do not fit on one
row. The bar becomes taller, so that every tab is visible. The layout can add buttons to the
bar, for example "Board" and "Notes" in the screenshot.

Folder: [`wrapping-tabs/`](wrapping-tabs/) · Recipe: [`RECIPE.md`](wrapping-tabs/RECIPE.md)

## Session names

![A Claude Code session renamed after its tab](session-names/preview.png)

This mod gives each Claude Code session the name of its Herdr tab. When a tab gets the name
"Flaky tests", the mod types `/rename Flaky tests` into its session, so that `/resume` shows
the same name. The mod types only into an idle session with an empty prompt.

Folder: [`session-names/`](session-names/) · Recipe: [`RECIPE.md`](session-names/RECIPE.md)

## Agent profiles

This mod shows which login each session uses: for example a personal subscription, a work
subscription, JetBrains Air or an API key. Start commands such as `claude-work` and `codex-api`
start an agent with a chosen login. Sessions with different logins run at the same time.

Folder: [`agent-profiles/`](agent-profiles/) · Recipe: [`RECIPE.md`](agent-profiles/RECIPE.md) ·
[Add a profile](agent-profiles/RECIPE.md#add-a-profile)

## Move tab

![The dialog "Move tab to space"](move-tab/preview.png)

This mod adds "Move tab to space…" to the command palette. The dialog lists the other spaces.
After the person chooses a space, the shown tab moves there with its splits, and its terminals
and agents keep running.

Folder: [`move-tab/`](move-tab/) · Recipe: [`RECIPE.md`](move-tab/RECIPE.md)

## Plex layout

This layout is the complete window in the first screenshot. It uses the IBM Plex Mono font, a
dark theme and a light theme. It contains:

- an agents list with a search field, where a click on an agent's ring or dot marks it unread
  or read,
- a spaces list where the person can choose the icon (an emoji or letters) and the color of each
  space,
- the wrapping tab bar with "Board" and "Notes" buttons,
- a notes panel with one note for each tab (`cmd-shift-s` shows and hides it),
- a status bar with the focused pane's program, folder, branch and buttons,
- the snapshots watcher,
- a badge with the profile of each agent,
- session names, which run only while the switch "Name Claude sessions after tabs" in
  Settings > Look is on.

Folder: [`plex-layout/`](plex-layout/) · Recipe: [`RECIPE.md`](plex-layout/RECIPE.md)

## Folder structure

Each folder has the same structure as a Herdr home (`~/.config/herdr-app`). Each folder also
contains a `RECIPE.md`, and each folder except `agent-profiles` contains a `preview.png`. The recipe is a description from which an agent
can build the same thing in an empty folder.

## Installation

A person can give the folder link to an agent that works in their Herdr home, for example:

> Add https://github.com/kvaleev/herdr-agentic-workbench/tree/main/agent-board to my Herdr.

The agent follows the rules in Herdr's `AGENTS.md`. It reads the recipe and the files, copies
the folder into `~/.config/herdr-app`, renames anything whose name is already taken, merges
the folder's `keys.json` into the person's `keys.json`, and runs `herdr-app check` on each mod.

A manual installation copies the folder contents into `~/.config/herdr-app`:

```sh
git clone https://github.com/kvaleev/herdr-agentic-workbench
cp -R herdr-agentic-workbench/agent-board/mods/agent-board ~/.config/herdr-app/mods/
herdr-app check ~/.config/herdr-app/mods/agent-board
```

The `keys.json` of a folder lists the keys that the mod expects. A manual installation adds
those keys to `~/.config/herdr-app/keys.json` by hand.

## Requirements

- Herdr 0.1.21 or later, with herdr-core (`hc`) 0.1.23 or later.
- `python3` (3.9 or later, standard library only) for `agent-board`, `agent-snapshots`,
  `agent-profiles`, `session-names` and `move-tab`.
- The mods are tested on macOS only. The code has paths for Linux and Windows, but nobody
  tested the mods on those systems.

## Files, programs and terminals that the mods use

Herdr gives each mod full access to programs, files and the network. Each mod does the
following:

- `agent-board` runs its `info.py` every 4 seconds while the board is open. The script reads
  Claude Code files in `~/.claude/` and the Codex database `~/.codex/state_5.sqlite`, and it
  writes a cache to `~/.cache/herdr-board/`. The script sends nothing over the network.
- `agent-snapshots` runs its `herdr-snapshot` script, which writes snapshots to
  `~/.local/share/herdr-snapshots/` and keeps the newest 200. The archive is
  `~/.local/share/herdr-archive/archive.json`. Archiving a tab closes it, which ends its
  terminals. A restore runs Herdr commands and
  types `claude --resume <id>` or `codex resume <id>` into terminals that show a plain shell.
- `session-names` types `/rename <tab name>` into Claude Code sessions. It types only into an
  idle session with an empty prompt.
- `agent-profiles` reads the environment of the running agents to find their configuration
  folders. It does not save or print keys. Its start commands change the environment of the agent
  that they start.
  Every 5 minutes it asks Air and Codex for the usage limits of their logins. It saves the limits in
  `~/.local/state/agent-profiles`.
- `move-tab` runs its `herdr-move-tab` script only when the person chooses a space. The script
  changes the document in herdr-core that contains Herdr's spaces and tabs.
- `plex-layout` contains all of the above. In this layout, `session-names` runs only while the
  switch "Name Claude sessions after tabs" in Settings > Look is on.

The Claude Code and Codex files that these scripts read have no documented format. A new
version of Claude Code or Codex can change these files. Then the feature that reads them does
not work until somebody changes the script.

## Development

The standalone mod folders are the source. `plex-layout/mods/` contains copies of the six
mods, which `tools/sync.sh` makes. After a change to a mod, the developer runs `tools/sync.sh`,
and then `herdr-app check` on each changed mod. `python3 -m unittest discover tests` runs the tests.

## Preview screenshots

`tools/demo/` makes a separate Herdr with made-up spaces and agents, for the `preview.png`
files. The demo uses its own home folder, Herdr home and herdr-core session under
`/tmp/herdr-demo`, so that the screenshots show no real projects and the demo changes no real
files. [`tools/demo/README.md`](tools/demo/README.md) describes the steps.

## License

The repository uses the Apache License 2.0 ([`LICENSE`](LICENSE), [`NOTICE`](NOTICE)). Some
files are changed copies of mods that ship with Herdr, which also uses the Apache License 2.0.
The IBM Plex Mono font uses the SIL Open Font License 1.1
([`plex-layout/mods/plex/fonts/OFL.txt`](plex-layout/mods/plex/fonts/OFL.txt)).
