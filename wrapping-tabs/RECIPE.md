# Wrapping tabs

Herdr's tab bar with two changes: when the tabs do not fit on one row, they wrap onto more
rows, and the bar grows so that every tab stays visible. Tabs have square corners. The layout
can add extra buttons to the bar, for example a button that opens a mod or a button that shows
and hides a panel.

![Wrapping tabs](preview.png)

## What you see

- A bar with the `chrome` background and a 1px `border` line below. One row is 35px high (a 27px tab, with 4px above and below), so a bar with one row is 36px.
- Tabs, 27px high, 3px corners, 10px side padding, 12.8px text, 3px apart. The active tab has
  the `raised` background, a `border` line and `foreground` text. Other tabs have `muted`
  text.
- In a tab: the program icon, the tab name (at most 170px), a spinner for a working agent, a
  6px dot in the `blocked` or `done` color, and a close button (×) on the active tab. A zoomed
  tab ends with " Z".
- An unnamed tab shows its agent's live title, else the program name, the same as Herdr's
  shipped `tabs` mod.
- At the right of the first row: "+", the extra buttons from props, "Files" and "Changes"
  (when the welcome screen turned those panels on), and, on Linux and Windows, the window
  buttons.

## How it behaves

- When the tabs need more width than the bar has, the next tab starts a new row. The mod
  measures the rows and runs `layout.resize` on its own block (`props.bar`, default `"tabs"`)
  with the height of all rows plus 1px.
- A click selects a tab. A double-click renames it. A drag from one tab to another moves the
  tab there (`tab.move`). A right-click opens Herdr's tab menu.
- The mouse wheel or a touchpad swipe over the bar goes to the previous or next tab.
- "+" opens Herdr's new-tab menu (`new-menu`).
- "Files" and "Changes" show the side panel with that view, or hide it. The bar remembers the
  panel for each space, the same as the shipped `tabs` mod.
- An extra button with `command` runs that command with `args`. An extra button with `toggle`
  runs `layout.toggle` on that node id and uses the `selected` background while the node shows.
- Agent states: a working agent shows a spinner. A blocked agent shows a `blocked` dot. A done
  agent shows a `done` dot. An idle agent shows nothing.

## Built from

- `mods/wrapping-tabs/main.js`, a modified copy of Herdr's `tabs` mod (Apache License 2.0).
  `mod.json` sets `place: "none"`.
- Props, all optional:
  ```json
  { "bar": "tabs",
    "buttons": [
      { "label": "Board", "icon": "mods/agent-board/board.svg", "command": "mod.open",
        "args": { "name": "agent-board" }, "tip": "Agent board" },
      { "label": "Notes", "icon": "mods/plex-notes/note.svg", "toggle": "notes" } ] }
  ```
- The layout block needs an id equal to `bar`, a starting size of `{"px": 36}`, and
  `window_drag: true` if the bar is also the title bar.
- Herdr's own icons: `mods/workspace-chrome/spinner.svg`, `mods/pane/close.svg`,
  `mods/files/file.svg` and `mods/changes/changes.svg`. The window icons `win-*.svg` are in the
  mod folder.
- Commands: `tab.select`, `tab.rename`, `tab.move`, `tab.close`, `tab.prev`, `tab.next`,
  `layout.resize`, `layout.select`, `layout.show`, `layout.hide`, `layout.toggle`,
  `window.minimize`, `window.maximize` and `window.close`.

## Watch out

- The wrap needs `flex_wrap()`, `content_start()` and `on_size_change` on the row container.
  The size comes in window pixels, so divide it by `settings().zoom` before `layout.resize`.
- Resize only when the height changes (the mod keeps the last value), else each resize starts
  a new layout pass.
- The shipped `tabs` mod scrolls sideways with a `ScrollHandle`. The wrapping copy has no
  horizontal scroll, so it has no `scroll_to_item`.
- On macOS without a system title bar, the bar leaves room for the window buttons
  (`traffic_lights`), less the sidebar width.
- Tested on macOS only.

## Done when

- `herdr-app check mods/wrapping-tabs` passes.
- With more tabs than one row holds, a second row appears, and the bar block grows to 67px
  (two tabs of 27px, a 4px gap, 4px above and below, plus 1px for the line).
- When tabs close and one row is enough again, the bar goes back to 36px.
- An extra button with `toggle` shows and hides its node, and its background shows the state.
