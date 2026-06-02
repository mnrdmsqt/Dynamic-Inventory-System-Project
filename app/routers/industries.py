"""
Industry profile CRUD endpoints.
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.industry_profile import IndustryProfile
from app.models.user import User, UserRole
from app.schemas.industry_profile import IndustryProfileCreate, IndustryProfileUpdate, IndustryProfileResponse
from app.services.auth_service import get_current_user, require_role

router = APIRouter(prefix="/industries", tags=["Industries"])


@router.get("", response_model=list[IndustryProfileResponse])
async def list_industries(
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(IndustryProfile))
    return result.scalars().all()


@router.get("/{name}", response_model=IndustryProfileResponse)
async def get_industry(
    name: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(IndustryProfile).where(func.lower(IndustryProfile.name) == name.lower())
    )
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status_code=404, detail=f"Industry profile '{name}' not found.")
    return profile


@router.get("/{name}/config", response_model=IndustryProfileResponse)
async def get_industry_config(
    name: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Alias for getting the industry profile config."""
    return await get_industry(name, db, current_user)


@router.post("", response_model=IndustryProfileResponse, status_code=201)
async def create_industry(
    payload: IndustryProfileCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    result = await db.execute(
        select(IndustryProfile).where(IndustryProfile.name == payload.name)
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Industry profile '{payload.name}' already exists.",
        )

    profile_data = payload.model_dump()
    if not profile_data.get("role_labels"):
        name_lower = payload.name.lower()
        if name_lower == "retail":
            profile_data["role_labels"] = {"staff": "Store Clerk", "manager": "Store Manager", "admin": "Admin"}
        elif name_lower == "healthcare":
            profile_data["role_labels"] = {"staff": "Pharmacist", "manager": "Head Pharmacist", "admin": "Admin"}
        elif name_lower == "manufacturing":
            profile_data["role_labels"] = {"staff": "Floor Operator", "manager": "Production Manager", "admin": "Admin"}
        elif name_lower == "it_assets":
            profile_data["role_labels"] = {"staff": "IT Technician", "manager": "IT Manager", "admin": "Admin"}
        else:
            disp_name = payload.display_name or payload.name.replace("_", " ").title()
            profile_data["role_labels"] = {
                "staff": f"{disp_name} Staff",
                "manager": f"{disp_name} Manager",
                "admin": "Admin"
            }

    profile = IndustryProfile(**profile_data)
    db.add(profile)
    await db.flush()
    await db.commit()
    await db.refresh(profile)
    return profile


@router.put("/{name}", response_model=IndustryProfileResponse)
async def update_industry(
    name: str,
    payload: IndustryProfileUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    result = await db.execute(
        select(IndustryProfile).where(func.lower(IndustryProfile.name) == name.lower())
    )
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status_code=404, detail=f"Industry profile '{name}' not found.")

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(profile, k, v)

    await db.flush()
    await db.commit()
    await db.refresh(profile)
    return profile

@router.delete("/{name}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_industry(
    name: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_role(UserRole.admin)),
):
    result = await db.execute(
        select(IndustryProfile).where(IndustryProfile.name == name)
    )
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status_code=404, detail=f"Industry profile '{name}' not found.")

    await db.delete(profile)
    await db.commit()
    return None
