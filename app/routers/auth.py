"""
Authentication endpoints.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User, UserRole
from app.models.industry_profile import IndustryProfile
from app.schemas.user import UserCreate, UserResponse, TokenResponse, PasswordChangeRequest, ResetPasswordRequest, VerifyResetCredentialsRequest
from app.services.auth_service import (
    hash_password,
    verify_password,
    create_access_token,
    require_role,
    get_current_user,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=TokenResponse)
async def login(form: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.username == form.username))
    user = result.scalar_one_or_none()

    if user is None or not verify_password(form.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(data={"sub": user.username, "user_id": user.id, "role": user.role.value})

    return TokenResponse(
        access_token=token,
        role=user.role.value,
        username=user.username,
    )


@router.post("/register", response_model=UserResponse, status_code=201)
async def register(
    payload: UserCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    if payload.confirm_password is not None and payload.password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passwords do not match.",
        )

    result = await db.execute(select(User).where(User.username == payload.username))
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Username '{payload.username}' already exists.",
        )

    industry_id = None
    if payload.industry_name:
        result = await db.execute(
            select(IndustryProfile).where(IndustryProfile.name == payload.industry_name)
        )
        profile = result.scalar_one_or_none()
        if profile is None:
            raise HTTPException(status_code=404, detail=f"Industry '{payload.industry_name}' not found.")
        industry_id = profile.id

    user = User(
        username=payload.username,
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        industry_id=industry_id,
        display_role=payload.role.value.replace("_", " ").title()
    )
    db.add(user)
    await db.flush()
    await db.commit()
    await db.refresh(user)
    return user


@router.post("/signup", response_model=UserResponse, status_code=201)
async def signup(
    payload: UserCreate,
    db: AsyncSession = Depends(get_db),
):
    if payload.confirm_password is not None and payload.password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Passwords do not match.",
        )

    result = await db.execute(select(User).where(User.username == payload.username))
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Username '{payload.username}' already exists.",
        )

    industry_id = None
    if payload.industry_name:
        result = await db.execute(
            select(IndustryProfile).where(IndustryProfile.name == payload.industry_name)
        )
        profile = result.scalar_one_or_none()
        if profile is None:
            raise HTTPException(status_code=404, detail=f"Industry '{payload.industry_name}' not found.")
        industry_id = profile.id

    user = User(
        username=payload.username,
        email=payload.email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        industry_id=industry_id,
        display_role=payload.role.value.replace("_", " ").title()
    )
    db.add(user)
    await db.flush()
    await db.commit()
    await db.refresh(user)
    return user


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    """Return the currently authenticated user."""
    return current_user


@router.post("/reset-password")
async def reset_password(
    payload: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db),
):
    """Reset password without authentication — verifies identity via username, email, or a single identity value."""
    if payload.new_password != payload.confirm_new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password and confirm password do not match.",
        )

    # 1. If BOTH username and email are provided, verify BOTH (keeps existing tests green!)
    if payload.username and payload.email:
        result = await db.execute(
            select(User).where(
                (User.username == payload.username) & (User.email == payload.email)
            )
        )
        user = result.scalar_one_or_none()
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No account found with that username and email combination.",
            )
    else:
        # 2. Otherwise, find by matching either identity, username, or email
        identifier = payload.identity or payload.username or payload.email
        if not identifier:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please provide a username or email address to identify your account.",
            )
        
        result = await db.execute(
            select(User).where(
                (User.username == identifier) | (User.email == identifier)
            )
        )
        user = result.scalar_one_or_none()
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No account found with that username or email address.",
            )

    user.hashed_password = hash_password(payload.new_password)
    await db.flush()
    await db.commit()
    return {"message": "Password has been reset successfully. You can now sign in with your new password."}


@router.post("/verify-reset-credentials")
async def verify_reset_credentials(
    payload: VerifyResetCredentialsRequest,
    db: AsyncSession = Depends(get_db),
):
    """Verify identity via username, email, or a single identity value before resetting password."""
    # 1. If BOTH username and email are provided, verify BOTH
    if payload.username and payload.email:
        result = await db.execute(
            select(User).where(
                (User.username == payload.username) & (User.email == payload.email)
            )
        )
        user = result.scalar_one_or_none()
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No account found with that username and email combination.",
            )
    else:
        # 2. Otherwise, find by matching either identity, username, or email
        identifier = payload.identity or payload.username or payload.email
        if not identifier:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Please provide a username or email address.",
            )
        
        result = await db.execute(
            select(User).where(
                (User.username == identifier) | (User.email == identifier)
            )
        )
        user = result.scalar_one_or_none()
        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No account found with that username or email address.",
            )

    return {
        "message": "Identity verified successfully. You may now set your new password.",
        "username": user.username,
        "email": user.email
    }


@router.post("/change-password")
async def change_password(
    payload: PasswordChangeRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Change the currently logged-in user's password."""
    if payload.new_password != payload.confirm_new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password and confirmation password do not match.",
        )

    if not verify_password(payload.old_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect current password.",
        )

    current_user.hashed_password = hash_password(payload.new_password)
    await db.flush()
    await db.commit()
    return {"message": "Your password has been changed successfully."}

