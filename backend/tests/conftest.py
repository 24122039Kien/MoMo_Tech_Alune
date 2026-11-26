import httpx
import pytest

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

    original = httpx.AsyncHTTPTransport.handle_async_request
    httpx.AsyncHTTPTransport.handle_async_request = refuse
    try:
        yield
    finally:
        httpx.AsyncHTTPTransport.handle_async_request = original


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
