"""App FastAPI: registra routers, sirve la SPA y los estáticos del frontend."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .api import feedback as feedback_api
from .api import health as health_api
from .api import llm as llm_api
from .api import study as study_api
from .api import trainer as trainer_api
from .api import vocab as vocab_api
from .config import GENERATED_DIR, WEB_DIR
from .db import init_db
from .seed import seed_if_empty


def create_app() -> FastAPI:
    app = FastAPI(
        title="C1 Speaking Trainer",
        version=__version__,
        description=(
            "Entrenador local de speaking en inglés para nivel C1. "
            "100% offline para IA usando un LLM local OpenAI-compatible "
            "(LM Studio, Ollama, vLLM, MLX-LM)."
        ),
    )

    @app.on_event("startup")
    def _startup() -> None:
        init_db()
        seed_if_empty()

    # Routers de API
    app.include_router(health_api.router)
    app.include_router(llm_api.router)
    app.include_router(trainer_api.router)
    app.include_router(study_api.router)
    app.include_router(feedback_api.router)
    app.include_router(vocab_api.router)

    # Estáticos: assets del frontend y archivos generados (audios/PDFs).
    if WEB_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(WEB_DIR), html=False), name="static")
    app.mount("/generated", StaticFiles(directory=str(GENERATED_DIR)), name="generated")

    # SPA: el mismo index.html sirve para /, /coach, /trainer, /practice.
    index_html = WEB_DIR / "index.html"

    @app.get("/", include_in_schema=False)
    @app.get("/coach", include_in_schema=False)
    @app.get("/trainer", include_in_schema=False)
    @app.get("/practice", include_in_schema=False)
    def spa(_: str = "") -> FileResponse:
        return FileResponse(str(index_html))

    return app


app = create_app()
