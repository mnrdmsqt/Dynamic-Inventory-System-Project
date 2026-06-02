"""
Pydantic schemas for Item request/response validation.
"""

from datetime import datetime
from typing import Any, Optional
from pydantic import BaseModel, Field


class ItemCreate(BaseModel):
    """Schema for creating a new inventory item."""
    sku: str = Field(..., min_length=1, max_length=100, description="Unique stock-keeping unit")
    name: str = Field(..., min_length=1, max_length=255)
    category: Optional[str] = Field(None, max_length=100)
    industry_name: str = Field(..., description="Name of the industry profile to associate with")
    location_id: Optional[int] = Field(None, description="Location ID to place the item initially")
    quantity: int = Field(0, ge=0)
    attributes: dict[str, Any] = Field(default_factory=dict, description="Dynamic fields per industry")


class ItemUpdate(BaseModel):
    """Schema for updating an existing item."""
    sku: Optional[str] = Field(None, max_length=100)
    name: Optional[str] = Field(None, max_length=255)
    category: Optional[str] = Field(None, max_length=100)
    industry_name: Optional[str] = None
    location_id: Optional[int] = Field(None)
    quantity: Optional[int] = Field(None, ge=0)
    attributes: Optional[dict[str, Any]] = None


class ItemResponse(BaseModel):
    """Schema for item responses."""
    id: int
    sku: str
    name: str
    category: Optional[str]
    industry_id: int
    location_id: Optional[int] = None
    industry_name: Optional[str] = None
    quantity: int
    attributes: dict[str, Any]
    is_active: bool
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    model_config = {"from_attributes": True}


class ItemListResponse(BaseModel):
    """Paginated list of items."""
    items: list[ItemResponse]
    total: int
