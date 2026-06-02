import pytest
from httpx import AsyncClient
from tests.conftest import auth_header

@pytest.mark.asyncio
async def test_create_industry_auto_roles(client: AsyncClient, admin_user):
    user, token = admin_user

    # Create industry without role_labels
    response = await client.post("/industries", json={
        "name": "agriculture",
        "display_name": "Agriculture",
        "required_fields": ["sku", "name", "category"],
        "track_expiry": False,
        "reorder_threshold": 10,
        "forecast_days": 7,
    }, headers=auth_header(token))
    
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "agriculture"
    assert data["role_labels"] == {
        "staff": "Agriculture Staff",
        "manager": "Agriculture Manager",
        "admin": "Admin"
    }

    # Verify listing includes the auto-generated roles
    list_resp = await client.get("/industries")
    assert list_resp.status_code == 200
    industries = list_resp.json()
    agri = next(i for i in industries if i["name"] == "agriculture")
    assert agri["role_labels"]["staff"] == "Agriculture Staff"
