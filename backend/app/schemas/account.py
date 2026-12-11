from pydantic import BaseModel, Field


class WatchlistCreate(BaseModel):
    name: str = Field(default="默认分组", max_length=100)


class WatchlistRename(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)


class WatchlistItemAdd(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=16)


class SavedQueryCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    dsl: dict = Field(default_factory=dict)


class SavedQueryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    dsl: dict | None = None


class SavedQueryRunRequest(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=200)
