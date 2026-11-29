// Switching a tab between the terminal and its Code screen, and the tab actions that lead there.
import { openDraftShelf } from "./codex-shelf.mjs";
import { TerminalCode } from "./terminal-code.mjs";
import { terminals } from "./terminal-pool.mjs";

export function showSessionMode(ws, code, { focus = true } = {}) {
  if (!code) ws.code?.showTerminal();
  if (code && ws.options.sessionCode && terminals.get(ws.activeId)?.alive) {
    if (ws.code?.handoffId) {
      const source = ws.code.id;
      ws.code.handoffId = null;
      if (terminals.get(source)) ws.select(source, { handoff: true });
    }
    ws.code ||= new TerminalCode(ws, ws.body.parentElement);
    ws.code.showCode();
  }
  ws.renderTabs();
  if (!focus) return;
  if (code) ws.code?.button("files").focus();
  else if (!terminals.popped.has(ws.activeId)) terminals.get(ws.activeId)?.focus();
}

export function sessionTools(ws, action, target) {
  if (action === "session-code" || action === "session-pty") showSessionMode(ws, action === "session-code");
  if (action === "window-drafts") openDraftShelf(ws.code?.composer, target);
}
