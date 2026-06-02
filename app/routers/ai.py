"""
AI endpoints — forecast, reorder, anomaly detection, expiry risk, dashboard.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models.user import User
from app.schemas.ai import (
    DemandForecastResponse,
    ReorderRecommendationResponse,
    AnomalyDetectionResponse,
    ExpiryRiskResponse,
    IndustryDashboard,
    LocationOptimizationResponse,
    TransferSuggestion,

    ConfigSuggestionRequest,
    ConfigSuggestionResponse,
    NLPQueryRequest,
    NLPQueryResponse,
)
from app.services.auth_service import get_current_user
from app.services import ai_service

router = APIRouter(prefix="/ai", tags=["AI / ML"])


@router.get("/forecast/{sku}", response_model=DemandForecastResponse)
async def demand_forecast(
    sku: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await ai_service.get_demand_forecast(sku, db)


@router.get("/reorder/{sku}", response_model=ReorderRecommendationResponse)
async def reorder(
    sku: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await ai_service.get_reorder_recommendation(sku, db)


@router.get("/anomaly/{sku}", response_model=AnomalyDetectionResponse)
async def anomaly(
    sku: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await ai_service.get_anomaly_report(sku, db)


@router.get("/expiry-risk/{sku}", response_model=ExpiryRiskResponse)
async def expiry_risk(
    sku: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await ai_service.get_expiry_risk(sku, db)


@router.get("/optimize-locations/{industry}", response_model=LocationOptimizationResponse)
async def optimize_locations(
    industry: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await ai_service.optimize_locations(industry, db)



@router.post("/suggest-config", response_model=ConfigSuggestionResponse)
async def suggest_config(
    payload: ConfigSuggestionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await ai_service.suggest_config(payload.industry_name, db)



@router.post("/nlp-query", response_model=NLPQueryResponse)
async def nlp_query(
    payload: NLPQueryRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await ai_service.nlp_query(payload.query, db)


@router.get("/dashboard/{industry}", response_model=IndustryDashboard)
async def dashboard(
    industry: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await ai_service.get_industry_dashboard(industry, db)


@router.post("/resolve-anomaly/{sku}")
async def resolve_anomaly(
    sku: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    from app.models.anomaly_log import AnomalyLog
    from app.models.item import Item
    from datetime import datetime, timezone
    
    item_stmt = select(Item).where(Item.sku == sku)
    item_res = await db.execute(item_stmt)
    item = item_res.scalar_one_or_none()
    if not item:
        raise HTTPException(404, "Item not found")
        
    stmt = select(AnomalyLog).where(AnomalyLog.item_id == item.id, AnomalyLog.is_resolved == False)
    res = await db.execute(stmt)
    logs = res.scalars().all()
    
    for log in logs:
        log.is_resolved = True
        log.resolved_at = datetime.now(timezone.utc)
        
    await db.commit()
    return {"status": "success", "message": f"Resolved {len(logs)} anomalies for {sku}."}

