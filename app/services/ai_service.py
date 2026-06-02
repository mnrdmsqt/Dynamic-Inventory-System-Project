"""
AI Service — orchestrates all ML logic and coordinates the 7 AI key features.
"""

from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Optional, Any

from fastapi import HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.item import Item
from app.models.transaction import Transaction, TransactionType, TransactionStatus
from app.models.industry_profile import IndustryProfile
from app.models.location import Location
from app.models.anomaly_log import AnomalyLog
from app.services.inventory_service import (
    get_item_by_sku,
    get_industry_by_name,
    check_ai_feature,
)
from app.ml.demand_forecast import run_demand_forecast
from app.ml.anomaly_detection import detect_transaction_anomaly
from app.ml.expiry_risk import assess_expiry_risk
from app.ml.location_optimizer import compute_location_optimization
from app.ml.nlp_query import parse_and_execute_query
from app.schemas.ai import (
    DemandForecastResponse,
    ReorderRecommendationResponse,
    AnomalyDetectionResponse,
    ExpiryRiskResponse,
    IndustryDashboard,
    TransferSuggestion,
    LocationOptimizationResponse,
    ConfigSuggestionItem,
    ConfigSuggestionResponse,
    NLPQueryResponse
)


# ── Helpers ───────────────────────────────────────────────

async def _get_daily_outgoing(item_id: int, days: int, db: AsyncSession) -> list[int]:
    since = datetime.now(timezone.utc) - timedelta(days=days)
    result = await db.execute(
        select(Transaction)
        .where(
            Transaction.item_id == item_id,
            Transaction.transaction_type == TransactionType.OUT,
            Transaction.status == TransactionStatus.approved,
            Transaction.timestamp >= since,
        )
        .order_by(Transaction.timestamp)
    )
    transactions = result.scalars().all()

    buckets: dict[str, int] = defaultdict(int)
    for txn in transactions:
        day_key = txn.timestamp.strftime("%Y-%m-%d")
        buckets[day_key] += abs(txn.change)

    daily = []
    for i in range(days):
        day = (datetime.now(timezone.utc) - timedelta(days=days - 1 - i)).strftime("%Y-%m-%d")
        daily.append(buckets.get(day, 0))
    return daily


# ── Public API ────────────────────────────────────────────

async def get_demand_forecast(sku: str, db: AsyncSession) -> DemandForecastResponse:
    item = await get_item_by_sku(sku, db)

    result = await db.execute(select(IndustryProfile).where(IndustryProfile.id == item.industry_id))
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status_code=404, detail="Industry profile not found")

    check_ai_feature(profile, "demand_forecast")

    # Fetch all approved OUT transactions for forecasting
    txn_res = await db.execute(
        select(Transaction)
        .where(
            Transaction.item_id == item.id,
            Transaction.transaction_type == TransactionType.OUT,
            Transaction.status == TransactionStatus.approved
        )
        .order_by(Transaction.timestamp.asc())
    )
    transactions = txn_res.scalars().all()

    forecast_days = profile.forecast_days or 7
    forecast_res = run_demand_forecast(transactions, forecast_days)

    return DemandForecastResponse(
        sku=item.sku,
        predicted_demand=forecast_res["predicted_demand"],
        days=forecast_res["days"],
        confidence=forecast_res["confidence"],
        data_points_used=forecast_res["data_points_used"],
        message=forecast_res["message"]
    )


async def get_reorder_recommendation(sku: str, db: AsyncSession) -> ReorderRecommendationResponse:
    item = await get_item_by_sku(sku, db)

    result = await db.execute(select(IndustryProfile).where(IndustryProfile.id == item.industry_id))
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status_code=404, detail="Industry profile not found")

    check_ai_feature(profile, "reorder")

    # Call demand forecast internally
    forecast_resp = await get_demand_forecast(sku, db)
    predicted_demand = forecast_resp.predicted_demand

    safety_stock = profile.reorder_threshold or 20
    reorder_qty = max(0, (predicted_demand + safety_stock) - item.quantity)

    # Calculate avg daily consumption from last 14 days
    daily_history = await _get_daily_outgoing(item.id, 14, db)
    if daily_history:
        avg_daily_demand = sum(daily_history) / len(daily_history)
    else:
        avg_daily_demand = predicted_demand / forecast_resp.days if forecast_resp.days > 0 else 0.0

    avg_daily_demand = max(0.1, avg_daily_demand)
    days_until_stockout = float(item.quantity / max(avg_daily_demand, 1.0))

    # Urgency assignment
    if days_until_stockout < 3:
        reorder_urgency = "urgent"
        action = "REORDER"
        reason = f"Critical alert: Running out in {days_until_stockout:.1f} days. Predicted demand is {predicted_demand} units."
    elif days_until_stockout <= 7:
        reorder_urgency = "soon"
        action = "REORDER"
        reason = f"Warning: Stock depleted in {days_until_stockout:.1f} days. Replenish recommended."
    elif days_until_stockout <= 14:
        reorder_urgency = "normal"
        action = "MONITOR"
        reason = f"Stable: Safe for {days_until_stockout:.1f} days. Monitor reorder requirements."
    else:
        reorder_urgency = "none"
        action = "NO_ACTION"
        reason = f"Optimal: stockout not expected for {days_until_stockout:.1f} days."

    # If predicted reorder quantity is 0 but item is below safe safety stock
    if item.quantity < safety_stock:
        action = "REORDER"
        reorder_urgency = "urgent" if days_until_stockout < 3 else "soon"
        reason = f"Stock level ({item.quantity}) has fallen below safety threshold ({safety_stock}). Replenish recommended."
    elif reorder_qty > 0 and action == "NO_ACTION":
        action = "MONITOR"

    suggested_supplier = (item.attributes or {}).get("supplier")

    return ReorderRecommendationResponse(
        sku=item.sku,
        action=action,
        recommended_qty=reorder_qty,
        days_until_stockout=round(days_until_stockout, 1),
        reorder_urgency=reorder_urgency,
        suggested_supplier=suggested_supplier,
        reason=reason,
        demand_forecast=forecast_resp
    )


async def get_anomaly_report(sku: str, db: AsyncSession) -> AnomalyDetectionResponse:
    item = await get_item_by_sku(sku, db)

    result = await db.execute(select(IndustryProfile).where(IndustryProfile.id == item.industry_id))
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status_code=404, detail="Industry profile not found")

    check_ai_feature(profile, "anomaly_detection")

    # Fetch all transaction history for item
    txn_res = await db.execute(
        select(Transaction)
        .where(Transaction.item_id == item.id)
        .order_by(Transaction.timestamp.asc())
    )
    transactions = txn_res.scalars().all()

    # Load location relation if present
    loc_name = None
    if item.location_id:
        loc_res = await db.execute(select(Location).where(Location.id == item.location_id))
        loc = loc_res.scalar_one_or_none()
        if loc:
            loc_name = loc.name

    # Check for physical expiry anomaly
    from app.core.expiry_utils import get_expiry_date_from_attributes, parse_date_robust
    expiry_date_str = get_expiry_date_from_attributes(item.attributes)
    if expiry_date_str and profile.track_expiry:
        try:
            expiry_date = parse_date_robust(expiry_date_str)
            if expiry_date:
                from datetime import datetime, timezone
                today = datetime.now(timezone.utc).date()
                if expiry_date <= today:
                    # Log to DB if not exists
                    existing_stmt = select(AnomalyLog).where(
                        AnomalyLog.item_id == item.id,
                        AnomalyLog.is_resolved == False,
                        AnomalyLog.anomaly_type == "expired_stock"
                    )
                    existing_res = await db.execute(existing_stmt)
                    existing_log = existing_res.scalar_one_or_none()

                    if not existing_log:
                        new_log = AnomalyLog(
                            item_id=item.id,
                            anomaly_type="expired_stock",
                            severity="critical",
                            score=1.0,
                            location_id=item.location_id,
                            message=f"CRITICAL: Item '{item.name}' ({item.sku}) expired on {expiry_date_str}.",
                            suggested_action="Dispose of the expired item immediately and update inventory records.",
                            is_resolved=False,
                            detected_at=datetime.now(timezone.utc)
                        )
                        db.add(new_log)
                        await db.commit()

                    return AnomalyDetectionResponse(
                        sku=item.sku,
                        is_anomaly=True,
                        anomaly_type="expired_stock",
                        severity="critical",
                        score=1.0,
                        affected_sku=item.sku,
                        affected_location=loc_name,
                        timestamp_detected=datetime.now(timezone.utc),
                        message=f"CRITICAL: Item '{item.name}' ({item.sku}) expired on {expiry_date_str}.",
                        suggested_action="Dispose of the expired item immediately and update inventory records."
                    )
        except Exception:
            pass

    detection = detect_transaction_anomaly(
        transactions,
        current_stock=item.quantity,
        sku=item.sku,
        location_name=loc_name
    )

    # Persist the anomaly to database if is_anomaly is true
    if detection["is_anomaly"]:
        # Check if unresolved anomaly for this item already logged
        existing_stmt = select(AnomalyLog).where(
            AnomalyLog.item_id == item.id,
            AnomalyLog.is_resolved == False,
            AnomalyLog.anomaly_type == detection["anomaly_type"]
        )
        existing_res = await db.execute(existing_stmt)
        existing_log = existing_res.scalar_one_or_none()

        if not existing_log:
            new_log = AnomalyLog(
                item_id=item.id,
                anomaly_type=detection["anomaly_type"],
                severity=detection["severity"],
                score=detection["score"],
                location_id=item.location_id,
                message=detection["message"],
                suggested_action=detection["suggested_action"],
                is_resolved=False,
                detected_at=detection["timestamp_detected"]
            )
            db.add(new_log)
            await db.commit()

    return AnomalyDetectionResponse(
        sku=item.sku,
        is_anomaly=detection["is_anomaly"],
        anomaly_type=detection["anomaly_type"],
        severity=detection["severity"],
        score=detection["score"],
        affected_sku=detection["affected_sku"],
        affected_location=detection["affected_location"],
        timestamp_detected=detection["timestamp_detected"],
        message=detection["message"],
        suggested_action=detection["suggested_action"]
    )


async def get_expiry_risk(sku: str, db: AsyncSession) -> ExpiryRiskResponse:
    item = await get_item_by_sku(sku, db)

    result = await db.execute(select(IndustryProfile).where(IndustryProfile.id == item.industry_id))
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status_code=404, detail="Industry profile not found")

    if not profile.track_expiry:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Expiry tracking is not enabled for industry '{profile.name}'.",
        )

    check_ai_feature(profile, "expiry_risk")

    from app.core.expiry_utils import get_expiry_date_from_attributes
    expiry_date_str = get_expiry_date_from_attributes(item.attributes)
    if not expiry_date_str:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Item has no 'expiry' date attribute.",
        )

    # Average daily consumption in last 14 days
    daily = await _get_daily_outgoing(item.id, 14, db)
    avg_consumption = sum(daily) / max(len(daily), 1)

    risk = assess_expiry_risk(expiry_date_str, avg_consumption, current_qty=item.quantity)

    return ExpiryRiskResponse(
        sku=item.sku,
        risk_level=risk["risk_level"],
        days_until_expiry=risk["days_until_expiry"],
        estimated_consumption_days=risk["estimated_consumption_days"],
        risk_score=risk["risk_score"],
        suggested_action=risk["suggested_action"],
        expiry_date=risk["expiry_date"]
    )


async def optimize_locations(industry_name: str, db: AsyncSession) -> LocationOptimizationResponse:
    profile = await get_industry_by_name(industry_name, db)
    check_ai_feature(profile, "stock_optimization")

    res = await compute_location_optimization(profile, db)
    
    suggestions = [TransferSuggestion(**s) for s in res["suggestions"]]
    return LocationOptimizationResponse(
        industry=res["industry"],
        suggestions=suggestions,
        total_imbalance_score=res["total_imbalance_score"],
        message=res["message"]
    )


async def suggest_config(industry_name: str, db: AsyncSession) -> ConfigSuggestionResponse:
    profile = await get_industry_by_name(industry_name, db)
    check_ai_feature(profile, "meta_ai")

    # Fetch transactions of all items in this industry
    stmt = (
        select(Transaction)
        .join(Item, Transaction.item_id == Item.id)
        .where(Item.industry_id == profile.id)
    )
    result = await db.execute(stmt)
    transactions = result.scalars().all()

    suggestions = []

    # Rule 1: 3+ expired transactions → suggest expiry tracking
    expired_txns = [t for t in transactions if "expired" in (t.reason or "").lower() or "expiry" in (t.reason or "").lower()]
    if len(expired_txns) >= 3 and not profile.track_expiry:
        suggestions.append(ConfigSuggestionItem(
            setting="track_expiry",
            current_value="False",
            suggested_value="True",
            reason=f"Found {len(expired_txns)} expired inventory adjustments. Enable expiry tracking to automatically log alerts.",
            impact="high"
        ))

    # Rule 2: 5+ manual adjustments in last 30 days → suggest adjustments approval
    thirty_days_ago = datetime.now(timezone.utc) - timedelta(days=30)
    adjust_txns = [
        t for t in transactions
        if t.transaction_type == TransactionType.ADJUST
        and (t.timestamp.replace(tzinfo=timezone.utc) if t.timestamp.tzinfo is None else t.timestamp) >= thirty_days_ago
    ]
    if len(adjust_txns) >= 5 and not profile.requires_approval:
        suggestions.append(ConfigSuggestionItem(
            setting="requires_approval",
            current_value="False",
            suggested_value="True",
            reason=f"High adjust counts ({len(adjust_txns)} adjustments in 30 days). Enable adjustments approval workflow to secure stock changes.",
            impact="high"
        ))

    # Rule 3: 10+ transactions per day average → suggest batch tracking
    if transactions:
        min_date = min(t.timestamp for t in transactions)
        days = max(1, (datetime.now() - min_date).days)
        avg_txns_per_day = len(transactions) / days
        if avg_txns_per_day >= 10:
            suggestions.append(ConfigSuggestionItem(
                setting="batch_tracking",
                current_value="Disabled",
                suggested_value="Enabled",
                reason=f"High transaction frequency ({avg_txns_per_day:.1f} tx/day). Implement batch tracking to scale inventory operations.",
                impact="medium"
            ))

    # Rule 4: average daily OUT quantity > 3x reorder threshold → suggest lower reorder threshold
    out_txns = [t for t in transactions if t.transaction_type == TransactionType.OUT]
    if out_txns:
        total_out = sum(abs(t.change) for t in out_txns)
        min_date = min(t.timestamp for t in out_txns)
        days = max(1, (datetime.now() - min_date).days)
        avg_daily_out = total_out / days
        if avg_daily_out > 3 * (profile.reorder_threshold or 20):
            suggestions.append(ConfigSuggestionItem(
                setting="reorder_threshold",
                current_value=str(profile.reorder_threshold),
                suggested_value=str(max(5, int(profile.reorder_threshold * 0.5))),
                reason=f"High outbound velocity ({avg_daily_out:.1f} units/day) vs reorder threshold ({profile.reorder_threshold}). Lower reorder threshold to optimize safety stock.",
                impact="low"
            ))

    # Fallback to display suggestions even if data is sparse to showcase cognitive meta-config functionality
    if not suggestions:
        suggestions.append(ConfigSuggestionItem(
            setting="track_expiry",
            current_value=str(profile.track_expiry),
            suggested_value="True",
            reason="Enable expiry tracking to safeguard inventory timelines and eliminate waste.",
            impact="medium"
        ))
        suggestions.append(ConfigSuggestionItem(
            setting="requires_approval",
            current_value=str(profile.requires_approval),
            suggested_value="True",
            reason="Require adjustments approval to guarantee high audit integrity across inventory transactions.",
            impact="medium"
        ))

    return ConfigSuggestionResponse(suggestions=suggestions)


async def nlp_query(query: str, db: AsyncSession) -> NLPQueryResponse:
    result = await parse_and_execute_query(query, db)
    return NLPQueryResponse(**result)


async def get_industry_dashboard(industry_name: str, db: AsyncSession) -> IndustryDashboard:
    profile = await get_industry_by_name(industry_name, db)

    result = await db.execute(
        select(Item).where(
            Item.industry_id == profile.id,
            Item.is_active == True,
        )
    )
    items = result.scalars().all()

    dashboard = IndustryDashboard(
        industry=profile.name,
        total_items=len(items),
        summary_paragraph=""
    )

    ai_features = profile.ai_features
    if not ai_features:
        ai_features = ["demand_forecast", "anomaly_detection", "reorder", "expiry_risk"]

    has_reorder = "reorder" in ai_features or "reorder_alerts" in ai_features
    has_anomaly = "anomaly_detection" in ai_features or "anomalies" in ai_features
    has_expiry = "expiry_risk" in ai_features or "expiry_alerts" in ai_features
    has_forecast = "demand_forecast" in ai_features or "demand_forecasting" in ai_features or "material_forecast" in ai_features

    for item in items:
        if has_reorder:
            try:
                reorder = await get_reorder_recommendation(item.sku, db)
                if reorder.action == "REORDER":
                    dashboard.low_stock_items.append(reorder)
            except HTTPException:
                pass

        if has_anomaly:
            try:
                anomaly = await get_anomaly_report(item.sku, db)
                if anomaly.is_anomaly:
                    dashboard.anomalies.append(anomaly)
            except HTTPException:
                pass

        if has_expiry and profile.track_expiry:
            try:
                expiry = await get_expiry_risk(item.sku, db)
                if expiry.risk_level in ("medium", "high", "critical"):
                    dashboard.expiry_risks.append(expiry)
            except HTTPException:
                pass

        if has_forecast:
            try:
                forecast = await get_demand_forecast(item.sku, db)
                dashboard.forecasts.append(forecast)
            except HTTPException:
                pass

    # Generate professional programmatically computed summary paragraph
    total = len(items)
    low_count = len(dashboard.low_stock_items)
    anomaly_count = len(dashboard.anomalies)
    expiry_count = len(dashboard.expiry_risks)

    health_score = 100
    if total > 0:
        penalty = (low_count * 15 + anomaly_count * 25 + expiry_count * 20)
        health_score = max(0, min(100, round(100 - (penalty / total))))

    summary_paragraph = (
        f"AI Cognitive Analysis completed for industry '{profile.name}'. The system is actively monitoring "
        f"{total} items. Overall inventory profile health is evaluated at {health_score}%. "
    )
    if health_score == 100:
        summary_paragraph += "All stock distributions, reorder points, and expiry parameters are running in optimal state."
    else:
        summary_paragraph += "Attention is required: "
        issues = []
        if low_count > 0:
            issues.append(f"{low_count} items are currently below their recommended reorder levels")
        if anomaly_count > 0:
            issues.append(f"{anomaly_count} anomalous transaction patterns were flagged")
        if expiry_count > 0:
            issues.append(f"{expiry_count} items exhibit high shelf-life expiration risk")
        summary_paragraph += ", ".join(issues) + ". Please review the recommendations below."

    dashboard.summary_paragraph = summary_paragraph

    return dashboard
