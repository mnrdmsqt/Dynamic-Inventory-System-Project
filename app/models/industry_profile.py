"""
IndustryProfile ORM model.
Defines the configuration for each industry — fields, AI features, thresholds, workflows.
"""

from sqlalchemy import Column, Integer, String, Boolean, JSON
from app.database import Base


class IndustryProfile(Base):
    __tablename__ = "industry_profiles"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), unique=True, nullable=False, index=True)
    display_name = Column(String(100), nullable=True)
    required_fields = Column(JSON, nullable=False, default=list)
    optional_fields = Column(JSON, nullable=False, default=list)
    track_expiry = Column(Boolean, nullable=False, default=False)
    expiry_warning_days = Column(Integer, nullable=True)
    reorder_threshold = Column(Integer, nullable=False, default=20)
    forecast_days = Column(Integer, nullable=False, default=7)
    ai_features = Column(JSON, nullable=False, default=list)
    workflow_steps = Column(JSON, nullable=False, default=list)
    requires_approval = Column(Boolean, nullable=False, default=False)
    role_labels = Column(JSON, nullable=False, default=dict)

    def __repr__(self) -> str:
        return f"<IndustryProfile(name='{self.name}')>"
