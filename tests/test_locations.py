"""
Tests for Location endpoints.
"""
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from tests.conftest import auth_header

@pytest.mark.asyncio
async def test_create_location(client: AsyncClient, admin_user, db_session: AsyncSession):
    user, token = admin_user
    response = await client.post(
        "/locations",
        headers=auth_header(token),
        json={
            "name": "Warehouse A",
            "type": "warehouse",
            "industry_id": 1,
            "is_quarantine": False
        }
    )
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Warehouse A"
    assert data["type"] == "warehouse"
    
@pytest.mark.asyncio
async def test_get_locations(client: AsyncClient, admin_user):
    user, token = admin_user
    response = await client.get(
        "/locations",
        headers=auth_header(token)
    )
    assert response.status_code == 200
    assert isinstance(response.json(), list)

@pytest.mark.asyncio
async def test_create_location_unauthorized(client: AsyncClient, staff_user):
    user, token = staff_user
    response = await client.post(
        "/locations",
        headers=auth_header(token),
        json={
            "name": "Warehouse B",
            "type": "warehouse",
            "industry_id": 1,
            "is_quarantine": False
        }
    )
    assert response.status_code == 403
