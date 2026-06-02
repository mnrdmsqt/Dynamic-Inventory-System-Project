"""
Location ORM model.
"""

import enum
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Enum, Boolean, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from app.database import Base

class LocationType(str, enum.Enum):
    zone = "zone"
    bin = "bin"
    warehouse = "warehouse"

class Location(Base):
    __tablename__ = "locations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    type = Column(Enum(LocationType), nullable=False)
    industry_id = Column(Integer, ForeignKey("industry_profiles.id"), nullable=False)
    is_quarantine = Column(Boolean, nullable=False, default=False)
    capacity = Column(Integer, nullable=True)
    address = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    industry = relationship("IndustryProfile", lazy="selectin")

    def __repr__(self) -> str:
        return f"<Location(name='{self.name}', type='{self.type}')>"
