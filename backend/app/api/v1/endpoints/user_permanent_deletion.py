"""Dedicated Super Admin-only permanent user deletion endpoint.

Isolated from existing soft-deactivation (DELETE /api/v1/users/{user_id}) so
existing user-management workflows remain completely unchanged.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.permissions import require_roles
from app.db.session import get_db
from app.models.models import User
from app.services.user_deletion_service import permanently_delete_user_by_id

router = APIRouter()


class PermanentDeleteResponse(BaseModel):
    user_id: str
    outcome: str
    historical_records_preserved: int
    detail: str


@router.delete(
    "/{user_id}/permanent",
    response_model=PermanentDeleteResponse,
    status_code=status.HTTP_200_OK,
)
async def permanently_delete_user(
    user_id: str,
    current_user: User = Depends(require_roles("SUPER_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    """Permanently delete a user account (SUPER_ADMIN only).

    - Blocks self-deletion.
    - Protects the last active SUPER_ADMIN.
    - Preserves historical business records by anonymizing personal data when
      cascade-protected records exist; otherwise hard-deletes the user row.
    - Invalidates all existing JWTs/sessions and removes access permissions.
    - Records the deletion action and actor in audit_logs.
    """
    try:
        result = await permanently_delete_user_by_id(
            db,
            user_id,
            actor_id=current_user.id,
        )
    except ValueError as exc:
        code = str(exc)
        if code == "SELF_DELETE":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="የራስዎን መለያ በቋሚነት መሰረዝ አይችሉም (You cannot permanently delete your own account)",
            )
        if code == "LAST_SUPER_ADMIN":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="ብቸኛውን ንቁ የበላይ አስተዳዳሪ በቋሚነት መሰረዝ አይቻልም (Cannot permanently delete the last active Super Admin)",
            )
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=code)

    if not result.found:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="ተጠቃሚው አልተገኘም (User not found)",
        )

    preserved = result.report.historical_cascade_count if result.report else 0
    return PermanentDeleteResponse(
        user_id=user_id,
        outcome=result.outcome,
        historical_records_preserved=preserved,
        detail=result.reason or "User permanently deleted.",
    )
