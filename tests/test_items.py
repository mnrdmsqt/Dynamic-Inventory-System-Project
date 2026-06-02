"""
Tests for Item CRUD endpoints.
"""

import pytest
from httpx import AsyncClient
from tests.conftest import auth_header


@pytest.mark.asyncio
async def test_create_item_valid(client: AsyncClient, admin_user):
    user, token = admin_user
    payload = {
        "sku": "RETAIL-001",
        "name": "Blue T-Shirt",
        "category": "Apparel",
        "industry_name": "retail",
        "quantity": 100,
        "attributes": {
            "sku": "RETAIL-001",
            "name": "Blue T-Shirt",
            "category": "Apparel",
            "brand": "TestBrand",
            "size": "M",
            "color": "Blue",
        },
    }
    response = await client.post("/items", json=payload, headers=auth_header(token))
    assert response.status_code == 201
    data = response.json()
    assert data["sku"] == "RETAIL-001"
    assert data["industry_name"] == "retail"
    assert data["quantity"] == 100
    assert data["attributes"]["brand"] == "TestBrand"


@pytest.mark.asyncio
async def test_create_item_missing_industry_fields(client: AsyncClient, admin_user):
    user, token = admin_user
    payload = {
        "sku": "RETAIL-002",
        "name": "Red Hat",
        "category": "Apparel",
        "industry_name": "retail",
        "quantity": 50,
        "attributes": {
            "sku": "RETAIL-002",
            "name": "Red Hat",
            "category": "Apparel"
            # missing: brand
        },
    }
    response = await client.post("/items", json=payload, headers=auth_header(token))
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_create_item_duplicate_sku(client: AsyncClient, admin_user):
    user, token = admin_user
    payload = {
        "sku": "DUP-001",
        "name": "Item A",
        "category": "Cat A",
        "industry_name": "retail",
        "quantity": 10,
        "attributes": {"sku": "DUP-001", "name": "Item A", "category": "Cat A", "brand": "X", "size": "S", "color": "Red"},
    }
    await client.post("/items", json=payload, headers=auth_header(token))
    response = await client.post("/items", json=payload, headers=auth_header(token))
    assert response.status_code == 409


@pytest.mark.asyncio
async def test_get_item_by_sku(client: AsyncClient, admin_user):
    user, token = admin_user
    payload = {
        "sku": "GET-001",
        "name": "Get Test Item",
        "category": "Test",
        "industry_name": "retail",
        "quantity": 5,
        "attributes": {"sku": "GET-001", "name": "Get Test Item", "category": "Test", "brand": "B", "size": "L", "color": "Green"},
    }
    await client.post("/items", json=payload, headers=auth_header(token))
    response = await client.get("/items/GET-001", headers=auth_header(token))
    assert response.status_code == 200
    assert response.json()["sku"] == "GET-001"


@pytest.mark.asyncio
async def test_update_item(client: AsyncClient, admin_user):
    user, token = admin_user
    payload = {
        "sku": "UPD-001",
        "name": "Original Name",
        "category": "Original",
        "industry_name": "retail",
        "quantity": 10,
        "attributes": {"sku": "UPD-001", "name": "Original Name", "category": "Original", "brand": "B", "size": "M", "color": "Blue"},
    }
    await client.post("/items", json=payload, headers=auth_header(token))

    update = {"name": "Updated Name", "quantity": 99}
    response = await client.put("/items/UPD-001", json=update, headers=auth_header(token))
    assert response.status_code == 200
    assert response.json()["name"] == "Updated Name"
    assert response.json()["quantity"] == 99


@pytest.mark.asyncio
async def test_soft_delete_item(client: AsyncClient, admin_user):
    user, token = admin_user
    payload = {
        "sku": "DEL-001",
        "name": "To Delete",
        "category": "Test",
        "industry_name": "retail",
        "quantity": 1,
        "attributes": {"sku": "DEL-001", "name": "To Delete", "category": "Test", "brand": "B", "size": "S", "color": "Red"},
    }
    await client.post("/items", json=payload, headers=auth_header(token))
    response = await client.delete("/items/DEL-001", headers=auth_header(token))
    assert response.status_code == 200

    response = await client.get("/items/DEL-001", headers=auth_header(token))
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_list_items_filter_by_industry(client: AsyncClient, admin_user):
    user, token = admin_user
    await client.post("/items", json={
        "sku": "LIST-R1", "name": "Retail Item", "category": "RetailCat",
        "industry_name": "retail", "quantity": 5,
        "attributes": {"sku": "LIST-R1", "name": "Retail Item", "category": "RetailCat", "brand": "B", "size": "M", "color": "Red"},
    }, headers=auth_header(token))

    await client.post("/items", json={
        "sku": "LIST-H1", "name": "Healthcare Item", "category": "HealthCat",
        "industry_name": "healthcare", "quantity": 10,
        "attributes": {"sku": "LIST-H1", "name": "Healthcare Item", "category": "HealthCat", "batch_no": "B001", "expiry_date": "2025-12-31", "lot": "L1"},
    }, headers=auth_header(token))

    response = await client.get("/items?industry=retail", headers=auth_header(token))
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["items"][0]["sku"] == "LIST-R1"


@pytest.mark.asyncio
async def test_staff_cannot_create_item(client: AsyncClient, staff_user):
    user, token = staff_user
    payload = {
        "sku": "STAFF-001",
        "name": "Forbidden",
        "category": "Test",
        "industry_name": "retail",
        "quantity": 1,
        "attributes": {"sku": "STAFF-001", "name": "Forbidden", "category": "Test", "brand": "B", "size": "S", "color": "Red"},
    }
    response = await client.post("/items", json=payload, headers=auth_header(token))
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_store_clerk_can_create_retail_item(client: AsyncClient, store_clerk_user):
    user, token = store_clerk_user
    payload = {
        "sku": "CLERK-RETAIL",
        "name": "Clerk Retail Item",
        "category": "Test",
        "industry_name": "retail",
        "quantity": 10,
        "attributes": {"sku": "CLERK-RETAIL", "name": "Clerk Retail Item", "category": "Test", "brand": "B", "size": "S", "color": "Red"},
    }
    response = await client.post("/items", json=payload, headers=auth_header(token))
    assert response.status_code == 201
    assert response.json()["sku"] == "CLERK-RETAIL"


@pytest.mark.asyncio
async def test_store_clerk_cannot_create_healthcare_item(client: AsyncClient, store_clerk_user):
    user, token = store_clerk_user
    payload = {
        "sku": "CLERK-HEALTH",
        "name": "Clerk Health Item",
        "category": "Test",
        "industry_name": "healthcare",
        "quantity": 10,
        "attributes": {"sku": "CLERK-HEALTH", "name": "Clerk Health Item", "category": "Test", "batch_no": "B001", "expiry_date": "2030-01-01", "lot": "L1"},
    }
    response = await client.post("/items", json=payload, headers=auth_header(token))
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_create_retail_item_valid_price(client: AsyncClient, admin_user):
    user, token = admin_user
    payload = {
        "sku": "PRICE-001",
        "name": "Priced Item 1",
        "category": "Apparel",
        "industry_name": "retail",
        "quantity": 10,
        "attributes": {"sku": "PRICE-001", "name": "Priced Item 1", "category": "Apparel", "brand": "B", "size": "M", "color": "Blue", "price": 19.99},
    }
    response = await client.post("/items", json=payload, headers=auth_header(token))
    assert response.status_code == 201
    assert response.json()["attributes"]["price"] == 19.99


@pytest.mark.asyncio
async def test_create_retail_item_negative_price(client: AsyncClient, admin_user):
    user, token = admin_user
    payload = {
        "sku": "PRICE-002",
        "name": "Priced Item 2",
        "category": "Apparel",
        "industry_name": "retail",
        "quantity": 10,
        "attributes": {"sku": "PRICE-002", "name": "Priced Item 2", "category": "Apparel", "brand": "B", "size": "M", "color": "Blue", "price": -5.0},
    }
    response = await client.post("/items", json=payload, headers=auth_header(token))
    assert response.status_code == 400
    assert "Price cannot be negative" in response.json()["detail"]


@pytest.mark.asyncio
async def test_create_retail_item_character_price(client: AsyncClient, admin_user):
    user, token = admin_user
    payload = {
        "sku": "PRICE-003",
        "name": "Priced Item 3",
        "category": "Apparel",
        "industry_name": "retail",
        "quantity": 10,
        "attributes": {"sku": "PRICE-003", "name": "Priced Item 3", "category": "Apparel", "brand": "B", "size": "M", "color": "Blue", "price": "19.99abc"},
    }
    response = await client.post("/items", json=payload, headers=auth_header(token))
    assert response.status_code == 400
    assert "Price must be a valid number and cannot contain characters" in response.json()["detail"]
