"""
Industry Profile schemas.
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel


class IndustryProfileBase(BaseModel):
    name: str
    display_name: Optional[str] = None
    required_fields: List[str] = []
    optional_fields: List[str] = []
    track_expiry: bool = True
    expiry_warning_days: Optional[int] = 30
    reorder_threshold: int = 20
    forecast_days: int = 7
    ai_features: List[str] = ["demand_forecast", "anomaly_detection", "reorder", "expiry_risk"]
    workflow_steps: List[str] = []
    requires_approval: bool = False
    role_labels: Dict[str, str] = {}


class IndustryProfileCreate(IndustryProfileBase):
    pass


class IndustryProfileUpdate(BaseModel):
    name: Optional[str] = None
    display_name: Optional[str] = None
    required_fields: Optional[List[str]] = None
    optional_fields: Optional[List[str]] = None
    track_expiry: Optional[bool] = None
    expiry_warning_days: Optional[int] = None
    reorder_threshold: Optional[int] = None
    forecast_days: Optional[int] = None
    ai_features: Optional[List[str]] = None
    workflow_steps: Optional[List[str]] = None
    requires_approval: Optional[bool] = None
    role_labels: Optional[Dict[str, str]] = None


class IndustryProfileResponse(IndustryProfileBase):
    id: int

    class Config:
        from_attributes = True
