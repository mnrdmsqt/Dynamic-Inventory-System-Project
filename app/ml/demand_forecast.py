"""
Demand Forecasting using Scikit-Learn LinearRegression.
Takes historical daily sales quantities and predicts demand for the next N days.
Supports seasonal pattern matching (day of week, week of month) and falls back
gracefully under sparse data conditions.
"""

import numpy as np
import pandas as pd
from datetime import datetime, timezone, timedelta
from sklearn.linear_model import LinearRegression


def run_demand_forecast(transactions: list, forecast_days: int) -> dict:
    """
    Computes a demand forecast using a seasonal LinearRegression model.
    Falls back to a simple average if transaction count is sparse (< 3 non-zero days),
    and returns insufficient_data if history is virtually empty (< 3 transactions).
    
    Args:
        transactions: List of SQLAlchemy Transaction models representing OUT movements.
        forecast_days: Number of days to predict.
        
    Returns:
        dict: Containing predicted_demand, days, confidence, data_points_used, and message.
    """
    if not transactions:
        return {
            "predicted_demand": 0,
            "days": forecast_days,
            "confidence": "insufficient_data",
            "data_points_used": 0,
            "message": "Add transactions to enable forecasting"
        }

    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(days=30)
    
    data = []
    for txn in transactions:
        # Normalize timezone to UTC
        ts = txn.timestamp
        if ts.tzinfo is not None:
            ts = ts.astimezone(timezone.utc).replace(tzinfo=None)
        else:
            ts = ts.replace(tzinfo=None)
            
        # Use only the last 30 days of data
        if ts >= cutoff.replace(tzinfo=None):
            qty = abs(txn.change)
            # Normalize timestamp to date-only (midnight) to prevent mismatch during reindexing
            data.append({"timestamp": ts.replace(hour=0, minute=0, second=0, microsecond=0), "quantity": qty})

    data_points_used = len(data)

    # Rule 1: Fallback 2 (zero history or < 3 transactions)
    if data_points_used < 3:
        return {
            "predicted_demand": 0,
            "days": forecast_days,
            "confidence": "insufficient_data",
            "data_points_used": data_points_used,
            "message": "Add transactions to enable forecasting"
        }

    # Prepare Pandas DataFrame
    df = pd.DataFrame(data)
    df.set_index("timestamp", inplace=True)

    # Aggregate to daily totals using Pandas resample('D').sum()
    daily = df.resample("D").sum().fillna(0)

    # Reindex daily range to ensure last 30 days are filled with 0 where there are gaps
    # Normalize start/end dates to midnight (00:00:00) to ensure index matches the resampled daily index
    start_date = min(df.index.min(), cutoff.replace(tzinfo=None)).replace(hour=0, minute=0, second=0, microsecond=0)
    end_date = now.replace(tzinfo=None).replace(hour=0, minute=0, second=0, microsecond=0)
    full_idx = pd.date_range(start=start_date, end=end_date, freq="D")
    daily = daily.reindex(full_idx, fill_value=0)

    # Use only last 30 days of daily series
    daily = daily.tail(30).fillna(0)

    # Determine confidence levels
    if data_points_used < 3:
        confidence = "insufficient_data"
    elif 3 <= data_points_used <= 7:
        confidence = "low"
    elif 8 <= data_points_used <= 14:
        confidence = "medium"
    else:
        confidence = "high"

    # Fallback 1: if fewer than 3 daily data points with sales, use simple average
    non_zero_days = daily[daily["quantity"] > 0]
    if len(non_zero_days) < 3:
        avg_demand = float(daily["quantity"].mean())
        predicted_demand = int(round(avg_demand * forecast_days, 0))
        return {
            "predicted_demand": max(0, predicted_demand),
            "days": forecast_days,
            "confidence": confidence,
            "data_points_used": data_points_used,
            "message": "Not enough transaction history. Record at least 3 sales to enable AI forecasting for this item. Fallback to simple average."
        }

    # Model: LinearRegression with X = [day_index, day_of_week, week_of_month]
    n = len(daily)
    day_index = np.arange(n)
    day_of_week = daily.index.dayofweek.values
    week_of_month = np.minimum(4, (daily.index.day - 1) // 7 + 1)

    X = np.column_stack([day_index, day_of_week, week_of_month])
    y = daily["quantity"].values

    model = LinearRegression()
    model.fit(X, y)

    # Predict for the next N days
    future_day_indices = np.arange(n, n + forecast_days)
    future_dates = [now.replace(tzinfo=None) + timedelta(days=i) for i in range(1, forecast_days + 1)]
    future_dates_idx = pd.DatetimeIndex(future_dates)
    
    future_day_of_week = future_dates_idx.dayofweek.values
    future_week_of_month = np.minimum(4, (future_dates_idx.day - 1) // 7 + 1)

    future_X = np.column_stack([future_day_indices, future_day_of_week, future_week_of_month])
    predictions = model.predict(future_X)
    
    # Clamp negative demands to 0
    predictions = np.maximum(predictions, 0.0)
    total_forecast = int(round(float(np.sum(predictions)), 0))

    return {
        "predicted_demand": max(0, total_forecast),
        "days": forecast_days,
        "confidence": confidence,
        "data_points_used": data_points_used,
        "message": "AI seasonal regression forecasting computed successfully."
    }
