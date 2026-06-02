"""
Core inventory business logic / rule engine.
"""

from datetime import datetime, timezone
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import math

from app.models.industry_profile import IndustryProfile
from app.models.item import Item


async def get_industry_by_name(name: str, db: AsyncSession) -> IndustryProfile:
    """Fetch an industry profile by name or raise 404."""
    from sqlalchemy import func
    result = await db.execute(
        select(IndustryProfile).where(func.lower(IndustryProfile.name) == name.lower())
    )
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Industry profile '{name}' not found.",
        )
    return profile


async def get_item_by_sku(sku: str, db: AsyncSession, include_inactive: bool = False) -> Item:
    """Fetch an item by SKU or raise 404."""
    query = select(Item).where(Item.sku == sku)
    if not include_inactive:
        query = query.where(Item.is_active == True)
    result = await db.execute(query)
    item = result.scalar_one_or_none()
    if item is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Item with SKU '{sku}' not found.",
        )
    return item


def validate_item_attributes(attributes: dict, profile: IndustryProfile) -> None:
    """
    Validate that all required fields by the industry profile are present.
    """
    required_fields = profile.required_fields or []
    core_fields = {"sku", "name", "category", "industry_name", "location_id", "quantity", "attributes"}
    missing = [f for f in required_fields if f not in attributes and f not in core_fields]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Missing required fields for {profile.name}: {', '.join(missing)}."
        )

    # Custom price validation for retail industry
    if profile.name.lower() == "retail":
        price = attributes.get("price")
        if price is not None:
            if isinstance(price, bool):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Price must be a valid number and cannot contain boolean values."
                )
            if isinstance(price, (int, float)):
                if price < 0:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Price cannot be negative."
                    )
            elif isinstance(price, str):
                try:
                    price_val = float(price)
                    if price_val < 0:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Price cannot be negative."
                        )
                except ValueError:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Price must be a valid number and cannot contain characters."
                    )
            else:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Price must be a valid number."
                )


def check_ai_feature(profile: IndustryProfile, feature: str) -> None:
    """Raise 403 if the requested AI feature is not enabled."""
    enabled = profile.ai_features
    if not enabled:
        # Fallback to all features enabled if empty list
        enabled = ["demand_forecast", "demand_forecasting", "anomaly_detection", "reorder", "reorder_alerts", "expiry_risk", "expiry_alerts", "stock_optimization", "meta_ai"]
        
    # Check with aliases/variations
    allowed = False
    if feature == "demand_forecast":
        allowed = "demand_forecast" in enabled or "demand_forecasting" in enabled or "material_forecast" in enabled
    elif feature == "reorder":
        allowed = "reorder" in enabled or "reorder_alerts" in enabled
    elif feature == "expiry_risk":
        allowed = "expiry_risk" in enabled or "expiry_alerts" in enabled
    elif feature == "stock_optimization":
        allowed = "stock_optimization" in enabled or "stock_optimizations" in enabled
    else:
        allowed = feature in enabled

    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Feature '{feature}' not enabled for industry '{profile.name}'.",
        )


def check_minimum_stock_alert(item: Item, profile: IndustryProfile) -> dict:
    if item.quantity < profile.reorder_threshold:
        return {
            "alert": "LOW_STOCK",
            "message": f"Item {item.sku} is below reorder threshold ({profile.reorder_threshold})."
        }
    return None


def check_expiration_rule(item: Item, profile: IndustryProfile) -> dict:
    if not profile.track_expiry or not profile.expiry_warning_days:
        return None
    from app.core.expiry_utils import get_expiry_date_from_attributes, parse_date_robust
    expiry_date_str = get_expiry_date_from_attributes(item.attributes)
    if not expiry_date_str:
        return None
    try:
        expiry_date = parse_date_robust(expiry_date_str)
        if not expiry_date:
            return None
        today = datetime.now(timezone.utc).date()
        days_until = (expiry_date - today).days
        if days_until < profile.expiry_warning_days:
            return {
                "alert": "EXPIRING_SOON",
                "days_until_expiry": days_until,
                "message": f"Item {item.sku} expires in {days_until} days."
            }
    except Exception:
        pass
    return None


def needs_approval(transaction_type: str, change: int, profile: IndustryProfile) -> bool:
    if not profile.requires_approval:
        return False
    if transaction_type in ("ADJUST", "IN", "OUT"):
        return True
    return False

def consume_fifo(items: list[Item], quantity_needed: int) -> list[tuple[Item, int]]:
    """
    Helper function to consume items in FIFO order.
    Returns a list of tuples (item, quantity_to_deduct).
    Items must be pre-sorted by created_at ascending.
    """
    consumption = []
    remaining = quantity_needed
    for item in items:
        if remaining <= 0:
            break
        if item.quantity > 0:
            deduct = min(item.quantity, remaining)
            consumption.append((item, deduct))
            remaining -= deduct
    
    if remaining > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Not enough total stock. Short by {remaining} units."
        )
    return consumption
