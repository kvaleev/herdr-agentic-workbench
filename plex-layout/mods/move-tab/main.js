// "Move tab to space…" in the command palette: a list of the other spaces. Type to filter, ↑/↓ and
// Enter to move the shown tab there, Esc to leave. Herdr's tab.move only works inside one space, so
// the script herdr-move-tab changes Herdr's layout document. The terminals keep running.

import { View, div } from "gpui-kit";
import { v_flex, h_flex, InputState, Input } from "gpui-base";
import { spaces, run, exec, appHome, props, closeOverlay, theme, notify } from "herdr";

const ROW = 32;
const SHOWN = 10;

export default class MoveTab extends View {
  init(_props, cx) {
    // The tab that is shown now, also if another one is shown before the person chooses.
    this.from = spaces().find((s) => s.active) ?? null;
    this.tab = this.from?.tabs.find((t) => t.active) ?? null;
    this.at = 0;
    this.busy = false;
    this.input = InputState.new({ placeholder: "Move to space…" });
    this.input.on("change", (_e, cx) => { this.at = 0; cx.notify(); });
    this.input.on("submit", (_e, cx) => this.go(this.rows()[this.at], cx));
    this.input.focus();
  }

  close() {
    closeOverlay(props().overlay);
  }

  // The other spaces on the same machine: a running terminal can't change its machine.
  rows() {
    if (!this.tab) return [];
    const f = this.input.value().trim().toLowerCase();
    return spaces().filter((s) => s.id !== this.from.id && (s.machine ?? null) === (this.from.machine ?? null) && s.name.toLowerCase().includes(f));
  }

  go(space, cx) {
    if (!space || this.busy) return;
    this.busy = true;
    cx.notify();
    const { tab, from } = this;
    cx.spawn(async (cx) => {
      let error = null;
      try {
        const on = from.machine ? ["--on", from.machine] : [];
        const r = await exec("python3", [`${appHome()}/mods/move-tab/herdr-move-tab`, tab.id, space.id, ...on]);
        if (r.code !== 0) error = r.stderr.trim() || "herdr-move-tab failed";
      } catch (e) {
        error = String(e?.message ?? e);
      }
      if (error) notify({ title: `"${tab.name}" did not move`, body: error, level: "error" });
      else {
        // The window reads the changed document a moment later. Then show the tab in its new space.
        for (let i = 0; i < 40 && !spaces().find((s) => s.id === space.id)?.tabs.some((t) => t.id === tab.id); i++) await cx.sleep(50);
        try { run("tab.select", { id: tab.id }); } catch {}
      }
      this.close();
    });
  }

  render() {
    const t = theme();
    const rows = this.rows();
    this.at = Math.max(0, Math.min(this.at, rows.length - 1));
    const first = Math.max(0, Math.min(this.at - SHOWN + 1, rows.length - SHOWN));
    const empty = !this.tab ? "No tab is shown." : this.input.value().trim() ? "No space has this name." : "There is no other space on this machine.";
    return v_flex()
      .id("move-tab")
      .w_full()
      .p(18)
      .gap(10)
      .bg(t.popover)
      .text_size(13)
      .on_key_down((e, cx) => {
        if (e.key === "escape") return this.close();
        if (e.key === "down") this.at = (this.at + 1) % Math.max(1, rows.length);
        else if (e.key === "up") this.at = (this.at + rows.length - 1) % Math.max(1, rows.length);
        else return;
        cx.stop_propagation();
        cx.notify();
      })
      .child(div().truncate().text_size(15).font_semibold().text_color(t.foreground).child(this.tab ? `Move "${this.tab.name}" to…` : "Move tab to…"))
      .child(
        h_flex().h(36).flex_none().px(10).items_center().rounded(9).border_1().border_color(t.accent).bg(t.background)
          .child(Input.new(this.input).flex_1().h_full().text_size(12.8).text_color(t.foreground)),
      )
      .child(
        v_flex()
          .when(!rows.length, (el) => el.child(div().px(10).py(6).text_color(t.dim).child(empty)))
          .children(rows.slice(first, first + SHOWN).map((s, i) =>
            h_flex()
              .id(`mt-${s.id}`)
              .h(ROW)
              .px(10)
              .gap(8)
              .items_center()
              .rounded(7)
              .cursor_pointer()
              .when(first + i === this.at, (el) => el.bg(t.hover))
              .hover((el) => el.bg(t.hover))
              .on_click((_e, cx) => this.go(s, cx))
              .child(div().flex_1().truncate().text_color(this.busy ? t.dim : t.foreground).child(s.name))
              .child(div().text_size(11).text_color(t.dim).child(`${s.tabs.length} tab${s.tabs.length === 1 ? "" : "s"}`)))),
      );
  }
}
