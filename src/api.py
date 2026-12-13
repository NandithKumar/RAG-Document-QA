"""Loopback-only, single-user API for a trusted personal device."""

import json, os, time, subprocess, sys, threading, logging
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, Request, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.concurrency import run_in_threadpool
from starlette.middleware.trustedhost import TrustedHostMiddleware
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from .document_loader import MAX_BYTES, Document, valid_name
from .library import Library
from .retriever import Retriever
from .generator import Generator, Provider, ProviderError
from .embedder import Embedder
from .review import compare, extract, csv_bytes

ROOT = Path(__file__).resolve().parents[1]
LOG = logging.getLogger("uvicorn.error")


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Workspace(Input):
    name: str = Field(max_length=60)


class Connection(Input):
    provider: Literal["ollama", "groq", "openai", "compatible"]
    key: SecretStr = SecretStr("")


class Ask(Input):
    question: str = Field(min_length=1, max_length=600)
    k: int = Field(4, ge=1, le=10, strict=True)
    doc: str | None = Field(None, max_length=32)
    provider: Literal["offline", "ollama", "groq", "openai", "compatible"] = "offline"
    key: SecretStr = SecretStr("")
    model: str = Field("", max_length=128)
    consent: bool = Field(False, strict=True)
    embedding: str = Field("", max_length=128)
    follow_up: str = Field("", max_length=200)


class Fields(Input):
    labels: list[str] = Field(default_factory=list, max_length=10)


def parse(name, raw):
    # No session environment or API keys are passed to the child.
    env = {
        k: v
        for k, v in os.environ.items()
        if k.upper() in {"PATH", "SYSTEMROOT", "TEMP", "TMP", "LANG", "WINDIR"}
    }
    try:
        proc = subprocess.run(
            [sys.executable, "-B", "-m", "src.parse_worker", name],
            env=env,
            cwd=ROOT,
            input=raw,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=30,
            check=True,
        )
        data = json.loads(proc.stdout)
    except (subprocess.SubprocessError, ValueError, OSError) as exc:
        raise ValueError(
            "Document processing exceeded a resource limit or failed."
        ) from exc
    if "error" in data:
        raise ValueError(data["error"])
    return [Document(**c) for c in data["passages"]], data["skipped"]


def fail(status, message):
    return JSONResponse({"detail": message}, status_code=status)


def create_app(path: Path):
    db = Library(path)
    api = FastAPI(
        title="RAG Document Q&A",
        version="0.2.0",
        docs_url=None,
        redoc_url=None,
        openapi_url="/api/v1/schema",
    )
    api.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])
    parsers = threading.BoundedSemaphore(1)
    queries = threading.BoundedSemaphore(2)

    @api.middleware("http")
    async def guard(request: Request, call_next):
        h = request.headers
        if request.url.path.startswith("/api/"):
            if (
                h.get("x-rag-client") != "local"
                or h.get("sec-fetch-site", "same-origin") not in {"same-origin", "none"}
                or ("origin" in h and h["origin"] != f"http://{h.get('host')}")
            ):
                return fail(403, "Use the local app or the documented API header.")
            if request.method in {"POST", "PUT", "PATCH"}:
                limit = MAX_BYTES if request.url.path.endswith("/documents") else 16384
                if (
                    "transfer-encoding" in h
                    or not h.get("content-length", "").isdecimal()
                ):
                    return fail(411, "Provide a content length.")
                if len(h["content-length"]) > 10 or int(h["content-length"]) > limit:
                    return fail(413, "Request too large.")
        response = await call_next(request)
        response.headers.update(
            {
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "no-store",
                "Referrer-Policy": "no-referrer",
                "Content-Security-Policy": "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; connect-src 'self'; img-src 'self' data:",
            }
        )
        return response

    @api.exception_handler(RequestValidationError)
    async def invalid(_, exc):
        return fail(422, "Check the submitted fields, quantities and lengths.")

    @api.exception_handler(LookupError)
    async def missing(_, exc):
        return fail(404, "Workspace or version not found.")

    @api.exception_handler(ValueError)
    async def bad(_, exc):
        return fail(400, str(exc))

    @api.exception_handler(ProviderError)
    async def unavailable(_, exc):
        return fail(502, str(exc))

    base = "/api/v1"
    spaces = base + "/spaces"
    scope = spaces + "/{ws}"
    library = scope + "/documents"
    item = library + "/{doc}"

    @api.get(spaces)
    def workspaces():
        return db.spaces()

    @api.post(spaces)
    def add_workspace(form: Workspace):
        return {"id": db.create(form.name)}

    @api.delete(scope)
    def remove_workspace(ws: str):
        db.remove_space(ws)
        return {"removed": True}

    @api.get(library)
    def catalogue(ws: str):
        return db.list(ws)

    @api.post(library)
    async def upload(ws: str, name: str, request: Request):
        valid_name(name)
        if not parsers.acquire(False):
            raise HTTPException(429, "An import is in progress. Retry shortly.")
        try:
            raw = await request.body()
            chunks, skipped = await run_in_threadpool(parse, name, raw)
            result = await run_in_threadpool(db.store, ws, name, raw, chunks)
            LOG.info("event=indexed size=%d passages=%d", len(raw), len(chunks))
            return {**result, "skipped": skipped}
        finally:
            parsers.release()

    @api.get(item)
    def preview(ws: str, doc: str):
        return db.preview(ws, doc)

    @api.delete(item)
    def remove(ws: str, doc: str):
        db.delete(ws, doc)
        return {"removed": True}

    @api.post(item + "/reindex")
    def reindex(ws: str, doc: str):
        return {"count": db.rebuild(ws, doc)}

    @api.post(item + "/extract")
    def fields(ws: str, doc: str, form: Fields, fmt: Literal["csv", "json"] = "json"):
        rows = extract(db.preview(ws, doc), form.labels)
        if fmt == "csv":
            return Response(
                csv_bytes(rows),
                media_type="text/csv",
                headers={"Content-Disposition": "attachment; filename=fields.csv"},
            )
        return rows

    @api.get(scope + "/compare")
    def compare_docs(ws: str, left: str, right: str):
        if left == right:
            raise ValueError("Choose two different versions.")
        return compare(db.preview(ws, left), db.preview(ws, right))

    @api.post(base + "/evaluation")
    def evaluation():
        from evaluation.run import evaluate

        if not queries.acquire(False):
            raise HTTPException(429, "Two queries are already running.")
        try:
            return evaluate()
        finally:
            queries.release()

    @api.post(base + "/models")
    def models(form: Connection):
        return Provider(form.provider, form.key.get_secret_value()).models()

    @api.post(scope + "/ask")
    def ask(ws: str, form: Ask):
        if form.provider not in {"offline", "ollama"} and not form.consent:
            raise ValueError("Cloud consent is required.")
        if not queries.acquire(False):
            raise HTTPException(429, "Two queries are already running.")
        start = time.perf_counter()
        try:
            query = (form.follow_up + " " + form.question).strip()
            semantic = Embedder(form.embedding) if form.embedding else None
            note = ""
            try:
                sources = Retriever(db).search(
                    ws, query, form.k, form.doc, semantic=semantic
                )
            except ProviderError as e:
                sources = Retriever(db).search(ws, query, form.k, form.doc)
                note = str(e) + " Used keyword search."
            claims = []
            status = "evidence" if sources else "insufficient"
            if form.provider != "offline" and sources:
                provider = Provider(form.provider, form.key.get_secret_value())
                try:
                    # Bounded context, ranked evidence only. No previous answers are sent.
                    selected = []
                    for p in sources:
                        if sum(len(s["body"].encode()) for s in selected + [p]) > 5200:
                            break
                        selected.append(p)
                    claims = Generator(provider, form.model).generate(
                        query, selected, consent=form.consent
                    )
                    status = "generated" if claims else "unverified"
                except ProviderError as e:
                    note = (note + " " + str(e) + " Showing evidence only.").strip()
            ms = round((time.perf_counter() - start) * 1000, 1)
            LOG.info("event=search matches=%d elapsed_ms=%s", len(sources), ms)
            return dict(
                status=status,
                claims=claims,
                sources=sources,
                note=note,
                ms=ms,
                query=query,
            )
        finally:
            queries.release()

    dist = ROOT / "web" / "dist"
    if (dist / "index.html").is_file():
        api.mount("/", StaticFiles(directory=dist, html=True), name="web")
    return api
