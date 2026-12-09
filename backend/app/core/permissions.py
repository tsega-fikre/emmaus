from typing import List, Optional, Callable
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
import jwt
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.db.session import get_db
from app.models.models import User, UserRole, Role, Department

oauth2_scheme = OAuth2PasswordBearer(tokenUrl=f"{settings.API_V1_STR}/auth/login")


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="ትክክለኛ ያልሆነ የማረጋገጫ መረጃ (የይለፍ ቃል ወይም ቶከን አብቅቷል)",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: str = payload.get("sub")
        token_version = payload.get("ver")
        if user_id is None:
            raise credentials_exception
        # bool is an int subclass in Python, so require the exact integer type.
        if type(token_version) is not int or token_version < 1:
            raise credentials_exception
    except jwt.PyJWTError:
        raise credentials_exception

    stmt = (
        select(User)
        .where(User.id == user_id)
        .options(
            selectinload(User.roles).selectinload(UserRole.role),
            selectinload(User.roles).selectinload(UserRole.department),
            selectinload(User.expert_profile),
        )
    )
    result = await db.execute(stmt)
    user = result.scalars().first()
    if (
        user is None
        or not user.is_active
        or user.account_status != "ACTIVE"
        or token_version != user.auth_version
    ):
        raise credentials_exception
    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    if not current_user.is_active or current_user.account_status != "ACTIVE":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="ይህ መለያ የታገደ ወይም የማይሰራ ነው",
        )
    return current_user


class RoleChecker:
    def __init__(self, allowed_roles: List[str]):
        if len(allowed_roles) == 1 and isinstance(allowed_roles[0], (list, tuple)):
            self.allowed_roles = list(allowed_roles[0])
        else:
            self.allowed_roles = list(allowed_roles)

    def __call__(self, user: User = Depends(get_current_active_user)) -> User:
        user_roles = [ur.role.role_name for ur in user.roles if ur.role]
        if "SUPER_ADMIN" in user_roles:
            return user

        allowed = set(self.allowed_roles)
        # DEPUTY_HEAD has delegated departmental administrative responsibilities
        if "DEPARTMENT_HEAD" in allowed:
            allowed.add("DEPUTY_HEAD")

        has_role = any(role in allowed for role in user_roles)
        if not has_role:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="ይህን ተግባር ለማከናወን የሚያስፈልገው ፈቃድ የለዎትም",
            )
        return user


def require_roles(*roles: str):
    return RoleChecker(list(roles))


def get_user_department_ids(user: User) -> List[str]:
    """Returns list of department IDs the user is associated with (as head, deputy, or expert)."""
    dept_ids = []
    for ur in user.roles:
        if ur.department_id:
            dept_ids.append(ur.department_id)
    return dept_ids


def is_super_admin(user: User) -> bool:
    return any(ur.role.role_name == "SUPER_ADMIN" for ur in user.roles if ur.role)


def is_sub_admin(user: User) -> bool:
    return any(ur.role.role_name in ["SUPER_ADMIN", "SUB_ADMIN"] for ur in user.roles if ur.role)


def has_department_access(user: User, department_id: Optional[str]) -> bool:
    """Verifies if user has authority over a specific department."""
    if is_super_admin(user) or is_sub_admin(user):
        return True
    if not department_id:
        return False
    user_depts = get_user_department_ids(user)
    return department_id in user_depts

