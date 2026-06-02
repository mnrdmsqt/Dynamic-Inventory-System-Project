"""
Workflow validation service.
Enforces industry-specific step progression and location rules.
"""

from fastapi import HTTPException, status
from app.models.industry_profile import IndustryProfile
from app.models.location import Location


def validate_workflow_step(
    profile: IndustryProfile,
    current_step: str,
    submitted_step: str,
    location: Location = None,
    item_quantity: int = 0
) -> None:
    """
    Validates that submitted_step is the correct next step in the profile.workflow_steps array.
    """
    steps = profile.workflow_steps or []
    if not steps:
        # If no workflow defined, allow any or None
        return

    if not submitted_step:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Transaction must include a workflow_step."
        )

    # 1. First step (e.g. "receive") is always allowed to add/restart workflow
    if submitted_step == steps[0]:
        return

    # 2. Final step (e.g. "dispense" / "sell") is allowed if there is existing stock
    if submitted_step == steps[-1] and item_quantity > 0:
        return

    # 3. Allow staying in the same step (e.g. repeating a step)
    if current_step == submitted_step:
        return

    if current_step is None:
        expected_next = steps[0]
    else:
        try:
            current_idx = steps.index(current_step)
            if current_idx + 1 < len(steps):
                expected_next = steps[current_idx + 1]
            else:
                expected_next = steps[-1]
        except ValueError:
            expected_next = steps[0]

    if submitted_step != expected_next:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid workflow step. Expected: {expected_next}, got: {submitted_step}"
        )

    # Healthcare quarantine rule
    if profile.name == "healthcare" and submitted_step == "quarantine":
        if location is None or not location.is_quarantine:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Healthcare items in quarantine step must be assigned to a quarantine location."
            )
