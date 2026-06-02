"""
FastAPI application entry point.

Assembles routers, middleware, and startup events.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy import select

from app.config import get_settings
from app.database import engine, Base, AsyncSessionLocal
from app.middleware.audit_log import AuditLogMiddleware
from app.models.user import User, UserRole
from app.services.auth_service import hash_password

# Import all routers
from app.routers import auth, users, items, transactions, locations, industries, ai, reports, dashboard

settings = get_settings()


# ── Lifespan (startup / shutdown) ─────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create tables and seed initial data on startup."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

        # Check and add missing columns in users table, and update ENUM values
        def add_missing_columns(connection):
            from sqlalchemy import inspect, text
            inspector = inspect(connection)
            columns = [c['name'] for c in inspector.get_columns('users')]
            if 'email' not in columns:
                connection.exec_driver_sql("ALTER TABLE users ADD COLUMN email VARCHAR(255) NULL")
            if 'full_name' not in columns:
                connection.exec_driver_sql("ALTER TABLE users ADD COLUMN full_name VARCHAR(255) NULL")
            if 'display_role' not in columns:
                connection.exec_driver_sql("ALTER TABLE users ADD COLUMN display_role VARCHAR(100) NULL")

            # Expand the role ENUM to include all current UserRole values.
            # This is safe to run on every startup — MySQL ignores no-op ENUM changes.
            try:
                connection.exec_driver_sql(
                    "ALTER TABLE users MODIFY COLUMN `role` ENUM("
                    "'admin','manager','staff','store_clerk','warehouse_staff','pharmacist'"
                    ") NOT NULL DEFAULT 'staff'"
                )
            except Exception:
                pass  # If the column type is already correct, ignore

        await conn.run_sync(add_missing_columns)

    async with AsyncSessionLocal() as session:
        # Seed first admin if not exists
        result = await session.execute(
            select(User).where(User.username == settings.FIRST_ADMIN_USERNAME)
        )
        if not result.scalars().first():
            admin = User(
                username=settings.FIRST_ADMIN_USERNAME,
                hashed_password=hash_password(settings.FIRST_ADMIN_PASSWORD),
                role=UserRole.admin,
                display_role="Admin"
            )
            session.add(admin)
            await session.commit()

    yield

    # Shutdown: dispose engine
    await engine.dispose()


# ── Application ───────────────────────────────────────────

app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "An AI-Enabled Dynamic Inventory Management System for Multi-Industry Applications. "
        "Configuration-driven — add new industries without code changes."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Audit log middleware
app.add_middleware(AuditLogMiddleware)

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Register routers
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(items.router)
app.include_router(transactions.router)
app.include_router(locations.router)
app.include_router(industries.router)
app.include_router(ai.router)
app.include_router(reports.router)
app.include_router(dashboard.router, prefix="/dashboard")


# ── Global Exception Handler (always return JSON) ──────────

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Catch-all: return JSON instead of HTML so the frontend can parse errors."""
    import traceback
    traceback.print_exc()
    return JSONResponse(
        status_code=500,
        content={"detail": f"Internal Server Error: {str(exc)}"},
    )


@app.get("/", tags=["UI"])
async def read_index():
    """Serve the enhanced frontend dashboard."""
    with open("static/index.html", "r") as f:
        return HTMLResponse(content=f.read(), status_code=200)


@app.get("/health", tags=["Health"])
async def root():
    """Health-check endpoint."""
    return {
        "status": "healthy",
        "app": settings.APP_NAME,
        "version": "1.0.0",
        "docs": "/docs",
    }
