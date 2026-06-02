"""
Tests for Workflow validation.
"""
import pytest
from app.services.workflow_service import validate_workflow_step
from app.models.industry_profile import IndustryProfile
from app.models.location import Location
from fastapi import HTTPException

def test_workflow_valid_step():
    profile = IndustryProfile(name="retail", workflow_steps=["receive", "store", "sell"])
    
    # Valid first step
    validate_workflow_step(profile, None, "receive")
    
    # Valid next step
    validate_workflow_step(profile, "receive", "store")

def test_workflow_invalid_step():
    profile = IndustryProfile(name="retail", workflow_steps=["receive", "store", "sell"])
    
    # Skip a step
    with pytest.raises(HTTPException) as exc:
        validate_workflow_step(profile, "receive", "sell")
    assert exc.value.status_code == 400
    assert "Expected: store" in exc.value.detail

def test_healthcare_quarantine_rule():
    profile = IndustryProfile(name="healthcare", workflow_steps=["receive", "quarantine", "dispense"])
    loc_normal = Location(name="Bin 1", is_quarantine=False)
    loc_quarantine = Location(name="Iso Zone", is_quarantine=True)
    
    # Enters quarantine with normal location -> should fail
    with pytest.raises(HTTPException) as exc:
        validate_workflow_step(profile, "receive", "quarantine", loc_normal)
    assert exc.value.status_code == 400
    
    # Enters quarantine with quarantine location -> should pass
    validate_workflow_step(profile, "receive", "quarantine", loc_quarantine)
