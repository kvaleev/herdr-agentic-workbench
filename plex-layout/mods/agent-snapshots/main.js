// agent-snapshots: saves and restores Herdr's spaces, tabs and agent sessions with
// ./herdr-snapshot (Python 3, standard library only).
//
// Two roles:
//  - props { role: "watcher" }: a 0px block in the layout. It saves a snapshot a few
//    seconds after spaces, tabs, panes or running agents change, and every 10 minutes
//    (to catch a new session inside a running agent). It draws nothing.
//  - no role: the Snapshots dialog (`mod.open:agent-snapshots`): save now, open the folder,
//    pick a snapshot, see its restore plan, apply it.
import { View, div } from "gpui-kit";
import { v_flex, h_flex } from "gpui-base";
import { spaces, panes, terminals, exec, appHome, props, closeOverlay, theme, notify, checking, settings, window } from "herdr";

const QUIET_MS = 3000;          // wait this long after the last change before saving
const FALLBACK_MS = 10 * 60 * 1000;

const script = () => `${appHome()}/mods/agent-snapshots/herdr-snapshot`;
const snapshot = (args, timeout) => exec("python3", [script(), ...args], { timeout });

// Opens a folder with the system's file manager.
const openFolder = (dir) => {
  const p = window()?.platform;
  return exec(p === "windows" ? "explorer" : p === "linux" ? "xdg-open" : "open", [dir]);
};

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
