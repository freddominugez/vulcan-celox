"""Which folders the Code screen may open: the known ones and those the user chose. Removing one only takes it off the list."""

from __future__ import annotations

import os
import stat
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from vulcan_celox.server.fs_api import expand, home_dir, short
from vulcan_celox.server.known_roots import known_folders, touches_agent_data
from vulcan_celox.server.local_http import HttpError

MAX_CHOSEN = 50
KNOWN_TTL = 10.0
STORE = "code_roots"
REFUSALS = {
    "agent_data": "esta pasta contém os dados dos agentes e não pode ser aberta",
    "home": "a pasta pessoal inteira não pode ser aberta: escolha uma pasta de projeto",
    "disk": "a raiz do disco não pode ser aberta: escolha uma pasta de projeto",
    "app_data": "esta pasta contém os dados do Vulcan Celox e não pode ser aberta",
}


def _linked_worktree(marker: Path) -> bool:
    """Whether a .git file belongs to a linked worktree (gitdir: .../worktrees/<name>).

    A submodule's .git file points to .../modules/<name> instead,
    where <name> may hold slashes. Anything unreadable or
    unexpected counts as a worktree, the stricter answer."""
    try:
        with open(marker, "rb") as handle:
            text = handle.read(4096).decode("utf-8", "replace")
    except OSError:
        return True
    first = text.splitlines()[0].strip() if text.strip() else ""
    if not first.startswith("gitdir:"):
        return True
    gitdir = Path(first[len("gitdir:"):].strip())
    if not gitdir.parts:
        return True
    if not gitdir.is_absolute():
        gitdir = marker.parent / gitdir
    parts = Path(os.path.normpath(str(gitdir))).parts
    # A submodule keeps its repository under .../modules/<name>, and the name may hold slashes.
    return len(parts) < 2 or parts[-2] == "worktrees" or "modules" not in parts[:-1]


class CodeRoots:
    def __init__(self, app):
        self.app = app
        self.lock = threading.Lock()
        self.write_lock = threading.Lock()  # two requests at once must not lose a folder
        self.known_at = -KNOWN_TTL
        self.known_cache: List[str] = []

    def chosen(self) -> List[str]:
        data = self.app.store.load(STORE, [])
        return [p for p in data if isinstance(p, str)] if isinstance(data, list) else []

    def known(self) -> List[str]:
        """Sites and the session index do not change every second, and the screen asks every second."""
        now = time.monotonic()
        with self.lock:
            if now - self.known_at < KNOWN_TTL:
                return self.known_cache
        folders = []
        for path in known_folders(self.app):
            try:
                folders.append(str(Path(path).resolve()))
            except (OSError, RuntimeError, ValueError):
                continue
        with self.lock:
            self.known_cache, self.known_at = folders, now
        return folders

    def refusal(self, path: str) -> Optional[str]:
        """The reason this folder can never be a root, or None."""
        try:
            real = Path(path).resolve()
            home = Path(home_dir(self.app.env)).resolve()
            data = Path(self.app.data_dir).resolve()
        except (OSError, RuntimeError, ValueError):
            return "disk"
        if real == Path(real.anchor) or str(real) == real.anchor:
            return "disk"
        if real == home or home.is_relative_to(real):
            return "home"
        if real == data or data.is_relative_to(real) or real.is_relative_to(data):
            return "app_data"
        if touches_agent_data(str(real), self.app.env):
            return "agent_data"
        return None

    def allowed(self, root: Optional[str]) -> str:
        """Real path of a root the user may read, or a 403 with the reason."""
        if not root or "\x00" in root or not os.path.isabs(root):
            raise HttpError(403, "pasta não permitida", {"reason": "root_refused"})
        reason = self.refusal(root)
        if reason:
            raise HttpError(403, REFUSALS[reason], {"reason": "root_refused", "why": reason})
        real = str(Path(root).resolve())
        approved = {*self.chosen(), *self.known()}
        if real in approved and (root not in approved or root == real):
            return real
        raise HttpError(403, "pasta não permitida", {"reason": "root_refused"})

    def _sources(self) -> List[Tuple[str, str]]:
        out: List[Tuple[str, str]] = []
        node = getattr(self.app, "node", None)
        out += [(p, "chosen") for p in self.chosen()]
        out += [(s.path, "site") for s in self.app.sites() if s.path]
        if node is not None:
            out += [(p, "node") for p in node.saved().values()]
        out += [(p, "session") for p in self.known()]
        return out

    def listing(self) -> Dict[str, Any]:
        """Each folder once, with the strongest origin. A known folder that no longer exists does not appear; a chosen one does, so it can be removed.

        A chosen folder that became a link (or now sits under one) never opens, but stays on the
        list as unavailable so it can be removed and does not silently hold one of the slots."""
        seen: Dict[str, Dict[str, Any]] = {}
        chosen = set(self.chosen())
        for path, source in self._sources():
            try:
                real = str(Path(path).resolve())
            except (OSError, RuntimeError, ValueError):
                continue
            if source == "chosen" and real != path:
                if path not in seen:
                    seen[path] = {"path": path, "name": os.path.basename(path) or path, "short": short(path, self.app.env),
                                  "source": source, "exists": False, "removable": True, "unavailable": "link"}
                continue
            if source == "session" and real != path:
                continue
            exists = os.path.isdir(real)
            if real in seen or self.refusal(real) or (not exists and source != "chosen"):
                continue
            seen[real] = {"path": real, "name": os.path.basename(real) or real, "short": short(real, self.app.env),
                          "source": source, "exists": exists, "removable": real in chosen, "unavailable": None}
        order = {"chosen": 0, "site": 1, "node": 2, "session": 3}
        roots = sorted(seen.values(), key=lambda r: (order[r["source"]], r["name"].casefold(), r["path"]))
        return {"roots": roots, "max_chosen": MAX_CHOSEN}

    def terminal_context(self, terminal_id: str) -> Dict[str, Any]:
        terminal = self.app.terminals.get(terminal_id)
        blank = {"root": None, "reason": "choose"}
        if terminal is None:
            return blank
        try:
            cwd = Path(terminal.cwd).resolve(strict=True)
        except (OSError, RuntimeError):
            return blank
        matches = []
        for entry in self.listing()["roots"]:
            path = Path(entry["path"])
            if entry["exists"] and cwd.is_relative_to(path):
                try:
                    matches.append(Path(self.allowed(str(path))))
                except HttpError:
                    continue
        if not matches:
            return blank
        best = max(matches, key=lambda path: len(path.parts))
        # A linked worktree has a .git file. Only inspect markers under an approved
        # ancestor and require the worktree's own approval before opening it.
        for folder in [cwd, *cwd.parents]:
            if not any(folder.is_relative_to(candidate) for candidate in matches):
                break
            try:
                git_mode = (folder / ".git").lstat().st_mode
            except OSError:
                continue
            if stat.S_ISREG(git_mode) and _linked_worktree(folder / ".git"):
                return {"root": str(folder), "reason": None} if folder in matches else blank
            if stat.S_ISREG(git_mode):
                continue  # a submodule: the enclosing approved root still applies
            if stat.S_ISDIR(git_mode):
                break
        return {"root": str(best), "reason": None}

    def add(self, raw: Any) -> Dict[str, Any]:
        if not isinstance(raw, str) or not raw.strip() or "\x00" in raw:
            raise HttpError(400, "path deve ser o caminho de uma pasta", {"reason": "invalid"})
        path = expand(raw, self.app.env)
        real = path.resolve() if path.exists() else path
        if not path.is_dir():
            raise HttpError(400, "pasta não encontrada", {"reason": "missing"})
        reason = self.refusal(str(real))
        if reason:
            raise HttpError(403, REFUSALS[reason], {"reason": "root_refused", "why": reason})
        with self.write_lock:
            chosen = self.chosen()
            if str(real) not in chosen:
                if len(chosen) >= MAX_CHOSEN:
                    raise HttpError(400, "limite de pastas escolhidas: remova uma da lista", {"reason": "limit"})
                self.app.store.save(STORE, [*chosen, str(real)])
        return {**self.listing(), "added": str(real)}

    def remove(self, raw: Optional[str]) -> Dict[str, Any]:
        if not raw:
            raise HttpError(400, "path deve ser o caminho de uma pasta", {"reason": "invalid"})
        real = os.path.realpath(raw)
        with self.write_lock:
            chosen = self.chosen()
            if raw in chosen:  # exact entry, e.g. one that became a link: leave the folder it points to alone
                left = [p for p in chosen if p != raw]
            else:
                left = [p for p in chosen if os.path.realpath(p) != real]
            self.app.store.save(STORE, left)
        return self.listing()
