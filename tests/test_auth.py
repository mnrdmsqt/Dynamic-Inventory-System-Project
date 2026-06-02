"""
Tests for Authentication and Authorization.
"""

import pytest
from httpx import AsyncClient
from tests.conftest import auth_header


@pytest.mark.asyncio
async def test_login_success(client: AsyncClient, admin_user):
    response = await client.post("/auth/login", data={
        "username": "testadmin",
        "password": "adminpass",
    })
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["role"] == "admin"
    assert data["username"] == "testadmin"


@pytest.mark.asyncio
async def test_login_failure(client: AsyncClient, admin_user):
    response = await client.post("/auth/login", data={
        "username": "testadmin",
        "password": "wrongpassword",
    })
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_register_by_admin(client: AsyncClient, admin_user):
    user, token = admin_user
    response = await client.post("/auth/register", json={
        "username": "newstaff",
        "password": "password123",
        "role": "staff",
        "industry_name": "retail",
    }, headers=auth_header(token))
    assert response.status_code == 201
    data = response.json()
    assert data["username"] == "newstaff"
    assert data["role"] == "staff"


@pytest.mark.asyncio
async def test_register_by_staff_forbidden(client: AsyncClient, staff_user):
    user, token = staff_user
    response = await client.post("/auth/register", json={
        "username": "hacker",
        "password": "password123",
        "role": "admin",
    }, headers=auth_header(token))
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_me_endpoint(client: AsyncClient, admin_user):
    user, token = admin_user
    response = await client.get("/auth/me", headers=auth_header(token))
    assert response.status_code == 200
    assert response.json()["username"] == "testadmin"


@pytest.mark.asyncio
async def test_invalid_token(client: AsyncClient):
    response = await client.get("/items", headers=auth_header("invalid-token-string"))
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_no_token(client: AsyncClient):
    response = await client.get("/items")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_register_duplicate_username(client: AsyncClient, admin_user):
    user, token = admin_user
    payload = {
        "username": "duplicate_user",
        "password": "password123",
        "role": "staff",
    }
    await client.post("/auth/register", json=payload, headers=auth_header(token))
    response = await client.post("/auth/register", json=payload, headers=auth_header(token))
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_industry_crud_admin_only(client: AsyncClient, admin_user, staff_user):
    _, admin_token = admin_user
    _, staff_token = staff_user

    response = await client.post("/industries", json={
        "name": "logistics",
        "display_name": "Logistics",
        "required_fields": ["sku", "name", "warehouse", "zone"],
        "track_expiry": False,
        "ai_features": ["demand_forecast"],
        "reorder_threshold": 30,
        "forecast_days": 7,
        "workflow_steps": ["receive", "store"]
    }, headers=auth_header(admin_token))
    assert response.status_code == 201

    response = await client.post("/industries", json={
        "name": "agriculture",
        "display_name": "Agriculture",
        "required_fields": ["sku", "name"],
        "workflow_steps": ["receive"]
    }, headers=auth_header(staff_token))
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_industry_update(client: AsyncClient, admin_user):
    _, token = admin_user
    response = await client.put("/industries/retail", json={
        "reorder_threshold": 25,
    }, headers=auth_header(token))
    assert response.status_code == 200
    assert response.json()["reorder_threshold"] == 25


@pytest.mark.asyncio
async def test_reset_password_success(client: AsyncClient, admin_user):
    user, token = admin_user
    # 1. Register a user that has an email address
    reg_response = await client.post("/auth/register", json={
        "username": "resetuser",
        "email": "reset@example.com",
        "password": "oldpassword123",
        "role": "staff",
        "industry_name": "retail",
    }, headers=auth_header(token))
    assert reg_response.status_code == 201

    # 2. Reset the password
    response = await client.post("/auth/reset-password", json={
        "username": "resetuser",
        "email": "reset@example.com",
        "new_password": "newsecurepassword",
        "confirm_new_password": "newsecurepassword"
    })
    assert response.status_code == 200
    assert "reset successfully" in response.json()["message"]

    # 3. Verify login works with new password
    login_resp = await client.post("/auth/login", data={
        "username": "resetuser",
        "password": "newsecurepassword"
    })
    assert login_resp.status_code == 200


@pytest.mark.asyncio
async def test_reset_password_email_mismatch(client: AsyncClient, admin_user):
    response = await client.post("/auth/reset-password", json={
        "username": "resetuser",
        "email": "wrongemail@example.com",
        "new_password": "newsecurepassword",
        "confirm_new_password": "newsecurepassword"
    })
    assert response.status_code == 404
    assert response.json()["detail"] == "No account found with that username and email combination."


@pytest.mark.asyncio
async def test_reset_password_mismatched_passwords(client: AsyncClient, admin_user):
    response = await client.post("/auth/reset-password", json={
        "username": "resetuser",
        "email": "reset@example.com",
        "new_password": "newsecurepassword",
        "confirm_new_password": "wrongconfirmation"
    })
    assert response.status_code == 400
    assert response.json()["detail"] == "New password and confirm password do not match."


