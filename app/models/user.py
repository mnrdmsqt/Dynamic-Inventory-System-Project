"""
User ORM model with role-based access control.
"""

import enum
from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Enum, ForeignKey, DateTime
from app.database import Base


class UserRole(str, enum.Enum):
    admin = "admin"
    manager = "manager"
    staff = "staff"
    store_clerk = "store_clerk"
    warehouse_staff = "warehouse_staff"
    pharmacist = "pharmacist"


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(100), unique=True, nullable=False, index=True)
    email = Column(String(255), nullable=True)
    full_name = Column(String(255), nullable=True)
    hashed_password = Column(String(255), nullable=False)
    role = Column(Enum(UserRole), nullable=False, default=UserRole.staff)
    industry_id = Column(Integer, ForeignKey("industry_profiles.id"), nullable=True)
    display_role = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    from sqlalchemy.orm import relationship
    industry = relationship("IndustryProfile", lazy="joined")

    @property
    def industry_name(self) -> str | None:
        return self.industry.name if self.industry else None

    def __repr__(self) -> str:
        return f"<User(username='{self.username}', role='{self.role}')>"
