from pydantic import BaseModel, Field


class ScreenerQueryRequest(BaseModel):
    dsl: dict = Field(default_factory=dict)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=200)


class ScreenerExportRequest(BaseModel):
    dsl: dict = Field(default_factory=dict)
