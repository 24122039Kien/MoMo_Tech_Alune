"""FastAPI entrypoint. Chạy: uvicorn alune.main:app --reload"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from alune import __version__
from alune.config import get_settings
from alune.errors import install_error_handlers
from alune.llm.providers.registry import get_gateway
from alune.routers import meta


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    yield
    # Close the providers' open connections, only if the gateway was ever built
    if get_gateway.cache_info().currsize:
        await get_gateway().aclose()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Alune API", version=__version__, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    install_error_handlers(app)
    app.include_router(meta.router, prefix="/api")
    return app


app = create_app()
