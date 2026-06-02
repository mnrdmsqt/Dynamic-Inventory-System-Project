"""
Seed script to inject anomalous transactions for testing the AI Anomaly Detection feature.
"""

import asyncio
from datetime import datetime, timedelta, timezone
from sqlalchemy import select

from app.database import AsyncSessionLocal
from app.models.item import Item
from app.models.transaction import Transaction, TransactionType
from app.services.ai_service import get_anomaly_report


async def inject_anomalies():
    print("Connecting to the database...")
    async with AsyncSessionLocal() as session:
        # Find an item to target (preferably one in healthcare where anomaly detection is enabled)
        from app.models.industry_profile import IndustryProfile
        stmt = select(Item).join(IndustryProfile).where(Item.is_active == True, IndustryProfile.name == "healthcare").limit(1)
        result = await session.execute(stmt)
        item = result.scalar_one_or_none()
        
        if not item:
            print("ERROR: No active items found in the database. Please run seed_data.py first.")
            return

        print(f"Targeting Item: {item.name} (SKU: {item.sku}) in Industry ID: {item.industry_id}")
        
        # Clear out existing transactions for this item to have a clean, predictable state for the IsolationForest
        print("Clearing out existing transactions for target item to establish baseline...")
        clear_stmt = select(Transaction).where(Transaction.item_id == item.id)
        clear_res = await session.execute(clear_stmt)
        for t in clear_res.scalars().all():
            await session.delete(t)
        await session.commit()

        now = datetime.now(timezone.utc)

        # 1. Establish a normal history baseline (need at least 6 normal transactions first)
        print("Injecting normal transaction baseline...")
        for i in range(6):
            txn = Transaction(
                item_id=item.id,
                location_id=item.location_id,
                change=-10, # Normal outbound transactions of size 10
                transaction_type=TransactionType.OUT,
                reason="Normal Customer Sale",
                status="approved",
                user_id=1,
                timestamp=now - timedelta(days=7 - i)
            )
            session.add(txn)
        await session.commit()
        
        # Test Anomaly Type 1: Unusual Stock Loss (large negative OUT)
        print("\n--- Injecting Anomaly Type 1: Unusual Stock Loss ---")
        large_loss = Transaction(
            item_id=item.id,
            location_id=item.location_id,
            change=-85, # Large OUT transaction (> 50 units)
            transaction_type=TransactionType.OUT,
            reason="Unexplained Warehouse Variance / Possible Damage",
            status="approved",
            user_id=1,
            timestamp=now - timedelta(minutes=45)
        )
        session.add(large_loss)
        await session.commit()
        
        # Run report
        report = await get_anomaly_report(item.sku, session)
        print(f"Is Anomaly: {report.is_anomaly}")
        print(f"Type: {report.anomaly_type}")
        print(f"Severity: {report.severity}")
        print(f"Score: {report.score}")
        print(f"Message: {report.message}")
        
        # Clear/Restore baseline
        print("Restoring baseline...")
        await session.delete(large_loss)
        await session.commit()

        # Test Anomaly Type 2: Abnormal Adjustment (ADJUST > 50% of current stock)
        print("\n--- Injecting Anomaly Type 2: Abnormal Adjustment ---")
        # Current stock is usually around item.quantity. We adjust by > 50% of it.
        adjust_val = int(item.quantity * 0.75) if item.quantity > 10 else 40
        abnormal_adjust = Transaction(
            item_id=item.id,
            location_id=item.location_id,
            change=adjust_val,
            transaction_type=TransactionType.ADJUST,
            reason="System Calibration Adjustment",
            status="approved",
            user_id=1,
            timestamp=now - timedelta(minutes=30)
        )
        session.add(abnormal_adjust)
        await session.commit()
        
        report = await get_anomaly_report(item.sku, session)
        print(f"Is Anomaly: {report.is_anomaly}")
        print(f"Type: {report.anomaly_type}")
        print(f"Severity: {report.severity}")
        print(f"Message: {report.message}")
        
        await session.delete(abnormal_adjust)
        await session.commit()

        # Test Anomaly Type 3: Possible Fraud (multiple adjustments within 1 hour)
        print("\n--- Injecting Anomaly Type 3: Possible Fraud ---")
        fraud1 = Transaction(
            item_id=item.id,
            location_id=item.location_id,
            change=5,
            transaction_type=TransactionType.ADJUST,
            reason="Manual count adjustment",
            status="approved",
            user_id=1,
            timestamp=now - timedelta(minutes=20)
        )
        fraud2 = Transaction(
            item_id=item.id,
            location_id=item.location_id,
            change=-8,
            transaction_type=TransactionType.ADJUST,
            reason="Clerical error adjustment",
            status="approved",
            user_id=1,
            timestamp=now - timedelta(minutes=5)
        )
        session.add(fraud1)
        session.add(fraud2)
        await session.commit()
        
        report = await get_anomaly_report(item.sku, session)
        print(f"Is Anomaly: {report.is_anomaly}")
        print(f"Type: {report.anomaly_type}")
        print(f"Severity: {report.severity}")
        print(f"Message: {report.message}")
        print(f"Suggested Action: {report.suggested_action}")

        print("\nAnomaly Injection Simulation Completed successfully!")


if __name__ == "__main__":
    asyncio.run(inject_anomalies())
