"""
Transactions endpoints.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.transaction import Transaction, TransactionType, TransactionStatus
from app.models.location import Location
from app.models.user import User, UserRole
from app.schemas.transaction import TransactionCreate, TransactionResponse, TransactionListResponse
from app.services.auth_service import get_current_user, require_role
from app.services.inventory_service import get_item_by_sku, needs_approval
from app.services.workflow_service import validate_workflow_step

router = APIRouter(prefix="/transactions", tags=["Transactions"])


@router.post("", response_model=TransactionResponse, status_code=201)
async def create_transaction(
    payload: TransactionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Enforce role-based transaction permissions
    if current_user.role == UserRole.staff:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Staff role is view-only and cannot perform transactions."
        )
    elif current_user.role == UserRole.store_clerk:
        if payload.transaction_type != TransactionType.OUT:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Store Clerk role can only perform Sell (OUT) transactions."
            )
    elif current_user.role == UserRole.warehouse_staff:
        if payload.transaction_type == TransactionType.ADJUST and not payload.location_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Warehouse Staff role can only perform Move (location change) or Pack (IN/OUT) transactions."
            )
    elif current_user.role == UserRole.pharmacist:
        if payload.transaction_type != TransactionType.OUT:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Pharmacist role can only perform Dispense (OUT) transactions."
            )

    item = await get_item_by_sku(payload.item_sku, db)
    profile = item.industry

    location = None
    if payload.location_id:
        location = await db.get(Location, payload.location_id)
        if not location:
            raise HTTPException(status_code=400, detail="Invalid location_id")

    # Verify workflow
    if payload.transaction_type != TransactionType.ADJUST:
        # Get the latest transaction for the item to find current_step
        latest_tx_result = await db.execute(
            select(Transaction)
            .where(Transaction.item_id == item.id)
            .order_by(Transaction.id.desc())
            .limit(1)
        )
        latest_tx = latest_tx_result.scalar_one_or_none()
        current_step = latest_tx.workflow_step if latest_tx else None
        
        # Auto-infer workflow step if not provided based on transaction type
        if not payload.workflow_step and profile.workflow_steps:
            steps = profile.workflow_steps
            if payload.transaction_type == TransactionType.OUT:
                payload.workflow_step = steps[-1]
            elif payload.transaction_type == TransactionType.IN:
                payload.workflow_step = steps[0]
            elif len(steps) > 1:
                payload.workflow_step = steps[1]
            else:
                payload.workflow_step = steps[0]
        
        validate_workflow_step(profile, current_step, payload.workflow_step, location, item.quantity)

    tx_status = TransactionStatus.approved
    if needs_approval(payload.transaction_type, payload.change, profile):
        tx_status = TransactionStatus.pending

    tx = Transaction(
        item_id=item.id,
        location_id=payload.location_id,
        change=payload.change,
        transaction_type=payload.transaction_type,
        workflow_step=payload.workflow_step,
        reason=payload.reason,
        status=tx_status,
        user_id=current_user.id
    )
    db.add(tx)
    
    if tx_status == TransactionStatus.approved:
        if item.quantity + payload.change < 0:
            raise HTTPException(status_code=400, detail="Insufficient stock")
            
        item.quantity += payload.change
        # If moving to a new location during workflow
        if payload.location_id:
            item.location_id = payload.location_id

    await db.commit()
    await db.refresh(tx)

    # Invalidate dashboard cache
    from app.routers.dashboard import clear_dashboard_cache
    clear_dashboard_cache()

    # Run real-time anomaly detection for the item if anomaly detection is enabled for this industry
    try:
        from app.services.ai_service import get_anomaly_report
        ai_features = profile.ai_features or ["demand_forecast", "anomaly_detection", "reorder", "expiry_risk"]
        if "anomaly_detection" in ai_features:
            await get_anomaly_report(item.sku, db)
    except Exception as e:
        import logging
        logging.getLogger("uvicorn").error(f"Error running real-time anomaly detection: {e}")

    return tx


from typing import Optional
from app.models.item import Item
from app.schemas.transaction import TransactionCreate, TransactionResponse, TransactionListResponse, TransactionHistoryItem

@router.get("/history", response_model=list[TransactionHistoryItem])
async def get_all_transactions(
    industry_name: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    query = (
        select(Transaction, Item.sku, User.username)
        .join(Item, Transaction.item_id == Item.id)
        .join(User, Transaction.user_id == User.id)
        .join(Location, Item.location_id == Location.id, isouter=True) # or IndustryProfile
    )
    
    if industry_name:
        query = query.where(Item.industry.has(name=industry_name))
        
    query = query.order_by(Transaction.timestamp.desc()).limit(100)
    
    result = await db.execute(query)
    
    response = []
    for tx, sku, username in result:
        response.append({
            "id": tx.id,
            "timestamp": tx.timestamp,
            "item_sku": sku,
            "transaction_type": tx.transaction_type.value,
            "change": tx.change,
            "status": tx.status.value,
            "username": username,
            "reason": tx.reason
        })
    return response


@router.get("/{item_id}", response_model=TransactionListResponse)
async def list_transactions(
    item_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = select(Transaction).where(Transaction.item_id == item_id).order_by(Transaction.timestamp.desc())
    
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar() or 0
    
    result = await db.execute(query.limit(100))
    transactions = result.scalars().all()
    
    return TransactionListResponse(transactions=transactions, total=total)


@router.put("/{tx_id}/approve", response_model=TransactionResponse)
async def approve_transaction(
    tx_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin, UserRole.manager)),
):
    tx = await db.get(Transaction, tx_id)
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    if tx.status != TransactionStatus.pending:
        raise HTTPException(status_code=400, detail="Transaction is not pending")
        
    if tx.item.quantity + tx.change < 0:
        raise HTTPException(status_code=400, detail="Insufficient stock to approve this transaction")
        
    tx.status = TransactionStatus.approved
    tx.item.quantity += tx.change
    if tx.location_id:
        tx.item.location_id = tx.location_id
        
    await db.commit()
    await db.refresh(tx)

    # Invalidate dashboard cache
    from app.routers.dashboard import clear_dashboard_cache
    clear_dashboard_cache()

    # Run real-time anomaly detection for the item if anomaly detection is enabled for this industry
    try:
        from app.services.ai_service import get_anomaly_report
        profile = tx.item.industry
        ai_features = profile.ai_features or ["demand_forecast", "anomaly_detection", "reorder", "expiry_risk"]
        if "anomaly_detection" in ai_features:
            await get_anomaly_report(tx.item.sku, db)
    except Exception as e:
        import logging
        logging.getLogger("uvicorn").error(f"Error running real-time anomaly detection in approve_transaction: {e}")

    return tx


@router.put("/{tx_id}/reject", response_model=TransactionResponse)
async def reject_transaction(
    tx_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin, UserRole.manager)),
):
    tx = await db.get(Transaction, tx_id)
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    if tx.status != TransactionStatus.pending:
        raise HTTPException(status_code=400, detail="Transaction is not pending")
        
    tx.status = TransactionStatus.rejected
    await db.commit()
    await db.refresh(tx)

    # Invalidate dashboard cache
    from app.routers.dashboard import clear_dashboard_cache
    clear_dashboard_cache()

    return tx
