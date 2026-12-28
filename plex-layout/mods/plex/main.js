// plex: the Plex layout's own mod. It carries the layout's font (fonts/IBMPlexMono-Text.otf,
// loaded by Herdr at start) and draws the empty spacers left and right of the panes.
//
// Props (optional): { "notes": "<id>", "margin": "<id>" } shows the layout node `margin` only
// while the node `notes` is hidden. Both are in one node, so they have the same width, and the
// panes always have a boundary at the right to drag.
import { View, div } from "gpui-kit";
import { checking, layout, props, run } from "herdr";

function find(node, id) {
  if (node?.id === id) return node;
  for (const child of node?.children ?? []) {
    const found = find(child, id);
    if (found) return found;
  }
  return null;
}

export default class Spacer extends View {
  render() {
    const p = props();
    if (p?.notes && p?.margin && !checking()) {
      const root = layout(), notes = find(root, p.notes), margin = find(root, p.margin);
      if (notes && margin && Boolean(notes.hidden) === Boolean(margin.hidden)) {
        run(notes.hidden ? "layout.show" : "layout.hide", { id: p.margin });
      }
    }
    return div().size_full();
  }
}
