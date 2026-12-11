# Agent board

The agent board covers the whole window and shows every coding agent in Herdr as a card. Each
card shows the agent's state, its session title, the start of its last message, the tool it
runs now, its task progress and its sub-agents. The board has two arrangements: lanes (a row
for each space and a column for each state) and columns (a column for each space). A click on
a card closes the board and focuses that agent's pane.

![Agent board](preview.png)

## What you see

The board opens as a dialog that covers the whole window (`overlay` width 1 and height 1).
The area behind the board has the theme's `canvas` color.

- **Top bar**: the top bar is 48px high, has a `chrome` background and has a 1px `border` line
  below it. From left to right, it contains:
  - The title "Agents", 15px semibold.
  - A pill "N waiting for you" in the `blocked` color. If one or more agents are blocked or
    done, the top bar shows this pill. The pill counts both states.
  - Filter pills "All", "Working" and "Idle", 26px high, with a 13px corner radius.
  - A pill "N hidden". If the person hides one or more spaces, the top bar shows this pill.
  - A search box, 220px wide, with the text "Type to search".
  - A switch with two parts, "Lanes" and "Columns".
  - The agent count ("43 agents"). While `info.py` runs, "· updating…" comes after the count.
  - A close button (×, 28px).
  On macOS without a system title bar, the top bar starts after the window buttons.
- **Lanes** (the default):
  - A row of state headings: "Idle", "Working", "Needs you" and "Done". Each heading has a 7px
    dot in the state color (`dim`, `working`, `blocked`, `done`) and a count. The headings do
    not move while the lanes scroll.
  - One lane for each space with agents, in the sidebar's order. A lane has a `chrome`
    background, a 1px `border` line and 9px corners. The left part of the lane is 170px wide
    and contains a chevron, the space name (13px semibold), "N agents", a "+" button and a
    hide button (◌, or ◉ when hidden). To the right of that part, the lane has one cell for
    each state. Each cell is at least 220px wide and has a 1px `border` line on its left side.
  - Each cell of a folded lane shows only a dot and a count. If the cell is empty, it shows
    "–".
- **Columns**: one column for each space. Each column is 330px wide and has the space name,
  the count, "+" and the hide button at the top. The cards in a column are in this order:
  pinned, then needs you, done, working, idle, then the newest change first.
- **A card**: a card has 7px corners and a `surface` background. The card of the focused agent
  has a `raised` background. A 3px stripe on the left side has the state color. For idle
  agents, the stripe has no color. The card contains:
  - A top line: a state dot (a spinner for working agents), a pin icon for pinned agents, the
    program icon, the tab name, "/ branch" (or the folder), and the age of the last change
    ("now", "5 min", "2 h", "1 d").
  - Chips: the program name and a pull request chip, for example "PR #2513". The pull request
    chip shows only if the session linked a pull request. In the columns arrangement, the
    state word ("needs you", "done", "working", "idle") comes first.
  - The session title, 13.5px semibold, at most 2 lines.
  - The start of the agent's last message, or "asked: …" with the last prompt, at most 3 lines.
  - For a working agent: the tool that it runs now, in the `accent` color ("editing main.js").
  - If the agent keeps a task list (Claude Code's TodoWrite): a progress bar with "3/7".
  - Sub-agents: "N sub-agents running", up to 4 lines with a spinner, the description and the
    tool, "+N more", and "N finished in the last 30 min · N sub-agent terminals".

## How it behaves

- **Agent states**: the board shows a working agent with a spinner and the `working` color.
  The board shows a blocked agent as "Needs you" in the `blocked` color. A done agent (an
  agent that finished while the person was not looking) has the `done` color. Idle cards have
  no stripe and dimmer text.
- A click on a card closes the board and runs `pane.focus` for that agent's pane.
- A click on a "PR #" chip opens the pull request in the browser.
- When the person types a letter, the board adds it to the search. Backspace removes one
  letter. Esc clears the search, and a second Esc closes the board. The search matches the
  title, the tab, the space, the last message, the last prompt, the folder and the branch.
- A click on a filter pill shows only the agents in that state. In lanes, the filter also
  hides the columns of the other states.
- A click on the chevron or the space name folds or unfolds the lane.
- A click on "+" closes the board and opens a new Claude Code tab in that space (`tab.new`
  with `argv: ["claude"]`).
- A click on the hide button dims a space and hides it from the board. A click on the
  "N hidden" pill shows the hidden spaces again.
- The board saves the arrangement, the folded lanes and the hidden spaces in `localStorage`.
- While the board is open, it runs `info.py` every 4 seconds. Only the spinners move. They use
  `.spin(900)`.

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
  - It caches the results in `~/.cache/herdr-board/cache.json`, by file size and time.
- The board reads the live facts (state, space, tab, pin, focus, branch, sub-agent terminals)
  from `agents()`, `terminals()`, `spaces()` and `panes()`.
- Herdr's own icons: `mods/workspace-chrome/spinner.svg`, `mods/workspace-chrome/pin.svg` and
  `mods/pane/close.svg`. The board's icon is `mods/agent-board/board.svg`.

## Watch out

- The Claude Code and Codex files that `info.py` reads have no documented format. A new
  version of Claude Code or Codex can change them. If that happens, the cards show only
  Herdr's live facts.
- `info.py` cannot always find the correct Codex thread. If the terminal runs
  `codex resume <id>`, `info.py` uses that thread. Otherwise it takes the first thread in the
  same folder that no other terminal claimed. If two Codex agents work in one folder, a card
  can show text from the other conversation.
- On some systems, `exec` gives `info.py` a PATH with few folders. The script adds
  `~/.local/bin`, `/opt/homebrew/bin` and `/usr/local/bin` to find `hc`.
- `herdr-app check` renders the board with no agents, so it does not check the card code.
  Only a test in the app with running agents shows that the card code works.
- GPUI in Herdr has no `rotate`. For this reason, the board uses two icons for the chevron:
  `chevron-right.svg` and `chevron-down.svg`.
- The board reads the keyboard with `track_focus` and `on_key_down`. It has no text field.
- The author tested the mod on macOS only. `openExternal` uses `xdg-open` on Linux and
  `explorer` on Windows.

## Done when

- `herdr-app check mods/agent-board` passes.
- `python3 mods/agent-board/info.py` prints JSON with one entry for each running Claude Code
  or Codex terminal.
- `cmd-alt-a` and the palette entry "Agent board" open the board over the whole window.
- In lanes, each space with agents has a lane, and each card is in the column of its state.
- A click on a space name folds its lane to counts. After the board closes and opens again,
  the lane is still folded.
- The switch changes the board to one column for each space. After the board closes and opens
  again, the board still shows columns.
- A click on a card closes the board and focuses that agent's pane.
- When the person types "abc", the board shows only the cards that contain "abc". Esc clears
  the search.
