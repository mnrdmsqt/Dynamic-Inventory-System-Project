import asyncio
from app.database import AsyncSessionLocal
from app.models.item import Item
from sqlalchemy import select
from app.models.industry_profile import IndustryProfile

async def f():
    db = AsyncSessionLocal()
    r = await db.execute(select(Item).where(Item.sku == 'HC-001'))
    i = r.scalar_one_or_none()
    print('HC-001 attributes:', i.attributes if i else "Not found")
    r2 = await db.execute(select(IndustryProfile))
    ip = r2.scalars().all()
    print('IndustryProfiles:')
    for p in ip:
        print(p.name, "req:", p.required_fields, "opt:", p.optional_fields)
    await db.close()

if __name__ == '__main__':
    asyncio.run(f())
