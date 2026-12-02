import os
from collections.abc import Iterator

import httpx
import pytest
from sqlalchemy import create_engine, text

from alune.config import get_settings
from alune.llm.providers import registry
from alune.llm.providers.registry import get_gateway


@pytest.fixture(autouse=True)
def block_real_network():
    """
    No test may reach a real AI provider: CI has no keys, and a test that forgot a mock
    must fail at once instead of hanging on a timeout or spending money on a dev machine.

    Tests talk to fake servers through httpx.MockTransport, which this does not touch.
    """

    async def refuse(self, request):
        raise RuntimeError(
            f"A test tried to reach {request.url.host} for real. "
            "Pass transport=httpx.MockTransport(...) instead."
        )

    def refuse_sync(self, request):  # the remote forecaster calls out synchronously
        raise RuntimeError(f"A test tried to reach {request.url.host} for real.")

    original = httpx.AsyncHTTPTransport.handle_async_request
    original_sync = httpx.HTTPTransport.handle_request
    httpx.AsyncHTTPTransport.handle_async_request = refuse
    httpx.HTTPTransport.handle_request = refuse_sync
    try:
        yield
    finally:
        httpx.AsyncHTTPTransport.handle_async_request = original
        httpx.HTTPTransport.handle_request = original_sync


@pytest.fixture(autouse=True)
def fresh_settings():
    """
    Settings, the gateway and the app's day budget are process-wide; every test starts
    from new ones, so a spend recorded in one test cannot change the result of another.
    """

    def reset() -> None:
        get_settings.cache_clear()
        get_gateway.cache_clear()
        registry._app_budget = None

    reset()
    yield
    reset()


@pytest.fixture
def database_url(tmp_path) -> Iterator[str]:
    """
    The database of one test. A new SQLite file by default (fast, nothing to install).
    With TEST_DATABASE_URL=postgresql+psycopg://... the same tests run on Postgres, the
    database the app uses when deployed, from an empty schema each time (CI does this).
    """
    url = os.environ.get("TEST_DATABASE_URL", "")
    if not url:
        yield f"sqlite:///{tmp_path / 'test.db'}"
        return
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    engine.dispose()
    yield url
