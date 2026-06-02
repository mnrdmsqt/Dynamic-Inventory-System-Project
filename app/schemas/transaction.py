"""
Pydantic schemas for Transaction request/response validation.
"""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
from app.models.transaction import TransactionType, TransactionStatus


class TransactionCreate(BaseModel):
    """Schema for recording a new transaction."""
    item_sku: str = Field(..., description="SKU of the item")
    location_id: Optional[int] = Field(None, description="Location context of transaction")
    change: int = Field(..., description="Quantity change (positive for IN, negative for OUT)")
    transaction_type: TransactionType
    workflow_step: Optional[str] = Field(None, description="Current step in the industry workflow")
    reason: Optional[str] = Field(None, max_length=500)


class TransactionResponse(BaseModel):
    """Schema for transaction responses."""
    id: int
    item_id: int
    location_id: Optional[int]
    change: int
    transaction_type: TransactionType
    workflow_step: Optional[str]
    reason: Optional[str]
    status: TransactionStatus
    user_id: int
    timestamp: Optional[datetime]

    model_config = {"from_attributes": True}


class TransactionListResponse(BaseModel):
    """List of transactions for an item."""
    transactions: list[TransactionResponse]
    total: int

class TransactionHistoryItem(BaseModel):
    """Schema for global transaction history."""
    id: int
    timestamp: datetime
    item_sku: str
    transaction_type: str
    change: int
    status: str
    username: str
    reason: Optional[str]

    model_config = {"from_attributes": True}
