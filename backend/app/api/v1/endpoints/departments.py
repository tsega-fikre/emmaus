from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.models.models import Department, Specialization, User, Question, UserRole
from app.schemas.schemas import (
    DepartmentResponse,
    DepartmentCreate,
    DepartmentUpdate,
    SpecializationResponse,
    SpecializationCreate,
)
from app.core.permissions import require_roles, get_current_active_user, is_super_admin, has_department_access

router = APIRouter()


@router.get("", response_model=List[DepartmentResponse])
async def list_departments(
    include_inactive: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Department).options(selectinload(Department.specializations))
    if not include_inactive:
        stmt = stmt.where(Department.is_active == True)
    stmt = stmt.order_by(Department.created_at.asc())
    result = await db.execute(stmt)
    departments = result.scalars().all()
    return departments


@router.get("/{department_id}", response_model=DepartmentResponse)
async def get_department(
    department_id: str,
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(Department)
        .where(Department.id == department_id)
        .options(selectinload(Department.specializations))
    )
    result = await db.execute(stmt)
    department = result.scalars().first()
    if not department:
        raise HTTPException(status_code=404, detail="ዘርፉ አልተገኘም")
    return department


@router.post("", response_model=DepartmentResponse, status_code=status.HTTP_201_CREATED)
async def create_department(
    dept_in: DepartmentCreate,
    current_user: User = Depends(require_roles("SUPER_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    existing = await db.execute(select(Department).where(Department.name_am == dept_in.name_am))
    if existing.scalars().first():
        raise HTTPException(status_code=400, detail="ይህ የዘርፍ ስም ቀድሞ ተመዝግቧል")

    department = Department(**dept_in.model_dump())
    db.add(department)
    await db.commit()
    await db.refresh(department)
    return department


@router.put("/{department_id}", response_model=DepartmentResponse)
async def update_department(
    department_id: str,
    dept_in: DepartmentUpdate,
    current_user: User = Depends(require_roles("SUPER_ADMIN")),
    db: AsyncSession = Depends(get_db),
):

    stmt = select(Department).where(Department.id == department_id).options(selectinload(Department.specializations))
    result = await db.execute(stmt)
    department = result.scalars().first()
    if not department:
        raise HTTPException(status_code=404, detail="ዘርፉ አልተገኘም")

    update_data = dept_in.model_dump(exclude_unset=True)
    for field, val in update_data.items():
        setattr(department, field, val)

    await db.commit()
    await db.refresh(department)
    return department


@router.post("/specializations", response_model=SpecializationResponse, status_code=status.HTTP_201_CREATED)
async def create_specialization(
    spec_in: SpecializationCreate,
    current_user: User = Depends(require_roles("SUPER_ADMIN", "DEPARTMENT_HEAD")),
    db: AsyncSession = Depends(get_db),
):
    if not has_department_access(current_user, spec_in.department_id):
        raise HTTPException(status_code=403, detail="በዚህ ዘርፍ ስር ልዩ ሙያ የመጨመር ፈቃድ የለዎትም")

    spec = Specialization(**spec_in.model_dump())
    db.add(spec)
    await db.commit()
    await db.refresh(spec)
    return spec


@router.delete("/{department_id}")
async def delete_or_archive_department(
    department_id: str,
    current_user: User = Depends(require_roles("SUPER_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    """
    Safely remove a department.
    If historical questions, user roles, or specializations exist, deactivate
    (archive) the department instead of hard-deleting it.
    """
    stmt = select(Department).where(Department.id == department_id)
    result = await db.execute(stmt)
    department = result.scalars().first()
    if not department:
        raise HTTPException(status_code=404, detail="ዘርፉ አልተገኘም")

    q_count = (await db.execute(
        select(func.count(Question.id)).where(
            (Question.primary_department_id == department_id)
            | (Question.secondary_department_id == department_id)
        )
    )).scalar() or 0
    role_count = (await db.execute(
        select(func.count(UserRole.id)).where(UserRole.department_id == department_id)
    )).scalar() or 0
    spec_count = (await db.execute(
        select(func.count(Specialization.id)).where(Specialization.department_id == department_id)
    )).scalar() or 0

    if q_count > 0 or role_count > 0 or spec_count > 0:
        department.is_active = False
        await db.commit()
        return {
            "status": "deactivated",
            "id": department_id,
            "detail": "ዘርፉ ተያያዥ መረጃዎች ስላሉት ከንቁ ዝርዝር ታግዷል (ታሪካዊ መረጃዎች ተጠብቀዋል)",
        }

    await db.delete(department)
    await db.commit()
    return {"status": "deleted", "id": department_id, "detail": "ዘርፉ በቋሚነት ተሰርዟል"}

