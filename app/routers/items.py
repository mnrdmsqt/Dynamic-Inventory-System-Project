"""
CRUD endpoints for inventory items.
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.item import Item
from app.models.user import User, UserRole
from app.schemas.item import ItemCreate, ItemUpdate, ItemResponse, ItemListResponse
from app.services.auth_service import get_current_user, require_role
from app.services.inventory_service import (
    get_industry_by_name,
    get_item_by_sku,
    validate_item_attributes,
)

router = APIRouter(prefix="/items", tags=["Items"])


@router.get("", response_model=ItemListResponse)
async def list_items(
    industry: Optional[str] = Query(None, description="Filter by industry name"),
    category: Optional[str] = Query(None, description="Filter by category"),
    location_id: Optional[int] = Query(None, description="Filter by location"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = select(Item).where(Item.is_active == True)

    if industry:
        profile = await get_industry_by_name(industry, db)
        query = query.where(Item.industry_id == profile.id)

    if category:
        query = query.where(Item.category == category)
        
    if location_id:
        query = query.where(Item.location_id == location_id)

    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar() or 0

    result = await db.execute(query.offset(skip).limit(limit))
    items = result.scalars().all()

    item_responses = []
    for item in items:
        resp = ItemResponse.model_validate(item)
        if item.industry:
            resp.industry_name = item.industry.name
        item_responses.append(resp)

    return ItemListResponse(items=item_responses, total=total)


@router.post("", response_model=ItemResponse, status_code=201)
async def create_item(
    payload: ItemCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Enforce role restrictions
    if current_user.role not in [UserRole.admin, UserRole.manager]:
        if current_user.role == UserRole.store_clerk:
            if payload.industry_name != "retail":
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="Store Clerk role can only create items for the retail industry."
                )
        else:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Operation not allowed for this role."
            )

    profile = await get_industry_by_name(payload.industry_name, db)

    result = await db.execute(select(Item).where(Item.sku == payload.sku))
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Item with SKU '{payload.sku}' already exists.",
        )

    validate_item_attributes(payload.attributes, profile)

    item = Item(
        sku=payload.sku,
        name=payload.name,
        category=payload.category,
        industry_id=profile.id,
        location_id=payload.location_id,
        quantity=payload.quantity,
        attributes=payload.attributes,
    )
    db.add(item)
    await db.flush()
    await db.refresh(item)

    from app.routers.dashboard import clear_dashboard_cache
    clear_dashboard_cache()

    resp = ItemResponse.model_validate(item)
    resp.industry_name = profile.name
    return resp


@router.get("/{sku}", response_model=ItemResponse)
async def get_item(
    sku: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = await get_item_by_sku(sku, db)
    resp = ItemResponse.model_validate(item)
    if item.industry:
        resp.industry_name = item.industry.name
    return resp


@router.put("/{sku}", response_model=ItemResponse)
async def update_item(
    sku: str,
    payload: ItemUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin, UserRole.manager)),
):
    item = await get_item_by_sku(sku, db)

    if payload.sku is not None and payload.sku != item.sku:
        result = await db.execute(select(Item).where(Item.sku == payload.sku))
        if result.scalar_one_or_none():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Item with SKU '{payload.sku}' already exists.",
            )
        item.sku = payload.sku
        
    if payload.industry_name is not None and (not item.industry or payload.industry_name != item.industry.name):
        new_profile = await get_industry_by_name(payload.industry_name, db)
        item.industry_id = new_profile.id

    if payload.name is not None:
        item.name = payload.name
    if payload.category is not None:
        item.category = payload.category
    if payload.quantity is not None:
        item.quantity = payload.quantity
    if payload.location_id is not None:
        item.location_id = payload.location_id
    if payload.attributes is not None:
        validate_item_attributes(payload.attributes, item.industry)
        item.attributes = payload.attributes

    await db.flush()
    await db.refresh(item)

    from app.routers.dashboard import clear_dashboard_cache
    clear_dashboard_cache()

    resp = ItemResponse.model_validate(item)
    if item.industry:
        resp.industry_name = item.industry.name
    return resp


@router.delete("/{sku}", status_code=200)
async def delete_item(
    sku: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    item = await get_item_by_sku(sku, db)
    item.is_active = False
    await db.flush()

    from app.routers.dashboard import clear_dashboard_cache
    clear_dashboard_cache()

    return {"message": f"Item '{sku}' has been soft-deleted."}
