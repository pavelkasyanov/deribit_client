from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, FiniteFloat


class PriceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ticker: str
    price: FiniteFloat = Field(gt=0)
    timestamp: datetime = Field(
        description="ISO-8601 date-time with timezone",
    )


class PriceHealth(BaseModel):
    timestamp: datetime | None
    age_seconds: float | None
    stale: bool


class HealthOut(BaseModel):
    status: Literal["ok", "degraded"]
    prices: dict[str, PriceHealth]
