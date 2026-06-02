"""
Anomaly & Fraud Detection using Scikit-Learn IsolationForest.
Tracks recent transaction patterns for an item to flag potential fraud, stock loss, or adjustments.
"""

import numpy as np
from datetime import datetime, timezone, timedelta
from sklearn.ensemble import IsolationForest


def detect_transaction_anomaly(transactions: list, current_stock: int, sku: str, location_name: str = None) -> dict:
    """
    Runs anomaly detection on an item's transactions.
    
    Args:
        transactions: List of SQLAlchemy Transaction models for this item, sorted by timestamp ASC.
        current_stock: Current quantity of the item in stock.
        sku: SKU of the item.
        location_name: Location name.
        
    Returns:
        dict: Dict containing AnomalyDetectionResponse fields.
    """
    now = datetime.now(timezone.utc)
    
    # 1. Check data points requirement (fewer than 5 transactions total)
    if not transactions or len(transactions) < 5:
        return {
            "sku": sku,
            "is_anomaly": False,
            "anomaly_type": None,
            "severity": "insufficient_data",
            "score": 0.0,
            "affected_sku": sku,
            "affected_location": location_name,
            "timestamp_detected": now,
            "message": "Insufficient transaction data for anomaly detection (need ≥ 5 records).",
            "suggested_action": "Record more inventory transactions to enable AI anomaly detection."
        }

    # 2. Extract last 30 transaction changes for IsolationForest
    recent_txns = transactions[-30:]
    changes = [t.change for t in recent_txns]
    
    data = np.array(changes, dtype=float).reshape(-1, 1)
    
    model = IsolationForest(
        contamination=0.1,
        random_state=42
    )
    model.fit(data)
    
    # Score the most recent transaction
    latest_val = data[-1].reshape(1, -1)
    score = float(model.decision_function(latest_val)[0])
    
    # Severity classification:
    #   IsolationForest score < -0.3: HIGH
    #   score -0.3 to -0.1: MEDIUM
    #   score > -0.1: LOW or clean
    is_anomaly = score < -0.1
    
    if score < -0.3:
        severity = "high"
    elif score < -0.1:
        severity = "medium"
    else:
        severity = "clean"
        is_anomaly = False

    # 3. Label anomaly types
    latest_txn = recent_txns[-1]
    latest_type = latest_txn.transaction_type
    latest_change = latest_txn.change
    
    anomaly_type = None
    suggested_action = "No action needed. Transaction is within normal parameters."
    message = f"Transaction is normal (IsolationForest score: {score:.3f})."

    if is_anomaly:
        # Check rule 4: possible_fraud (multiple adjustments within 1 hour)
        recent_adjusts_1h = [
            t for t in recent_txns
            if t.transaction_type == "ADJUST"
            and (now - (t.timestamp.replace(tzinfo=timezone.utc) if t.timestamp.tzinfo is None else t.timestamp)) <= timedelta(hours=1)
        ]
        
        if len(recent_adjusts_1h) >= 2:
            anomaly_type = "possible_fraud"
            suggested_action = "Perform immediate physical stock audit and review user access logs."
            message = f"CRITICAL ALERT: Multiple manual stock adjustments ({len(recent_adjusts_1h)}) detected within 1 hour."
            severity = "high"
            
        # Check rule 3: abnormal_adjustment (ADJUST > 50% of current stock)
        elif latest_type == "ADJUST" and abs(latest_change) > 0.5 * max(1, current_stock):
            anomaly_type = "abnormal_adjustment"
            suggested_action = "Verify audit trails and request manager approval for this adjustment."
            message = f"WARNING: Adjustment of {latest_change} units exceeds 50% of current stock ({current_stock})."
            
        # Check rule 2: sudden_demand_spike (OUT quantity 3x above 7-day average)
        elif latest_type == "OUT":
            # calculate average OUT change over past 7 days (or last 10 transactions)
            past_outs = [abs(t.change) for t in recent_txns[:-1] if t.transaction_type == "OUT"]
            avg_out = sum(past_outs) / len(past_outs) if past_outs else 1.0
            
            if abs(latest_change) > 3 * avg_out:
                anomaly_type = "sudden_demand_spike"
                suggested_action = "Verify customer sales invoice to ensure correct entry."
                message = f"ALERT: Outgoing stock spike of {abs(latest_change)} units is 3x higher than average ({avg_out:.1f} units)."
                
            # Check rule 1: unusual_stock_loss (large negative OUT in short time)
            elif latest_change < -50:
                anomaly_type = "unusual_stock_loss"
                suggested_action = "Investigate potential inventory shrinkage, damage, or theft."
                message = f"ALERT: Unusual stock loss detected with a massive decrement of {abs(latest_change)} units."

        if not anomaly_type:
            # General anomaly catch-all
            anomaly_type = "unusual_transaction"
            suggested_action = "Inspect transaction details for data-entry errors."
            message = f"System flagged unusual transaction value of {latest_change} (IsolationForest score: {score:.3f})."

    return {
        "sku": sku,
        "is_anomaly": is_anomaly,
        "anomaly_type": anomaly_type,
        "severity": severity,
        "score": round(score, 4),
        "affected_sku": sku,
        "affected_location": location_name,
        "timestamp_detected": latest_txn.timestamp,
        "message": message,
        "suggested_action": suggested_action
    }
