"""FastAPI application entry point (REST + OpenAPI/Swagger)."""
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

import app.models
from app.api import api_router
from app.config import get_settings

app = FastAPI(
    title="Портал проверки лабораторных отчетов УрФУ",
    description="Backend for the physics lab report checking portal (ТЗ, кафедра физики УрФУ)",
    version="0.1.0",
)


class _StripApiPrefix:
    """Allow the SPA on the same origin to call `/api/...` (production bundle default)."""

    def __init__(self, asgi_app):
        self.asgi_app = asgi_app

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            path = scope.get("path", "")
            if path == "/api" or path.startswith("/api/"):
                scope = dict(scope)
                scope["path"] = path[4:] or "/"
                if scope.get("raw_path"):
                    scope["raw_path"] = scope["raw_path"][4:] or b"/"
        await self.asgi_app(scope, receive, send)


app.add_middleware(_StripApiPrefix)

# dev-friendly CORS; restrict in production via env
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(api_router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "backend"}


def _mount_frontend(static_dir: str) -> None:
    root = Path(static_dir).resolve()
    index = root / "index.html"
    if not index.is_file():
        return
    assets = root / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str) -> FileResponse:
        if full_path:
            candidate = (root / full_path).resolve()
            if candidate.is_file() and root in candidate.parents:
                return FileResponse(candidate)
        return FileResponse(index)


if get_settings().static_dir:
    _mount_frontend(get_settings().static_dir)
