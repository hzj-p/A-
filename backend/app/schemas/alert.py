from typing import Literal

from pydantic import BaseModel, Field

AlertCondition = Literal[
    "price_above",
    "price_below",
    "pct_chg_above",
    "pct_chg_below",
]


class AlertCreate(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=16)
    condition: AlertCondition
    threshold: float


class AlertUpdate(BaseModel):
    enabled: bool | None = None
    threshold: float | None = None
