"""
Inventory Location Optimizer.
Analyzes stock distribution for each SKU across all locations within an industry.
Generates transfer suggestions from overstocked to understocked locations to balance levels.
"""

from collections import defaultdict
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.item import Item
from app.models.location import Location


async def compute_location_optimization(industry_profile, db: AsyncSession) -> dict:
    """
    Analyzes item quantities across different locations.
    
    Args:
        industry_profile: The IndustryProfile model.
        db: The database session.
        
    Returns:
        dict: A dict representing LocationOptimizationResponse.
    """
    # 1. Fetch all active items and their location names for this industry
    stmt = (
        select(Item, Location.name)
        .join(Location, Item.location_id == Location.id, isouter=True)
        .where(Item.industry_id == industry_profile.id, Item.is_active == True)
    )
    result = await db.execute(stmt)
    rows = result.all()

    # Group items by SKU
    sku_groups = defaultdict(list)
    for item, loc_name in rows:
        loc_name = loc_name or "Unknown Location"
        sku_groups[item.sku].append({
            "item": item,
            "location_name": loc_name,
            "quantity": item.quantity
        })

    suggestions = []
    total_imbalance = 0.0

    # 2. Iterate through each SKU and analyze balance
    for sku, locs in sku_groups.items():
        if len(locs) < 2:
            # Cannot balance if item is only in 0 or 1 location
            continue

        quantities = [loc["quantity"] for loc in locs]
        avg_qty = float(sum(quantities) / len(locs))

        # Calculate imbalance score for this SKU as sum of absolute deviations
        sku_imbalance = sum(abs(q - avg_qty) for q in quantities)
        total_imbalance += sku_imbalance

        # Flag overstocked (> 1.5 * avg) and understocked (< 0.5 * avg)
        overstocked = [loc for loc in locs if loc["quantity"] > avg_qty * 1.5]
        understocked = [loc for loc in locs if loc["quantity"] < avg_qty * 0.5]

        # Generate transfer suggestions
        # Match each overstocked location with understocked locations
        for over_loc in overstocked:
            for under_loc in understocked:
                suggested_qty = int((over_loc["quantity"] - avg_qty) // 2)
                if suggested_qty > 0:
                    reason = (
                        f"Overstocked {over_loc['location_name']} ({over_loc['quantity']} units) "
                        f"transfers to understocked {under_loc['location_name']} ({under_loc['quantity']} units) "
                        f"to balance inventory to average ({avg_qty:.1f} units)."
                    )
                    impact = "high" if suggested_qty > 20 else "medium" if suggested_qty > 5 else "low"
                    
                    suggestions.append({
                        "from_location": over_loc["location_name"],
                        "to_location": under_loc["location_name"],
                        "sku": sku,
                        "item_name": over_loc["item"].name,
                        "suggested_qty": suggested_qty,
                        "reason": reason,
                        "impact": impact
                    })
                    
                    # Adjust temporary quantities to prevent double-allocating in loop
                    over_loc["quantity"] -= suggested_qty
                    under_loc["quantity"] += suggested_qty

    return {
        "industry": industry_profile.name,
        "suggestions": suggestions,
        "total_imbalance_score": round(total_imbalance, 2),
        "message": (
            f"Successfully optimized stock layout for industry '{industry_profile.name}'. "
            f"Identified {len(suggestions)} transfer recommendations."
        )
    }
