// Code screen of a tab: with the Files column closed the empty viewer does not send the person to an invisible tree.
import assert from "node:assert/strict";

globalThis.window = new EventTarget();
globalThis.location = { hash: "", search: "", pathname: "/" };
globalThis.history = { replaceState() {} };
Object.defineProperty(globalThis, "navigator", { value: { platform: "Mac" } });
globalThis.fetch = () => Promise.reject(new Error("isolated"));

const { pickHint } = await import("../../vulcan_celox/web/js/session-code-layout.mjs");
const { TerminalCode } = await import("../../vulcan_celox/web/js/terminal-code.mjs");

const [, closedText, closedButton] = pickHint(false);
assert.equal(closedText, "Abra Arquivos para escolher um arquivo.");
assert.match(closedButton, /data-sc="open-files"/);
assert.match(closedButton, /Abrir Arquivos/);
const [, openText, openButton] = pickHint(true);
assert.equal(openText, "Clique num arquivo da árvore, ou use as setas e Enter.");
assert.equal(openButton, "");

// the real method, on a context whose tree is loaded and has no file open
const shown = [];
const code = {
  picking: true, hintOpen: null, column: { hidden: true },
  viewer: { path: null, message: (...args) => shown.push(args[1]) },
};
const paint = TerminalCode.prototype.showPickHint;
paint.call(code);
assert.deepEqual(shown, [closedText]);
paint.call(code);
assert.equal(shown.length, 1, "a resize with the same column does not repaint the message");
code.column.hidden = false;
paint.call(code);
assert.deepEqual(shown, [closedText, openText]);
code.column.hidden = true;
code.viewer.path = "a.txt";
paint.call(code);
assert.equal(shown.length, 2, "an open file is never replaced by the hint");
code.viewer.path = null;
code.picking = false;
paint.call(code);
assert.equal(shown.length, 2, "before the tree loads the viewer keeps its own message");

// the button in the hint opens the column and moves the focus to it
const calls = [];
const clicked = {
  setColumn: (open, focus) => calls.push([open, focus]),
  column: { hidden: true },
};
TerminalCode.prototype.clicked.call(clicked, { target: { closest: () => ({ dataset: { sc: "open-files" } }) } });
assert.deepEqual(calls, [[true, true]]);
process.exit(0);
