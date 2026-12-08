from fastapi import APIRouter, Depends, Response

from app.api.dependencies import get_health_service
from app.core.schemas import HealthOut
from app.core.services.health_service import HealthService

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
async def liveness() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/ready", response_model=HealthOut, responses={503: {"description": "Not ready"}})
async def readiness(
    response: Response,
    service: HealthService = Depends(get_health_service),
) -> HealthOut:
    report = await service.check_readiness()
    if report.status == "degraded":
        response.status_code = 503
    return report
