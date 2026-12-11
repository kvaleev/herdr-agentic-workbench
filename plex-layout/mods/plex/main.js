// plex: the Plex layout's own mod. It carries the layout's font (fonts/IBMPlexMono-Text.otf,
// loaded by Herdr at start) and draws the empty 15px spacer left of the panes.
import { View, div } from "gpui-kit";

export default class Spacer extends View {
  render() {
    return div().size_full();
  }
}
