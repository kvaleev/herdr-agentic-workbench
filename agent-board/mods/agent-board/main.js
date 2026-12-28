// agent-board: every agent as a card, one row (swimlane) per space and one column per state:
// idle, working, needs you, done (Cmd+Alt+A, or the palette's "Agent board"). A lane folds
// to its counts with a click on its name. The switch in the top bar turns it into one column
// per space instead, its cards sorted by how urgent they are; the board remembers the choice. A card shows the agent's status, its session title, what it said
// last and what it is doing now; a click goes to that agent.
//
// Live facts (status, space, tab, pin, sub-agents) come from herdr. The session text comes
// from ./info.py, which reads Claude Code and Codex transcripts; it runs every few seconds
// while the board is open.
import { View, div, svg, image } from "gpui-kit";
import { v_flex, h_flex } from "gpui-base";
import { agents, terminals, spaces, panes, exec, appHome, props, closeOverlay, run, theme, checking, layout, window, settings, shared } from "herdr";

const REFRESH_MS = 4000;
const LABEL_W = 170;      // the space name at the start of each row
const CELL_MIN_W = 220;
const STATES = [
  { id: "idle", label: "Idle" },
  { id: "working", label: "Working" },
  { id: "blocked", label: "Needs you" },
  { id: "done", label: "Done" },
];
const GAP = 12;           // space on each side of a column divider
const COL_W = 330;        // a space column, in the columns view
const RANK = { blocked: 0, done: 1, working: 2, idle: 3 };
const WORD = { blocked: "needs you", done: "done", working: "working", idle: "idle" };
const VIEWS = [
  { id: "lanes", label: "Lanes", tip: "A row per space, a column per state" },
  { id: "columns", label: "Columns", tip: "A column per space" },
];
const FILTERS = [
  { id: "all", label: "All" },
  { id: "waiting", label: "Waiting for you", test: (s) => s === "blocked" || s === "done" },
  { id: "working", label: "Working", test: (s) => s === "working" },
  { id: "idle", label: "Idle", test: (s) => s === "idle" },
];

const clean = (s) => (s ?? "").replace(/^[^\p{L}\p{N}]+/u, "").replace(/\s*\(Branch(?: \d+)?\)\s*⑂?$/, "").trim();
// Agent text without Markdown marks: **bold**, `code`, # headings, list dashes.
const plain = (s) => (s ?? "").replace(/\*\*|__|`/g, "").replace(/(^|\s)#{1,6}\s/g, "$1").replace(/\s-\s\*?/g, " · ").trim();
const toMs = (iso) => (iso ? Date.parse(iso) : null);

function ago(ms) {
  if (!ms) return "";
  const s = Math.max(0, (Date.now() - ms) / 1000);
  if (s < 60) return "now";
  if (s < 3600) return `${Math.floor(s / 60)} min`;
  if (s < 86400) return `${Math.floor(s / 3600)} h`;
  return `${Math.floor(s / 86400)} d`;
}

// Opens a URL with the system's handler.
const openExternal = (target) => {
  const p = window()?.platform;
  return p === "windows" ? exec("explorer", [target]) : exec(p === "linux" ? "xdg-open" : "open", [target]);
};

const shortCwd = (cwd) => (cwd ?? "").split("/").filter(Boolean).pop() ?? "";

export default class Board extends View {
  init(_props, cx) {
    this.handle = cx.focus_handle();
    this.handle.focus();
    this.info = {};
    this.filter = "all";
    this.query = "";
    this.hidden = new Set(JSON.parse(localStorage.getItem("hidden") ?? "[]"));
    this.folded = new Set(JSON.parse(localStorage.getItem("folded") ?? "[]"));
    this.view = localStorage.getItem("view") === "columns" ? "columns" : "lanes";
    this.showHidden = false;
    this.loading = false;
    if (checking()) return;
    this.refresh(cx);
    cx.timer.every(REFRESH_MS, (cx) => this.refresh(cx));
  }

  refresh(cx) {
    if (this.loading) return;
    this.loading = true;
    cx.spawn(async (cx) => {
      try {
        const r = await exec("python3", [`${appHome()}/mods/agent-board/info.py`], { timeout: 20000 });
        if (r.code === 0) this.info = JSON.parse(r.stdout).agents ?? {};
        else console.log(`agent-board: info.py failed: ${r.stderr.trim()}`);
      } catch (e) {
        console.log(`agent-board: ${e}`);
      }
      this.loading = false;
      cx.notify();
    });
  }

  close() {
    closeOverlay(props().overlay);
  }

  go(a) {
    this.close();
    run("pane.focus", { pane: a.pane });
  }

  toggleHidden(spaceId) {
    if (this.hidden.has(spaceId)) this.hidden.delete(spaceId);
    else this.hidden.add(spaceId);
    localStorage.setItem("hidden", JSON.stringify([...this.hidden]));
  }

  toggleFolded(spaceId) {
    if (this.folded.has(spaceId)) this.folded.delete(spaceId);
    else this.folded.add(spaceId);
    localStorage.setItem("folded", JSON.stringify([...this.folded]));
  }

  key(e, cx) {
    const m = e.modifiers ?? {};
    if (e.key === "escape") {
      if (this.query) this.query = "";
      else this.close();
    } else if (e.key === "backspace") {
      this.query = this.query.slice(0, -1);
    } else if (e.key_char && !m.platform && !m.control && e.key_char.length === 1 && e.key_char >= " ") {
      this.query += e.key_char;
    } else return;
    cx.stop_propagation();
    cx.notify();
  }

  // Agents with what the board needs: one row per space (in the sidebar's order), and in
  // each row one cell per state.
  rows() {
    const subs = new Map();
    for (const t of terminals()) if (t.parent) subs.set(t.parent, (subs.get(t.parent) ?? 0) + 1);
    const cwd = new Map(panes().map((p) => [p.pane, p]));
    const f = FILTERS.find((x) => x.id === this.filter);
    const q = this.query.toLowerCase();
    const cards = agents().map((a) => {
      const i = this.info[a.address] ?? {};
      const p = cwd.get(a.pane);
      // A title that only repeats the tab name says nothing new: try the next one.
      const title = [i.title, a.title, i.ask].map(clean).find((x) => x && x !== a.tab_name) ?? a.tab_name;
      return {
        ...a, info: i, title, branch: p?.branch ?? null, folder: shortCwd(i.cwd ?? p?.cwd),
        changed: i.status_ms ?? toMs(i.at), subs: subs.get(a.address) ?? 0,
      };
    }).filter((c) => (!f.test || f.test(c.status)) &&
      (!q || [c.title, c.tab_name, c.space_name, c.info.said, c.info.ask, c.folder, c.branch]
        .some((s) => (s ?? "").toLowerCase().includes(q))));
    cards.sort((x, y) => (y.pinned - x.pinned) || ((y.changed ?? 0) - (x.changed ?? 0)));
    return spaces().map((s) => {
      const mine = cards.filter((c) => c.space === s.id);
      const cells = Object.fromEntries(STATES.map((st) => [st.id, mine.filter((c) => c.status === st.id)]));
      return { space: s, cards: mine, cells };
    }).filter((row) => row.cards.length > 0);
  }

  // The state columns the filter leaves.
  states() {
    const f = FILTERS.find((x) => x.id === this.filter);
    return STATES.filter((st) => !f.test || f.test(st.id));
  }

  card(c, t) {
    const color = { blocked: t.blocked, done: t.done, working: t.working, idle: t.dim }[c.status];
    const i = c.info;
    const quiet = c.status === "idle";
    const chip = (id, label, fg, bg, onClick) => div().id(id).px(6).h(18).flex().items_center().rounded(9)
      .text_size(11).text_color(fg).bg(bg ?? t.raised).border(1).border_color(t.border)
      .when(Boolean(onClick), (el) => el.cursor_pointer().hover((s) => s.bg(t.hover))
        .on_mouse_down("left", (_e, cx) => cx.stop_propagation()).on_click((_e, cx) => { cx.stop_propagation(); onClick(); }))
      .child(label);
    const icon = c.program?.icon
      ? (c.program.tint ? svg(c.program.icon).size(13).text_color(t.muted) : image(c.program.icon).size(13))
      : null;
    // A row: the status stripe on the left (stretched to the card's height), then the content.
    return div().id(`card-${c.address}`).flex().flex_row().flex_none().rounded(7).overflow_hidden()
      .bg(c.focused ? t.raised : t.surface).border(1).border_color(c.focused ? t.input : t.border)
      .cursor_pointer().hover((s) => s.bg(t.hover))
      .on_click(() => this.go(c))
      .child(div().w(3).flex_none().bg(quiet ? t.surface : color))
      .child(this.cardBody(c, t, color, quiet, icon, chip));
  }

  cardBody(c, t, color, quiet, icon, chip) {
    const i = c.info, steps = i.steps;
    // The login the agent uses, if the agent-profiles mod is installed.
    const login = shared("agent-profiles.badges")?.[c.address];
    return v_flex().flex_1().min_w(0).gap(5).pl(9).pr(10).py(9)
      // Top line: status dot, pin, program, tab / branch, age
      .child(h_flex().gap(6).items_center().text_size(11.5).text_color(t.dim).min_w(0)
        .child(c.status === "working"
          ? svg("mods/workspace-chrome/spinner.svg").size(11).flex_none().text_color(t.working).spin(900)
          : div().size(7).flex_none().rounded(4).bg(color))
        .when(c.pinned, (el) => el.child(svg("mods/workspace-chrome/pin.svg").size(12).flex_none().text_color(t.muted)))
        .when(Boolean(icon), (el) => el.child(icon))
        .child(div().flex_none().max_w(150).truncate().text_color(t.muted).child(c.tab_name))
        .when(Boolean(c.branch || c.folder), (el) => el.child(div().flex_1().min_w(0).truncate().child(`/ ${c.branch ?? c.folder}`)))
        .when(!(c.branch || c.folder), (el) => el.child(div().flex_1()))
        .child(div().flex_none().child(ago(c.changed))))
      // State word (columns view only: in lanes the column says it) and chips
      .when(this.view === "columns" || Boolean(c.app || i.kind || i.pr || login), (el) => el.child(h_flex().gap(6).items_center()
        .when(this.view === "columns", (el) => el.child(div().text_size(12).font_semibold()
          .text_color(quiet ? t.dim : color).child(WORD[c.status])))
        .when(Boolean(c.app || i.kind), (el) => el.child(chip(`app-${c.address}`, c.program?.name ?? i.kind, t.muted)))
        .when(Boolean(login), (el) => el.child(div().id(`login-${c.address}`).flex_none().text_size(11)
          .text_color(login.color ?? (login.name === "?" ? t.muted : t.dim)).tooltip(login.tip).child(login.name)))
        .when(Boolean(i.pr), (el) => el.child(chip(`pr-${c.address}`, `PR #${i.pr.number}`, t.foreground, null,
          () => openExternal(i.pr.url))))))
      // Title
      .child(div().text_size(13.5).line_height("19px").font_semibold().text_color(quiet ? t.muted : t.foreground)
        .max_h(38).overflow_hidden().child(c.title))
      // What it said last (or, with nothing said yet, what it was asked)
      .when(Boolean(i.said || i.ask), (el) => el.child(div().text_size(12).line_height("17px").text_color(t.muted)
        .max_h(51).overflow_hidden().child(i.said ? plain(i.said) : `asked: ${plain(i.ask)}`)))
      // What it is doing now
      .when(c.status === "working" && Boolean(i.doing), (el) => el.child(div().text_size(12)
        .text_color(t.accent).truncate().child(i.doing)))
      .when(Boolean(steps), (el) => el.child(h_flex().gap(8).items_center()
        .child(div().flex_1().h(3).rounded(2).bg(t.border)
          .child(div().h(3).rounded(2).bg(t.working).w(`${Math.max(2, Math.min(100, (100 * steps[0]) / steps[1]))}%`)))
        .child(div().text_size(11).text_color(t.dim).child(`${steps[0]}/${steps[1]}`))))
      .when(Boolean(i.subagents) || c.subs > 0, (el) => el.child(this.subagents(c, t)));
  }

  // Sub-agents: the session's own (Claude Code's Task/Agent tool, read from its transcript
  // folder) and terminals the agent started with `hc run`.
  subagents(c, t) {
    const sa = c.info.subagents ?? { running: [], done: 0 };
    const MAX = 4;
    const line = (key, lead, text, extra) => h_flex().id(key).gap(6).items_center().min_w(0).text_size(11.5)
      .child(lead).child(div().flex_none().max_w(190).truncate().text_color(t.muted).child(text))
      .when(Boolean(extra), (el) => el.child(div().flex_1().min_w(0).truncate().text_color(t.dim).child(extra)));
    const spin = () => svg("mods/workspace-chrome/spinner.svg").size(10).flex_none().text_color(t.working).spin(900);
    const notes = [];
    if (sa.done) notes.push(`${sa.done} finished in the last 30 min`);
    if (c.subs) notes.push(`${c.subs} sub-agent terminal${c.subs > 1 ? "s" : ""}`);
    return v_flex().gap(3).pt(5).border_t(1).border_color(t.border)
      .when(sa.running.length > 0, (el) => el.child(div().text_size(11).text_color(t.dim)
        .child(`${sa.running.length} sub-agent${sa.running.length > 1 ? "s" : ""} running`)))
      .children(sa.running.slice(0, MAX).map((r, n) => line(`sa-${c.address}-${n}`, spin(),
        r.desc, r.doing ? `· ${r.doing}` : null)))
      .when(sa.running.length > MAX, (el) => el.child(div().text_size(11.5).text_color(t.dim)
        .child(`+${sa.running.length - MAX} more`)))
      .when(notes.length > 0, (el) => el.child(div().text_size(11.5).text_color(t.dim).child(notes.join(" · "))));
  }

  // One space: its name on the left, then one cell per state column, with a line between
  // columns. Folded, the lane shows only how many agents each state has.
  row(row, states, t) {
    const s = row.space;
    const hidden = this.hidden.has(s.id);
    const folded = this.folded.has(s.id);
    const iconButton = (id, label, tip, onClick) => div().id(id).size(22).flex().items_center().justify_center()
      .rounded(5).text_color(t.dim).hover((st) => st.bg(t.hover).text_color(t.foreground)).tooltip(tip)
      .on_click((_e, cx) => { cx.stop_propagation(); onClick(); cx.notify(); }).child(label);
    const label = v_flex().w(LABEL_W).flex_none().gap(4).py(10).pl(10).pr(GAP)
      .child(h_flex().id(`fold-${s.id}`).gap(6).items_center().cursor_pointer().rounded(5)
        .hover((st) => st.text_color(t.foreground))
        .tooltip(folded ? "Unfold" : "Fold")
        .on_click((_e, cx) => { this.toggleFolded(s.id); cx.notify(); })
        .child(svg(`mods/workspace-chrome/chevron-${folded ? "right" : "down"}.svg`).size(11).flex_none().text_color(t.dim))
        .child(div().min_w(0).text_size(13).font_semibold().text_color(t.foreground).child(s.name)))
      .child(h_flex().gap(4).items_center().pl(17)
        .child(div().text_size(12).text_color(t.dim).mr(4)
          .child(`${row.cards.length} agent${row.cards.length === 1 ? "" : "s"}`))
        .child(iconButton(`new-${s.id}`, "+", "New Claude tab", () => {
          this.close();
          run("tab.new", { space: s.id, argv: ["claude"] });
        }))
        .child(iconButton(`hide-${s.id}`, hidden ? "◉" : "◌", hidden ? "Show" : "Hide", () => this.toggleHidden(s.id))));
    const color = { blocked: t.blocked, done: t.done, working: t.working, idle: t.dim };
    const cell = (st) => v_flex().id(`cell-${s.id}-${st.id}`).flex_1().flex_basis(0).min_w(CELL_MIN_W)
      .border_l(1).border_color(t.border).px(GAP).py(10).gap(8)
      .when(folded, (el) => el.justify_center().child(row.cells[st.id].length
        ? h_flex().gap(6).items_center().text_size(12).text_color(t.muted)
          .child(div().size(7).rounded(4).bg(color[st.id])).child(String(row.cells[st.id].length))
        : div().text_size(12).text_color(t.border).child("–")))
      .when(!folded, (el) => el.children(row.cells[st.id].map((c) => this.card(c, t))));
    return h_flex().id(`row-${s.id}`).flex_none().items_stretch().rounded(9).bg(t.chrome)
      .border(1).border_color(t.border).when(hidden, (el) => el.opacity(0.55))
      .child(label)
      .children(states.map(cell));
  }

  // Columns view: one space, its cards most urgent first.
  spaceColumn(row, t) {
    const s = row.space;
    const hidden = this.hidden.has(s.id);
    const cards = [...row.cards].sort((x, y) => (y.pinned - x.pinned) || (RANK[x.status] - RANK[y.status]) ||
      ((y.changed ?? 0) - (x.changed ?? 0)));
    const iconButton = (id, label, tip, onClick) => div().id(id).size(22).flex().items_center().justify_center()
      .rounded(5).text_color(t.dim).hover((st) => st.bg(t.hover).text_color(t.foreground)).tooltip(tip)
      .on_click((_e, cx) => { onClick(); cx.notify(); }).child(label);
    return v_flex().id(`col-${s.id}`).w(COL_W).flex_none().h_full().min_h(0).rounded(9).bg(t.chrome)
      .border(1).border_color(t.border).when(hidden, (el) => el.opacity(0.55))
      .child(h_flex().px(12).h(40).flex_none().gap(6).items_center()
        .child(div().text_size(13).font_semibold().text_color(t.foreground).truncate().child(s.name))
        .child(div().text_size(12).text_color(t.dim).child(String(cards.length)))
        .child(div().flex_1())
        .child(iconButton(`new-${s.id}`, "+", "New Claude tab", () => {
          this.close();
          run("tab.new", { space: s.id, argv: ["claude"] });
        }))
        .child(iconButton(`hide-${s.id}`, hidden ? "◉" : "◌", hidden ? "Show" : "Hide", () => this.toggleHidden(s.id))))
      .child(v_flex().id(`cards-${s.id}`).flex_1().min_h(0).overflow_y_scrollbar().px(8).pb(8).gap(8)
        .children(cards.map((c) => this.card(c, t))));
  }

  render(cx) {
    const t = theme();
    const all = agents();
    const waiting = all.filter((a) => a.status === "blocked" || a.status === "done").length;
    const rows = this.rows();
    const states = this.states();
    const hiddenCount = rows.filter((r) => this.hidden.has(r.space.id)).length;
    const shown = rows.filter((r) => this.showHidden || !this.hidden.has(r.space.id));
    // The board covers the window: on macOS without a title bar, leave the window buttons room.
    const root = layout(), w = window();
    const lightsPadding = w?.platform === "macos" && w.titlebar === "none" && !w.fullscreen && root?.traffic_lights
      ? Math.max(16, (root.traffic_lights[0] + 64) / (settings().zoom || 1) + 8)
      : 16;
    const pill = (id, label, on, onClick) => h_flex().id(id).h(26).px(10).gap(6).items_center().rounded(13)
      .text_size(12).border(1).border_color(on ? t.input : t.border).bg(on ? t.selected : t.surface)
      .text_color(on ? t.foreground : t.muted).cursor_pointer().hover((s) => s.bg(t.hover))
      .on_click((_e, cx) => { onClick(); cx.notify(); }).child(label);
    return v_flex().id("board").track_focus(this.handle).on_key_down((e, cx) => this.key(e, cx))
      .size_full().min_h(0).bg(t.canvas).text_color(t.foreground)
      // Top bar
      .child(h_flex().h(48).flex_none().px(16).pl(lightsPadding).gap(8).items_center().border_b(1).border_color(t.border).bg(t.chrome)
        .child(div().text_size(15).font_semibold().mr(8).child("Agents"))
        .when(waiting > 0, (el) => el.child(pill("waiting", `${waiting} waiting for you`, this.filter === "waiting",
          () => { this.filter = this.filter === "waiting" ? "all" : "waiting"; })
          .text_color(t.blocked).font_semibold()))
        .children(FILTERS.filter((f) => f.id !== "waiting").map((f) =>
          pill(`f-${f.id}`, f.label, this.filter === f.id, () => { this.filter = f.id; })))
        .when(hiddenCount > 0, (el) => el.child(pill("hidden", this.showHidden ? `showing ${hiddenCount} hidden` : `${hiddenCount} hidden`,
          this.showHidden, () => { this.showHidden = !this.showHidden; })))
        .child(h_flex().h(26).px(10).ml(8).w(220).items_center().rounded(6).border(1).border_color(t.border).bg(t.background)
          .text_size(12).text_color(this.query ? t.foreground : t.dim)
          .child(this.query ? `${this.query}▏` : "Type to search"))
        .child(div().flex_1())
        .child(h_flex().h(26).p(2).gap(2).items_center().rounded(7).border(1).border_color(t.border).bg(t.surface)
          .children(VIEWS.map((v) => div().id(`view-${v.id}`).h_full().px(10).flex().items_center().rounded(5)
            .text_size(12).cursor_pointer().tooltip(v.tip)
            .bg(this.view === v.id ? t.selected : t.surface).text_color(this.view === v.id ? t.foreground : t.muted)
            .hover((st) => st.text_color(t.foreground))
            .on_click((_e, cx) => { this.view = v.id; localStorage.setItem("view", v.id); cx.notify(); })
            .child(v.label))))
        .child(div().text_size(11.5).text_color(t.dim).child(`${all.length} agents${this.loading ? " · updating…" : ""}`))
        .child(div().id("board-close").size(28).ml(4).flex_none().flex().items_center().justify_center().rounded(6)
          .text_color(t.dim).hover((s) => s.bg(t.hover).text_color(t.foreground))
          .on_click(() => this.close()).tooltip("Close (Esc)")
          .child(svg("mods/pane/close.svg").size(14))))
      .when(this.view === "columns", (el) => el
        .child(h_flex().id("columns").flex_1().min_h(0).overflow_x_scrollbar().items_start().p(14).gap(12)
          .children(shown.map((r) => this.spaceColumn(r, t)))
          .when(shown.length === 0, (el) => el.child(div().p(20).text_color(t.dim)
            .child(this.query || this.filter !== "all" ? "No agents match." : "No agents running.")))))
      .when(this.view === "lanes", (el) => el
        // State headings, then one row per space. The headings stay while the rows scroll.
        .child(h_flex().flex_none().px(15).pt(12).pb(6).items_center()
        .child(div().w(LABEL_W).flex_none())
        .children(states.map((st) => {
          const n = shown.reduce((sum, r) => sum + r.cells[st.id].length, 0);
          const color = { blocked: t.blocked, done: t.done, working: t.working, idle: t.dim }[st.id];
          return h_flex().id(`head-${st.id}`).flex_1().flex_basis(0).min_w(CELL_MIN_W).gap(7).items_center()
            .border_l(1).border_color(t.border).px(GAP).h(22)
            .child(div().size(7).flex_none().rounded(4).bg(color))
            .child(div().text_size(12.5).font_semibold().text_color(n ? t.foreground : t.dim).child(st.label))
            .child(div().text_size(12).text_color(t.dim).child(String(n)));
        })))
        .child(v_flex().id("rows").flex_1().min_h(0).overflow_y_scrollbar().px(14).pb(14).gap(10)
        .children(shown.map((r) => this.row(r, states, t)))
        .when(shown.length === 0, (el) => el.child(div().p(20).text_color(t.dim)
          .child(this.query || this.filter !== "all" ? "No agents match." : "No agents running.")))));
  }
}
