"""
Pydantic schemas for AI recommendation responses.
"""

from typing import Optional, Any
from datetime import datetime, date
from pydantic import BaseModel, Field



class DemandForecastResponse(BaseModel):

    sku: str
    predicted_demand: int
    days: int
    confidence: str
    data_points_used: int
    message: str


class ReorderRecommendationResponse(BaseModel):
    sku: Optional[str] = None
    action: str
    recommended_qty: int
    days_until_stockout: float
    reorder_urgency: str
    suggested_supplier: Optional[str] = None
    reason: str
    demand_forecast: DemandForecastResponse


class AnomalyDetectionResponse(BaseModel):
    sku: Optional[str] = None
    is_anomaly: bool
    anomaly_type: Optional[str] = None
    severity: str
    score: float
    affected_sku: str
    affected_location: Optional[str] = None
    timestamp_detected: datetime
    message: str
    suggested_action: str


class ExpiryRiskResponse(BaseModel):
    sku: Optional[str] = None
    risk_level: str
    days_until_expiry: int
    estimated_consumption_days: float
    risk_score: float
    suggested_action: str
    expiry_date: date



class TransferSuggestion(BaseModel):
    from_location: str
    to_location: str
    sku: str
    item_name: str
    suggested_qty: int
    reason: str
    impact: str


class LocationOptimizationResponse(BaseModel):
    industry: str
    suggestions: list[TransferSuggestion]
    total_imbalance_score: float
    message: str


class ConfigSuggestionItem(BaseModel):
    setting: str
    current_value: str
    suggested_value: str
    reason: str
    impact: str


class ConfigSuggestionRequest(BaseModel):
    industry_name: str


class ConfigSuggestionResponse(BaseModel):
    suggestions: list[ConfigSuggestionItem]



class NLPQueryRequest(BaseModel):
    query: str


class NLPQueryResponse(BaseModel):
    filters: dict[str, Any]
    sql_hint: str
    result: list[dict[str, Any]]


class IndustryDashboard(BaseModel):
    industry: str
    total_items: int
    summary_paragraph: Optional[str] = None
    low_stock_items: list[Any] = Field(default_factory=list)
    anomalies: list[Any] = Field(default_factory=list)
    expiry_risks: list[Any] = Field(default_factory=list)
    forecasts: list[Any] = Field(default_factory=list)

