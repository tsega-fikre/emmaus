from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, desc
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.db.session import get_db
from app.models.models import AuditLog, User
from app.schemas.schemas import AuditLogResponse
from app.core.permissions import require_roles

router = APIRouter()


@router.get("", response_model=List[AuditLogResponse])
async def list_audit_logs(
    entity_type: Optional[str] = Query(None),
    limit: int = Query(50, le=100),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(require_roles("SUPER_ADMIN")),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(AuditLog).options(selectinload(AuditLog.actor)).order_by(desc(AuditLog.created_at))
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)

    stmt = stmt.offset(offset).limit(limit)
    result = await db.execute(stmt)
    logs = result.scalars().all()

    resp = []
    for l in logs:
        safe_new = dict(l.new_values) if isinstance(l.new_values, dict) else l.new_values
        if isinstance(safe_new, dict):
            for k in ("sender_telegram_id", "telegram_user_id", "telegram_id", "phone_number"):
                safe_new.pop(k, None)

        safe_prev = dict(l.previous_values) if isinstance(l.previous_values, dict) else l.previous_values
        if isinstance(safe_prev, dict):
            for k in ("sender_telegram_id", "telegram_user_id", "telegram_id", "phone_number"):
                safe_prev.pop(k, None)

        resp.append(
            AuditLogResponse(
                id=l.id,
                actor_id=l.actor_id,
                actor_name=l.actor.full_name if l.actor else "ስርዓት",
                action=l.action,
                entity_type=l.entity_type,
                entity_id=l.entity_id,
                previous_values=safe_prev,
                new_values=safe_new,
                ip_address=l.ip_address,
                created_at=l.created_at,
            )
        )
    return resp

