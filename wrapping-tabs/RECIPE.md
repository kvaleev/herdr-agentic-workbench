# Wrapping tabs

This mod is Herdr's tab bar with two changes. If the tabs do not fit on one row, the mod wraps
them onto more rows, and the bar becomes higher so that every tab is visible. Tabs have 3px
corners. The layout can add extra buttons to the bar, for example a button that opens a mod or
a button that shows and hides a panel.

![Wrapping tabs](preview.png)

## What you see

- The bar has the `chrome` background and a 1px `border` line below it. One row is 35px high
  (a 27px tab, with 4px above and below), so a bar with one row is 36px high.
- Each tab is 27px high, with 3px corners, 10px padding at each side and 12.8px text. The
  space between two tabs is 3px. The active tab has the `raised` background, a `border` line
  and `foreground` text. The other tabs have `muted` text.
- A tab shows the program icon, the tab name (at most 170px), a spinner for a working agent
  and a 6px dot in the `blocked` or `done` color. The active tab also shows a close button
  (×). A zoomed tab shows " Z" at the end.
- If nobody named a tab, the tab shows the live title of its agent. If there is no agent
  title, the tab shows the program name. Herdr's shipped `tabs` mod does the same.
- At the right of the first row, the bar shows "+", the extra buttons from props, "Files" and
  "Changes", and the window buttons. The bar shows "Files" and "Changes" only if the welcome
  screen turned on those panels. The bar shows the window buttons only on Linux and Windows.

## How it behaves

- If the tabs need more width than the bar has, the mod puts the next tab on a new row. The
  mod measures the rows and runs `layout.resize` on its own block (`props.bar`, default
  `"tabs"`) with the height of all rows plus 1px.
- A click on a tab selects the tab. A double-click on a tab renames it. A drag from one tab
  onto another tab moves the dragged tab to that place (`tab.move`). A right-click on a tab
  opens Herdr's tab menu.
- If the props have `"wheel_switch": true`, the mouse wheel or a touchpad swipe over the bar
  selects the previous or next tab. Otherwise, scrolling over the bar does nothing.
- A click on "+" opens Herdr's new-tab menu (`new-menu`).
- A click on "Files" or "Changes" shows the side panel with that view or hides the side
  panel. The mod remembers the panel for each space. The shipped `tabs` mod does the same.
- If the person clicks an extra button with `command`, the mod runs that command with `args`.
  If the person clicks an extra button with `toggle`, the mod runs `layout.toggle` on that node
  id. A `toggle` button has the `selected` background while its node is visible.
- For agent states, the tab shows a spinner for a working agent, a `blocked` dot for a blocked
  agent and a `done` dot for a done agent. The tab shows nothing for an idle agent.

## Built from

- `mods/wrapping-tabs/main.js` is a modified copy of Herdr's `tabs` mod (Apache License
  2.0). `mod.json` sets `place: "none"`.
- The props are all optional:
  ```json
  { "bar": "tabs",
    "wheel_switch": false,
    "buttons": [
      { "label": "Board", "icon": "mods/agent-board/board.svg", "command": "mod.open",
        "args": { "name": "agent-board" }, "tip": "Agent board" },
      { "label": "Notes", "icon": "mods/plex-notes/note.svg", "toggle": "notes" } ] }
  ```
- The layout block needs an id equal to `bar` and a starting size of `{"px": 36}`. If the bar
  is also the title bar, the layout block also needs `window_drag: true`.
- The mod uses Herdr's own icons `mods/workspace-chrome/spinner.svg`, `mods/pane/close.svg`,
  `mods/files/file.svg` and `mods/changes/changes.svg`. The window icons `win-*.svg` are in
  the mod folder.
- The mod runs these commands: `tab.select`, `tab.rename`, `tab.move`, `tab.close`,
  `tab.prev`, `tab.next`, `layout.resize`, `layout.select`, `layout.show`, `layout.hide`,
  `layout.toggle`, `window.minimize`, `window.maximize` and `window.close`.

## Watch out

- The wrap needs `flex_wrap()`, `content_start()` and `on_size_change` on the row container.
  `on_size_change` gives the size in window pixels. The mod divides the size by
  `settings().zoom` before it runs `layout.resize`.
- The mod runs `layout.resize` only when the height changes, because each resize causes a new
  layout pass. The mod keeps the last height value for this comparison.
- The shipped `tabs` mod scrolls sideways with a `ScrollHandle`. This mod has no horizontal
  scroll, so it does not use `scroll_to_item`.
- On macOS, if the layout has no system title bar, the bar has empty space for the window
  buttons (`traffic_lights`). The space is as wide as the window buttons need, minus the width
  of the sidebar.
- The author tested the mod only on macOS.

## Done when

- `herdr-app check mods/wrapping-tabs` passes.
- If there are more tabs than one row can show, the mod adds a second row, and the bar block
  is 67px high (two tabs of 27px, a 4px gap, 4px above and below, plus 1px for the line).
- If the person closes tabs and the tabs fit on one row again, the bar block is 36px high
  again.
- A click on an extra button with `toggle` shows or hides its node. The button has the
  `selected` background while its node is visible.
