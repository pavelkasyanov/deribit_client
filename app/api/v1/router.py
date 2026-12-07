from fastapi import APIRouter

from app.api.v1.prices import router as prices_router

router = APIRouter()
router.include_router(prices_router)
