"""
Item ORM model.
Uses a JSON 'attributes' column for dynamic per-industry fields.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, JSON, ForeignKey, DateTime, Boolean
from sqlalchemy.orm import relationship
from app.database import Base


class Item(Base):
    __tablename__ = "items"

    id = Column(Integer, primary_key=True, autoincrement=True)
    sku = Column(String(100), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    category = Column(String(100), nullable=True)
    industry_id = Column(Integer, ForeignKey("industry_profiles.id"), nullable=False)
    location_id = Column(Integer, ForeignKey("locations.id"), nullable=True)
    quantity = Column(Integer, nullable=False, default=0)
    attributes = Column(JSON, nullable=True, default=dict)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    industry = relationship("IndustryProfile", lazy="selectin")
    location = relationship("Location", lazy="selectin")
    transactions = relationship("Transaction", back_populates="item", lazy="selectin")

    def __repr__(self) -> str:
        return f"<Item(sku='{self.sku}', name='{self.name}')>"
