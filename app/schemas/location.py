"""
Location schemas.
"""

from typing import Optional
from datetime import datetime
from pydantic import BaseModel
from app.models.location import LocationType


class LocationBase(BaseModel):
    name: str
    type: LocationType
    industry_id: int
    is_quarantine: bool = False
    capacity: Optional[int] = None
    address: Optional[str] = None


class LocationCreate(LocationBase):
    pass


class LocationUpdate(BaseModel):
    name: Optional[str] = None
    type: Optional[LocationType] = None
    industry_id: Optional[int] = None
    is_quarantine: Optional[bool] = None
    capacity: Optional[int] = None
    address: Optional[str] = None


class LocationResponse(LocationBase):
    id: int
    created_at: datetime

    class Config:
        from_attributes = True
