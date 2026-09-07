from http import HTTPStatus

from httpx import AsyncClient

from gateway import __version__
from gateway.health.models import HealthStatus


async def test_health_returns_ok(client: AsyncClient) -> None:
    response = await client.get("/health")

    assert response.status_code == HTTPStatus.OK
    assert response.json() == {
        "status": HealthStatus.OK,
        "version": __version__,
    }
