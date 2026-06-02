# An AI-Enabled Dynamic Inventory Management System for Multi-Industry Applications

## Problem Statement
Existing inventory management systems are rigidly designed for specific industries. A retail system cannot easily handle healthcare expiry dates or quarantine workflows, while a manufacturing system is over-engineered for simple retail POS operations. This project solves this by introducing a **Configuration-Driven Architecture** where a single robust core engine adapts to any industry purely through configuration, assisted by modular AI components.

## High-Level Architecture

```text
  [Web / Mobile UI]
        ↓
  [REST API Layer]
        ↓
  [Inventory Core Engine]
      ↓           ↓
  [Rules Engine] [AI Engine]
        ↓
   [Database]
```

## AI Integration Flow

```text
  Inventory Data
        ↓
  Data Preprocessing
        ↓
  ML Models
        ↓
  Predictions & Insights
        ↓
  Decision Support (Not Auto-Control)
```

## Setup Instructions

### Local (venv)
1. Ensure Python 3.11+ is installed.
2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
4. Copy `.env.example` to `.env` and set variables.
5. Run migrations:
   ```bash
   alembic upgrade head
   ```
6. Start the server:
   ```bash
   uvicorn app.main:app --reload
   ```

### Docker Setup
1. Ensure Docker and Docker Compose are installed.
2. Run the application stack:
   ```bash
   docker-compose up -d
   ```

## .env Variables Documented
- `DATABASE_URL`: Connection string for MySQL.
- `SECRET_KEY`: Random string for JWT signing.
- `ALGORITHM`: JWT signing algorithm (HS256).
- `ACCESS_TOKEN_EXPIRE_MINUTES`: JWT token expiration time.
- `FIRST_ADMIN_USERNAME`: Initial admin username.
- `FIRST_ADMIN_PASSWORD`: Initial admin password.

## Seeding Data
Run the demo/seed script to insert the 4 industry profiles, create locations, generate items, and simulate 10 days of sales:
```bash
python -m scripts.seed_data
```
**Expected Output:**
```
CURRENT STOCK
{'sku': 'SKU1001', 'name': 'Wireless Mouse', 'quantity': 35, 'attributes': {'brand': 'Generic', 'color': 'Black'}}
...
AI ANALYSIS
Predicted demand for SKU1001: 14.50 over next 7 days
```

## API Usage Examples

**Auth**
```bash
curl -X POST "http://localhost:8000/auth/login" -H "Content-Type: application/x-www-form-urlencoded" -d "username=admin&password=admin123"
```

**Items**
```python
import requests
headers = {"Authorization": "Bearer <TOKEN>"}
data = {
  "sku": "NEW-SKU",
  "name": "New Item",
  "industry_name": "retail",
  "quantity": 100,
  "attributes": {"brand": "Acme", "category": "General"}
}
requests.post("http://localhost:8000/items", json=data, headers=headers)
```

## Adding a New Industry
To onboard a new industry, NO CODE CHANGES ARE NEEDED. Simply create a new configuration via the API:
```bash
curl -X POST "http://localhost:8000/industries" -H "Authorization: Bearer <TOKEN>" -H "Content-Type: application/json" -d '{
  "name": "food_service",
  "display_name": "Food Service",
  "required_fields": ["sku", "name", "expiry_date", "temperature_zone"],
  "track_expiry": true,
  "ai_features": ["demand_forecast", "expiry_risk"]
}'
```

## AI Components

1. **Demand Forecast:** LinearRegression predicting future sales based on historical data.
2. **Intelligent Reorder:** Uses demand forecast + threshold to recommend reordering quantities.
3. **Location Optimization:** Suggests transferring stock between locations to balance inventory.
4. **Anomaly Detection:** IsolationForest to detect unusual stock changes or potential fraud.
5. **Expiry Risk:** Rule-based scoring to flag items nearing expiration.
6. **Dynamic Config Suggestions:** Meta-AI that analyzes sample transactions and recommends industry config.
7. **NLP Query Interface:** Converts plain-language queries into API filters.

## Role Permission Matrix

| Role | View Items | Transact | Create/Update Items | Approve Transactions | Manage Users/Industries |
|---|---|---|---|---|---|
| Admin | ✅ | ✅ | ✅ | ✅ | ✅ |
| Manager | ✅ | ✅ | ✅ | ✅ | ❌ |
| Staff | ✅ | ✅ | ❌ | ❌ | ❌ |

## Workflow Steps per Industry

| Industry | Steps | Note |
|---|---|---|
| Retail | receive → store → sell | |
| Healthcare | receive → quarantine → dispense | Quarantine step requires quarantine location |
| Manufacturing | receive → assemble → produce | |
| IT Assets | receive → provision → assign | |

## Challenges and Mitigations

| Challenge | Mitigation |
|---|---|
| Schema Rigidity | Used JSON columns for attributes, letting configuration dictate fields. |
| Workflow Differences | Configured ordered workflow steps as data strings validated at runtime. |
| Unpredictable Demand | Integrated LinearRegression models per item to adapt to usage patterns. |

## Real-world System Comparisons

- **Odoo / SAP:** Highly capable but require deep, expensive customization per industry. Our system dynamically adapts via simple configuration JSONs.
- **Oracle NetSuite:** Powerful financial focus, but inventory rules are often rigid. Our system puts flexible, multi-industry workflows first.

## Future Improvements
- **NLP Enhancement:** Upgrade rule-based NLP to use an LLM for more complex intent parsing.
- **Larger ML Models:** Use advanced time-series models (e.g., Prophet, LSTM) for seasonality detection.
- **UI Dashboard:** Complete the frontend dashboard for intuitive visualization of AI insights.
