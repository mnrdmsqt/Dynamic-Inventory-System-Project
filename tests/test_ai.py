"""
Tests for AI endpoints covering all 7 AI Key Features.
"""

import pytest
from httpx import AsyncClient
from tests.conftest import auth_header


# ── FEATURE 1: Demand Forecasting ─────────────────────────

@pytest.mark.asyncio
async def test_forecast_endpoint(client: AsyncClient, admin_user):
    user, token = admin_user
    await client.post("/items", json={
        "sku": "FOR-001", "name": "Forecast Item",
        "category": "Cat", "industry_name": "retail", "quantity": 10,
        "attributes": {"sku": "FOR-001", "name": "Forecast Item", "category": "Cat", "brand": "B", "size": "M", "color": "Blue"},
    }, headers=auth_header(token))
    
    response = await client.get("/ai/forecast/FOR-001", headers=auth_header(token))
    assert response.status_code == 200
    res_json = response.json()
    assert "predicted_demand" in res_json
    assert res_json["sku"] == "FOR-001"
    assert "confidence" in res_json


@pytest.mark.asyncio
async def test_forecast_insufficient_data(client: AsyncClient, admin_user):
    user, token = admin_user
    await client.post("/items", json={
        "sku": "FOR-002", "name": "New Item No Txns",
        "category": "Cat", "industry_name": "retail", "quantity": 5,
        "attributes": {"sku": "FOR-002", "name": "New Item No Txns", "category": "Cat", "brand": "B", "size": "M", "color": "Blue"},
    }, headers=auth_header(token))
    
    response = await client.get("/ai/forecast/FOR-002", headers=auth_header(token))
    assert response.status_code == 200
    res_json = response.json()
    assert res_json["confidence"] == "insufficient_data"
    assert res_json["predicted_demand"] == 0


# ── FEATURE 2: Intelligent Reorder Recommendations ────────

@pytest.mark.asyncio
async def test_reorder_endpoint(client: AsyncClient, admin_user):
    user, token = admin_user
    await client.post("/items", json={
        "sku": "REO-001", "name": "Reorder Test Item",
        "category": "Cat", "industry_name": "retail", "quantity": 10,
        "attributes": {"sku": "REO-001", "name": "Reorder Test Item", "category": "Cat", "brand": "B", "size": "M", "color": "Blue", "supplier": "Test supplier"},
    }, headers=auth_header(token))
    
    response = await client.get("/ai/reorder/REO-001", headers=auth_header(token))
    assert response.status_code == 200
    res_json = response.json()
    assert "action" in res_json
    assert res_json["action"] in ["REORDER", "MONITOR", "NO_ACTION"]
    assert "reorder_urgency" in res_json
    assert "days_until_stockout" in res_json
    assert res_json["suggested_supplier"] == "Test supplier"


@pytest.mark.asyncio
async def test_reorder_endpoint_urgent(client: AsyncClient, admin_user):
    user, token = admin_user
    await client.post("/items", json={
        "sku": "REO-002", "name": "Urgent Reorder Item",
        "category": "Cat", "industry_name": "retail", "quantity": 0,
        "attributes": {"sku": "REO-002", "name": "Urgent Reorder Item", "category": "Cat", "brand": "B", "size": "M", "color": "Blue"},
    }, headers=auth_header(token))
    
    response = await client.get("/ai/reorder/REO-002", headers=auth_header(token))
    assert response.status_code == 200
    res_json = response.json()
    assert res_json["reorder_urgency"] == "urgent"
    assert res_json["action"] == "REORDER"


# ── FEATURE 3: Location Optimization Cross-Locations ──────

@pytest.mark.asyncio
async def test_optimize_locations_endpoint(client: AsyncClient, admin_user):
    user, token = admin_user
    response = await client.get("/ai/optimize-locations/retail", headers=auth_header(token))
    assert response.status_code == 200
    res_json = response.json()
    assert "industry" in res_json
    assert res_json["industry"] == "retail"
    assert "suggestions" in res_json
    assert "total_imbalance_score" in res_json


@pytest.mark.asyncio
async def test_optimize_locations_forbidden_if_missing(client: AsyncClient, admin_user):
    user, token = admin_user
    # If the industry doesn't exist, we expect a 404
    response = await client.get("/ai/optimize-locations/nonexistent", headers=auth_header(token))
    assert response.status_code == 404


# ── FEATURE 4: Anomaly & Fraud Detection ──────────────────

@pytest.mark.asyncio
async def test_anomaly_endpoint(client: AsyncClient, admin_user):
    user, token = admin_user
    await client.post("/items", json={
        "sku": "ANM-001", "name": "Anomaly Test Item",
        "category": "Cat", "industry_name": "retail", "quantity": 100,
        "attributes": {"sku": "ANM-001", "name": "Anomaly Test Item", "category": "Cat", "brand": "B", "size": "M", "color": "Blue"},
    }, headers=auth_header(token))
    
    response = await client.get("/ai/anomaly/ANM-001", headers=auth_header(token))
    assert response.status_code == 200
    res_json = response.json()
    assert "is_anomaly" in res_json
    assert "severity" in res_json
    assert "suggested_action" in res_json


@pytest.mark.asyncio
async def test_anomaly_insufficient_data(client: AsyncClient, admin_user):
    user, token = admin_user
    await client.post("/items", json={
        "sku": "ANM-002", "name": "New Anomaly Item",
        "category": "Cat", "industry_name": "retail", "quantity": 50,
        "attributes": {"sku": "ANM-002", "name": "New Anomaly Item", "category": "Cat", "brand": "B", "size": "M", "color": "Blue"},
    }, headers=auth_header(token))
    
    response = await client.get("/ai/anomaly/ANM-002", headers=auth_header(token))
    assert response.status_code == 200
    res_json = response.json()
    assert res_json["severity"] == "insufficient_data"
    assert res_json["is_anomaly"] is False


# ── FEATURE 5: Expiry & Waste Reduction ───────────────────

@pytest.mark.asyncio
async def test_expiry_risk_endpoint(client: AsyncClient, admin_user):
    user, token = admin_user
    await client.post("/items", json={
        "sku": "EXP-001", "name": "Expiry Test Item",
        "category": "Cat", "industry_name": "healthcare", "quantity": 10,
        "attributes": {"sku": "EXP-001", "name": "Expiry Test Item", "category": "Cat", "batch_no": "B1", "expiry_date": "2026-12-31", "lot": "L1"},
    }, headers=auth_header(token))
    
    response = await client.get("/ai/expiry-risk/EXP-001", headers=auth_header(token))
    assert response.status_code == 200
    res_json = response.json()
    assert "risk_level" in res_json
    assert "days_until_expiry" in res_json
    assert "risk_score" in res_json
    assert "estimated_consumption_days" in res_json


@pytest.mark.asyncio
async def test_expiry_risk_forbidden_for_retail(client: AsyncClient, admin_user):
    user, token = admin_user
    await client.post("/items", json={
        "sku": "EXP-002", "name": "Retail Expiry Test",
        "category": "Cat", "industry_name": "retail", "quantity": 10,
        "attributes": {"sku": "EXP-002", "name": "Retail Expiry Test", "category": "Cat", "brand": "B", "size": "M", "color": "Blue"},
    }, headers=auth_header(token))
    
    response = await client.get("/ai/expiry-risk/EXP-002", headers=auth_header(token))
    # Expiry tracking is not enabled for Retail industry
    assert response.status_code == 403


# ── FEATURE 6: Dynamic Config Suggestions / Meta-AI ───────

@pytest.mark.asyncio
async def test_suggest_config_endpoint(client: AsyncClient, admin_user):
    user, token = admin_user
    response = await client.post("/ai/suggest-config", json={
        "industry_name": "retail"
    }, headers=auth_header(token))
    assert response.status_code == 200
    res_json = response.json()
    assert "suggestions" in res_json
    assert len(res_json["suggestions"]) > 0
    assert "setting" in res_json["suggestions"][0]
    assert "suggested_value" in res_json["suggestions"][0]


@pytest.mark.asyncio
async def test_suggest_config_endpoint_invalid_industry(client: AsyncClient, admin_user):
    user, token = admin_user
    response = await client.post("/ai/suggest-config", json={
        "industry_name": "nonexistent"
    }, headers=auth_header(token))
    assert response.status_code == 404


# ── FEATURE 7: Natural Language Interface / NLP ───────────

@pytest.mark.asyncio
async def test_nlp_query_endpoint(client: AsyncClient, admin_user):
    user, token = admin_user
    response = await client.post("/ai/nlp-query", json={
        "query": "low stock items"
    }, headers=auth_header(token))
    assert response.status_code == 200
    res_json = response.json()
    assert "filters" in res_json
    assert "sql_hint" in res_json
    assert "result" in res_json


@pytest.mark.asyncio
async def test_nlp_query_category_filter(client: AsyncClient, admin_user):
    user, token = admin_user
    response = await client.post("/ai/nlp-query", json={
        "query": "food items less than 20"
    }, headers=auth_header(token))
    assert response.status_code == 200
    res_json = response.json()
    assert "filters" in res_json
    assert "result" in res_json


# ── AI Dashboard Endpoint (Aggregate) ─────────────────────

@pytest.mark.asyncio
async def test_dashboard_endpoint(client: AsyncClient, admin_user):
    user, token = admin_user
    response = await client.get("/ai/dashboard/retail", headers=auth_header(token))
    assert response.status_code == 200
    res_json = response.json()
    assert "industry" in res_json
    assert res_json["industry"] == "retail"
    assert "summary_paragraph" in res_json
    assert "low_stock_items" in res_json
