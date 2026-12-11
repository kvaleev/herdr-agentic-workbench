// session-names: a 0px block that keeps each Claude Code session named after its Herdr tab.
// It runs ./herdr-name-sessions --apply a few seconds after tab names or programs
// change, and every minute (to catch sessions that were busy, or done and not seen yet).
// The script types `/rename <tab name>` only into idle sessions with an empty prompt.
//
// Props (optional): { "option": "<key>" } runs it only while that switch in the layout's
// options (Settings > Look) is on, so a layout can ship it switched off.
import { View, div } from "gpui-kit";
import { spaces, terminals, exec, appHome, checking, props, layoutOptions } from "herdr";

const QUIET_MS = 3000;
const EVERY_MS = 60 * 1000;

function names() {
  const tabs = spaces().map((s) => (s.tabs ?? []).map((t) => [t.id, t.named ? t.name : ""]));
  const progs = terminals().map((t) => [t.address, t.program?.key ?? null, t.status ?? null]);
  return JSON.stringify([tabs, progs]);
}

export default class SessionNames extends View {
  init(_props, cx) {
    this.last = null;
    this.dirtyAt = 0;
    this.running = false;
    if (checking()) return;
    cx.timer.every(1000, (cx) => {
      if (this.dirtyAt && Date.now() - this.dirtyAt >= QUIET_MS) this.run(cx);
    });
    cx.timer.every(EVERY_MS, (cx) => this.run(cx));
  }

  run(cx) {
    if (this.running) return;
    const option = props()?.option;
    if (option && layoutOptions()[option] !== true) return;
    this.dirtyAt = 0;
    this.running = true;
    cx.spawn(async () => {
      try {
        const r = await exec("python3", [`${appHome()}/mods/session-names/herdr-name-sessions`, "--apply", "--quiet"], { timeout: 120000 });
        if (r.stdout.trim()) console.log(`session-names: ${r.stdout.trim()}`);
        if (r.code !== 0) console.log(`session-names failed: ${r.stderr.trim()}`);
      } catch (e) {
        console.log(`session-names failed: ${e}`);
      }
      this.running = false;
    });
  }

  render() {
    const f = names();
    if (f !== this.last) {
      if (this.last !== null) this.dirtyAt = Date.now();
      this.last = f;
    }
    return div();
  }
}
