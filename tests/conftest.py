import os
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

# Set before the app is imported: the config is read at import time and has no
# defaults for the connection strings, by design.
os.environ.setdefault("GATEWAY_ENVIRONMENT", "dev")
os.environ.setdefault("GATEWAY_DATABASE_URL", "postgresql://test@localhost:5432/test")
os.environ.setdefault("GATEWAY_REDIS_URL", "redis://localhost:6379/0")


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    """HTTP client that talks to the app in-process, without a real socket."""
    from gateway.main import app

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
