// Sidebar session list: ARIA roles that fit together (N8) and the "Sessões" key the 1.4.0 sidebar reads (N16).
import assert from "node:assert/strict";

globalThis.window = new EventTarget();
globalThis.location = { hash: "", search: "" };
Object.defineProperty(globalThis, "navigator", { value: { platform: "Mac" } });
const store = new Map();
globalThis.localStorage = {
  getItem: (k) => (store.has(k) ? store.get(k) : null),
  setItem: (k, v) => store.set(k, String(v)),
  removeItem: (k) => store.delete(k),
};
globalThis.document = new EventTarget();
document.querySelectorAll = () => [];
document.querySelector = () => null;
document.getElementById = () => ({ classList: { contains: () => false } });
document.documentElement = { dataset: {}, lang: "pt", setAttribute() {} };
globalThis.fetch = () => Promise.reject(new Error("isolated"));

const { SessionTree } = await import("../../vulcan_celox/web/js/session-tree.mjs");
const { terminals } = await import("../../vulcan_celox/web/js/terminal-pool.mjs");

const VOID = new Set(["input", "img", "br", "hr", "meta", "link"]);

/** Minimal HTML parser: enough for the markup the tree renders (no comments, no raw text elements). */
function parse(html) {
  const root = { tag: "#root", attrs: {}, children: [], parent: null };
  let current = root;
  const re = /<(\/?)([a-zA-Z][\w-]*)((?:\s+[^\s=>/]+(?:="[^"]*")?)*)\s*(\/?)>/g;
  let match;
  while ((match = re.exec(html))) {
    const [, closing, name, rawAttrs, selfClosing] = match;
    const tag = name.toLowerCase();
    if (closing) {
      assert.equal(current.tag, tag, `</${tag}> fecha <${current.tag}>`);
      current = current.parent;
      continue;
    }
    const attrs = {};
    for (const [, key, value] of rawAttrs.matchAll(/([^\s=>/]+)(?:="([^"]*)")?/g)) attrs[key] = value ?? "";
    const node = { tag, attrs, children: [], parent: current };
    current.children.push(node);
    if (!selfClosing && !VOID.has(tag)) current = node;
  }
  assert.equal(current, root, "marcação desbalanceada");
  return root;
}

function* walk(node) {
  for (const child of node.children) {
    yield child;
    yield* walk(child);
  }
}

function checkRoles(html, label) {
  const tree = parse(html);
  for (const node of walk(tree)) {
    const role = node.attrs.role;
    const where = `${label}: <${node.tag} class="${node.attrs.class || ""}">`;
    assert.ok(!["tree", "treeitem", "treegrid"].includes(role), `${where} usa role=${role}`);
    if (role === "listitem") assert.equal(node.parent.attrs.role, "list", `${where} listitem fora de list`);
    if (role === "list") {
      for (const child of node.children) assert.equal(child.attrs.role, "listitem", `${where} filho sem listitem`);
    }
    if ("aria-expanded" in node.attrs) {
      assert.equal(node.tag, "button", `${where} aria-expanded fora de botão`);
      assert.ok(!("disabled" in node.attrs), `${where} aria-expanded num botão que não expande`);
    }
    if ((node.attrs.class || "").split(/\s+/).includes("tree-node")) {
      assert.equal(node.attrs.role, "listitem", `${where} nó sem listitem`);
    }
  }
  return tree;
}

const host = () => ({ innerHTML: "", markup: null, contains: () => false });
const head = host();
const body = host();
const root = {
  querySelector: (sel) => (sel === "#side-terminal-head" ? head : sel === "#side-sessions" ? body : null),
  addEventListener() {},
  contains: () => false,
};
const route = { name: "terminals", session: "vivo" };

function session(id, extra = {}) {
  return { id, title: `Sessão ${id}`, site: "", task_list: [], note_list: [], tags: [], tasks: {}, ...extra };
}

const tree = new SessionTree(root, { navigate() {}, route: () => route, openTerminal() {} });

// ── N8: no orphan treeitem, aria-expanded only where something expands ──
// empty sidebar
tree.data = { open: [], closed: [], closed_total: 0 };
tree.render(true);
checkRoles(head.innerHTML, "cabeçalho vazio");
checkRoles(body.innerHTML, "vazio");
assert.match(body.innerHTML, /tree-empty/);

// live terminals (one with items, one without) and a history over two days
const now = new Date();
const yesterday = new Date(Date.now() - 86400000);
const live = [
  session("vivo", { cwd: "/tmp/projeto", task_list: [{ id: "t1", title: "Tarefa", status: "doing" }], tasks: { done: 0, total: 1 } }),
  session("vazio", { cwd: "/tmp/outro" }),
];
for (const info of live) {
  terminals.sessions.set(info.id, { info: { id: info.id, title: info.title, cwd: info.cwd, site: "", alive: true }, alive: true });
  terminals.order.push(info.id);
}
tree.data = {
  open: live,
  closed: [
    session("h1", { closed_at: now.toISOString(), note_list: [{ id: "n1", title: "Nota", color: "yellow" }] }),
    session("h2", { closed_at: now.toISOString() }),
    session("h3", { closed_at: yesterday.toISOString(), tags: [{ id: "g", name: "tag", color: "#f00" }] }),
  ],
  closed_total: 40,
};
for (const key of ["group:closed", "s:vivo", "s:h1", `day:${[yesterday.getFullYear(), String(yesterday.getMonth() + 1).padStart(2, "0"), String(yesterday.getDate()).padStart(2, "0")].join("-")}`]) {
  if (!tree.isOpen(key)) tree.toggle(key);
}
tree.render(true);
checkRoles(head.innerHTML, "cabeçalho");
const parsed = checkRoles(body.innerHTML, "com sessões");
const nodes = [...walk(parsed)].filter((n) => (n.attrs.class || "").split(/\s+/).includes("tree-node"));
assert.deepEqual(nodes.map((n) => n.attrs["data-id"]), ["vivo", "vazio", "h1", "h2", "h3"]);
const twisty = (id) => [...walk(nodes.find((n) => n.attrs["data-id"] === id))].find((n) => n.attrs["data-toggle"] === `s:${id}`);
assert.equal(twisty("vivo").attrs["aria-expanded"], "true");
assert.ok(!("aria-expanded" in twisty("vazio").attrs), "twisty sem itens anuncia aria-expanded");
assert.equal(twisty("h3").attrs["aria-expanded"], "false");

// the same with the history and the sessions collapsed
for (const key of ["group:closed", "s:vivo"]) tree.toggle(key);
tree.render(true);
checkRoles(body.innerHTML, "recolhido");

// ── N16: every write keeps section:sessions, even when the saved list never had it ──
store.set("vulcan-tree-open", JSON.stringify(["section:sites"]));
const legacy = new SessionTree(root, { navigate() {}, route: () => route, openTerminal() {} });
legacy.toggle("group:closed");
let saved = JSON.parse(store.get("vulcan-tree-open"));
assert.ok(saved.includes("section:sessions"), `section:sessions ausente: ${saved}`);
assert.ok(saved.includes("group:closed"));
legacy.toggle("group:closed");
saved = JSON.parse(store.get("vulcan-tree-open"));
assert.ok(saved.includes("section:sessions"), `section:sessions ausente: ${saved}`);
assert.ok(!saved.includes("group:closed"));
store.delete("vulcan-tree-open");
const fresh = new SessionTree(root, { navigate() {}, route: () => route, openTerminal() {} });
fresh.toggle("section:sites");
assert.ok(JSON.parse(store.get("vulcan-tree-open")).includes("section:sessions"));
console.log("ok");
