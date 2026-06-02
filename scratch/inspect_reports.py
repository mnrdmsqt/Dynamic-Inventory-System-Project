import asyncio
from app.database import AsyncSessionLocal
from app.models.item import Item
from app.models.industry_profile import IndustryProfile
from sqlalchemy import select
from datetime import datetime, timezone

async def test_reports():
    db = AsyncSessionLocal()
    result = await db.execute(
        select(Item, IndustryProfile)
        .join(IndustryProfile, Item.industry_id == IndustryProfile.id)
        .where(Item.is_active == True)
        .where(IndustryProfile.track_expiry == True)
    )
    rows = result.all()
    print("Found active items in track_expiry industries:", len(rows))
    today = datetime.now(timezone.utc).date()
    for item, profile in rows:
        print(f"SKU: {item.sku}, Name: {item.name}, Attributes: {item.attributes}")
        from app.core.expiry_utils import get_expiry_date_from_attributes, parse_date_robust
        exp_str = get_expiry_date_from_attributes(item.attributes)
        print(f"  get_expiry_date_from_attributes: {exp_str}")
        if exp_str:
            exp_date = parse_date_robust(exp_str)
            print(f"  parsed date: {exp_date}, days until: {(exp_date - today).days if exp_date else 'N/A'}")
    await db.close()

if __name__ == '__main__':
    asyncio.run(test_reports())
