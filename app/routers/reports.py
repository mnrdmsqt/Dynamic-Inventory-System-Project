"""
Reporting endpoints — stock reports, low-stock alerts, audit logs, WIP, expiring soon.
"""

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Any, Optional
from datetime import datetime, timezone

from app.database import get_db
from app.models.item import Item
from app.models.industry_profile import IndustryProfile
from app.models.audit_log import AuditLog
from app.models.transaction import Transaction, TransactionStatus
from app.models.user import User, UserRole
from app.schemas.transaction import TransactionResponse
from app.services.auth_service import get_current_user, require_role
from app.services.inventory_service import get_industry_by_name

router = APIRouter(prefix="/reports", tags=["Reports"])


class StockReportItem(BaseModel):
    sku: str
    name: str
    category: Optional[str]
    industry_name: Optional[str]
    quantity: int
    attributes: dict[str, Any]

    model_config = {"from_attributes": True}


class AuditLogResponse(BaseModel):
    id: int
    user_id: Optional[int]
    username: Optional[str] = None
    endpoint: str
    method: str
    payload: Optional[Any]
    response_status: Optional[int]
    timestamp: Optional[datetime]

    model_config = {"from_attributes": True}


@router.get("/stock", response_model=list[StockReportItem])
async def stock_report(
    industry: Optional[str] = Query(None, description="Filter by industry name"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = select(Item).where(Item.is_active == True)
    if industry:
        profile = await get_industry_by_name(industry, db)
        query = query.where(Item.industry_id == profile.id)
        
    result = await db.execute(query.order_by(Item.name))
    items = result.scalars().all()

    report = []
    for item in items:
        report.append(StockReportItem(
            sku=item.sku,
            name=item.name,
            category=item.category,
            industry_name=item.industry.name if item.industry else None,
            quantity=item.quantity,
            attributes=item.attributes or {},
        ))
    return report


@router.get("/low-stock", response_model=list[StockReportItem])
async def low_stock_report(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Item, IndustryProfile)
        .join(IndustryProfile, Item.industry_id == IndustryProfile.id)
        .where(Item.is_active == True)
    )
    rows = result.all()

    low_stock = []
    for item, profile in rows:
        if item.quantity < profile.reorder_threshold:
            low_stock.append(StockReportItem(
                sku=item.sku,
                name=item.name,
                category=item.category,
                industry_name=profile.name,
                quantity=item.quantity,
                attributes=item.attributes or {},
            ))
    return low_stock


@router.get("/expiring-soon", response_model=list[StockReportItem])
async def expiring_soon_report(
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

    expiring = []
    today = datetime.now(timezone.utc).date()
    for item, profile in rows:
        from app.core.expiry_utils import get_expiry_date_from_attributes, parse_date_robust
        expiry_date_str = get_expiry_date_from_attributes(item.attributes)
        if not expiry_date_str:
            continue
        try:
            expiry_date = parse_date_robust(expiry_date_str)
            if not expiry_date:
                continue
            days_until = (expiry_date - today).days
            if profile.expiry_warning_days and days_until < profile.expiry_warning_days:
                expiring.append(StockReportItem(
                    sku=item.sku,
                    name=item.name,
                    category=item.category,
                    industry_name=profile.name,
                    quantity=item.quantity,
                    attributes=item.attributes or {},
                ))
        except Exception:
            pass
    return expiring


@router.get("/audit-logs", response_model=list[AuditLogResponse])
async def audit_logs(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    result = await db.execute(
        select(AuditLog, User.username)
        .outerjoin(User, AuditLog.user_id == User.id)
        .order_by(AuditLog.timestamp.desc())
        .offset(skip)
        .limit(limit)
    )
    
    logs = []
    for log, username in result.all():
        log_data = AuditLogResponse.model_validate(log)
        log_data.username = username or "System"
        logs.append(log_data)
        
    return logs


@router.get("/pending-approvals", response_model=list[TransactionResponse])
async def pending_approvals(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin, UserRole.manager)),
):
    result = await db.execute(
        select(Transaction)
        .where(Transaction.status == TransactionStatus.pending)
        .order_by(Transaction.timestamp.desc())
    )
    return result.scalars().all()


@router.get("/wip", response_model=list[StockReportItem])
async def wip_report(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Item, IndustryProfile)
        .join(IndustryProfile, Item.industry_id == IndustryProfile.id)
        .where(Item.is_active == True)
        .where(IndustryProfile.name == "manufacturing")
    )
    rows = result.all()

    wip_items = []
    for item, profile in rows:
        if item.attributes.get("production_stage") == "in_progress":
            wip_items.append(StockReportItem(
                sku=item.sku,
                name=item.name,
                category=item.category,
                industry_name=profile.name,
                quantity=item.quantity,
                attributes=item.attributes or {},
            ))
    return wip_items
