"""
Pytest configuration and fixtures.
Uses an in-memory SQLite database.
"""

import asyncio
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.database import Base, get_db
from app.main import app
from app.models.industry_profile import IndustryProfile
from app.models.user import User, UserRole
from app.services.auth_service import hash_password, create_access_token

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(TEST_DATABASE_URL, echo=False)
TestSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()

@pytest_asyncio.fixture(autouse=True)
async def setup_database():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
    async with TestSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()

app.dependency_overrides[get_db] = override_get_db

@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac

@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    async with TestSessionLocal() as session:
        yield session
        await session.commit()

@pytest_asyncio.fixture
async def seed_industries(db_session: AsyncSession):
    profiles = [
        IndustryProfile(
            name="retail",
            display_name="Retail",
            required_fields=["sku", "name", "category", "brand"],
            optional_fields=["size", "color"],
            track_expiry=False,
            ai_features=["demand_forecast", "reorder", "anomaly_detection", "stock_optimization", "meta_ai"],
            reorder_threshold=20,
            forecast_days=7,
            workflow_steps=["receive", "store", "sell"]
        ),
        IndustryProfile(
            name="healthcare",
            display_name="Healthcare",
            required_fields=["sku", "name", "batch_no", "expiry_date", "lot"],
            track_expiry=True,
            ai_features=["demand_forecast", "expiry_risk", "anomaly_detection", "stock_optimization", "meta_ai"],
            reorder_threshold=50,
            forecast_days=14,
            workflow_steps=["receive", "quarantine", "dispense"],
            requires_approval=True
        )
    ]
    db_session.add_all(profiles)
    await db_session.commit()
    return profiles


@pytest_asyncio.fixture
async def admin_user(db_session: AsyncSession, seed_industries):
    user = User(
        username="testadmin",
        hashed_password=hash_password("adminpass"),
        role=UserRole.admin,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    token = create_access_token(data={"sub": user.username, "user_id": user.id, "role": "admin"})
    return user, token

@pytest_asyncio.fixture
async def staff_user(db_session: AsyncSession, seed_industries):
    user = User(
        username="teststaff",
        hashed_password=hash_password("staffpass"),
        role=UserRole.staff,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    token = create_access_token(data={"sub": user.username, "user_id": user.id, "role": "staff"})
    return user, token

@pytest_asyncio.fixture
async def manager_user(db_session: AsyncSession, seed_industries):
    user = User(
        username="testmanager",
        hashed_password=hash_password("managerpass"),
        role=UserRole.manager,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    token = create_access_token(data={"sub": user.username, "user_id": user.id, "role": "manager"})
    return user, token


@pytest_asyncio.fixture
async def store_clerk_user(db_session: AsyncSession, seed_industries):
    user = User(
        username="testclerk",
        hashed_password=hash_password("clerkpass"),
        role=UserRole.store_clerk,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    token = create_access_token(data={"sub": user.username, "user_id": user.id, "role": "store_clerk"})
    return user, token


@pytest_asyncio.fixture
async def warehouse_staff_user(db_session: AsyncSession, seed_industries):
    user = User(
        username="testwarehouse",
        hashed_password=hash_password("warehousepass"),
        role=UserRole.warehouse_staff,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    token = create_access_token(data={"sub": user.username, "user_id": user.id, "role": "warehouse_staff"})
    return user, token


@pytest_asyncio.fixture
async def pharmacist_user(db_session: AsyncSession, seed_industries):
    user = User(
        username="testpharmacist",
        hashed_password=hash_password("pharmacistpass"),
        role=UserRole.pharmacist,
    )
    db_session.add(user)
    await db_session.commit()
    await db_session.refresh(user)
    token = create_access_token(data={"sub": user.username, "user_id": user.id, "role": "pharmacist"})
    return user, token

def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}
