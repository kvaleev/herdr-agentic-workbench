// The icon and the color of a space: props { space } or the shown space. Each change applies at
// once. The color goes to Herdr's shared "space.colors" (a theme color name or #rrggbb), which
// every Herdr mod uses. The icon goes to shared "space.icons", which plex-spaces draws.

import { View, div } from "gpui-kit";
import { v_flex, h_flex, InputState, Input } from "gpui-base";
import { spaces, shared, setShared, props, closeOverlay, theme } from "herdr";

// Herdr's names for its six space colors, as its spaces list draws them.
const NAMED = { ansi6: "#22a99a", ansi3: "#e3814f", ansi4: "#5b8def", ansi5: "#8b7cf6", ansi2: "#3fae6a", ansi1: "#d9649a" };
const COLORS = [...Object.keys(NAMED), "#e5484d", "#c99a12", "#1f9bcf", "#b557c9", "#a0714f", "#737a84"];
const EMOJIS = [..."🚀🔥⭐💡🎯🧪🔧📚🎓📝📊💬🎬🎨🏠💼🔒🐛🤖🧠🌍🌱☕🎵"];

const HEX = /^#?([0-9a-f]{6})$/i;
const EMOJI = /^(?:\p{Regional_Indicator}{2}|[#*0-9]\uFE0F?\u20E3|\p{Extended_Pictographic}[\uFE0F\p{Emoji_Modifier}]*(?:\u200D\p{Extended_Pictographic}[\uFE0F\p{Emoji_Modifier}]*)*)/u;
// One emoji, or at most two letters: more does not fit in the square.
const iconOf = (text) => {
  const s = text.trim();
  return EMOJI.exec(s)?.[0] ?? [...s].slice(0, 2).join("");
};

export default class SpaceIcon extends View {
  init() {
    this.id = props()?.space ?? spaces().find((s) => s.active)?.id ?? null;
    const color = shared("space.colors")?.[this.id] ?? "";
    this.icon = InputState.new({ placeholder: "Automatic", value: shared("space.icons")?.[this.id] ?? "" });
    this.icon.on("change", (_e, cx) => { this.save("space.icons", iconOf(this.icon.value())); cx.notify(); });
    this.icon.on("submit", () => this.close());
    this.hex = InputState.new({ placeholder: "#rrggbb", value: color.startsWith("#") ? color : "" });
    this.hex.on("change", (_e, cx) => {
      const m = HEX.exec(this.hex.value().trim());
      if (m) this.save("space.colors", `#${m[1].toLowerCase()}`);
      cx.notify();
    });
    this.hex.on("submit", () => this.close());
    this.icon.focus();
  }

  close() {
    closeOverlay(props().overlay);
  }

  // Without a value, the space gets Herdr's automatic icon or color again.
  save(key, value) {
    if (!this.id) return;
    const all = { ...(shared(key) ?? {}) };
    if ((all[this.id] ?? "") === value) return;
    if (value) all[this.id] = value;
    else delete all[this.id];
    setShared(key, all);
  }

  render() {
    const t = theme();
    const space = spaces().find((s) => s.id === this.id);
    const color = shared("space.colors")?.[this.id] ?? "ansi6";
    const icon = shared("space.icons")?.[this.id] ?? "";
    const label = (text) => div().text_size(11.5).text_color(t.dim).child(text);
    const field = (state) => h_flex().h(34).flex_1().min_w(0).px(10).items_center().rounded(8).border_1().border_color(t.border).bg(t.background)
      .child(Input.new(state).flex_1().h_full().text_size(13).text_color(t.foreground));
    const button = (id, text, act) => h_flex().id(id).h(34).px(12).flex_none().items_center().rounded(8).text_size(12).text_color(t.muted).cursor_pointer()
      .hover((s) => s.bg(t.hover).text_color(t.foreground)).on_click((_e, cx) => { act(); cx.notify(); }).child(text);
    if (!space) return div().p(18).text_color(t.dim).child("No space is shown.");
    const auto = /^\p{Extended_Pictographic}/u.test(space.name) ? EMOJI.exec(space.name)?.[0] : [...space.name][0]?.toUpperCase();
    return v_flex()
      .id("space-icon")
      .size_full()
      .p(18)
      .gap(10)
      .bg(t.popover)
      .text_size(13)
      .on_key_down((e, cx) => {
        if (e.key !== "escape") return;
        cx.stop_propagation();
        this.close();
      })
      .child(h_flex().gap(12).items_center().pb(4)
        .child(h_flex().size(36).flex_none().rounded(10).bg(NAMED[color] ?? (color.startsWith("#") ? color : t[color])).items_center().justify_center()
          .text_size(20).font_bold().text_color("#ffffff").child(icon || auto || "?"))
        .child(div().flex_1().truncate().text_size(15).font_semibold().text_color(t.foreground).child(space.name))
        .child(button("si-done", "Done", () => this.close())))
      .child(label("Icon: an emoji, or one or two letters"))
      .child(h_flex().gap(6).child(field(this.icon)).child(button("si-auto", "Automatic", () => { this.icon.set_value(""); this.save("space.icons", ""); })))
      .child(h_flex().flex_wrap().gap(4).children(EMOJIS.map((e) =>
        h_flex().id(`si-e-${e}`).size(28).rounded(7).items_center().justify_center().text_size(16).cursor_pointer()
          .when(e === icon, (el) => el.bg(t.selected))
          .hover((s) => s.bg(t.hover))
          .on_click((_e, cx) => { this.icon.set_value(e); this.save("space.icons", e); cx.notify(); })
          .child(e))))
      .child(div().pt(6).child(label("Color")))
      .child(h_flex().flex_wrap().gap(6).children(COLORS.map((c) =>
        h_flex().id(`si-c-${c}`).size(26).rounded(8).items_center().justify_center().cursor_pointer().bg(NAMED[c] ?? c)
          .on_click((_e, cx) => { this.hex.set_value(c.startsWith("#") ? c : ""); this.save("space.colors", c); cx.notify(); })
          .when(c === color, (el) => el.child(div().size(8).rounded(4).bg("#ffffff"))))))
      .child(h_flex().gap(6).child(field(this.hex)).child(button("si-color-auto", "Automatic", () => { this.hex.set_value(""); this.save("space.colors", ""); })));
  }
}
