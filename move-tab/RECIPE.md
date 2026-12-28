# Move tab

This mod adds the command "Move tab to space…" to the command palette. Herdr's own `tab.move`
only changes the position of a tab inside its space. This mod moves the shown tab to another
space, with its splits, and the terminals and agents in the tab keep running.

![Move tab](preview.png)

## What you see

A popup, 520px wide, at the top of the window. It contains the title `Move "<tab name>" to…`, a
search field, and a row for each other space with its name and its number of tabs.

## How it behaves

- If the person types, the list shows only the spaces whose name contains the text. The up and
  down keys change the row, Enter or a click moves the tab, and Esc closes the popup.
- The tab becomes the last tab of the chosen space. Then the window shows the tab there.
- If the tab was the only tab of its space, the old space closes. Herdr also closes a space with
  its last tab.
- The list contains only spaces on the machine of the tab. A running terminal cannot change its
  machine.
- If the move fails, a notification shows the reason and nothing changes.

## Built from

- `mods/move-tab/mod.json` declares the popup and the palette entry.
- `mods/move-tab/main.js` is the popup. It runs the script, waits until the window shows the
  change, and runs `tab.select`.
- `mods/move-tab/herdr-move-tab` is the script (Python 3, standard library only):
  `herdr-move-tab <tab id> <space id> [--on <machine>]`. `herdr-app ls` lists the ids.
- The script reads the document `herdr-app` from herdr-core with `doc.get`, moves the tab object
  and writes the document with `doc.set` and the version that it read. If something else changed
  the document after the read, herdr-core refuses the write. Then the script reads the document
  again, at most five times.
- After the move, the script sets the label `herdr.space` of each terminal in the tab.

## Watch out

- Herdr's `AGENTS.md` names the document `herdr-app`, but it does not describe the format. A new
  version of Herdr can change the format. If the document has no list of spaces, the script
  changes nothing.
- A mod that saves data under the space id and the tab id must look for the tab id in the old
  space. `plex-notes` does this.
- The author tested the mod only on macOS and only with spaces on one computer.

## Done when

- `herdr-app check mods/move-tab` passes.
- "Move tab to space…" is in the command palette.
- A tab with two panes moves to another space, both terminals show the same content as before,
  and the shells have the same process ids.
