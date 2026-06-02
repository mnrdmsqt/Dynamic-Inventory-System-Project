"""
NLP Query interface.
Rule-based NLP using keyword parsing to convert plain language to structured filters.
Executes queries safely and return educational SQL hints alongside serialized items.
"""

import re
from typing import Any
from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.item import Item
from app.models.industry_profile import IndustryProfile



async def parse_and_execute_query(query: str, db: AsyncSession) -> dict[str, Any]:
    """
    Parses a natural language query and executes it against the database.
    Supports keywords like "low stock", "expiring", "critical", and categories.
    """
    query_lower = query.lower()
    
    filters = {}
    sql_hint = "SELECT * FROM items i JOIN industry_profiles ip ON i.industry_id = ip.id"
    conditions = ["i.is_active = 1"]
    
    # 1. Keyword parsing
    if "out of stock" in query_lower or "zero stock" in query_lower:
        filters["status"] = "out_of_stock"
        conditions.append("i.quantity = 0")
    elif "low stock" in query_lower:
        filters["status"] = "low_stock"
        conditions.append("i.quantity < ip.reorder_threshold")
    elif "expiring" in query_lower:
        filters["status"] = "expiring"
        conditions.append("ip.track_expiry = 1 AND JSON_EXTRACT(i.attributes, '$.expiry_date') IS NOT NULL")
    elif "critical" in query_lower:
        filters["status"] = "critical"
        conditions.append("(i.quantity < ip.reorder_threshold OR JSON_EXTRACT(i.attributes, '$.expiry_date') IS NOT NULL)")

    # 2. Regex for quantity comparison
    match = re.search(r"less than (\d+)", query_lower)
    if match:
        qty = int(match.group(1))
        filters["quantity_lt"] = qty
        conditions.append(f"i.quantity < {qty}")
        
    match_gt = re.search(r"greater than (\d+)", query_lower)
    if match_gt:
        qty = int(match_gt.group(1))
        filters["quantity_gt"] = qty
        conditions.append(f"i.quantity > {qty}")

    # 3. Category matching (retail, medical, electronics, apparel, food)
    categories = ["food", "medical", "retail", "electronics", "apparel", "pharma", "cosmetics"]
    for cat in categories:
        if cat in query_lower:
            filters["category"] = cat
            conditions.append(f"(LOWER(i.category) = '{cat}' OR LOWER(ip.name) = '{cat}')")
            break

    # Build SQL Hint
    sql_hint += " WHERE " + " AND ".join(conditions)

    # 4. Fetch all active items and post-filter in Python for database independence
    stmt = (
        select(Item, IndustryProfile)
        .join(IndustryProfile, Item.industry_id == IndustryProfile.id)
        .where(Item.is_active == True)
    )
    result = await db.execute(stmt)
    rows = result.all()

    today = datetime.now(timezone.utc).date()
    filtered_items = []

    for item, profile in rows:
        # Check quantity filters
        if filters.get("status") == "out_of_stock" and item.quantity > 0:
            continue
        if filters.get("quantity_lt") is not None and item.quantity >= filters["quantity_lt"]:
            continue
        if filters.get("quantity_gt") is not None and item.quantity <= filters["quantity_gt"]:
            continue
        
        # Check category filter
        if filters.get("category"):
            cat = filters["category"]
            item_cat = (item.category or "").lower()
            ind_name = (profile.name or "").lower()
            if cat not in item_cat and cat not in ind_name:
                continue

        # Expiry & Reorder details
        from app.core.expiry_utils import get_expiry_date_from_attributes, parse_date_robust
        expiry_date_str = get_expiry_date_from_attributes(item.attributes)
        days_until_expiry = None
        if expiry_date_str:
            try:
                exp_date = parse_date_robust(expiry_date_str)
                if exp_date:
                    days_until_expiry = (exp_date - today).days
            except Exception:
                pass

        # Apply specific status filters
        if filters.get("status") == "low_stock":
            if item.quantity >= profile.reorder_threshold:
                continue
                
        elif filters.get("status") == "expiring":
            if not profile.track_expiry or days_until_expiry is None or days_until_expiry > 30:
                continue
                
        elif filters.get("status") == "critical":
            # Critical low stock (qty < threshold * 0.5 or < 3) OR expiring in less than 7 days
            is_crit_stock = item.quantity < max(3, int(profile.reorder_threshold * 0.5))
            is_crit_expiry = (
                profile.track_expiry
                and days_until_expiry is not None
                and days_until_expiry < 7
            )
            if not (is_crit_stock or is_crit_expiry):
                continue

        # If it passes all filters, add to results
        filtered_items.append({
            "sku": item.sku,
            "name": item.name,
            "category": item.category,
            "quantity": item.quantity,
            "industry": profile.name,
            "attributes": item.attributes
        })

    return {
        "filters": filters,
        "sql_hint": sql_hint,
        "result": filtered_items
    }
