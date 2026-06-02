"""
Expiry & Waste Reduction Risk Scoring.
Evaluates the risk of an item expiring before it is fully consumed.
"""

from datetime import datetime, timezone, date


def assess_expiry_risk(
    expiry_date_str: str,
    avg_daily_consumption: float,
    current_qty: int = 0
) -> dict:
    """
    Calculate expiry risk for a perishable / date-sensitive item.
    
    Args:
        expiry_date_str: ISO-format expiry date string (YYYY-MM-DD).
        avg_daily_consumption: Average units consumed per day (last 14 days).
        current_qty: Current stock level.
        
    Returns:
        dict: Containing risk_level, days_until_expiry, estimated_consumption_days,
              risk_score, suggested_action, and expiry_date.
    """
    from app.core.expiry_utils import parse_date_robust
    expiry_date = parse_date_robust(expiry_date_str)
    if not expiry_date:
        return {
            "risk_level": "low",
            "days_until_expiry": 365,
            "estimated_consumption_days": 0.0,
            "risk_score": 365.0,
            "suggested_action": "Invalid or missing expiry date. Please update the item record.",
            "expiry_date": date.today()
        }

    today = datetime.now(timezone.utc).date()
    days_until_expiry = (expiry_date - today).days

    # Clamp days_until_expiry to avoid negative date range errors
    days_until_expiry = max(0, days_until_expiry)

    # Denominator must be at least 1.0 or avg_daily_consumption
    avg_daily_consumption = max(0.0, avg_daily_consumption)
    consumption_days_left = float(current_qty / max(avg_daily_consumption, 1.0))

    risk_score = float(days_until_expiry - consumption_days_left)

    # Scoring levels:
    #   risk_score < 0   → CRITICAL
    #   risk_score 0-7   → HIGH
    #   risk_score 7-30  → MEDIUM
    #   risk_score 30+   → LOW
    if risk_score < 0:
        risk_level = "critical"
        suggested_action = "Redistribute stock immediately or mark for disposal"
    elif 0 <= risk_score <= 7:
        risk_level = "high"
        suggested_action = "Prioritize usage — move to high-demand location"
    elif 7 < risk_score <= 30:
        risk_level = "medium"
        suggested_action = "Reduce reorder volume for next cycle"
    else:
        risk_level = "low"
        suggested_action = "Monitor — no action needed"

    # If already physically expired
    if days_until_expiry <= 0:
        risk_level = "critical"
        suggested_action = "Redistribute stock immediately or mark for disposal"

    return {
        "risk_level": risk_level,
        "days_until_expiry": days_until_expiry,
        "estimated_consumption_days": round(consumption_days_left, 1),
        "risk_score": round(risk_score, 1),
        "suggested_action": suggested_action,
        "expiry_date": expiry_date
    }
