# Plex

Plex is a complete Herdr window for a person who runs many coding agents. It uses IBM Plex
Mono, a near-black dark theme and a light theme. The sidebar shows the spaces list and an
agents list with a search field. When there are many tabs, the tab bar shows more rows. The tab
bar has the Board and Notes buttons. A notes panel at the right shows a separate note for each
tab. The panes have no header, so a status bar shows the focused pane and its buttons. In the
background, the layout saves snapshots of the spaces and the agent sessions.

![Plex](preview.png)

## What you see

From left to right:

- **Sidebar**: 268px wide (44 to 480px), with a `chrome` background and a 1px `border` line at
  its right. The sidebar contains:
  - Herdr's brand bar (`workspace-chrome`), 46px high. A drag on the brand bar moves the
    window.
  - The spaces list (`plex-spaces`) and the agents list (`plex-agents`). The two lists have equal
    heights, and each list is at least 90px high.
  - Herdr's sidebar footer (`workspace-chrome` with `footer: true`), 69px high.
- **Work area**:
  - The tab bar (`wrapping-tabs`), 36px high for one row. A drag on the tab bar moves the
    window. The tab bar has two extra buttons: "Board" opens the agent board, and "Notes" shows
    or hides the notes panel.
  - An empty column, 15px wide, and then the panes of the shown tab. The panes have the
    terminal background, no border, no corner radius and 8px between them. A tab with one pane
    has the same frame. The terminals have 12px of padding at the left and right.
  - A side area, 340px wide (at least 15px). The person drags its left edge to change its width.
    The edge has an `accent` line only while the pointer is over it. The side area shows the
    notes panel, or an empty margin while the notes panel is hidden. Both have the same width,
    so the panes do not move when the person shows or hides the notes.
  - The notes panel has a 1px `border` line at the left, a 30px header with "Notes" and "Saved
    per tab", and an editor under the header.
  - The Files and Changes panel, 368px wide (280 to 900px). The panel is hidden until the
    person opens it.
  - The status bar (`plex-status`), 28px high. The status bar shows the program icon, the name
    and the folder of the focused pane (with `~` for the home folder), its agent state, the
    login of its agent with the usage limits (from `agent-profiles`), "This
    computer" (or the machine name), the branch, "N agents · N need you", the buttons Split
    right, Split down, Zoom (with two or more panes) and Close pane, and the palette key
    ("⌘⇧P  commands").
- **The look**: the terminals use the font IBM Plex Mono Text. The theme is `plex-dark` in dark
  mode and `plex-light` in light mode:
  - `plex-dark`: background `#0b0b0b`, text `#eaeaea`, canvas `#070707`, chrome `#0d0d0d`,
    surface `#101010`, raised `#1b1b1b`, border `#242424`, muted `#9a9b9b`, dim `#686969`,
    accent `#a3a4a4`.
  - `plex-light`: background `#fefefe`, text `#1a1a1a`, chrome `#f5f5f3`, raised `#e9e9e6`,
    border `#c8cbc7`, accent `#0675a3`, working `#cb720e`, blocked `#d0151c`, done `#127c43`.
- The layout hides the system title bar. On macOS, the window buttons are at 12, 16.

## How it behaves

- **The agents list** is Herdr's agents list with these changes:
  - A search field under the "Agents" heading filters the rows by title, tab name, space and
    program. Esc or × clears the search field. The agent navigation keys still move through
    every agent.
  - A click on the ring of an idle agent marks the agent unread, and the ring changes to a
    filled dot. A click on the dot of a done agent marks the agent read. As in Herdr, when the
    person looks at an agent, Herdr also marks the agent read.
  - A board button next to the sort button opens the agent board.
  - Pinned rows and rows sorted by priority show the tab title first and then "· space".
- **Agent states** look the same as in Herdr. A working agent shows a spinner. A blocked agent
  shows "Needs you" in the `blocked` color. A done agent shows a filled dot. An idle agent
  shows a ring.
- **Notes**: each tab has its own note. The editor saves each change in the `localStorage` of
  the mod. When the person comes back to a tab, the editor shows the note of that tab again.
  `cmd-shift-s` shows or hides the notes panel. If `agent-snapshots` restores an archived tab,
  the notes panel takes the tab's old note from the shared key `notes.carry` and shows it in
  the new tab.
- **The board**: `cmd-alt-a`, the Board button and the board button in the agents list open
  the agent board. The recipe of `agent-board` describes the agent board.
- **Snapshots**: `cmd-alt-s` opens the snapshots. A 0px watcher block saves a snapshot after
  each change. The recipe of `agent-snapshots` describes the snapshots.
- **Move tab**: "Move tab to space…" in the command palette moves the shown tab to another
  space. The note of the tab moves too. The recipe of `move-tab` describes the dialog.
- **Space icon and color**: "Icon and color" in the right-click menu of a space, or "Space icon
  and color…" in the command palette, opens a dialog. The person types an emoji or one or two
  letters, or clicks an emoji, and chooses one of 12 colors or types `#rrggbb`. Each change
  applies at once. "Automatic" goes back to the icon or the color that Herdr chooses.
- **Session names**: a 0px block runs `session-names` only while the layout option "Name
  Claude sessions after tabs" is on. The option is in Settings > Look, and its default value
  is off.

## Built from

- `layouts/plex.json`: the root is a `row` with `titlebar: "none"`, `traffic_lights: [12, 16]`,
  `font: "IBM Plex Mono Text"`, `theme: {"light": "plex-light", "dark": "plex-dark"}`,
  `terminal_padding: [0, 12]`, `background: "canvas"`, and the option `name_sessions` (a
  switch, default false). The node ids are `sidebar` (`brand`, `sidebar-lists` with `spaces`
  and `agents`, `sidebar-footer`) and `work` (`tabs`, `work-body` with `main-col` and `panel`,
  `status`, `snapshot-watcher`, `session-names`). `main-col` contains `left-inset` (15px) and
  `main-row`, and `main-row` contains `main` (the tab block) and `side`. `side` contains
  `notes` and `margin`. `panel` contains the stack `panel-body` with `files` and `changes`.
- `layouts/plex.svg`: the picture that Settings shows.
- `themes/plex-dark.json` and `themes/plex-light.json`.
- `keys.json`: `cmd-alt-a` opens the board, `cmd-alt-s` opens the snapshots, and in the
  section `layout:plex`, `cmd-shift-s` runs `layout.toggle:notes`.
- The mods of the layout:
  - `plex`: the empty spacers. The left spacer has the props `notes` and `margin`: it shows the
    node `margin` only while the node `notes` is hidden. The `fonts/` folder of `plex` contains `IBMPlexMono-Text.otf`
    and the license of the font, `OFL.txt`. Herdr loads fonts from the `fonts/` folder of a mod
    at start.
  - `plex-agents`: a modified copy of Herdr's `agents` mod. To mark an agent read or unread,
    `plex-agents` runs `hc label <address> herdr.seen=<turn>`. Herdr shows an agent as done
    while `herdr.seen` is lower than the `turn` of the terminal.
  - `plex-spaces`: a modified copy of Herdr's `spaces` mod. It draws the icon from the shared key
    `space.icons` (`{"<space id>": "<icon>"}`). Without an icon there, it draws the first letter or
    emoji of the name, as Herdr does. A right-click opens `plex-space-menu`.
  - `plex-space-menu`: a modified copy of Herdr's `menu` mod with only the menu of a space.
  - `plex-space-icon`: the dialog. It writes `space.icons` and Herdr's own shared key
    `space.colors`. Herdr's "Go to…" list also uses the color, but it does not use the icon.
  - `plex-notes`: one `EditorState` for each tab, with the space id and the tab id as the key. If a
    tab has no note under its key, `plex-notes` takes the note with the same tab id from the old
    space.
  - `plex-status`: a modified copy of Herdr's `workspace-status` mod. The button tooltips show
    the keys that `keys()` binds to `pane.split:right`, `pane.split:down`, `pane.zoom` and
    `pane.close`.
- Copies of `agent-board`, `agent-snapshots`, `wrapping-tabs`, `move-tab` and `session-names` (props:
  `{"option": "name_sessions"}`).
- Herdr's shipped mods: `workspace-chrome`, `files`, `changes`, `menu`, `new-menu`.

## Watch out

- The layout uses every mod in its `mods/` folder. If an installation renames a mod because of
  a name clash, the installation must also change the `mod` names in `plex.json`, the
  `mods/<name>/` paths in the mods and the props, and the name of the board in `plex-agents`
  and in the Board button props.
- Herdr loads the fonts at start. After the installation, the terminals show the correct font
  after a restart of Herdr or after the next look change.
- `plex-notes` uses a timer that checks for a tab change every 80ms, because the mod must
  create an `EditorState` outside `render`. The timer redraws the mod only when the tab
  changed.
- `agent-board`, `agent-snapshots` and `session-names` read undocumented Claude Code and Codex
  files. The recipes of these mods give the details.
- The author tested the layout only on macOS.

## Done when

- `herdr-app check` passes for each folder in `mods/`.
- `layout.switch {name: "plex"}` shows the layout, and no `layout.error` file exists.
- The terminals use IBM Plex Mono Text. In dark mode, the layout shows the `plex-dark` theme.
  In light mode, the layout shows the `plex-light` theme.
- When there are many tabs, the tab bar shows a second row.
- Text in the "Search agents" field filters the agents list. A click on the ring of an idle
  agent changes the ring to a filled dot.
- The Notes button and `cmd-shift-s` show and hide the notes panel. If the person writes a
  note in one tab, switches to another tab and comes back, the editor shows the note again.
- A drag on the right edge of the panes changes their width, with the notes shown or hidden. The
  width of the panes stays the same when the notes panel is shown or hidden.
- The status bar shows the focused pane. The Split right button splits the focused pane.
- If the option "Name Claude sessions after tabs" is off, a tab rename types no text into the
  session of that tab.
