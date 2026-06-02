"""
Tests for Transaction endpoints.
"""

import pytest
from httpx import AsyncClient
from tests.conftest import auth_header


@pytest.mark.asyncio
async def test_record_in_transaction(client: AsyncClient, admin_user):
    user, token = admin_user

    await client.post("/items", json={
        "sku": "TXN-001", "name": "Txn Test Item",
        "category": "Cat", "industry_name": "retail", "quantity": 10,
        "attributes": {"sku": "TXN-001", "name": "Txn Test Item", "category": "Cat", "brand": "B", "size": "M", "color": "Blue"},
    }, headers=auth_header(token))

    response = await client.post("/transactions", json={
        "item_sku": "TXN-001",
        "change": 20,
        "transaction_type": "IN",
        "workflow_step": "receive",
        "reason": "Restocking",
    }, headers=auth_header(token))
    assert response.status_code == 201
    assert response.json()["change"] == 20

    item_resp = await client.get("/items/TXN-001", headers=auth_header(token))
    assert item_resp.json()["quantity"] == 30


@pytest.mark.asyncio
async def test_record_out_transaction(client: AsyncClient, admin_user):
    user, token = admin_user

    await client.post("/items", json={
        "sku": "TXN-002", "name": "Out Test",
        "category": "Cat", "industry_name": "retail", "quantity": 50,
        "attributes": {"sku": "TXN-002", "name": "Out Test", "category": "Cat", "brand": "B", "size": "S", "color": "Red"},
    }, headers=auth_header(token))

    await client.post("/transactions", json={
        "item_sku": "TXN-002", "change": 50, "transaction_type": "IN", "workflow_step": "receive", "reason": "Restock"
    }, headers=auth_header(token))
    await client.post("/transactions", json={
        "item_sku": "TXN-002", "change": 0, "transaction_type": "ADJUST", "workflow_step": "store", "reason": "Store"
    }, headers=auth_header(token))

    response = await client.post("/transactions", json={
        "item_sku": "TXN-002",
        "change": -15,
        "transaction_type": "OUT",
        "workflow_step": "sell",
        "reason": "Sold",
    }, headers=auth_header(token))
    assert response.status_code == 201
    assert response.json()["change"] == -15

    item_resp = await client.get("/items/TXN-002", headers=auth_header(token))
    assert item_resp.json()["quantity"] == 85


@pytest.mark.asyncio
async def test_out_transaction_insufficient_stock(client: AsyncClient, admin_user):
    user, token = admin_user

    await client.post("/items", json={
        "sku": "TXN-003", "name": "Low Stock",
        "category": "Cat", "industry_name": "retail", "quantity": 5,
        "attributes": {"sku": "TXN-003", "name": "Low Stock", "category": "Cat", "brand": "B", "size": "M", "color": "Green"},
    }, headers=auth_header(token))

    await client.post("/transactions", json={
        "item_sku": "TXN-003", "change": 5, "transaction_type": "IN", "workflow_step": "receive", "reason": "Restock"
    }, headers=auth_header(token))
    await client.post("/transactions", json={
        "item_sku": "TXN-003", "change": 0, "transaction_type": "ADJUST", "workflow_step": "store", "reason": "Store"
    }, headers=auth_header(token))

    response = await client.post("/transactions", json={
        "item_sku": "TXN-003",
        "change": -100,
        "transaction_type": "OUT",
        "workflow_step": "sell",
        "reason": "Too much",
    }, headers=auth_header(token))
    assert response.status_code == 400
    assert "Insufficient stock" in response.json()["detail"]


@pytest.mark.asyncio
async def test_adjust_transaction(client: AsyncClient, admin_user):
    user, token = admin_user

    await client.post("/items", json={
        "sku": "TXN-004", "name": "Adjust Test",
        "category": "Cat", "industry_name": "retail", "quantity": 100,
        "attributes": {"sku": "TXN-004", "name": "Adjust Test", "category": "Cat", "brand": "B", "size": "L", "color": "Black"},
    }, headers=auth_header(token))

    response = await client.post("/transactions", json={
        "item_sku": "TXN-004",
        "change": -30,
        "transaction_type": "ADJUST",
        "reason": "Physical count correction",
    }, headers=auth_header(token))
    assert response.status_code == 201
    assert response.json()["status"] == "approved"

    item_resp = await client.get("/items/TXN-004", headers=auth_header(token))
    assert item_resp.json()["quantity"] == 70


@pytest.mark.asyncio
async def test_get_transaction_history(client: AsyncClient, admin_user):
    user, token = admin_user

    create_resp = await client.post("/items", json={
        "sku": "TXN-005", "name": "History Test",
        "category": "Cat", "industry_name": "retail", "quantity": 50,
        "attributes": {"sku": "TXN-005", "name": "History Test", "category": "Cat", "brand": "B", "size": "M", "color": "White"},
    }, headers=auth_header(token))
    item_id = create_resp.json()["id"]

    for i in range(3):
        await client.post("/transactions", json={
            "item_sku": "TXN-005", "change": 5,
            "transaction_type": "ADJUST", "reason": f"Restock #{i+1}",
        }, headers=auth_header(token))

    response = await client.get(f"/transactions/{item_id}", headers=auth_header(token))
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 3
    assert len(data["transactions"]) == 3


@pytest.mark.asyncio
async def test_store_clerk_transaction_restrictions(client: AsyncClient, admin_user, store_clerk_user):
    _, admin_token = admin_user
    _, clerk_token = store_clerk_user

    # Setup item
    await client.post("/items", json={
        "sku": "ROLE-001", "name": "Role Item 1",
        "category": "Cat", "industry_name": "retail", "quantity": 10,
        "attributes": {"sku": "ROLE-001", "name": "Role Item 1", "category": "Cat", "brand": "B", "size": "M", "color": "Blue"},
    }, headers=auth_header(admin_token))

    # Complete receive and store steps using admin
    await client.post("/transactions", json={
        "item_sku": "ROLE-001", "change": 10, "transaction_type": "IN", "workflow_step": "receive", "reason": "Receive"
    }, headers=auth_header(admin_token))
    await client.post("/transactions", json={
        "item_sku": "ROLE-001", "change": 0, "transaction_type": "ADJUST", "workflow_step": "store", "reason": "Store"
    }, headers=auth_header(admin_token))

    # Clerks CAN do OUT transactions
    res = await client.post("/transactions", json={
        "item_sku": "ROLE-001", "change": -2, "transaction_type": "OUT", "workflow_step": "sell", "reason": "Sale"
    }, headers=auth_header(clerk_token))
    assert res.status_code == 201

    # Clerks CANNOT do IN transactions
    res2 = await client.post("/transactions", json={
        "item_sku": "ROLE-001", "change": 5, "transaction_type": "IN", "workflow_step": "receive", "reason": "Restock"
    }, headers=auth_header(clerk_token))
    assert res2.status_code == 403


@pytest.mark.asyncio
async def test_pharmacist_transaction_restrictions(client: AsyncClient, admin_user, pharmacist_user):
    _, admin_token = admin_user
    _, pharmacist_token = pharmacist_user

    # Setup healthcare item
    await client.post("/items", json={
        "sku": "ROLE-002", "name": "Role Item 2",
        "category": "Meds", "industry_name": "healthcare", "quantity": 100,
        "attributes": {"sku": "ROLE-002", "name": "Role Item 2", "category": "Meds", "batch_no": "123", "expiry_date": "2030-01-01", "lot": "L1"},
    }, headers=auth_header(admin_token))

    # Complete receive and quarantine steps using admin
    await client.post("/transactions", json={
        "item_sku": "ROLE-002", "change": 20, "transaction_type": "IN", "workflow_step": "receive", "reason": "Receive"
    }, headers=auth_header(admin_token))
    await client.post("/transactions", json={
        "item_sku": "ROLE-002", "change": 0, "transaction_type": "ADJUST", "workflow_step": "quarantine", "reason": "Quarantine"
    }, headers=auth_header(admin_token))

    # Pharmacist CAN do OUT/Dispense transactions
    res = await client.post("/transactions", json={
        "item_sku": "ROLE-002", "change": -5, "transaction_type": "OUT", "workflow_step": "dispense", "reason": "Dispensed"
    }, headers=auth_header(pharmacist_token))
    assert res.status_code == 201

    # Pharmacist CANNOT do IN transactions
    res2 = await client.post("/transactions", json={
        "item_sku": "ROLE-002", "change": 10, "transaction_type": "IN", "workflow_step": "receive", "reason": "Restock"
    }, headers=auth_header(pharmacist_token))
    assert res2.status_code == 403


@pytest.mark.asyncio
async def test_warehouse_staff_transaction_restrictions(client: AsyncClient, admin_user, warehouse_staff_user):
    _, admin_token = admin_user
    _, warehouse_token = warehouse_staff_user

    # Setup item
    await client.post("/items", json={
        "sku": "ROLE-003", "name": "Role Item 3",
        "category": "Cat", "industry_name": "retail", "quantity": 10,
        "attributes": {"sku": "ROLE-003", "name": "Role Item 3", "category": "Cat", "brand": "B", "size": "M", "color": "Blue"},
    }, headers=auth_header(admin_token))

    # Warehouse staff CANNOT do ADJUST without location update
    res = await client.post("/transactions", json={
        "item_sku": "ROLE-003", "change": -1, "transaction_type": "ADJUST", "reason": "Lost stock"
    }, headers=auth_header(warehouse_token))
    assert res.status_code == 403


@pytest.mark.asyncio
async def test_staff_transaction_restrictions(client: AsyncClient, admin_user, staff_user):
    _, admin_token = admin_user
    _, staff_token = staff_user

    # Setup item
    await client.post("/items", json={
        "sku": "ROLE-004", "name": "Role Item 4",
        "category": "Cat", "industry_name": "retail", "quantity": 10,
        "attributes": {"sku": "ROLE-004", "name": "Role Item 4", "category": "Cat", "brand": "B", "size": "M", "color": "Blue"},
    }, headers=auth_header(admin_token))

    # Staff CANNOT do OUT transactions (restricted to view-only)
    res = await client.post("/transactions", json={
        "item_sku": "ROLE-004", "change": -2, "transaction_type": "OUT", "workflow_step": "sell", "reason": "Sale"
    }, headers=auth_header(staff_token))
    assert res.status_code == 403

    # Staff CANNOT do IN transactions
    res2 = await client.post("/transactions", json={
        "item_sku": "ROLE-004", "change": 5, "transaction_type": "IN", "workflow_step": "receive", "reason": "Restock"
    }, headers=auth_header(staff_token))
    assert res2.status_code == 403
