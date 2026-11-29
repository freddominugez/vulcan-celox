// A short window (900×480) keeps the Codex composer open with a two line field, so the viewer keeps room to read.
import assert from "node:assert/strict";

globalThis.window = new EventTarget();
window.innerHeight = 480;
globalThis.location = { hash: "", search: "", pathname: "/" };
globalThis.history = { replaceState() {} };
Object.defineProperty(globalThis, "navigator", { value: { platform: "Mac" } });
globalThis.fetch = () => Promise.reject(new Error("isolated"));

const { composerRows, SHORT_WINDOW } = await import("../../vulcan_celox/web/js/session-code-layout.mjs");
const { CodexComposer } = await import("../../vulcan_celox/web/js/codex-composer.mjs");

assert.equal(SHORT_WINDOW, 560);
assert.deepEqual([479, 480, 559, 560, 900].map(composerRows), [2, 2, 2, 3, 3]);

const element = () => {
  const el = { rows: 3, hidden: false, dataset: {}, setAttribute() {}, addEventListener() {}, remove() {} };
  el.querySelector = () => element();
  return el;
};
const elements = new Map();
const host = {
  set innerHTML(value) { this.markup = value; },
  querySelector(selector) {
    if (!elements.has(selector)) elements.set(selector, element());
    return elements.get(selector);
  },
  addEventListener() {},
  remove() {},
};
const composer = new CodexComposer({ id: null, root: null }, host);
const area = elements.get("textarea");
assert.match(host.markup, /<textarea[^>]*rows="3"/);
assert.equal(area.rows, 2, "at 480 px the field opens with two lines");
window.innerHeight = 900;
window.dispatchEvent(new Event("resize"));
assert.equal(area.rows, 3, "a taller window gives the three lines back");
window.innerHeight = 500;
window.dispatchEvent(new Event("resize"));
assert.equal(area.rows, 2);
assert.equal(host.markup.includes('data-codex="copy"'), true, "the composer itself stays open: only the field shrinks");
composer.destroy();
window.innerHeight = 900;
window.dispatchEvent(new Event("resize"));
assert.equal(area.rows, 2, "a closed composer no longer listens to the window");
process.exit(0);
