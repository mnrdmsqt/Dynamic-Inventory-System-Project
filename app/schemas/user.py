"""
Pydantic schemas for User and Auth request/response validation.
"""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field
from app.models.user import UserRole


class UserCreate(BaseModel):
    """Schema for registering a new user."""
    username: str = Field(..., min_length=3, max_length=100)
    email: Optional[str] = Field(None, min_length=3, max_length=255)
    full_name: Optional[str] = Field(None, min_length=3, max_length=255)
    password: str = Field(..., min_length=6, max_length=128)
    confirm_password: Optional[str] = Field(None, min_length=6, max_length=128)
    role: UserRole = Field(UserRole.staff)
    industry_name: Optional[str] = Field(None, description="Industry profile to assign user to")


class UserResponse(BaseModel):
    """Schema for user responses (no password)."""
    id: int
    username: str
    email: Optional[str] = None
    full_name: Optional[str] = None
    role: UserRole
    display_role: Optional[str] = None
    industry_id: Optional[int] = None
    industry_name: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class LoginRequest(BaseModel):
    """Schema for login."""
    username: str
    password: str


class TokenResponse(BaseModel):
    """JWT token response."""
    access_token: str
    token_type: str = "bearer"
    role: str
    username: str


class PasswordChangeRequest(BaseModel):
    """Schema for changing password."""
    old_password: str
    new_password: str = Field(..., min_length=6, max_length=128)
    confirm_new_password: str


class ResetPasswordRequest(BaseModel):
    """Schema for resetting password via forgot password (no auth required)."""
    identity: Optional[str] = None
    username: Optional[str] = None
    email: Optional[str] = None
    new_password: str = Field(..., min_length=6, max_length=128)
    confirm_new_password: str


class VerifyResetCredentialsRequest(BaseModel):
    """Schema for verifying identity during password reset."""
    identity: Optional[str] = None
    username: Optional[str] = None
    email: Optional[str] = None

