// plex-status: Herdr's status bar (the shipped `workspace-status` mod), plus what a pane header
// would show: the focused pane's program, name, folder and agent status, and its split, zoom
// and close buttons. The Plex layout's panes have no header, so this is where those live.
import { View, div, svg, image } from "gpui-kit";
import { h_flex } from "gpui-base";
import { spaces, agents, panes, theme, run, window, keys, home, shared } from "herdr";

function icon(p, size, color) {
  if (!p?.icon) return null;
  return p.tint ? svg(p.icon).size(size).flex_none().text_color(color) : image(p.icon).w(size).h(size).flex_none();
}

function folder(cwd) {
  if (!cwd) return "";
  const h = home();
  return cwd === h ? "~" : cwd.startsWith(h + "/") ? "~" + cwd.slice(h.length) : cwd;
}

function formatShortcut(keys, mac) {
  const labels = mac
    ? { control: "⌃", alt: "⌥", shift: "⇧", platform: "⌘", function: "Fn" }
    : { control: "Ctrl", alt: "Alt", shift: "⇧", platform: "Super", function: "Fn" };
  const modifier = new Map([
    ["ctrl", "control"], ["alt", "alt"], ["shift", "shift"], ["fn", "function"],
    ["cmd", "platform"], ["super", "platform"], ["win", "platform"],
    ["secondary", mac ? "platform" : "control"],
  ]);
  const keyLabels = new Map([...Object.entries(labels), ["escape", "Esc"], ["pageup", "Page Up"], ["pagedown", "Page Down"]]);
  const lowerAscii = text => text.replace(/[A-Z]/g, letter => letter.toLowerCase());

  return (keys ?? "").split(/\p{White_Space}+/u).filter(Boolean).map(stroke => {
    const parts = stroke.split("-");
    const held = new Set();
    let key;
    for (let i = 0; i < parts.length; i++) {
      const part = parts[i];
      const lower = lowerAscii(part);
      const mod = modifier.get(lower);
      if (mod) {
        held.add(mod);
      } else if (i === parts.length - 1) {
        if (/^[A-Z]$/.test(part)) held.add("shift");
        key = lower;
      } else if (parts[i + 1] === "" && stroke.endsWith("-")) {
        key = "-";
        break;
      } else if (parts[i + 1].length > 1 && parts[i + 1].startsWith(">")) {
        key = part;
        i++;
      } else {
        return stroke;
      }
    }
    // A modifier-only stroke presses the first held key in GPUI's priority order.
    if (key === undefined) {
      key = ["shift", "control", "alt", "platform", "function"].find(mod => held.has(mod));
      if (key === undefined) return stroke;
      held.delete(key);
    }
    const first = [...key][0] ?? "";
    const label = keyLabels.get(key) ?? first.toUpperCase() + key.slice(first.length);
    return [...Object.keys(labels).filter(mod => held.has(mod)).map(mod => labels[mod]), label].join(mac ? "" : " ");
  }).join(", ");
}

export default class PlexStatus extends View {
  // The palette key as actually bound, not a hardcoded one; without a
  // binding the hint stays useful ("commands") instead of lying.
  hint(t) {
    const b = keys().find((k) => k.section === "global" && k.action === "app.palette");
    const key = formatShortcut(b?.keys, window()?.platform === "macos");
    return key ? `${key}  commands` : "commands";
  }

  // A tooltip with the key bound to that action, if any ("Split right (⌘D)").
  tip(text, action) {
    const b = keys().find((k) => (k.section === "global" || k.section === "terminal") && k.action === action);
    const key = formatShortcut(b?.keys, window()?.platform === "macos");
    return key ? `${text} (${key})` : text;
  }

  // The focused pane of the shown tab.
  pane() {
    const space = spaces().find((s) => s.active);
    const tab = space?.tabs.find((t) => t.active);
    const mine = panes().filter((p) => p.tab === tab?.id);
    return { pane: mine.find((p) => p.focused) ?? mine[0] ?? null, count: mine.length };
  }

  render() {
    const t = theme();
    const space = spaces().find(s => s.active);
    const list = agents();
    const needs = list.filter(a => a.status === "blocked").length;
    const label = (icon, text) => h_flex().flex_none().gap(6).items_center().child(svg(`mods/workspace-chrome/${icon}.svg`).size(13)).child(text);
    const { pane: p, count } = this.pane();
    const name = p && (p.name || ((p.program?.agent || p.program?.shell) && p.program.name) || p.title || p.program?.name || "shell");
    const pic = p && icon(p.program, 13, t.dim);
    // The login the pane's agent uses, from the agent-profiles mod.
    const login = p && shared("agent-profiles.badges")?.[p.terminal];
    // The usage limits of that login, from the same mod.
    const limits = p && shared("agent-profiles.limits")?.[p.terminal];
    const button = (id, glyph, tip, command, args) => div().id(id).p(3).rounded(4).flex_none().text_color(t.dim)
      .hover((s) => s.bg(t.hover).text_color(t.foreground)).tooltip(tip)
      .on_click((_e, cx) => { cx.stop_propagation(); run(command, args); })
      .child(svg(`mods/pane/${glyph}.svg`).size(13));
    return h_flex().size_full().min_w(0).px(14).gap(16).items_center().bg(t.chrome).border_t(1).border_color(t.border).text_size(11.8).text_color(t.muted)
      // The focused pane: what a pane header would show.
      .when(Boolean(p), (el) => el.child(h_flex().id("status-pane").flex_1().min_w(0).gap(7).items_center()
        .on_click(() => run("pane.focus", { pane: p.pane }))
        .when(Boolean(pic), (el) => el.child(pic))
        .child(div().flex_none().max_w(240).truncate().font_medium().text_color(t.foreground).child(name))
        .child(div().min_w(0).truncate().text_color(t.dim).child(folder(p.cwd)))
        .when(p.status === "working", (el) => el.child(svg("mods/workspace-chrome/spinner.svg").size(11).flex_none().text_color(t.working).spin(900)))
        .when(p.status === "blocked", (el) => el.child(div().flex_none().px(6).h(17).flex().items_center().rounded(5).bg(t.blocked + "26").text_size(10.5).font_semibold().text_color(t.blocked).child("Needs you")))
        .when(p.status === "done", (el) => el.child(div().size(7).flex_none().rounded(4).bg(t.done)))))
      .when(!p, (el) => el.child(div().flex_1()))
      // The login of the pane's agent, and its usage limits.
      .when(Boolean(login), (el) => el.child(h_flex().flex_none().gap(8).items_center()
        .child(h_flex().id("status-login").gap(6).items_center().tooltip(login.tip).child(svg("mods/plex-status/user.svg").size(13))
          .child(div().text_color(login.color ?? t.muted).child(login.name)))
        .when(Boolean(limits?.parts?.length), (el) => el.child(h_flex().id("status-limits").gap(6).items_center().tooltip(limits.tip)
          .children(limits.parts.flatMap(({ label, value, level }, i) => [
            ...(i ? [div().text_color(t.dim).child("·")] : []),
            h_flex().gap(4).when(Boolean(label), (el) => el.child(div().text_color(t.dim).child(label)))
              .child(div().text_color([t.muted, t.ansi3, t.ansi1][level] ?? t.muted).child(value)),
          ]))))))
      .child(label(space?.machine ? "server" : "monitor", space?.machine ?? "This computer"))
      .when(Boolean(space?.branch), el => el.child(label("branch", space.branch)))
      .child(h_flex().flex_none().gap(6).items_center().child(div().size(6).rounded(3).bg(t.dim)).child(`${list.length} ${list.length === 1 ? "agent" : "agents"}`)
        .when(needs > 0, el => el.child(div().text_color(t.blocked).child(`· ${needs} ${needs === 1 ? "needs" : "need"} you`))))
      .when(Boolean(p), (el) => el.child(h_flex().flex_none().gap(2).items_center()
        .child(button("st-split-r", "split-right", this.tip("Split right", "pane.split:right"), "pane.split", { direction: "right", pane: p.pane }))
        .child(button("st-split-d", "split-down", this.tip("Split down", "pane.split:down"), "pane.split", { direction: "down", pane: p.pane }))
        .when(count > 1, (el) => el.child(button("st-zoom", p.zoomed ? "unzoom" : "zoom", this.tip(p.zoomed ? "Unzoom" : "Zoom", "pane.zoom"), "pane.zoom", { pane: p.pane })))
        .child(button("st-close", "close", this.tip("Close pane", "pane.close"), "pane.close", { pane: p.pane }))))
      .child(div().id("palette").flex_none().text_color(t.dim).on_click(() => run("app.palette")).child(this.hint(t)));
  }
}
