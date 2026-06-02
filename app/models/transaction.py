"""
Transaction ORM model.
Records every inventory change (IN / OUT / ADJUST).
"""

import enum
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Enum, Text, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from app.database import Base


class TransactionType(str, enum.Enum):
    IN = "IN"
    OUT = "OUT"
    ADJUST = "ADJUST"

class TransactionStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"


class Transaction(Base):
    __tablename__ = "transactions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    item_id = Column(Integer, ForeignKey("items.id"), nullable=False)
    location_id = Column(Integer, ForeignKey("locations.id"), nullable=True)
    change = Column(Integer, nullable=False)
    transaction_type = Column(Enum(TransactionType), nullable=False)
    workflow_step = Column(String(100), nullable=True)
    reason = Column(Text, nullable=True)
    status = Column(Enum(TransactionStatus), nullable=False, default=TransactionStatus.approved)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    # Relationships
    item = relationship("Item", back_populates="transactions", lazy="selectin")
    location = relationship("Location", lazy="selectin")
    user = relationship("User", lazy="selectin")

    def __repr__(self) -> str:
        return f"<Transaction(item_id={self.item_id}, type={self.transaction_type}, change={self.change})>"
