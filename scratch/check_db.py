import asyncio
from sqlalchemy import select
from app.database import AsyncSessionLocal
from app.models.user import User
from app.services.auth_service import verify_password, hash_password

async def check():
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(User))
        users = result.scalars().all()
        print(f"Total users found: {len(users)}")
        for user in users:
            print(f"Username: {user.username}")
            print(f"Hashed Password: {user.hashed_password}")
            # Test if it verifies with 'admin123'
            is_match = False
            try:
                is_match = verify_password("admin123", user.hashed_password)
            except Exception as e:
                print(f"Verify failed with error: {e}")
            print(f"Matches 'admin123': {is_match}")
            print("-" * 20)

if __name__ == "__main__":
    asyncio.run(check())
