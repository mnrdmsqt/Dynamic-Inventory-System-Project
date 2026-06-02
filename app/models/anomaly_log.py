"""
AnomalyLog ORM model.
Stores detected anomaly logs for history tracking and resolution.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, Text, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from app.database import Base


class AnomalyLog(Base):
    __tablename__ = "anomaly_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    item_id = Column(Integer, ForeignKey("items.id"), nullable=False)
    anomaly_type = Column(String(255), nullable=True)
    severity = Column(String(50), nullable=False)
    score = Column(Float, nullable=False)
    location_id = Column(Integer, ForeignKey("locations.id"), nullable=True)
    message = Column(Text, nullable=True)
    suggested_action = Column(Text, nullable=True)
    is_resolved = Column(Boolean, default=False, nullable=False)
    detected_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    resolved_at = Column(DateTime, nullable=True)

    # Relationships
    item = relationship("Item", lazy="selectin")
    location = relationship("Location", lazy="selectin")

    def __repr__(self) -> str:
        return f"<AnomalyLog(item_id={self.item_id}, type={self.anomaly_type}, severity={self.severity})>"
