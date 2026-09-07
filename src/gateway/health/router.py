from fastapi import APIRouter

from gateway.health.models import HealthResponse, HealthStatus

router = APIRouter(prefix="/health")


@router.get("", response_model=HealthResponse)
async def check_health() -> HealthResponse:
    return HealthResponse(status=HealthStatus.OK)
