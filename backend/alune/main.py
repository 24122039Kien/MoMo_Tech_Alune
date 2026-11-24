"""FastAPI entrypoint. Chạy: uvicorn alune.main:app --reload"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from alune import __version__
from alune.config import get_settings
from alune.routers import meta


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Alune API", version=__version__)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(meta.router, prefix="/api")
    return app


app = create_app()
