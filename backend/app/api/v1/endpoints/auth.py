from datetime import timedelta
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.security import verify_password, create_access_token, get_password_hash
from app.core.permissions import get_current_user
from app.db.session import get_db
from app.models.models import User, UserRole, Role, Department
from app.schemas.schemas import Token, LoginRequest, UserResponse, UserProfileResponse, UserCreate

router = APIRouter()


@router.post("/login", response_model=Token)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(User)
        .where(User.email == form_data.username)
        .options(
            selectinload(User.roles).selectinload(UserRole.role),
            selectinload(User.roles).selectinload(UserRole.department),
        )
    )
    result = await db.execute(stmt)
    user = result.scalars().first()

    if not user or not user.hashed_password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="የኢሜይል ወይም የይለፍ ቃል ስህተት አለ። እባክዎ እንደገና ይሞክሩ።",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="የኢሜይል ወይም የይለፍ ቃል ስህተት አለ። እባክዎ እንደገና ይሞክሩ።",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active or user.account_status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="መለያዎ እንዲዘጋ ወይም እንዲታገድ ተደርጓል",
        )

    roles = [ur.role.role_name for ur in user.roles if ur.role]
    departments = [ur.department_id for ur in user.roles if ur.department_id]

    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    token = create_access_token(
        subject=user.id,
        token_version=user.auth_version,
        expires_delta=access_token_expires,
    )

    return Token(
        access_token=token,
        token_type="bearer",
        user_id=user.id,
        full_name=user.full_name,
        email=user.email,
        roles=roles,
        departments=departments,
    )


@router.post("/login/json", response_model=Token)
async def login_json(
    login_data: LoginRequest,
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(User)
        .where((User.email == login_data.username) | (User.telegram_user_id == login_data.username))
        .options(
            selectinload(User.roles).selectinload(UserRole.role),
            selectinload(User.roles).selectinload(UserRole.department),
        )
    )
    result = await db.execute(stmt)
    user = result.scalars().first()

    if not user or not user.hashed_password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="የኢሜይል ወይም የይለፍ ቃል ስህተት አለ። እባክዎ እንደገና ይሞክሩ።",
        )

    if not verify_password(login_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="የኢሜይል ወይም የይለፍ ቃል ስህተት አለ። እባክዎ እንደገና ይሞክሩ።",
        )

    if not user.is_active or user.account_status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="መለያዎ እንዲዘጋ ወይም እንዲታገድ ተደርጓል",
        )

    roles = [ur.role.role_name for ur in user.roles if ur.role]
    departments = [ur.department_id for ur in user.roles if ur.department_id]

    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    token = create_access_token(
        subject=user.id,
        token_version=user.auth_version,
        expires_delta=access_token_expires,
    )

    return Token(
        access_token=token,
        token_type="bearer",
        user_id=user.id,
        full_name=user.full_name,
        email=user.email,
        roles=roles,
        departments=departments,
    )


@router.get("/me", response_model=UserProfileResponse)
async def get_me(current_user: User = Depends(get_current_user)):
    has_sender_role = any(ur.role.role_name == "QUESTION_SENDER" for ur in current_user.roles if ur.role)
    if has_sender_role:
        return UserProfileResponse(
            id=current_user.id,
            email=None,
            full_name="ቴሌግራም ተጠቃሚ",
            phone_number=None,
            language=current_user.language or "am",
            account_status=current_user.account_status,
            is_active=current_user.is_active,
            roles=[
                {
                    "id": ur.id,
                    "role_id": ur.role_id,
                    "role_name": "QUESTION_SENDER",
                    "department_id": None,
                    "department_name": None,
                }
                for ur in current_user.roles
                if ur.role and ur.role.role_name == "QUESTION_SENDER"
            ],
            expert_profile_id=None,
        )

    user_roles = []
    for ur in current_user.roles:
        if ur.role:
            user_roles.append({
                "id": ur.id,
                "role_id": ur.role_id,
                "role_name": ur.role.role_name,
                "department_id": ur.department_id,
                "department_name": ur.department.name_am if ur.department else None,
            })

    return UserProfileResponse(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        phone_number=current_user.phone_number,
        language=current_user.language,
        account_status=current_user.account_status,
        is_active=current_user.is_active,
        roles=user_roles,
        expert_profile_id=current_user.expert_profile.id if current_user.expert_profile else None,
    )

