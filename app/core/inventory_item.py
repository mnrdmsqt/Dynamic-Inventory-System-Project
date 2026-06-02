"""
Core Inventory Item module.
Used as in-memory model mirroring the persistent entities.
"""

from datetime import datetime


class InventoryItem:
    def __init__(self, sku: str, name: str, quantity: int, **attributes):
        self.sku = sku
        self.name = name
        self.quantity = quantity
        self.attributes = attributes   # dynamic — no hardcoded fields
        self.history = []

    def update_stock(self, qty_change: int):
        self.quantity += qty_change
        self.history.append({"date": datetime.today(), "change": qty_change})
