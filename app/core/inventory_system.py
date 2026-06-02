"""
Core Inventory System module.
"""

class InventorySystem:
    def __init__(self, config=None):
        self.config = config or {}
        self.items = {}

    def add_item(self, item):
        self.items[item.sku] = item

    def record_sale(self, sku, quantity_sold):
        if sku in self.items:
            # For sales, quantity_sold should typically be passed as a positive number and subtracted,
            # but to be safe we handle it assuming it might be subtracted.
            # Assuming record_sale implies an OUT transaction, we change by -quantity_sold
            # unless quantity_sold is already negative.
            change = -abs(quantity_sold)
            self.items[sku].update_stock(change)
        else:
            raise ValueError(f"Item {sku} not found")

    def get_stock_report(self):
        report = []
        for sku, item in self.items.items():
            report.append({
                "sku": sku,
                "name": item.name,
                "quantity": item.quantity,
                "attributes": item.attributes
            })
        return report
