// agent-snapshots: saves and restores Herdr's spaces, tabs and agent sessions with
// ./herdr-snapshot (Python 3, standard library only).
//
// Three roles:
//  - props { role: "watcher" }: a 0px block in the layout. It saves a snapshot a few
//    seconds after spaces, tabs, panes or running agents change, and every 10 minutes
//    (to catch a new session inside a running agent). It draws nothing. It also takes the
//    commands `agent-snapshots.archive` (archive the shown tab) and `agent-snapshots.archived`
//    (open the archived tabs).
//  - no role: the Snapshots dialog (`mod.open:agent-snapshots`): save now, open the folder,
//    pick a snapshot, see its restore plan, apply it.
//  - props { view: "archive" }: the Archived tabs dialog: search, restore, delete.
import { View, div } from "gpui-kit";
import { v_flex, h_flex } from "gpui-base";
import { spaces, panes, terminals, agents, exec, appHome, props, closeOverlay, openOverlay, theme, notify, checking, settings,
  window, nextCommand, shared, setShared, run, keys, home } from "herdr";

const QUIET_MS = 3000;          // wait this long after the last change before saving
const FALLBACK_MS = 10 * 60 * 1000;

const script = () => `${appHome()}/mods/agent-snapshots/herdr-snapshot`;
const snapshot = (args, timeout) => exec("python3", [script(), ...args], { timeout });

// Opens a folder with the system's file manager.
const openFolder = (dir) => {
  const p = window()?.platform;
  return exec(p === "windows" ? "explorer" : p === "linux" ? "xdg-open" : "open", [dir]);
};

// The key bound to one of this mod's commands, for hints ("⌘⌥R"), or null.
function keyFor(action) {
  const b = keys().find((k) => k.action === action);
  if (!b) return null;
  const mac = window()?.platform === "macos";
  const names = mac ? { cmd: "⌘", ctrl: "⌃", alt: "⌥", shift: "⇧" } : { cmd: "Super+", ctrl: "Ctrl+", alt: "Alt+", shift: "Shift+" };
  return b.keys.split("-").map((p) => names[p] ?? p.toUpperCase()).join("");
}

const ago = (iso) => {
  const s = Math.max(0, (Date.now() - Date.parse(iso)) / 1000);
  if (s < 3600) return `${Math.max(1, Math.floor(s / 60))} min ago`;
  if (s < 86400) return `${Math.floor(s / 3600)} h ago`;
  return `${Math.floor(s / 86400)} d ago`;
};
const tilde = (p) => (p && p.startsWith(home() + "/") ? "~" + p.slice(home().length) : p ?? "");

// What a snapshot cares about: structure and which program runs where (not titles or status).
function structure() {
  const s = spaces().map((p) => [p.id, p.name, p.machine ?? null, (p.tabs ?? []).map((t) => [t.id, t.name])]);
  const pn = panes().map((p) => [p.pane, p.tab, p.terminal, p.mod ?? null]);
  const tm = terminals().map((t) => [t.address, t.program?.key ?? null]);
  return JSON.stringify([s, pn, tm]);
}

export default class Snapshots extends View {
  init(_props, cx) {
    this.watcher = props()?.role === "watcher";
    if (this.watcher) {
      this.last = null;
      if (checking()) return;
      this.dirtyAt = 0;
      this.saving = false;
      cx.timer.every(1000, (cx) => {
        if (this.dirtyAt && Date.now() - this.dirtyAt >= QUIET_MS) this.save(cx);
      });
      cx.timer.every(FALLBACK_MS, (cx) => this.save(cx));
      cx.spawn(async (cx) => {
        for (;;) {
          const c = await nextCommand();
          if (c === "archive") this.archiveShown(cx);
          else if (c === "archived") openOverlay({ mod: "agent-snapshots", kind: "dialog", width: 720, height: 560,
                                                   props: { view: "archive" } });
        }
      });
      return;
    }
    if (props()?.view === "archive") {
      this.archive = true;
      this.handle = cx.focus_handle();
      this.handle.focus();
      this.tabs = [];
      this.query = "";
      this.busy = "Loading…";
      this.confirmDelete = null;
      this.loadArchive(cx);
      return;
    }
    this.handle = cx.focus_handle();
    this.handle.focus();
    this.list = [];
    this.dir = "";
    this.selected = null;
    this.plan = "";
    this.busy = "";
    this.refresh(cx);
  }

  // ---- watcher

  save(cx) {
    if (this.saving) return;
    this.dirtyAt = 0;
    this.saving = true;
    cx.spawn(async () => {
      try {
        const r = await snapshot(["save", "--quiet"], 60000);
        if (r.code !== 0) console.log(`herdr-snapshot save failed: ${r.stderr.trim()}`);
      } catch (e) {
        console.log(`herdr-snapshot save failed: ${e}`);
      }
      this.saving = false;
    });
  }

  // The shown tab goes to the archive: the script records it, then closes it.
  archiveShown(cx) {
    const space = spaces().find((s) => s.active);
    const tab = space?.tabs?.find((t) => t.active);
    if (!tab) return;
    if (space.machine) {
      notify({ title: "Not archived", body: "Tabs on other machines can't be archived yet.", level: "warning" });
      return;
    }
    const lead = agents().find((a) => a.tab === tab.id);
    const meta = JSON.stringify({ title: lead?.title || null });
    cx.spawn(async () => {
      let r;
      try {
        r = await snapshot(["archive", tab.id, "--meta", meta], 60000);
      } catch (e) {
        r = { code: 1, stderr: String(e) };
      }
      const key = keyFor("agent-snapshots.archived");
      if (r.code === 0) notify({ title: "Tab archived", body: `${tab.name}${key ? ` · ${key} shows the archived tabs` : ""}`,
                                 level: "success" });
      else notify({ title: "Archive failed", body: (r.stderr || "").trim().slice(0, 200), level: "error" });
    });
  }

  // ---- archive dialog

  loadArchive(cx) {
    cx.spawn(async (cx) => {
      try {
        const r = await snapshot(["archived", "--json"], 30000);
        this.tabs = JSON.parse(r.stdout).tabs;
        this.busy = "";
      } catch (e) {
        this.busy = `Could not read the archive: ${e}`;
      }
      cx.notify();
    });
  }

  restoreArchived(cx, e) {
    this.busy = `Restoring ${e.label}…`;
    cx.notify();
    cx.spawn(async (cx) => {
      let r;
      try {
        r = await snapshot(["unarchive", e.id], 120000);
      } catch (err) {
        r = { code: 1, stdout: "", stderr: String(err) };
      }
      if (r.code !== 0) {
        this.busy = "";
        notify({ title: "Restore failed", body: (r.stderr || "").trim().slice(0, 200), level: "error" });
        cx.notify();
        return;
      }
      const out = JSON.parse(r.stdout);
      // The notes panel (plex-notes) takes the note for the new tab from this shared key.
      if (out.note && out.tab && out.space) {
        const carry = { ...(shared("notes.carry") ?? {}) };
        carry[`note:${JSON.stringify([out.space, out.tab])}`] = out.note;
        setShared("notes.carry", carry);
      }
      if (out.tab) run("tab.select", { id: out.tab });
      notify({ title: "Tab restored", body: e.label, level: "success" });
      closeOverlay(props().overlay);
    });
  }

  forgetArchived(cx, e) {
    cx.spawn(async (cx) => {
      await snapshot(["unarchive", e.id, "--forget"], 30000);
      this.confirmDelete = null;
      this.loadArchive(cx);
    });
  }

  archiveKey(e, cx) {
    const m = e.modifiers ?? {};
    if (e.key === "escape") {
      if (this.query) this.query = "";
      else closeOverlay(props().overlay);
    } else if (e.key === "backspace") {
      this.query = this.query.slice(0, -1);
    } else if (e.key_char && !m.platform && !m.control && e.key_char.length === 1 && e.key_char >= " ") {
      this.query += e.key_char;
    } else return;
    cx.stop_propagation();
    cx.notify();
  }

  renderArchive(t) {
    const q = this.query.toLowerCase();
    const shown = this.tabs.filter((e) => !q || [e.label, e.title, e.said, e.folder, e.space?.name]
      .some((x) => (x ?? "").toLowerCase().includes(q)));
    const groups = [];
    for (const e of shown) {
      const name = e.space?.name || "(unnamed space)";
      const g = groups.find((x) => x.name === name);
      if (g) g.items.push(e); else groups.push({ name, items: [e] });
    }
    const button = (id, label, primary, onClick) => h_flex().id(id).h(26).px(10).flex_none().items_center().rounded(6)
      .border_1().border_color(primary ? t.solid : t.input).bg(primary ? t.solid : t.raised)
      .text_size(12).text_color(primary ? t.solid_foreground : t.foreground)
      .cursor_pointer().hover((s) => s.opacity(0.88))
      .on_click((_ev, cx) => { cx.stop_propagation(); onClick(cx); }).child(label);
    const row = (e) => {
      const facts = [tilde(e.folder), ago(e.archived_at), e.panes > 1 ? `${e.panes} panes` : null,
        e.agents.length ? e.agents.join(", ") : "shell", e.has_note ? "note" : null].filter(Boolean).join(" · ");
      return h_flex().id(`arch-${e.id}`).gap(12).items_start().px(10).py(8).rounded(7).hover((s) => s.bg(t.hover))
        .child(v_flex().flex_1().min_w(0).gap(3)
          .child(h_flex().gap(8).items_center().min_w(0)
            .child(div().flex_none().text_size(13).font_semibold().child(e.label))
            .when(Boolean(e.title) && e.title !== e.label, (el) => el.child(div().min_w(0).truncate().text_size(12.5)
              .text_color(t.muted).child(e.title))))
          .when(Boolean(e.said), (el) => el.child(div().text_size(12).line_height("17px").text_color(t.muted)
            .max_h(34).overflow_hidden().child(e.said)))
          .child(div().text_size(11.5).text_color(t.dim).truncate().child(facts)))
        .child(h_flex().flex_none().gap(6).pt(2)
          .child(button(`restore-${e.id}`, "Restore", true, (cx) => this.restoreArchived(cx, e)))
          .child(this.confirmDelete === e.id
            ? button(`forget-${e.id}`, "Delete?", false, (cx) => this.forgetArchived(cx, e))
            : button(`delete-${e.id}`, "Delete", false, (cx) => { this.confirmDelete = e.id; cx.notify(); })));
    };
    const key = keyFor("agent-snapshots.archive");
    return v_flex().id("archive").track_focus(this.handle).on_key_down((e, cx) => this.archiveKey(e, cx))
      .size_full().min_h(0).p(16).gap(10).bg(t.popover).text_size(13).text_color(t.foreground)
      .child(h_flex().items_center().gap(8)
        .child(div().text_size(15).font_semibold().child("Archived tabs"))
        .child(div().text_size(12).text_color(t.dim).child(String(this.tabs.length)))
        .child(div().flex_1())
        .child(div().text_size(11).text_color(t.dim).child(this.busy || "Esc")))
      .child(h_flex().h(28).px(10).items_center().rounded(6).border_1().border_color(t.border).bg(t.background)
        .text_size(12).text_color(this.query ? t.foreground : t.dim)
        .child(this.query ? `${this.query}▏` : "Type to search"))
      .child(v_flex().id("archive-list").flex_1().min_h(0).overflow_y_scrollbar().gap(10)
        .children(groups.map((g) => v_flex().gap(2)
          .child(div().px(10).text_size(11.5).font_medium().text_color(t.dim).child(g.name))
          .children(g.items.map(row))))
        .when(shown.length === 0 && !this.busy, (el) => el.child(div().p(10).text_size(12.5).text_color(t.dim)
          .child(this.query ? "No archived tab matches."
            : `No archived tabs.${key ? ` ${key} archives the shown tab.` : ""}`))));
  }

  // ---- dialog

  run(cx, args, label, then) {
    this.busy = label;
    cx.notify();
    cx.spawn(async (cx) => {
      let r;
      try {
        r = await snapshot(args, 300000);
      } catch (e) {
        r = { code: 1, stdout: "", stderr: String(e) };
      }
      this.busy = "";
      then(r, cx);
      cx.notify();
    });
  }

  refresh(cx) {
    this.run(cx, ["list", "--json"], "Loading…", (r) => {
      try {
        const d = JSON.parse(r.stdout);
        this.list = d.snapshots;
        this.dir = d.dir;
      } catch {
        this.list = [];
        this.plan = r.stderr || r.stdout;
      }
    });
  }

  pick(cx, s) {
    this.selected = s.name;
    this.plan = "";
    this.run(cx, ["restore", s.file], "Checking…", (r) => {
      // The script's last line speaks to the command line; the dialog has a Restore button.
      this.plan = (r.stdout + r.stderr).trim()
        .replace("nothing changed. run again with --apply to do this.", "Nothing has changed yet. Press Restore to do this.");
    });
  }

  apply(cx) {
    const s = this.list.find((x) => x.name === this.selected);
    if (!s) return;
    this.run(cx, ["restore", s.file, "--apply"], "Restoring…", (r, cx) => {
      this.plan = (r.stdout + r.stderr).trim();
      notify({ title: r.code === 0 ? "Snapshot restored" : "Restore had errors", body: s.name,
               level: r.code === 0 ? "success" : "error" });
      this.refresh(cx);
    });
  }

  render(cx) {
    if (this.watcher) {
      const f = structure();
      if (f !== this.last) {
        if (this.last !== null) this.dirtyAt = Date.now();
        this.last = f;
      }
      return div();
    }
    const t = theme();
    if (this.archive) return this.renderArchive(t);
    const close = () => closeOverlay(props().overlay);
    const button = (id, label, primary, onClick, enabled = true) =>
      h_flex().id(id).h(30).px(12).items_center().rounded(7).border_1()
        .border_color(primary ? t.solid : t.input).bg(primary ? t.solid : t.raised)
        .text_color(primary ? t.solid_foreground : t.foreground)
        .when(!enabled, (el) => el.opacity(0.4))
        .when(enabled, (el) => el.cursor_pointer().hover((s) => s.opacity(0.88)).on_click((_e, cx) => onClick(cx)))
        .child(label);
    const canApply = Boolean(this.selected) && !this.busy && /\n  \S/.test(this.plan) && !this.plan.includes("nothing to restore");
    const fmt = (s) => s.name.replace(/^(\d{4})(\d\d)(\d\d)-(\d\d)(\d\d)(\d\d)$/, "$1-$2-$3  $4:$5:$6");
    return v_flex().id("snapshots").track_focus(this.handle)
      .on_key_down((e, cx) => { if (e.key === "escape") { close(); cx.stop_propagation(); } })
      .size_full().min_h(0).p(16).gap(10).bg(t.popover).text_size(13).text_color(t.foreground)
      .child(h_flex().items_center().gap(8)
        .child(div().flex_1().text_size(15).font_semibold().child("Snapshots"))
        .child(div().text_size(11).text_color(t.dim).child(this.busy || "Esc")))
      .child(div().text_size(11).text_color(t.dim).truncate().child(this.dir))
      .child(h_flex().gap(8).text_size(12)
        .child(button("save", "Save now", true, (cx) => this.run(cx, ["save"], "Saving…", (r, cx) => {
          this.plan = (r.stdout + r.stderr).trim();
          this.refresh(cx);
        })))
        .child(button("folder", window()?.platform === "macos" ? "Show in Finder" : "Show folder", false, () => openFolder(this.dir)))
        .child(div().flex_1())
        .child(button("apply", "Restore", false, (cx) => this.apply(cx), canApply)))
      .child(h_flex().flex_1().min_h(0).gap(10)
        .child(v_flex().id("list").w(230).flex_none().min_h(0).overflow_y_scrollbar().gap(2)
          .children(this.list.map((s) =>
            v_flex().id(`snap-${s.name}`).px(8).py(5).rounded(6).cursor_pointer()
              .bg(s.name === this.selected ? t.selected : t.popover).hover((st) => st.bg(t.hover))
              .on_click((_e, cx) => this.pick(cx, s))
              .child(div().text_size(12.5).child(fmt(s)))
              .child(div().text_size(11).text_color(t.dim)
                .child(`${s.spaces} spaces · ${s.tabs} tabs · ${s.agents} agents`)))))
        .child(div().id("plan").flex_1().min_w(0).min_h(0).overflow_y_scrollbar().p(10).rounded(6)
          .bg(t.background).text_size(11.5).font_family(settings().font_family ?? "JetBrains Mono").text_color(t.muted)
          .child(this.plan || (this.selected ? "" : "Pick a snapshot to see what restoring it would do. Nothing changes until you press Restore."))));
  }
}
