"""Seed industry profiles

Revision ID: 002_seed_profiles
Revises: 001_initial
Create Date: 2024-01-01 00:00:01.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import json

# revision identifiers, used by Alembic.
revision: str = "002_seed_profiles"
down_revision: Union[str, None] = "001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Table reference for bulk insert
industry_profiles = sa.table(
    "industry_profiles",
    sa.column("name", sa.String),
    sa.column("fields", sa.JSON),
    sa.column("track_expiry", sa.Boolean),
    sa.column("ai_features", sa.JSON),
    sa.column("reorder_threshold", sa.Integer),
    sa.column("forecast_days", sa.Integer),
)


def upgrade() -> None:
    op.bulk_insert(
        industry_profiles,
        [
            {
                "name": "retail",
                "fields": json.dumps(["sku", "name", "category", "brand", "size", "color"]),
                "track_expiry": False,
                "ai_features": json.dumps(["demand_forecast", "reorder"]),
                "reorder_threshold": 20,
                "forecast_days": 7,
            },
            {
                "name": "healthcare",
                "fields": json.dumps(["sku", "name", "batch_no", "expiry_date", "lot"]),
                "track_expiry": True,
                "ai_features": json.dumps(["demand_forecast", "expiry_risk", "anomaly_detection"]),
                "reorder_threshold": 50,
                "forecast_days": 14,
            },
            {
                "name": "manufacturing",
                "fields": json.dumps(["sku", "name", "bom", "supplier", "raw_material_type"]),
                "track_expiry": False,
                "ai_features": json.dumps(["material_forecast", "anomaly_detection"]),
                "reorder_threshold": 100,
                "forecast_days": 30,
            },
        ],
    )


def downgrade() -> None:
    op.execute("DELETE FROM industry_profiles WHERE name IN ('retail', 'healthcare', 'manufacturing')")
