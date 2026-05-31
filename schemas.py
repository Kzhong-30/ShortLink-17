from pydantic import BaseModel, HttpUrl, Field
from datetime import datetime
from typing import Optional, List


class LinkCreate(BaseModel):
    original_url: HttpUrl
    custom_code: Optional[str] = Field(None, min_length=3, max_length=20)
    expires_at: Optional[datetime] = None


class LinkResponse(BaseModel):
    short_code: str
    original_url: str
    manage_token: str
    expires_at: Optional[datetime]
    created_at: datetime

    class Config:
        from_attributes = True


class ClickLogResponse(BaseModel):
    ip_address: str
    user_agent: str
    device_type: str
    clicked_at: datetime

    class Config:
        from_attributes = True


class DailyStats(BaseModel):
    date: str
    clicks: int


class DeviceStats(BaseModel):
    device: str
    count: int


class LinkStatsResponse(BaseModel):
    total_clicks: int
    daily_stats: List[DailyStats]
    device_distribution: List[DeviceStats]
    recent_clicks: List[ClickLogResponse]


class LinkListResponse(BaseModel):
    short_code: str
    original_url: str
    expires_at: Optional[datetime]
    created_at: datetime
    total_clicks: int

    class Config:
        from_attributes = True


class PaginatedLinksResponse(BaseModel):
    items: List[LinkListResponse]
    total: int
    page: int
    page_size: int


class ErrorResponse(BaseModel):
    detail: str


class LinkQueryParams(BaseModel):
    page: int = Field(1, ge=1, description="Page number")
    page_size: int = Field(10, ge=1, le=100, description="Items per page")
    sort_by: str = Field("created_at", description="Sort field")
    sort_order: str = Field("desc", pattern="^(asc|desc)$", description="Sort order")
    search: Optional[str] = Field(None, description="Search keyword")
