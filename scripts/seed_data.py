"""
Seed script for multi-industry inventory system.
"""

import asyncio
import random
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import AsyncSessionLocal, engine, Base
from app.models.industry_profile import IndustryProfile
from app.models.location import Location, LocationType
from app.models.item import Item
from app.models.transaction import Transaction, TransactionType, TransactionStatus
from app.models.user import User, UserRole
from app.services.auth_service import hash_password
from app.core.inventory_item import InventoryItem
from app.core.inventory_system import InventorySystem

INDUSTRY_PROFILES = {
  "retail": {
    "display_name": "Retail",
    "required_fields": ["sku", "name", "category", "brand"],
    "optional_fields": ["size", "color", "price"],
    "track_expiry": False,
    "reorder_threshold": 20,
    "forecast_days": 7,
    "ai_features": ["demand_forecast", "reorder", "anomaly_detection"],
    "workflow_steps": ["receive", "store", "sell"],
    "requires_approval": False,
    "role_labels": {"staff": "Store Clerk", "manager": "Store Manager", "admin": "Admin"}
  },
  "healthcare": {
    "display_name": "Healthcare",
    "required_fields": ["sku", "name", "batch_no", "expiry_date", "lot"],
    "optional_fields": ["manufacturer"],
    "track_expiry": True,
    "expiry_warning_days": 30,
    "reorder_threshold": 50,
    "forecast_days": 14,
    "ai_features": ["demand_forecast", "expiry_risk", "anomaly_detection"],
    "workflow_steps": ["receive", "quarantine", "dispense"],
    "requires_approval": True,
    "role_labels": {"staff": "Pharmacist", "manager": "Head Pharmacist", "admin": "Admin"}
  },
  "manufacturing": {
    "display_name": "Manufacturing",
    "required_fields": ["sku", "name", "bom", "supplier", "raw_material_type"],
    "optional_fields": ["production_stage"],
    "track_expiry": False,
    "reorder_threshold": 100,
    "forecast_days": 30,
    "ai_features": ["material_forecast", "anomaly_detection"],
    "workflow_steps": ["receive", "assemble", "produce"],
    "requires_approval": True,
    "role_labels": {"staff": "Floor Operator", "manager": "Production Manager", "admin": "Admin"}
  },
  "it_assets": {
    "display_name": "IT Assets",
    "required_fields": ["sku", "name", "serial_no", "warranty_expiry"],
    "optional_fields": ["assigned_to", "department"],
    "track_expiry": True,
    "expiry_warning_days": 90,
    "reorder_threshold": 5,
    "forecast_days": 90,
    "ai_features": ["demand_forecast", "expiry_risk"],
    "workflow_steps": ["receive", "provision", "assign"],
    "requires_approval": True,
    "role_labels": {"staff": "IT Technician", "manager": "IT Manager", "admin": "Admin"}
  }
}

async def seed_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as db:
        # Seed Admin
        admin = User(username="admin", hashed_password=hash_password("admin123"), role=UserRole.admin, display_role="Admin")
        db.add(admin)
        
        profiles = {}
        for name, data in INDUSTRY_PROFILES.items():
            profile = IndustryProfile(name=name, **data)
            db.add(profile)
            profiles[name] = profile
        
        await db.flush()

        locations = {}
        for name, profile in profiles.items():
            loc = Location(name=f"{profile.display_name} Main Warehouse", type=LocationType.warehouse, industry_id=profile.id)
            db.add(loc)
            locations[name] = [loc]
            if name == "healthcare":
                quar_loc = Location(name="Quarantine Zone", type=LocationType.zone, industry_id=profile.id, is_quarantine=True)
                db.add(quar_loc)
                locations[name].append(quar_loc)
        
        await db.flush()

        items_to_create = [
            ("retail", "SKU1001", "Wireless Mouse", 50, "Electronics", {"brand": "Generic", "color": "Black"}),
            ("healthcare", "SKU2001", "Paracetamol 500mg", 200, "Medication", {"batch_no": "B001", "expiry_date": "2026-12-01", "lot": "L1"}),
            ("manufacturing", "SKU3001", "Steel Rod", 500, "Raw Material", {"bom": "BOM-101", "supplier": "SteelCo", "raw_material_type": "Steel"}),
            ("it_assets", "SKU4001", "Laptop Dell XPS", 15, "Hardware", {"serial_no": "SN-XPS-001", "warranty_expiry": "2027-01-01"}),
        ]
        
        system = InventorySystem()
        
        for ind_name, sku, name, qty, cat, attrs in items_to_create:
            core_item = InventoryItem(sku, name, qty, **attrs)
            system.add_item(core_item)
            
            db_item = Item(
                sku=sku,
                name=name,
                category=cat,
                industry_id=profiles[ind_name].id,
                location_id=locations[ind_name][0].id,
                quantity=qty,
                attributes=attrs
            )
            db.add(db_item)
            await db.flush()
            
            # Simulate 10 days of sales in core system and DB
            for i in range(10):
                sale_qty = random.randint(1, 5)
                if sale_qty > db_item.quantity:
                    sale_qty = db_item.quantity
                    
                if sale_qty > 0:
                    system.record_sale(sku, sale_qty)
                    db_item.quantity -= sale_qty
                    
                    txn = Transaction(
                        item_id=db_item.id,
                        change=-sale_qty,
                        transaction_type=TransactionType.OUT,
                        status=TransactionStatus.approved,
                        user_id=admin.id,
                        timestamp=datetime.now(timezone.utc) - timedelta(days=10-i)
                    )
                    db.add(txn)

        await db.commit()
        
        print("CURRENT STOCK")
        for report in system.get_stock_report():
            print(report)
            
        print("AI ANALYSIS")
        for sku, item in system.items.items():
            sales = [-t["change"] for t in item.history if t["change"] < 0]
            if not sales:
                continue
            avg = sum(sales) / len(sales)
            predicted = avg * 7
            print(f"Predicted demand for {sku}: {predicted:.2f} over next 7 days")

if __name__ == "__main__":
    asyncio.run(seed_db())
