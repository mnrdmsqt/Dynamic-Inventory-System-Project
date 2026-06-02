"""
Dashboard endpoints for analytics, breakdown, transaction charts, warehouse distribution, expiry risks, and pending approvals.
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from datetime import datetime, timedelta, timezone
import time

from app.database import get_db
from app.models.item import Item
from app.models.industry_profile import IndustryProfile
from app.models.transaction import Transaction, TransactionStatus, TransactionType
from app.models.user import User, UserRole
from app.models.location import Location
from app.models.anomaly_log import AnomalyLog
from app.services.auth_service import get_current_user

router = APIRouter(tags=["Dashboard"])

def clear_dashboard_cache():
    pass


@router.get("/transactions-chart")
async def transactions_chart(
    days: int = Query(7, ge=1),
    industry: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    query = select(Transaction).where(Transaction.timestamp >= cutoff)

    if industry and industry != "all":
        query = (
            query.join(Item, Transaction.item_id == Item.id)
            .join(IndustryProfile, Item.industry_id == IndustryProfile.id)
            .where(IndustryProfile.name == industry)
        )

    result = await db.execute(query.order_by(Transaction.timestamp.asc()))
    txs = result.scalars().all()

    today = datetime.now(timezone.utc).date()
    days_list = [today - timedelta(days=i) for i in range(days - 1, -1, -1)]
    day_labels = [d.strftime("%a") for d in days_list]
    day_strs = [d.strftime("%Y-%m-%d") for d in days_list]

    in_counts = [0] * days
    out_counts = [0] * days
    adjust_counts = [0] * days

    for tx in txs:
        tx_date_str = tx.timestamp.date().strftime("%Y-%m-%d")
        if tx_date_str in day_strs:
            idx = day_strs.index(tx_date_str)
            t_type = tx.transaction_type.value if hasattr(tx.transaction_type, "value") else str(tx.transaction_type)
            if t_type == "IN":
                in_counts[idx] += 1
            elif t_type == "OUT":
                out_counts[idx] += 1
            elif t_type == "ADJUST":
                adjust_counts[idx] += 1

    data = {
        "labels": day_labels,
        "datasets": {
            "IN": in_counts,
            "OUT": out_counts,
            "ADJUST": adjust_counts
        }
    }
    return data


@router.get("/warehouse-distribution")
async def warehouse_distribution(
    industry: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = select(
        Location.name.label("warehouse_name"),
        func.count(Item.id.distinct()).label("total_items"),
        func.coalesce(func.sum(Item.quantity), 0).label("total_stock")
    ).outerjoin(Item, (Item.location_id == Location.id) & (Item.is_active == True))

    if industry and industry != "all":
        query = query.join(IndustryProfile, Location.industry_id == IndustryProfile.id).where(IndustryProfile.name == industry)

    query = query.group_by(Location.id, Location.name)
    res = await db.execute(query)
    rows = res.all()

    warehouses = []
    for row in rows:
        warehouses.append({
            "name": row.warehouse_name,
            "total_items": row.total_items,
            "total_stock": int(row.total_stock or 0)
        })

    data = {"warehouses": warehouses}
    return data



@router.get("/expiry-risks")
async def expiry_risks(
    industry: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Item, IndustryProfile)
        .join(IndustryProfile, Item.industry_id == IndustryProfile.id)
        .where(Item.is_active == True)
        .where(IndustryProfile.track_expiry == True)
    )
    rows = result.all()

    items_list = []
    today = datetime.now(timezone.utc).date()
    for item, profile in rows:
        if industry and industry != "all" and profile.name != industry:
            continue
        from app.core.expiry_utils import get_expiry_date_from_attributes, parse_date_robust
        expiry_date_str = get_expiry_date_from_attributes(item.attributes)
        if not expiry_date_str:
            continue
        try:
            expiry_date = parse_date_robust(expiry_date_str)
            if not expiry_date:
                continue
            days_until = (expiry_date - today).days
            
            # If already physically expired
            if days_until <= 0:
                risk_level = "critical"
                suggested_action = "Dispose of expired stock immediately"
            elif days_until <= 30:
                risk_level = "high"
                suggested_action = "Prioritize usage — move to high-demand location"
            elif days_until <= 45:
                risk_level = "medium"
                suggested_action = "Reduce reorder volume for next cycle"
            else:
                risk_level = "low"
                suggested_action = "Monitor stock"

            items_list.append({
                "sku": item.sku,
                "name": item.name,
                "days_until_expiry": days_until,
                "risk_level": risk_level,
                "current_stock": item.quantity,
                "suggested_action": suggested_action,
                "expiry_date": expiry_date_str
            })
        except Exception:
            pass

    items_list.sort(key=lambda x: x["days_until_expiry"])
    data = {"items": items_list}
    return data


@router.get("/recent-transactions")
async def recent_transactions(
    limit: int = Query(5, ge=1, le=50),
    industry: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = select(Transaction).join(Item, Transaction.item_id == Item.id).join(User, Transaction.user_id == User.id)
    if industry and industry != "all":
        query = query.join(IndustryProfile, Item.industry_id == IndustryProfile.id).where(IndustryProfile.name == industry)

    query = query.order_by(Transaction.timestamp.desc()).limit(limit)
    res = await db.execute(query)
    txs = res.scalars().all()

    out = []
    now = datetime.now(timezone.utc)
    for tx in txs:
        tx_ts = tx.timestamp.replace(tzinfo=timezone.utc) if tx.timestamp.tzinfo is None else tx.timestamp
        time_diff = now - tx_ts
        seconds = time_diff.total_seconds()
        if seconds < 60:
            time_ago = "just now"
        elif seconds < 3600:
            time_ago = f"{int(seconds // 60)} mins ago"
        elif seconds < 86400:
            time_ago = f"{int(seconds // 3600)} hrs ago"
        else:
            time_ago = f"{int(seconds // 86400)} days ago"

        out.append({
            "id": tx.id,
            "user_name": tx.user.username,
            "transaction_type": tx.transaction_type.value if hasattr(tx.transaction_type, "value") else str(tx.transaction_type),
            "quantity": abs(tx.change),
            "item_name": tx.item.name,
            "item_sku": tx.item.sku,
            "timestamp": tx.timestamp.isoformat(),
            "time_ago": time_ago,
            "status": tx.status.value if hasattr(tx.status, "value") else str(tx.status)
        })

    return {"transactions": out}


@router.get("/pending-approvals")
async def pending_approvals(
    industry: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = (
        select(Transaction)
        .join(Item, Transaction.item_id == Item.id)
        .join(User, Transaction.user_id == User.id)
        .join(IndustryProfile, Item.industry_id == IndustryProfile.id)
        .where(Transaction.status == TransactionStatus.pending)
    )

    if industry and industry != "all":
        query = query.where(IndustryProfile.name == industry)

    query = query.order_by(Transaction.timestamp.desc())
    res = await db.execute(query)
    txs = res.scalars().all()

    items_out = []
    now = datetime.now(timezone.utc)
    for tx in txs:
        tx_ts = tx.timestamp.replace(tzinfo=timezone.utc) if tx.timestamp.tzinfo is None else tx.timestamp
        time_diff = now - tx_ts
        seconds = time_diff.total_seconds()
        if seconds < 60:
            time_ago = "just now"
        elif seconds < 3600:
            time_ago = f"{int(seconds // 60)} mins ago"
        elif seconds < 86400:
            time_ago = f"{int(seconds // 3600)} hrs ago"
        else:
            time_ago = f"{int(seconds // 86400)} days ago"

        items_out.append({
            "id": tx.id,
            "transaction_type": tx.transaction_type.value if hasattr(tx.transaction_type, "value") else str(tx.transaction_type),
            "item_name": tx.item.name,
            "item_sku": tx.item.sku,
            "quantity": tx.change,
            "requested_by": tx.user.username,
            "industry": tx.item.industry.name,
            "created_at": tx.timestamp.isoformat(),
            "time_ago": time_ago
        })

    data = {
        "total_pending": len(items_out),
        "items": items_out
    }
    return data


@router.get("/anomalies-count")
async def anomalies_count(
    industry: Optional[str] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):

    query = select(func.count(AnomalyLog.id)).where(AnomalyLog.is_resolved == False)
    if industry and industry != "all":
        query = (
            query.join(Item, AnomalyLog.item_id == Item.id)
            .join(IndustryProfile, Item.industry_id == IndustryProfile.id)
            .where(IndustryProfile.name == industry)
        )

    res = await db.execute(query)
    count = res.scalar() or 0
    data = {"count": count}
    return data
