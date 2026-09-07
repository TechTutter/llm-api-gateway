from enum import StrEnum

from gateway.shared.models import VersionedModel


class HealthStatus(StrEnum):
    OK = "ok"
    DEGRADED = "degraded"
    DOWN = "down"


class HealthResponse(VersionedModel):
    status: HealthStatus
