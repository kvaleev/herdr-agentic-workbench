# Agent board

A full-window board that shows every coding agent in Herdr as a card. Each card shows the
agent's state, its session title, the start of its last message, the tool it runs now, its
task progress and its sub-agents. The board has two arrangements: lanes (a row for each space
and a column for each state) and columns (a column for each space). A click on a card closes
the board and focuses that agent's pane.

![Agent board](preview.png)

## What you see

The board opens as a dialog that covers the whole window (`overlay` width 1 and height 1),
with the theme's `canvas` color behind it.

- **Top bar**, 48px, `chrome` background, 1px `border` line below. From left to right:
  - The title "Agents", 15px semibold.
  - A pill "N waiting for you" in the `blocked` color, if one or more agents are blocked or
    done. The pill counts both states.
  - Filter pills "All", "Working" and "Idle", 26px high, 13px corner radius.
  - A pill "N hidden" if the person hid one or more spaces.
  - A search box, 220px wide, with the text "Type to search".
  - A switch with two parts, "Lanes" and "Columns".
  - The agent count ("43 agents"), followed by "· updating…" while `info.py` runs.
  - A close button (×, 28px).
  On macOS without a system title bar, the top bar starts after the window buttons.
- **Lanes** (the default):
  - A row of state headings: "Idle", "Working", "Needs you" and "Done", each with a 7px dot in
    the state color (`dim`, `working`, `blocked`, `done`) and a count. The headings stay in
    place while the lanes scroll.
  - One lane for each space with agents, in the sidebar's order. A lane has a `chrome`
    background, a 1px `border` line and 9px corners. At the left, 170px wide: a chevron, the
    space name (13px semibold), "N agents", a "+" button and a hide button (◌, or ◉ when
    hidden). Then one cell for each state, at least 220px wide, with a 1px `border` line on
    its left side.
  - A folded lane shows only a dot and a count in each cell, or "–" if the cell is empty.
- **Columns**: one column for each space, 330px wide, with the space name, the count, "+" and
  the hide button at the top. The cards in a column are in this order: pinned, then needs
  you, done, working, idle, then the newest change first.
- **A card**: 7px corners, `surface` background (`raised` for the focused agent). A 3px stripe
  on the left side has the state color, and no color for idle agents. The card contains:
  - A top line: a state dot (a spinner for working agents), a pin icon for pinned agents, the
    program icon, the tab name, "/ branch" (or the folder), and the age of the last change
    ("now", "5 min", "2 h", "1 d").
  - Chips: the program name and, if the session linked a pull request, "PR #2513". In the
    columns arrangement, the state word ("needs you", "done", "working", "idle") comes first.
  - The session title, 13.5px semibold, at most 2 lines.
  - The start of the agent's last message, or "asked: …" with the last prompt, at most 3 lines.
  - For a working agent: the tool that it runs now, in the `accent` color ("editing main.js").
  - A progress bar with "3/7", if the agent keeps a task list (Claude Code's TodoWrite).
  - Sub-agents: "N sub-agents running", up to 4 lines with a spinner, the description and the
    tool, "+N more", and "N finished in the last 30 min · N sub-agent terminals".

## How it behaves

- **Agent states**: working shows a spinner and the `working` color. Blocked shows as "Needs
  you" in the `blocked` color. Done (finished while the person was not looking) shows the
  `done` color. Idle cards have no stripe and dimmer text.
- A click on a card closes the board and runs `pane.focus` for that agent's pane.
- A click on a "PR #" chip opens the pull request in the browser.
- Typing a letter adds it to the search. Backspace removes one. Esc clears the search, and a
  second Esc closes the board. The search matches the title, the tab, the space, the last
  message, the last prompt, the folder and the branch.
- A click on a filter pill shows only the agents in that state. In lanes, the filter also
  hides the state columns that it leaves out.
- A click on the chevron or the space name folds or unfolds the lane.
- "+" closes the board and opens a new Claude Code tab in that space (`tab.new` with
  `argv: ["claude"]`).
- The hide button dims a space and hides it from the board. The "N hidden" pill shows the
  hidden spaces again.
- The board saves the arrangement, the folded lanes and the hidden spaces in `localStorage`.
- While the board is open, it runs `info.py` every 4 seconds. Nothing moves except the
  spinners, which use `.spin(900)`.

## Built from

- `mods/agent-board/main.js`: the view. `mod.json` sets `place: "none"`, a dialog overlay of
  width 1 and height 1, and a palette entry "Agent board" (`mod.open {name: "agent-board"}`).
- `keys.json`: `cmd-alt-a` runs `mod.open:agent-board`.
- `mods/agent-board/info.py` (Python 3, standard library only) prints
  `{"agents": {address: {kind, session, title, ask, said, doing, pr, steps, subagents, at,
  status_ms, cwd}}}` for each live Claude Code and Codex terminal:
  - It gets the terminals from herdr-core (`hc connect --json`, method `terminal.list`).
  - For Claude Code, it reads `~/.claude/sessions/<pid>.json` for the session ID, and the end
    (400 KB) of the session transcript in `~/.claude/projects/`. It takes the title from the
    `ai-title` and `custom-title` entries. It reads sub-agents from
    `<session>/subagents/agent-*.meta.json` and `agent-*.jsonl`.
  - For Codex, it reads the threads table of `~/.codex/state_5.sqlite` and the thread's
    rollout file.
  - It caches results by file size and time in `~/.cache/herdr-board/cache.json`.
- The live facts (state, space, tab, pin, focus, branch, sub-agent terminals) come from
  `agents()`, `terminals()`, `spaces()` and `panes()`.
- Herdr's own icons: `mods/workspace-chrome/spinner.svg`, `mods/workspace-chrome/pin.svg` and
  `mods/pane/close.svg`. The board's icon is `mods/agent-board/board.svg`.

## Watch out

- The Claude Code and Codex files that `info.py` reads have no documented format. A new
  version can change them. Then cards show only Herdr's live facts.
- Codex support is best-effort. If the terminal runs `codex resume <id>`, `info.py` uses that
  thread. Otherwise it takes the first thread in the same folder that no other terminal
  claimed. If two Codex agents work in one folder, a card can show text from the other
  conversation.
- `exec` gives `info.py` a short PATH on some systems. The script adds `~/.local/bin`,
  `/opt/homebrew/bin` and `/usr/local/bin` to find `hc`.
- `herdr-app check` renders the board with no agents, so it does not check the card code.
  Test the board in the app with agents running.
- GPUI in Herdr has no `rotate`. Use `chevron-right.svg` and `chevron-down.svg`.
- The board reads the keyboard with `track_focus` and `on_key_down`. It has no text field.
- Tested on macOS only. `openExternal` uses `xdg-open` on Linux and `explorer` on Windows.

## Done when

- `herdr-app check mods/agent-board` passes.
- `python3 mods/agent-board/info.py` prints JSON with one entry for each running Claude Code
  or Codex terminal.
- `cmd-alt-a` and the palette entry "Agent board" open the board over the whole window.
- In lanes, each space with agents has a lane, and each card is in the column of its state.
- A click on a space name folds its lane to counts, and the fold stays after the board closes
  and opens again.
- The switch changes to one column for each space, and the choice stays after the board closes.
- A click on a card closes the board and focuses that agent's pane.
- Typing "abc" shows only the cards that contain "abc", and Esc clears the search.
