# 📋 Changelog & Iteration History

> This document tracks all changes, iterations, and decisions made throughout the project lifecycle.
> Use this to look back at possible mistakes, design pivots, and lessons learned.

---

## v1.0.0 — Initial Release (2026-05-14)

### 🏗️ Project Scaffolding
- **Decision**: Chose FastAPI over Flask/Django for async support and auto-generated OpenAPI docs.
- **Decision**: Used async SQLAlchemy (`AsyncSession`) for non-blocking DB operations compatible with FastAPI's async endpoints.
- **Decision**: Used MySQL as primary database, SQLite for test isolation (no external dependency needed for CI).

### 📦 Dependencies Established
- `requirements.txt` created with pinned versions for reproducibility.
- Key stack: FastAPI 0.111.0, SQLAlchemy 2.0.30, scikit-learn 1.5.0, python-jose 3.3.0.
- **Note**: `aiomysql` for async MySQL; `aiosqlite` for async SQLite in tests.

### 🗄️ Database Models Created
- **5 tables**: `industry_profiles`, `items`, `transactions`, `users`, `audit_logs`
- **Design Decision**: Used JSON column for `items.attributes` instead of per-industry columns.
  - **Rationale**: Allows adding new industries without schema migrations.
  - **Trade-off**: JSON columns can't be indexed/queried as efficiently as native columns in MySQL. Acceptable for this use case since filtering is primarily by SKU, industry, and category (all native columns).
- **Design Decision**: Used `Enum` for `transaction_type` (IN/OUT/ADJUST) and `user.role` (admin/manager/staff).
  - **Risk**: Enums in MySQL require migrations to add new values. If more types are needed, consider switching to a string column with application-level validation.
- **Design Decision**: Soft-delete on items (`is_deleted` flag) instead of hard delete.
  - **Rationale**: Preserves referential integrity with transactions and audit trail.

### 🔐 Authentication & Authorization
- JWT-based auth using `python-jose` + `passlib[bcrypt]`.
- Role hierarchy: `admin > manager > staff`.
- **Implementation Note**: `require_role()` is a dependency factory that returns a FastAPI dependency — this pattern allows composable role checks.
- **Auto-seeding**: First admin user is created on startup from env vars if not present.
- **Potential Mistake to Watch**: The `OAuth2PasswordRequestForm` uses form data, not JSON. Clients must send `username` and `password` as form fields, not JSON body.

### 🤖 AI/ML Layer
- **Demand Forecast**: `LinearRegression` on daily OUT transaction sums.
  - **Limitation**: Linear regression assumes a constant trend. Real-world demand is often seasonal/cyclical. This is a baseline — future versions should consider ARIMA or Prophet.
  - **Edge Case Handled**: If fewer than 2 data points, returns the average as prediction.
  - **Edge Case Handled**: Negative predictions are clamped to 0 (demand can't be negative).
- **Anomaly Detection**: `IsolationForest` with contamination=0.1.
  - **Limitation**: Requires at least 5 transaction records. Returns "insufficient data" otherwise.
  - **Design Decision**: Only analyses the most recent transaction for anomaly flag, but trains on all available data.
- **Expiry Risk**: Rule-based scoring (not ML).
  - **Thresholds**: high = ≤7 days or coverage < 1.0; medium = ≤30 days or coverage < 3.0; low = everything else.
  - **Only available** when `industry.track_expiry == True`.

### 🛣️ API Endpoints
- **Auth**: `/auth/login`, `/auth/register`, `/auth/me`
- **Items**: Full CRUD with industry validation on create/update
- **Transactions**: Record IN/OUT/ADJUST with automatic quantity updates
- **Industries**: CRUD for industry profiles (admin only)
- **AI**: Forecast, reorder, anomaly, expiry-risk, dashboard
- **Reports**: Stock report, low-stock, audit logs
- **Design Decision**: AI endpoints use SKU (not item ID) in URL paths for readability.

### 🧪 Testing
- Pytest + httpx async client with SQLite in-memory database.
- **Coverage Areas**: Item CRUD, transactions, auth/roles, AI endpoints, industry config.
- **Design Decision**: Used `pytest-asyncio` with `autouse=True` fixture to create/drop tables per test for isolation.
- **Known Consideration**: SQLite has different JSON handling than MySQL. Tests validate logic, but production behavior with MySQL JSON functions may differ slightly.

### 🐳 Containerization
- `Dockerfile`: Python 3.11-slim base, multi-stage dependency install.
- `docker-compose.yml`: MySQL 8.0 + FastAPI app with health checks.
- **Startup sequence**: Wait for DB → Alembic migrate → Seed data → Start server.

### 📝 Alembic Migrations
- `001_initial`: Creates all 5 tables with foreign keys and indexes.
- `002_seed_profiles`: Inserts the 3 default industry profiles.
- **Note**: The app's `lifespan` event also calls `create_all` and seeds profiles. This provides redundancy — Alembic for production, `create_all` for development convenience.

### ⚠️ Known Limitations / Future Fixes
1. **No pagination on reports**: Stock and low-stock reports return all items. Should add pagination for large datasets.
2. **No rate limiting**: API is unprotected against abuse. Add rate limiting middleware in production.
3. **Audit middleware reads body**: The `AuditLogMiddleware` attempts to read the request body. This works but may have issues with streaming uploads. Consider using a different approach for large payloads.
4. **ML models are stateless**: Models are retrained on every request. For production, consider training models periodically and caching them.
5. **No email/notification system**: Reorder recommendations require manual checking. Should add push notifications.

---

## Template for Future Iterations

```markdown
## vX.Y.Z — [Title] (YYYY-MM-DD)

### What Changed
- [Description of changes]

### Why
- [Rationale for the change]

### Mistakes Found
- [Any bugs or design issues discovered]

### Lessons Learned
- [What we learned from this iteration]
```
