// plex-notes: a notes panel for the Plex layout. Each tab has its own note, saved as you type
// (in this mod's localStorage) and shown again when you come back to the tab.
// A tab that agent-snapshots restores from its archive gets its old note back: agent-snapshots
// puts it in the shared key "notes.carry" ({"note:[space,tab]": text}), and this mod moves it
// into its storage.
// A tab that moved to another space keeps its id, so its note moves to the new key.
import { View, div } from "gpui-kit";
import { EditorState, Editor } from "gpui-base";
import { spaces, theme, settings, shared, setShared } from "herdr";

function current() {
  const space = spaces().find(s => s.active);
  const tab = space?.tabs.find(t => t.active);
  return tab ? { key: JSON.stringify([space.id, tab.id]), id: tab.id } : null;
}

export default class Scratchpad extends View {
  init(_props, cx) {
    this.notes = new Map();
    this.sync(cx);
    // Native editor states must be created outside render. Each tab owns its
    // state and callback, so delayed edits can never save into another tab.
    cx.timer.every(80, cx => this.sync(cx));
  }

  // Notes for restored tabs, from agent-snapshots.
  takeCarried() {
    const carry = shared("notes.carry");
    if (!carry || typeof carry !== "object" || !Object.keys(carry).length) return;
    for (const [storageKey, text] of Object.entries(carry)) {
      if (!storageKey.startsWith("note:") || typeof text !== "string") continue;
      localStorage.setItem(storageKey, text);
      this.notes.get(storageKey.slice(5))?.set_value(text);
    }
    setShared("notes.carry", {});
  }

  // The note of this tab from the space that it was in before, if it moved.
  takeMoved(tab) {
    const old = [];
    for (let i = 0; i < localStorage.length; i++) {
      const k = localStorage.key(i);
      if (!k?.startsWith("note:") || k === `note:${tab.key}`) continue;
      try { if (JSON.parse(k.slice(5))[1] === tab.id) old.push(k); } catch {}
    }
    for (const k of old) {
      const text = this.notes.get(k.slice(5))?.value() ?? localStorage.getItem(k);
      if (text && !localStorage.getItem(`note:${tab.key}`)) localStorage.setItem(`note:${tab.key}`, text);
      this.notes.delete(k.slice(5));
      localStorage.removeItem(k);
    }
  }

  sync(cx) {
    this.takeCarried();
    const tab = current();
    if (!tab || tab.key === this.key) return;
    if (!this.notes.has(tab.key)) {
      this.takeMoved(tab);
      const storageKey = `note:${tab.key}`;
      const state = EditorState.new({
        language: "text", value: localStorage.getItem(storageKey) ?? "",
        font_family: settings().font_family ?? "JetBrains Mono", font_size: 14,
        line_numbers: false, folding: false, soft_wrap: true
      });
      state.on("change", () => localStorage.setItem(storageKey, state.value()));
      this.notes.set(tab.key, state);
    }
    this.key = tab.key;
    cx.notify();
  }

  async close() {
    for (const [key, state] of this.notes) localStorage.setItem(`note:${key}`, state.value());
    await localStorage.flush();
  }

  render() {
    const t = theme(), tab = current();
    const state = tab && this.notes.get(tab.key);
    return div().size_full().flex().flex_col().min_w(0).min_h(0).bg(t.background).text_color(t.foreground)
      .border_l(1).border_color(t.border)
      .child(div().h(30).flex_none().px(12).flex().items_center().border_b(1).border_color(t.border)
        .text_size(12).child("Notes").child(div().flex_1())
        .child(div().text_size(10).text_color(t.muted).child("Saved per tab")))
      .child(div().flex().flex_col().flex_1().min_h(0).min_w(0).p(12)
        .child(state ? Editor.new(state).flex_1().min_h(0) : div().flex_1()));
  }
}
