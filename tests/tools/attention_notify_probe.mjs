// Proves the OSC -> system notification boundary: what a program writes to the terminal stays inside the app.
// Runs the real modules (terminal-attention, attention-state, attention-notify) with stubbed browser globals.
// api.mjs reads window.VULCAN.native once, at import time, so each scenario runs in its own node process and
// imports attention-notify.mjs with its own ?n= query: fresh module state, no listener left over from another scenario.
// Without arguments it runs every scenario and prints a JSON summary; exit 1 on any violation.
import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const SENTINEL = "<segredo-osc>";
const GENERIC = "Uma aba do terminal pediu atenção";
const SCENARIOS = [
  { name: "native", native: true, focus: false, enabled: true, expect: 1 },
  { name: "web", native: false, focus: false, enabled: true, expect: 1 },
  { name: "native-focus", native: true, focus: true, enabled: true, expect: 0 },
  { name: "web-focus", native: false, focus: true, enabled: true, expect: 0 },
  { name: "native-off", native: true, focus: false, enabled: false, expect: 0 },
  { name: "web-off", native: false, focus: false, enabled: false, expect: 0 },
];

async function runScenario(index) {
  const scenario = SCENARIOS[index];
  const nativeCalls = [];
  const fetchCalls = [];
  const element = () => ({ innerHTML: "", querySelector: () => null, addEventListener() {} });
  globalThis.window = new EventTarget();
  if (scenario.native) {
    window.VULCAN = { native: true, token: "tok" };
    window.webkit = { messageHandlers: { vulcan: { postMessage: (m) => nativeCalls.push(JSON.parse(JSON.stringify(m))) } } };
  }
  globalThis.location = { hash: "", search: "", pathname: "/", reload() {} };
  globalThis.history = { replaceState() {} };
  const store = new Map([["vulcan-token", "tok"]]);
  const storage = { getItem: (k) => (store.has(k) ? store.get(k) : null), setItem: (k, v) => store.set(k, String(v)) };
  globalThis.sessionStorage = storage;
  globalThis.localStorage = storage;
  globalThis.CustomEvent = class extends Event { constructor(type, init = {}) { super(type); this.detail = init.detail; } };
  globalThis.document = {
    documentElement: {}, hasFocus: () => scenario.focus, getElementById: element,
    querySelector: () => null, querySelectorAll: () => [],
  };
  Object.defineProperty(globalThis, "navigator", { value: { platform: "MacIntel", userAgent: "probe" }, configurable: true });
  globalThis.fetch = async (path, init = {}) => {
    fetchCalls.push({ path: String(path), method: init.method || "GET", body: init.body === undefined ? null : String(init.body) });
    let data = {};
    if (String(path) === "/api/preferences") data = { attention_notify: scenario.enabled };
    if (String(path).endsWith("languages.json")) data = [];
    if (String(path) === "/api/i18n") data = { language: "pt", dictionary: {} };
    return { ok: true, status: 200, json: async () => data };
  };

  const notify = await import(`../../vulcan_celox/web/js/attention-notify.mjs?n=${index + 1}`);
  const { attentionTerminal, labelFor } = await import("../../vulcan_celox/web/js/attention-state.mjs");
  const { watchTerminal } = await import("../../vulcan_celox/web/js/terminal-attention.mjs");
  notify.startNotices();
  await new Promise((r) => setTimeout(r, 20));  // the preference read settles before the first notice

  // the real path: an xterm OSC handler -> watchTerminal -> attentionTerminal -> onAttention listener in attention-notify
  const handlers = {};
  const term = { parser: { registerOscHandler: (code, f) => { handlers[code] = f; } }, onBell() {} };
  watchTerminal(term, "tab-1", attentionTerminal, () => true);
  handlers[9](`terminou ${SENTINEL}`);
  handlers[777](`notify;${SENTINEL};corpo ${SENTINEL}`);
  handlers[99](`i=1:d=0;${SENTINEL}`);
  attentionTerminal("tab-2", SENTINEL);  // direct call too, the entry point other code uses
  await new Promise((r) => setTimeout(r, 20));

  const notices = [
    ...nativeCalls.filter((m) => m.type === "notice"),
    ...fetchCalls.filter((c) => c.path === "/api/agents/notice").map((c) => JSON.parse(c.body)),
  ];
  const leaks = [...nativeCalls.map((m) => JSON.stringify(m)), ...fetchCalls.map((c) => JSON.stringify(c))]
    .filter((s) => s.includes(SENTINEL) || s.includes("segredo-osc"));
  const violations = [];
  // positive control: the program's text did arrive and stays inside the app (tab label), only the system notice is generic
  const inApp = labelFor("tab-2");
  if (!scenario.focus && inApp !== SENTINEL) violations.push(`in-app label lost the text: ${JSON.stringify(inApp)}`);
  if (leaks.length) violations.push(`sentinel reached the system: ${leaks.join(" | ")}`);
  if (scenario.expect && notices.length !== 4) violations.push(`expected 4 notices, got ${notices.length}`);
  if (!scenario.expect && notices.length) violations.push(`expected no notice, got ${notices.length}`);
  if (notices.some((n) => n.title !== "Vulcan" || n.text !== GENERIC)) violations.push(`non-generic notice: ${JSON.stringify(notices)}`);
  if (scenario.native && fetchCalls.some((c) => c.path === "/api/agents/notice")) violations.push("native shell also POSTed /api/agents/notice");
  if (!scenario.native && nativeCalls.length) violations.push("browser mode called native()");
  return {
    scenario: scenario.name, native_calls: nativeCalls.length, fetch_calls: fetchCalls.length,
    in_app_label: inApp, notices: notices.length, notice_sample: notices[0] || null, leaks: leaks.length, violations,
  };
}

if (process.argv[2] !== undefined) {
  const result = await runScenario(Number(process.argv[2]));
  console.log(JSON.stringify(result));
  process.exit(0);
}

const self = fileURLToPath(import.meta.url);
const results = SCENARIOS.map((_, index) => {
  const out = spawnSync(process.execPath, [self, String(index)], { encoding: "utf8", timeout: 30000 });
  if (out.status !== 0) return { scenario: SCENARIOS[index].name, violations: [`child failed: ${out.stderr.trim()}`] };
  return JSON.parse(out.stdout.trim().split("\n").pop());
});
const ok = results.every((r) => r.violations.length === 0);
console.log(JSON.stringify({ sentinel: SENTINEL, ok, scenarios: results }));
process.exit(ok ? 0 : 1);
