import asyncio
from app.database import AsyncSessionLocal
from app.routers.reports import expiring_soon_report, stock_report
from app.models.user import User

async def main():
    db = AsyncSessionLocal()
    # Mock user
    user = User(id=1, username="admin", role="admin")
    
    print("--- Stock Report ---")
    items = await stock_report(industry=None, db=db, current_user=user)
    for it in items:
        print(f"SKU: {it.sku}, Name: {it.name}, Attributes type: {type(it.attributes)}, Attributes: {it.attributes}")
        
    print("\n--- Expiring Soon Report ---")
    expiring = await expiring_soon_report(db=db, current_user=user)
    for it in expiring:
        print(f"SKU: {it.sku}, Name: {it.name}, Attributes type: {type(it.attributes)}, Attributes: {it.attributes}")
        
    await db.close()

if __name__ == '__main__':
    asyncio.run(main())
