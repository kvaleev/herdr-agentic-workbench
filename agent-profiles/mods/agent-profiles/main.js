// agent-profiles: a 0px block that finds which login ("profile") each live agent uses.
// It runs ./agent_profile.py detect when the programs in the terminals change, and every
// 30 seconds. It puts the result in the shared value "agent-profiles.badges":
//   { "<terminal address>": { name, color, tip } }
// The agents list, the agent board and the status bar draw the badges from that value.
// The same command gives the saved usage limits of the logins, for "agent-profiles.limits":
//   { "<terminal address>": { parts: [{ label, value, level }], tip } }   level: 0, 1 (80%), 2 (95%)
// Every 5 minutes, ./agent_profile.py fetch asks Air and Codex for new numbers.
import { View, div } from "gpui-kit";
import { terminals, exec, appHome, checking, setShared } from "herdr";

const KEY = "agent-profiles.badges";
const LIMITS = "agent-profiles.limits";
const QUIET_MS = 1500;
const EVERY_MS = 30 * 1000;
const FETCH_MS = 5 * 60 * 1000;

const script = (command, timeout) =>
  exec("python3", [`${appHome()}/mods/agent-profiles/agent_profile.py`, command], { timeout });

const programs = () => JSON.stringify(terminals().map((t) => [t.address, t.state, t.program?.key ?? null]));

export default class AgentProfiles extends View {
  init(_props, cx) {
    this.last = null;
    this.dirtyAt = 0;
    this.running = false;
    if (checking()) return;
    this.refresh(cx);
    cx.timer.every(500, (cx) => {
      if (this.dirtyAt && Date.now() - this.dirtyAt >= QUIET_MS) this.refresh(cx);
    });
    cx.timer.every(EVERY_MS, (cx) => this.refresh(cx));
    this.fetch(cx);
    cx.timer.every(FETCH_MS, (cx) => this.fetch(cx));
  }

  fetch(cx) {
    if (this.fetching) return;
    this.fetching = true;
    cx.spawn(async () => {
      try {
        const r = await script("fetch", 90000);
        if (r.stderr.trim()) console.log(`agent-profiles: limits: ${r.stderr.trim()}`);
        this.dirtyAt ||= Date.now(); // read the new numbers soon
      } catch (e) {
        console.log(`agent-profiles: ${e}`);
      }
      this.fetching = false;
    });
  }

  refresh(cx) {
    if (this.running) return;
    this.dirtyAt = 0;
    this.running = true;
    cx.spawn(async () => {
      let next = {}, limits = {};
      try {
        const r = await script("detect", 20000);
        if (r.code === 0) ({ agents: next = {}, limits = {} } = JSON.parse(r.stdout));
        else console.log(`agent-profiles: detect failed: ${r.stderr.trim()}`);
      } catch (e) {
        console.log(`agent-profiles: ${e}`);
      }
      // After a failure there are no badges: an old badge could name the wrong login.
      // Each write renders every mod again, so write only a change.
      const text = JSON.stringify(next);
      if (text !== this.written) {
        this.written = text;
        setShared(KEY, next);
      }
      const numbers = JSON.stringify(limits);
      if (numbers !== this.numbers) {
        this.numbers = numbers;
        setShared(LIMITS, limits);
      }
      this.running = false;
    });
  }

  render() {
    const now = programs();
    if (now !== this.last) {
      if (this.last !== null) this.dirtyAt = Date.now();
      this.last = now;
    }
    return div();
  }
}
