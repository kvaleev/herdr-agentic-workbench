# Plex

A complete Herdr window for a person who runs many coding agents. It uses IBM Plex Mono, a
near-black dark theme and a warm light theme. The sidebar has the spaces and a searchable
agents list. The tab bar wraps onto more rows and has Board and Notes buttons. Each tab has its
own notes panel at the right. A status bar shows the focused pane and its buttons, because the
panes have no header. In the background, the layout saves snapshots of the spaces and agent
sessions.

![Plex](preview.png)

## What you see

From left to right:

- **Sidebar**, 268px (44 to 480px), `chrome` background, 1px `border` line at its right:
  - Herdr's brand bar, 46px (`workspace-chrome`), which also moves the window.
  - The spaces list (`spaces`) and the agents list (`plex-agents`), with equal heights, at
    least 90px each.
  - Herdr's sidebar footer, 69px (`workspace-chrome` with `footer: true`).
- **Work area**:
  - The tab bar, 36px for one row (`wrapping-tabs`), which also moves the window. Its extra
    buttons are "Board" (opens the agent board) and "Notes" (shows or hides the notes panel).
  - A 15px empty column, then the shown tab's panes. Panes have the terminal background, no
    border, no corner radius and 8px between them. A tab with one pane has the same frame.
    The terminals have 12px of padding at the left and right.
  - The notes panel, 340px (at least 220px), with a 1px `border` line between it and the
    panes: a 30px header "Notes" with "Saved per tab", then an editor.
  - The Files and Changes panel, 368px (280 to 900px), hidden until the person opens it.
  - The status bar, 28px (`plex-status`): the focused pane's program icon, name and folder
    (with `~` for the home folder), its agent state, "This computer" (or the machine name),
    the branch, "N agents · N need you", the buttons Split right, Split down, Zoom (with two or
    more panes) and Close pane, and the palette key ("⌘⇧P  commands").
- **The look**: the font is IBM Plex Mono Text for terminals. The theme is `plex-dark` in dark
  mode and `plex-light` in light mode:
  - `plex-dark`: background `#0b0b0b`, text `#eaeaea`, canvas `#070707`, chrome `#0d0d0d`,
    surface `#101010`, raised `#1b1b1b`, border `#242424`, muted `#9a9b9b`, dim `#686969`,
    accent `#a3a4a4`.
  - `plex-light`: background `#fefefe`, text `#1a1a1a`, chrome `#f5f5f3`, raised `#e9e9e6`,
    border `#c8cbc7`, accent `#0675a3`, working `#cb720e`, blocked `#d0151c`, done `#127c43`.
- The system title bar is hidden. On macOS, the window buttons are at 12, 16.

## How it behaves

- **The agents list** is Herdr's agents list with these changes:
  - A search field under the "Agents" heading filters the rows by title, tab name, space and
    program. Esc or × clears it. Agent navigation keys still go through every agent.
  - A click on an idle agent's ring marks it unread (a filled dot). A click on a done agent's
    dot marks it read. Looking at the agent marks it read too, as usual.
  - A board button next to the sort button opens the agent board.
  - Pinned rows and rows sorted by priority show the tab title first, then "· space".
- **Agent states** follow Herdr: working shows a spinner, blocked shows "Needs you" in the
  `blocked` color, done shows a filled dot, idle shows a ring.
- **Notes**: each tab has its own note. The editor saves each change in the mod's
  `localStorage` and shows the note again when the person comes back to that tab.
  `cmd-shift-s` shows or hides the panel.
- **The board** (`cmd-alt-a`, the Board button or the agents list button): see `agent-board`.
- **Snapshots** (`cmd-alt-s`): a 0px watcher block saves a snapshot after each change. See
  `agent-snapshots`.
- **Session names**: a 0px block runs `session-names`, but only while the layout option "Name
  Claude sessions after tabs" is on (Settings > Look). The default is off.

## Built from

- `layouts/plex.json`: root `row` with `titlebar: "none"`, `traffic_lights: [12, 16]`,
  `font: "IBM Plex Mono Text"`, `theme: {"light": "plex-light", "dark": "plex-dark"}`,
  `terminal_padding: [0, 12]`, `background: "canvas"`, and the option `name_sessions`
  (switch, default false). Node ids: `sidebar` (`brand`, `sidebar-lists` with `spaces` and
  `agents`, `sidebar-footer`), `work` (`tabs`, `work-body` with `main-col` and `panel`,
  `status`, `snapshot-watcher`, `session-names`). `main-col` has `left-inset` (15px) and
  `main-row` with `main` (the tab block) and `notes`. `panel` has the stack `panel-body` with
  `files` and `changes`.
- `layouts/plex.svg`: the picture for Settings.
- `themes/plex-dark.json`, `themes/plex-light.json`.
- `keys.json`: `cmd-alt-a` opens the board, `cmd-alt-s` opens the snapshots, and in the
  section `layout:plex`, `cmd-shift-s` runs `layout.toggle:notes`.
- The layout's own mods:
  - `plex`: the empty 15px spacer. Its `fonts/` folder has `IBMPlexMono-Text.otf` and the
    font's license, `OFL.txt`. Herdr loads fonts from a mod's `fonts/` folder at start.
  - `plex-agents`: a modified copy of Herdr's `agents` mod. It runs
    `hc label <address> herdr.seen=<turn>` for read and unread. Herdr shows an agent as done
    while `herdr.seen` is lower than the terminal's `turn`.
  - `plex-notes`: an `EditorState` for each tab, keyed by space id and tab id.
  - `plex-status`: a modified copy of Herdr's `workspace-status` mod. The button tooltips show
    the keys that `keys()` binds to `pane.split:right`, `pane.split:down`, `pane.zoom` and
    `pane.close`.
- Copies of `agent-board`, `agent-snapshots`, `wrapping-tabs` and `session-names` (props:
  `{"option": "name_sessions"}`).
- Herdr's shipped mods: `workspace-chrome`, `spaces`, `files`, `changes`, `menu`, `new-menu`.

## Watch out

- The layout needs every mod in its `mods/` folder. An installation that renames a mod (for a
  name clash) must change the `mod` names in `plex.json`, the `mods/<name>/` paths in the mods
  and the props, and the board's name in `plex-agents` and in the Board button props.
- The fonts load at start: after the installation, the terminal font is right after a restart
  of Herdr or the next look change.
- `plex-notes` checks for a tab change with a timer every 80ms, because an `EditorState` must
  be made outside `render`. The timer does not redraw unless the tab changed.
- The agent board, snapshots and session names read undocumented Claude Code and Codex files.
  See their recipes.
- Tested on macOS only.

## Done when

- `herdr-app check` passes for each folder in `mods/`.
- `layout.switch {name: "plex"}` shows the layout with no `layout.error` file.
- The terminals use IBM Plex Mono Text, and dark and light mode switch between the two themes.
- With many tabs, the tab bar shows a second row.
- Typing in "Search agents" filters the agents list. A click on a ring fills the dot.
- The Notes button and `cmd-shift-s` show and hide the notes panel. A note written in one tab
  shows again after a switch to another tab and back.
- The status bar shows the focused pane, and Split right splits it.
- With "Name Claude sessions after tabs" off, renaming a tab types nothing into its session.
