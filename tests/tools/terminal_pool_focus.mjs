// Browser and Windows: bringing a detached terminal forward also puts the keyboard in its xterm.
import assert from "node:assert/strict";

globalThis.window = new EventTarget();
globalThis.location = { hash: "", search: "", pathname: "/" };
globalThis.document = { getElementById: () => ({ innerHTML: "", querySelector: () => null }) };
Object.defineProperty(globalThis, "navigator", { value: { platform: "Win32" } });
globalThis.fetch = () => Promise.reject(new Error("isolated"));

const { terminals } = await import("../../vulcan_celox/web/js/terminal-pool.mjs");
const calls = [];
const popup = { closed: false, focus: () => calls.push("window"), vulcanFocusTerminal: () => calls.push("terminal") };
terminals.popoutWindows.set("a", popup);
terminals.focusPopout("a");
assert.deepEqual(calls, ["window", "terminal"]);

// a detached window still loading (no function yet) or one that throws does not break the main window
calls.length = 0;
terminals.popoutWindows.set("b", { closed: false, focus: () => calls.push("window") });
terminals.focusPopout("b");
terminals.popoutWindows.set("c", { closed: false, focus: () => calls.push("window"), vulcanFocusTerminal: () => { throw new Error("closing"); } });
terminals.focusPopout("c");
assert.deepEqual(calls, ["window", "window"]);

// a closed window is not touched
calls.length = 0;
terminals.popoutWindows.set("d", { closed: true, focus: () => calls.push("window"), vulcanFocusTerminal: () => calls.push("terminal") });
terminals.focusPopout("d");
assert.deepEqual(calls, []);
process.exit(0);
