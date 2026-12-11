# herdr-agentic-workbench

Mods and a layout for [Herdr](https://herdr.dev), the desktop app for terminals and coding
agents. They help a person who runs many Claude Code and Codex agents at the same time.

![The Plex layout with the agents list, wrapping tabs, notes and status bar](plex-layout/preview.png)

The repository has four mods and one layout. Each mod works alone. The Plex layout uses all
four. All screenshots show made-up projects and agents.

## Agent board

![Agent board: a lane for each space and a column for each state](agent-board/preview.png)

A full-window board with a card for each agent (`cmd-alt-a`, or "Agent board" in the command
palette).

- Lanes: a row for each space, and a column for each state: idle, working, needs you, done.
  A click on a space name folds its lane to a count for each state.
- Columns: a switch at the top changes to one column for each space, with the most urgent
  agents first.
- Each card shows the session title, the start of the agent's last message, the tool that it
  runs now, the progress of its task list, a linked pull request and its sub-agents.
- Typing searches the cards. A click on a card closes the board and goes to that agent.

Folder: [`agent-board/`](agent-board/) · Recipe: [`RECIPE.md`](agent-board/RECIPE.md)

## Agent snapshots

![Snapshots dialog with a restore plan](agent-snapshots/preview.png)

After a reboot or a crash, Herdr keeps the tabs but shows a plain shell where each agent ran.
This mod saves the spaces, tabs, splits and agent sessions a few seconds after each change. A
restore types `claude --resume <id>` (or `codex resume <id>`) into each of those shells, and
creates tabs and spaces that are gone.

- The dialog (`cmd-alt-s`, or "Snapshots" in the command palette) lists the snapshots and
  shows the restore plan before anything changes.
- One conversation is resumed in one tab only.
- The script also works from a shell: `herdr-snapshot list`, `restore`, `restore --apply`.

Folder: [`agent-snapshots/`](agent-snapshots/) · Recipe: [`RECIPE.md`](agent-snapshots/RECIPE.md)

## Wrapping tabs

![Tab bar with tabs on two rows](wrapping-tabs/preview.png)

Herdr's tab bar, with tabs that wrap onto more rows when they do not fit. The bar grows, so
every tab stays visible. The layout can add buttons to the bar, for example "Board" and
"Notes" in the screenshot.

Folder: [`wrapping-tabs/`](wrapping-tabs/) · Recipe: [`RECIPE.md`](wrapping-tabs/RECIPE.md)

## Session names

![A Claude Code session renamed after its tab](session-names/preview.png)

Gives each Claude Code session the name of its Herdr tab. When a tab gets the name "Flaky
tests", the mod types `/rename Flaky tests` into its session, so `/resume` shows the same
name. It types only into an idle session with an empty prompt.

Folder: [`session-names/`](session-names/) · Recipe: [`RECIPE.md`](session-names/RECIPE.md)

## Plex layout

The complete window in the first screenshot: IBM Plex Mono, a dark and a light theme, and:

- an agents list with a search field, where a click on an agent's ring or dot marks it unread
  or read,
- the wrapping tab bar with "Board" and "Notes" buttons,
- a notes panel with one note for each tab (`cmd-shift-s` shows and hides it),
- a status bar with the focused pane's program, folder, branch and buttons,
- the snapshots watcher, and session names (off until turned on in Settings > Look).

Folder: [`plex-layout/`](plex-layout/) · Recipe: [`RECIPE.md`](plex-layout/RECIPE.md)

## Folder structure

Each folder has the same structure as a Herdr home (`~/.config/herdr-app`), a `RECIPE.md` and
a `preview.png`. The recipe is a brief from which an agent can build the same thing from an
empty folder.

## Installation

Give the folder link to an agent that works in your Herdr home, for example:

> Add https://github.com/kvaleev/herdr-agentic-workbench/tree/main/agent-board to my Herdr.

The agent follows the rules in Herdr's `AGENTS.md`. It reads the recipe and the files, copies
the folder into `~/.config/herdr-app`, renames anything whose name is already taken, merges
`keys.json` into your keys, and runs `herdr-app check` on each mod.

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
- `python3` (3.9 or later, standard library only) for `agent-board`, `agent-snapshots` and
  `session-names`.
- Tested on macOS only. The code has Linux and Windows paths, but nobody tested them.

## What the mods read, run and change

Herdr mods are trusted code. Before an installation, read what each mod does:

- `agent-board` runs its `info.py` every 4 seconds while the board is open. The script reads
  Claude Code files in `~/.claude/` and the Codex database `~/.codex/state_5.sqlite`, and it
  writes a cache to `~/.cache/herdr-board/`. Nothing goes to the network.
- `agent-snapshots` runs its `herdr-snapshot` script, which writes snapshots to
  `~/.local/share/herdr-snapshots/` (the newest 200 stay). A restore runs Herdr commands and
  types `claude --resume <id>` or `codex resume <id>` into terminals that show a plain shell.
- `session-names` types `/rename <tab name>` into Claude Code sessions. It types only into an
  idle session with an empty prompt.
- `plex-layout` contains all of the above. In this layout, `session-names` stays off until the
  person turns on "Name Claude sessions after tabs" in Settings > Look.

The Claude Code and Codex files that these scripts read have no documented format. A new
version of Claude Code or Codex can change them and stop a feature.

## Development

The standalone mod folders are the source. `plex-layout/mods/` contains copies of the four
mods, which `tools/sync.sh` makes. After a change to a mod, run `tools/sync.sh`, and then
`herdr-app check` on the changed mods.

## Preview screenshots

`tools/demo/` makes a separate Herdr with made-up spaces and agents, for the `preview.png`
files. It uses its own home folder, Herdr home and herdr-core session under `/tmp/herdr-demo`,
so it never shows or changes real work. See [`tools/demo/README.md`](tools/demo/README.md).

## License

Apache License 2.0, see [`LICENSE`](LICENSE) and [`NOTICE`](NOTICE). Some files are modified
copies of mods that ship with Herdr, which also uses the Apache License 2.0. The IBM Plex Mono
font uses the SIL Open Font License 1.1, see
[`plex-layout/mods/plex/fonts/OFL.txt`](plex-layout/mods/plex/fonts/OFL.txt).
