"""AI documentation: preview of what will be sent, background generation and reading of the generated files."""

from __future__ import annotations

import datetime
import hashlib
import re
import secrets
import threading
import time
from pathlib import Path
from typing import Any, Dict, Tuple

from vulcan_celox.core.doc_prompts import Prompt, SessionEntry, general_doc_prompt, relative_link, session_doc_prompt
from vulcan_celox.core.i18n import tr
from vulcan_celox.core.session_memory import GENERAL_DOC_FILENAME, doc_path, extract_transcript
from vulcan_celox.core.store import write_text_atomic
from vulcan_celox.server.ai_jobs import AiJobs
from vulcan_celox.server.local_http import HttpError, Request

SESSION_MAX_TOKENS = 8000
GENERAL_MAX_TOKENS = 12000
PREVIEW_TTL = 30 * 60  # a preview left open longer than this has to be opened again
PREVIEW_KEEP = 16
HEADER = re.compile(r"\A<!-- vulcan:documentacao[^\n]*-->\n(?:>[^\n]*\n)*\n?")


def _now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def prompt_digest(prompt: Prompt) -> str:
    """Hash of exactly what goes to the Anthropic: the system text and the user text."""
    return hashlib.sha256(prompt.system.encode("utf-8") + b"\0" + prompt.user.encode("utf-8")).hexdigest()


def doc_header(kind: str, model: str, source: str) -> str:
    return (f"<!-- vulcan:documentacao {kind} modelo={model} gerado={_now()} -->\n"
            f"> {tr('Gerado por IA ({model}) em {when} a partir de {source}. Confira antes de usar; segredos foram mascarados antes do envio.', model=model, when=_now(), source=source)}\n\n")


class AiDocs:
    def __init__(self, app) -> None:
        self.app = app
        self.jobs = AiJobs()
        # previews the person saw: the send uses exactly that text, never one recomputed at send time
        self._previews: Dict[str, Dict[str, Any]] = {}
        self._previews_lock = threading.Lock()

    # ── session ────────────────────────────────────────────────────────
    def record(self, session_id: str):
        record = self.app.hub.sessions.get(session_id)
        if record is None:
            raise HttpError(404, "sessão não encontrada")
        return record

    def session_prompt(self, record) -> Prompt:
        hub, nb = self.app.hub, self.app.notebook
        with self.app.notebook_api.lock:
            tasks = [t for t in nb.tasks if t.terminal == record.id]
            notes = [n for n in nb.notes if n.terminal == record.id]
            tags = dict(nb.tags)
        memory = hub.memory_text(record) or ""
        transcript, _ = extract_transcript(memory) if memory else ("", False)
        return session_doc_prompt(record, tasks, notes, tags, transcript, agents=self.app.hub.agents_for(record.id))

    def preview(self, prompt: Prompt, kind: str, target: str) -> Dict[str, Any]:
        digest = prompt_digest(prompt)
        preview_id = secrets.token_hex(16)
        now = time.monotonic()
        with self._previews_lock:
            for key in [k for k, v in self._previews.items() if now - v["created"] > PREVIEW_TTL]:
                del self._previews[key]
            self._previews[preview_id] = {"kind": kind, "target": target, "prompt": prompt, "sha256": digest,
                                          "created": now}
            for key in sorted(self._previews, key=lambda k: self._previews[k]["created"])[:-PREVIEW_KEEP]:
                del self._previews[key]
        return {"chars": prompt.chars, "redactions": prompt.redactions, "truncated": prompt.truncated,
                "stats": prompt.stats, "model": self.app.ai.model(), "configured": bool(self.app.ai.key()),
                "preview_id": preview_id, "sha256": digest}

    def approved(self, body: Dict[str, Any], kind: str, target: str) -> Tuple[str, Prompt]:
        """The preview the person confirmed. Without a valid one nothing is sent (400)."""
        preview_id = body.get("preview_id")
        with self._previews_lock:
            entry = self._previews.get(preview_id) if isinstance(preview_id, str) else None
            if (entry is None or entry["kind"] != kind or entry["target"] != target
                    or time.monotonic() - entry["created"] > PREVIEW_TTL):
                raise HttpError(400, "prévia ausente ou expirada: abra a prévia de novo antes de enviar")
            return preview_id, entry["prompt"]

    def consume(self, preview_id: str) -> None:
        with self._previews_lock:
            self._previews.pop(preview_id, None)

    def generate_session(self, record, body: Dict[str, Any]) -> Dict[str, Any]:
        client = self.app.ai.client()  # 409 without a key, before creating the task
        model = self.app.ai.model()
        preview_id, prompt = self.approved(body, "session", record.id)
        if not record.memory_file:
            self.app.hub.write_memory(record.id)
            record = self.record(record.id)

        def work():
            result = client.complete(prompt.system, prompt.user, model=model, max_tokens=SESSION_MAX_TOKENS)
            target = doc_path(record.memory_file)
            source = tr("[memória da sessão]({file})", file=Path(record.memory_file).name)
            text = doc_header(f"sessao={record.id}", result.model, source) + result.text.strip() + "\n"
            if result.stop_reason == "max_tokens":
                text += "\n> " + tr("A resposta atingiu o limite de tamanho e pode estar incompleta.") + "\n"
            write_text_atomic(target, text)
            self.app.hub.write_index()
            note = " " + tr("({n} segredos mascarados)", n=prompt.redactions) if prompt.redactions else ""
            return str(target), tr("documentação de “{title}” gerada", title=record.title) + note

        job = self.jobs.start("session", record.id, record.title, work)
        self.consume(preview_id)  # one confirmation, one send
        return job

    # ── geral ────────────────────────────────────────────────────────────
    def general_path(self) -> Path:
        return Path(self.app.data_dir) / GENERAL_DOC_FILENAME

    def general_prompt(self) -> Prompt:
        nb, data_dir = self.app.notebook, self.app.data_dir
        with self.app.notebook_api.lock:
            tasks, notes, tags = list(nb.tasks), list(nb.notes), dict(nb.tags)
        entries = []
        for record in self.app.hub.sessions.list():  # mais recentes primeiro
            doc = doc_path(record.memory_file)
            doc_text = None
            if doc and doc.is_file():
                doc_text = HEADER.sub("", doc.read_text(encoding="utf-8"))
            link = relative_link(str(doc) if doc_text else record.memory_file, data_dir)
            entries.append(SessionEntry(record, [t for t in tasks if t.terminal == record.id],
                                        [n for n in notes if n.terminal == record.id], link, doc_text))
        return general_doc_prompt(entries, tags)

    def generate_general(self, body: Dict[str, Any]) -> Dict[str, Any]:
        client = self.app.ai.client()
        model = self.app.ai.model()
        if not self.app.hub.sessions.list():
            raise HttpError(409, "ainda não há sessões de terminal para documentar")
        preview_id, prompt = self.approved(body, "general", "all")

        def work():
            result = client.complete(prompt.system, prompt.user, model=model, max_tokens=GENERAL_MAX_TOKENS)
            text = doc_header("geral", result.model, tr("[índice geral](INDICE.md)")) + result.text.strip() + "\n"
            if result.stop_reason == "max_tokens":
                text += "\n> " + tr("A resposta atingiu o limite de tamanho e pode estar incompleta.") + "\n"
            write_text_atomic(self.general_path(), text)
            self.app.hub.write_index()
            note = " " + tr("({n} segredos mascarados)", n=prompt.redactions) if prompt.redactions else ""
            return str(self.general_path()), tr("documentação geral gerada") + note

        job = self.jobs.start("general", "all", tr("documentação geral"), work)
        self.consume(preview_id)
        return job


def register_ai_docs_api(app) -> AiDocs:
    srv = app.server
    docs = AiDocs(app)

    @srv.route("GET", r"/api/ai/preview/session/(?P<sid>[0-9a-f]+)")
    def preview_session(req: Request):
        record = docs.record(req.params["sid"])
        return docs.preview(docs.session_prompt(record), "session", record.id)

    @srv.route("POST", r"/api/ai/docs/session/(?P<sid>[0-9a-f]+)")
    def generate_session(req: Request):
        return 202, docs.generate_session(docs.record(req.params["sid"]), req.json())

    @srv.route("GET", "/api/ai/preview/general")
    def preview_general(_req: Request):
        return docs.preview(docs.general_prompt(), "general", "all")

    @srv.route("POST", "/api/ai/docs/general")
    def generate_general(req: Request):
        return 202, docs.generate_general(req.json())

    @srv.route("GET", "/api/index/documentation")
    def general_doc(_req: Request):
        path = docs.general_path()
        if not path.is_file():
            raise HttpError(404, "a documentação geral ainda não foi gerada")
        return {"path": str(path), "markdown": path.read_text(encoding="utf-8")}

    @srv.route("GET", "/api/ai/jobs")
    def list_jobs(_req: Request):
        return {"jobs": docs.jobs.list(), "running": docs.jobs.running()}

    @srv.route("GET", r"/api/sessions/(?P<sid>[0-9a-f]+)/doc")
    def session_doc(req: Request):
        record = docs.record(req.params["sid"])
        path = doc_path(record.memory_file)
        if not path or not path.is_file():
            raise HttpError(404, "esta sessão ainda não tem documentação")
        return {"path": str(path), "markdown": path.read_text(encoding="utf-8")}

    return docs
