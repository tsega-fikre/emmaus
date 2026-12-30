"""Safe permanent deletion / anonymization service for deactivated user accounts.

Design guarantees:
- Only targets accounts explicitly matched by exact email (case-insensitive).
- Refuses to delete active accounts (must already be deactivated).
- Protects the last active SUPER_ADMIN using PostgreSQL transaction advisory +
  row locks (matching the existing account-state locking convention).
- Inspects every foreign-key dependency before modifying any row:
  * If the user has NO cascade-protected historical records (questions,
    question_messages, consent_records, assignments, answers), all SET NULL
    references are cleared, access/personal rows are removed, and the user row
    (and empty expert_profile if any) is permanently deleted (outcome: PURGED).
  * If the user HAS cascade-protected historical records, access/personal rows
    are removed, ALL personal account fields (email, phone_number,
    telegram_user_id, hashed_password, full_name) are scrubbed, auth_version is
    incremented, account_status is set to "DELETED", is_active is set to False,
    and historical records remain intact (outcome: ANONYMIZED_AND_REMOVED).
- Never deletes unrelated users or unrelated records.
- Never stores raw passwords, tokens, or phone numbers in audit logs.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Dict, List, Optional, Sequence

from sqlalchemy import delete, func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.models import (
    AIClassification,
    Answer,
    AnswerReview,
    Assignment,
    AuditLog,
    ConsentRecord,
    Department,
    DepartmentMember,
    EscalationEvent,
    ExpertAvailability,
    ExpertLinkToken,
    ExpertProfile,
    ExpertSpecialization,
    Notification,
    PublicationRecord,
    Question,
    QuestionMessage,
    Role,
    SystemSetting,
    User,
    UserRole,
)

# Exact 4 deactivated accounts requested for permanent deletion.
DEFAULT_TARGET_EMAILS: tuple[str, ...] = (
    "natineelexpert@gmail.com",
    "tsegazeabfikre@gmail.com",
    "surafelikibeteiminet@gmail.com",
    "Abyssiniapychohead@gmail.com",
)


def _normalize_email(email: str) -> str:
    return email.strip().lower()


def _mask_email(email: Optional[str]) -> Optional[str]:
    if not email or "@" not in email:
        return None
    local, domain = email.split("@", 1)
    if len(local) <= 2:
        return f"{local[:1]}***@{domain}"
    return f"{local[:2]}***@{domain}"


async def _acquire_account_lock(db: AsyncSession) -> None:
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        await db.execute(
            text("SELECT pg_advisory_xact_lock(:namespace, :resource)"),
            {"namespace": 0x454D4D41, "resource": 1},
        )
    elif dialect != "sqlite":
        raise RuntimeError("Permanent user deletion requires PostgreSQL transaction locking")


async def _count_active_super_admins(db: AsyncSession) -> int:
    stmt = (
        select(User.id)
        .where(
            User.is_active.is_(True),
            User.account_status == "ACTIVE",
        )
        .where(User.roles.any(UserRole.role.has(Role.role_name == "SUPER_ADMIN")))
        .order_by(User.id)
        .with_for_update(of=User)
    )
    res = await db.execute(stmt)
    return len(list(res.scalars().all()))


async def _count_rows(db: AsyncSession, stmt) -> int:
    res = await db.execute(stmt)
    return int(res.scalar() or 0)


@dataclass
class UserDependencyReport:
    user_id: str
    email: Optional[str]
    full_name: str
    account_status: str
    is_active: bool
    roles: List[str] = field(default_factory=list)
    has_expert_profile: bool = False
    expert_profile_id: Optional[str] = None
    # Cascade-protected historical records (if any > 0, anonymize instead of hard delete)
    questions_sent: int = 0
    question_messages_sent: int = 0
    consent_records: int = 0
    expert_assignments: int = 0
    expert_answers: int = 0
    # Access/personal records deleted in both modes
    user_roles_count: int = 0
    department_members_count: int = 0
    notifications_count: int = 0
    expert_link_tokens_count: int = 0
    expert_specializations_count: int = 0
    expert_availability_count: int = 0
    # Nullable historical references set to NULL
    department_head_refs: int = 0
    deputy_head_refs: int = 0
    user_roles_assigned_by_refs: int = 0
    expert_profiles_verified_by_refs: int = 0
    expert_specializations_verified_by_refs: int = 0
    ai_classifications_reviewed_by_refs: int = 0
    assignments_assigned_by_refs: int = 0
    answer_reviews_reviewer_refs: int = 0
    publication_records_approved_by_refs: int = 0
    escalations_by_refs: int = 0
    escalations_to_refs: int = 0
    system_settings_updated_by_refs: int = 0
    audit_logs_actor_refs: int = 0
    expert_link_tokens_created_by_refs: int = 0

    @property
    def historical_cascade_count(self) -> int:
        return (
            self.questions_sent
            + self.question_messages_sent
            + self.consent_records
            + self.expert_assignments
            + self.expert_answers
        )

    @property
    def planned_action(self) -> str:
        if self.is_active or self.account_status == "ACTIVE":
            return "SKIP_ACTIVE"
        if self.historical_cascade_count > 0:
            return "ANONYMIZE_AND_REMOVE"
        return "PURGE"

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self)
        data["historical_cascade_count"] = self.historical_cascade_count
        data["planned_action"] = self.planned_action
        return data


@dataclass
class DeletionResult:
    email_requested: str
    found: bool
    user_id: Optional[str] = None
    outcome: str = "NOT_FOUND"  # NOT_FOUND | DRY_RUN | PURGED | ANONYMIZED_AND_REMOVED | SKIPPED_ACTIVE | BLOCKED_LAST_SUPER_ADMIN
    reason: Optional[str] = None
    report: Optional[UserDependencyReport] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "email_requested": self.email_requested,
            "found": self.found,
            "user_id": self.user_id,
            "outcome": self.outcome,
            "reason": self.reason,
            "report": self.report.to_dict() if self.report else None,
        }


async def inspect_user_dependencies(db: AsyncSession, user: User) -> UserDependencyReport:
    exp_id = user.expert_profile.id if user.expert_profile else None
    roles = sorted({ur.role.role_name for ur in (user.roles or []) if ur.role})

    report = UserDependencyReport(
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        account_status=user.account_status or "",
        is_active=bool(user.is_active),
        roles=roles,
        has_expert_profile=exp_id is not None,
        expert_profile_id=exp_id,
        questions_sent=await _count_rows(db, select(func.count(Question.id)).where(Question.sender_id == user.id)),
        question_messages_sent=await _count_rows(db, select(func.count(QuestionMessage.id)).where(QuestionMessage.sender_id == user.id)),
        consent_records=await _count_rows(db, select(func.count(ConsentRecord.id)).where(ConsentRecord.user_id == user.id)),
        expert_assignments=(
            await _count_rows(db, select(func.count(Assignment.id)).where(Assignment.expert_id == exp_id))
            if exp_id
            else 0
        ),
        expert_answers=(
            await _count_rows(db, select(func.count(Answer.id)).where(Answer.expert_id == exp_id))
            if exp_id
            else 0
        ),
        user_roles_count=await _count_rows(db, select(func.count(UserRole.id)).where(UserRole.user_id == user.id)),
        department_members_count=await _count_rows(db, select(func.count(DepartmentMember.id)).where(DepartmentMember.user_id == user.id)),
        notifications_count=await _count_rows(db, select(func.count(Notification.id)).where(Notification.recipient_id == user.id)),
        expert_link_tokens_count=await _count_rows(db, select(func.count(ExpertLinkToken.id)).where(ExpertLinkToken.user_id == user.id)),
        expert_specializations_count=(
            await _count_rows(db, select(func.count(ExpertSpecialization.id)).where(ExpertSpecialization.expert_id == exp_id))
            if exp_id
            else 0
        ),
        expert_availability_count=(
            await _count_rows(db, select(func.count(ExpertAvailability.id)).where(ExpertAvailability.expert_id == exp_id))
            if exp_id
            else 0
        ),
        department_head_refs=await _count_rows(db, select(func.count(Department.id)).where(Department.department_head_id == user.id)),
        deputy_head_refs=await _count_rows(db, select(func.count(Department.id)).where(Department.deputy_head_id == user.id)),
        user_roles_assigned_by_refs=await _count_rows(db, select(func.count(UserRole.id)).where(UserRole.assigned_by == user.id)),
        expert_profiles_verified_by_refs=await _count_rows(db, select(func.count(ExpertProfile.id)).where(ExpertProfile.verified_by == user.id)),
        expert_specializations_verified_by_refs=await _count_rows(db, select(func.count(ExpertSpecialization.id)).where(ExpertSpecialization.verified_by == user.id)),
        ai_classifications_reviewed_by_refs=await _count_rows(db, select(func.count(AIClassification.id)).where(AIClassification.reviewed_by == user.id)),
        assignments_assigned_by_refs=await _count_rows(db, select(func.count(Assignment.id)).where(Assignment.assigned_by == user.id)),
        answer_reviews_reviewer_refs=await _count_rows(db, select(func.count(AnswerReview.id)).where(AnswerReview.reviewer_id == user.id)),
        publication_records_approved_by_refs=await _count_rows(db, select(func.count(PublicationRecord.id)).where(PublicationRecord.approved_by == user.id)),
        escalations_by_refs=await _count_rows(db, select(func.count(EscalationEvent.id)).where(EscalationEvent.escalated_by == user.id)),
        escalations_to_refs=await _count_rows(db, select(func.count(EscalationEvent.id)).where(EscalationEvent.escalated_to == user.id)),
        system_settings_updated_by_refs=await _count_rows(db, select(func.count(SystemSetting.id)).where(SystemSetting.updated_by == user.id)),
        audit_logs_actor_refs=await _count_rows(db, select(func.count(AuditLog.id)).where(AuditLog.actor_id == user.id)),
        expert_link_tokens_created_by_refs=await _count_rows(db, select(func.count(ExpertLinkToken.id)).where(ExpertLinkToken.created_by == user.id)),
    )
    return report


async def _clear_department_leadership_refs(db: AsyncSession, user_id: str) -> None:
    await db.execute(
        update(Department)
        .where(Department.department_head_id == user_id)
        .values(department_head_id=None)
    )
    await db.execute(
        update(Department)
        .where(Department.deputy_head_id == user_id)
        .values(deputy_head_id=None)
    )


async def _nullify_set_null_refs(db: AsyncSession, user_id: str) -> None:
    await _clear_department_leadership_refs(db, user_id)
    await db.execute(update(UserRole).where(UserRole.assigned_by == user_id).values(assigned_by=None))
    await db.execute(update(ExpertProfile).where(ExpertProfile.verified_by == user_id).values(verified_by=None))
    await db.execute(update(ExpertSpecialization).where(ExpertSpecialization.verified_by == user_id).values(verified_by=None))
    await db.execute(update(AIClassification).where(AIClassification.reviewed_by == user_id).values(reviewed_by=None))
    await db.execute(update(Assignment).where(Assignment.assigned_by == user_id).values(assigned_by=None))
    await db.execute(update(AnswerReview).where(AnswerReview.reviewer_id == user_id).values(reviewer_id=None))
    await db.execute(update(PublicationRecord).where(PublicationRecord.approved_by == user_id).values(approved_by=None))
    await db.execute(update(EscalationEvent).where(EscalationEvent.escalated_by == user_id).values(escalated_by=None))
    await db.execute(update(EscalationEvent).where(EscalationEvent.escalated_to == user_id).values(escalated_to=None))
    await db.execute(update(SystemSetting).where(SystemSetting.updated_by == user_id).values(updated_by=None))
    await db.execute(update(AuditLog).where(AuditLog.actor_id == user_id).values(actor_id=None))
    await db.execute(update(ExpertLinkToken).where(ExpertLinkToken.created_by == user_id).values(created_by=None))


async def permanently_delete_deactivated_users(
    db: AsyncSession,
    target_emails: Sequence[str],
    *,
    dry_run: bool = True,
    actor_id: Optional[str] = None,
) -> List[DeletionResult]:
    """Inspect and optionally permanently delete/anonymize deactivated users.

    Parameters
    ----------
    db:
        Async SQLAlchemy session.
    target_emails:
        Explicit non-empty list of exact emails to process (case-insensitive).
    dry_run:
        When True (default), performs inspection only and makes NO DB writes.
    actor_id:
        Optional ID of the SUPER_ADMIN executing the cleanup (recorded in AuditLog).
    """
    normalized_emails: List[str] = []
    seen = set()
    for raw in target_emails:
        norm = _normalize_email(raw)
        if not norm:
            continue
        if norm not in seen:
            seen.add(norm)
            normalized_emails.append(norm)

    if not normalized_emails:
        raise ValueError("target_emails must contain at least one valid email address")

    if not dry_run:
        await _acquire_account_lock(db)

    results: List[DeletionResult] = []
    for email_norm in normalized_emails:
        stmt = (
            select(User)
            .where(func.lower(User.email) == email_norm)
            .options(
                selectinload(User.roles).selectinload(UserRole.role),
                selectinload(User.expert_profile),
            )
            .execution_options(populate_existing=True)
        )
        if not dry_run:
            stmt = stmt.with_for_update()

        res = await db.execute(stmt)
        user = res.scalars().first()
        if not user:
            results.append(DeletionResult(email_requested=email_norm, found=False, outcome="NOT_FOUND"))
            continue

        report = await inspect_user_dependencies(db, user)

        # Safety Rule 1: refuse to delete active accounts.
        if user.is_active or user.account_status == "ACTIVE":
            results.append(
                DeletionResult(
                    email_requested=email_norm,
                    found=True,
                    user_id=user.id,
                    outcome="SKIPPED_ACTIVE",
                    reason="Account is still active. Deactivate it before permanent deletion.",
                    report=report,
                )
            )
            continue

        # Safety Rule 2: protect last active SUPER_ADMIN (defensive guard).
        is_super = "SUPER_ADMIN" in report.roles
        if is_super:
            active_super_count = await _count_active_super_admins(db)
            if active_super_count < 1:
                results.append(
                    DeletionResult(
                        email_requested=email_norm,
                        found=True,
                        user_id=user.id,
                        outcome="BLOCKED_LAST_SUPER_ADMIN",
                        reason="Cannot permanently delete when no active SUPER_ADMIN exists.",
                        report=report,
                    )
                )
                continue

        if dry_run:
            results.append(
                DeletionResult(
                    email_requested=email_norm,
                    found=True,
                    user_id=user.id,
                    outcome="DRY_RUN",
                    reason=f"Would execute {report.planned_action}",
                    report=report,
                )
            )
            continue

        # Delete non-historical access/personal rows in both modes.
        await db.execute(delete(UserRole).where(UserRole.user_id == user.id))
        await db.execute(delete(DepartmentMember).where(DepartmentMember.user_id == user.id))
        await db.execute(delete(Notification).where(Notification.recipient_id == user.id))
        await db.execute(delete(ExpertLinkToken).where(ExpertLinkToken.user_id == user.id))

        exp_id = report.expert_profile_id
        if report.historical_cascade_count == 0:
            # Safe hard-delete path: zero historical cascade records exist.
            await _nullify_set_null_refs(db, user.id)
            if exp_id:
                await db.execute(delete(ExpertSpecialization).where(ExpertSpecialization.expert_id == exp_id))
                await db.execute(delete(ExpertAvailability).where(ExpertAvailability.expert_id == exp_id))
                await db.execute(delete(ExpertProfile).where(ExpertProfile.id == exp_id))

            user_id = user.id
            masked = _mask_email(user.email)
            prev_status = user.account_status
            await db.execute(delete(User).where(User.id == user_id))

            db.add(
                AuditLog(
                    actor_id=actor_id if actor_id != user_id else None,
                    action="USER_PERMANENTLY_PURGED",
                    entity_type="User",
                    entity_id=user_id,
                    previous_values={
                        "account_status": prev_status,
                        "email_masked": masked,
                        "roles": report.roles,
                        "had_expert_profile": report.has_expert_profile,
                    },
                    new_values={
                        "outcome": "PURGED",
                        "user_row_deleted": True,
                    },
                )
            )
            results.append(
                DeletionResult(
                    email_requested=email_norm,
                    found=True,
                    user_id=user_id,
                    outcome="PURGED",
                    reason="No historical cascade records found; user row permanently deleted.",
                    report=report,
                )
            )
        else:
            # Historical-preservation path: remove personal account data & access,
            # invalidate all tokens, keep only non-PII anchor for FK integrity.
            await _clear_department_leadership_refs(db, user.id)
            if exp_id:
                await db.execute(delete(ExpertAvailability).where(ExpertAvailability.expert_id == exp_id))
                await db.execute(
                    update(ExpertProfile)
                    .where(ExpertProfile.id == exp_id)
                    .values(
                        qualifications=None,
                        experience=None,
                        availability_status="UNAVAILABLE",
                        verification_status="SUSPENDED",
                        maximum_pending_questions=0,
                    )
                )

            masked = _mask_email(user.email)
            prev_status = user.account_status
            new_auth_version = int(user.auth_version or 1) + 1
            await db.execute(
                update(User)
                .where(User.id == user.id)
                .values(
                    email=None,
                    hashed_password=None,
                    telegram_user_id=None,
                    phone_number=None,
                    full_name=f"Deleted User ({user.id[:8]})",
                    is_active=False,
                    account_status="DELETED",
                    auth_version=new_auth_version,
                )
            )

            db.add(
                AuditLog(
                    actor_id=actor_id if actor_id != user.id else None,
                    action="USER_ANONYMIZED_FOR_HISTORY",
                    entity_type="User",
                    entity_id=user.id,
                    previous_values={
                        "account_status": prev_status,
                        "email_masked": masked,
                        "roles": report.roles,
                        "historical_cascade_count": report.historical_cascade_count,
                    },
                    new_values={
                        "outcome": "ANONYMIZED_AND_REMOVED",
                        "account_status": "DELETED",
                        "is_active": False,
                        "auth_version": new_auth_version,
                        "pii_scrubbed": True,
                    },
                )
            )
            results.append(
                DeletionResult(
                    email_requested=email_norm,
                    found=True,
                    user_id=user.id,
                    outcome="ANONYMIZED_AND_REMOVED",
                    reason=(
                        f"Preserved {report.historical_cascade_count} historical record(s); "
                        "removed roles/access, scrubbed personal data, and invalidated tokens."
                    ),
                    report=report,
                )
            )

    if not dry_run:
        await db.commit()

    return results


async def _execute_permanent_deletion_for_user(
    db: AsyncSession,
    user: User,
    report: UserDependencyReport,
    *,
    actor_id: Optional[str],
    email_label: str,
) -> DeletionResult:
    """Shared atomic delete-or-anonymize implementation for a locked user row."""
    # Delete non-historical access/personal rows in both modes.
    await db.execute(delete(UserRole).where(UserRole.user_id == user.id))
    await db.execute(delete(DepartmentMember).where(DepartmentMember.user_id == user.id))
    await db.execute(delete(Notification).where(Notification.recipient_id == user.id))
    await db.execute(delete(ExpertLinkToken).where(ExpertLinkToken.user_id == user.id))

    exp_id = report.expert_profile_id
    if report.historical_cascade_count == 0:
        await _nullify_set_null_refs(db, user.id)
        if exp_id:
            await db.execute(delete(ExpertSpecialization).where(ExpertSpecialization.expert_id == exp_id))
            await db.execute(delete(ExpertAvailability).where(ExpertAvailability.expert_id == exp_id))
            await db.execute(delete(ExpertProfile).where(ExpertProfile.id == exp_id))

        user_id = user.id
        masked = _mask_email(user.email)
        prev_status = user.account_status
        await db.execute(delete(User).where(User.id == user_id))

        db.add(
            AuditLog(
                actor_id=actor_id if actor_id != user_id else None,
                action="USER_PERMANENTLY_PURGED",
                entity_type="User",
                entity_id=user_id,
                previous_values={
                    "account_status": prev_status,
                    "email_masked": masked,
                    "roles": report.roles,
                    "had_expert_profile": report.has_expert_profile,
                },
                new_values={
                    "outcome": "PURGED",
                    "user_row_deleted": True,
                },
            )
        )
        return DeletionResult(
            email_requested=email_label,
            found=True,
            user_id=user_id,
            outcome="PURGED",
            reason="No historical cascade records found; user row permanently deleted.",
            report=report,
        )

    await _clear_department_leadership_refs(db, user.id)
    if exp_id:
        await db.execute(delete(ExpertAvailability).where(ExpertAvailability.expert_id == exp_id))
        await db.execute(
            update(ExpertProfile)
            .where(ExpertProfile.id == exp_id)
            .values(
                qualifications=None,
                experience=None,
                availability_status="UNAVAILABLE",
                verification_status="SUSPENDED",
                maximum_pending_questions=0,
            )
        )

    masked = _mask_email(user.email)
    prev_status = user.account_status
    new_auth_version = int(user.auth_version or 1) + 1
    await db.execute(
        update(User)
        .where(User.id == user.id)
        .values(
            email=None,
            hashed_password=None,
            telegram_user_id=None,
            phone_number=None,
            full_name=f"Deleted User ({user.id[:8]})",
            is_active=False,
            account_status="DELETED",
            auth_version=new_auth_version,
        )
    )

    db.add(
        AuditLog(
            actor_id=actor_id if actor_id != user.id else None,
            action="USER_ANONYMIZED_FOR_HISTORY",
            entity_type="User",
            entity_id=user.id,
            previous_values={
                "account_status": prev_status,
                "email_masked": masked,
                "roles": report.roles,
                "historical_cascade_count": report.historical_cascade_count,
            },
            new_values={
                "outcome": "ANONYMIZED_AND_REMOVED",
                "account_status": "DELETED",
                "is_active": False,
                "auth_version": new_auth_version,
                "pii_scrubbed": True,
            },
        )
    )
    return DeletionResult(
        email_requested=email_label,
        found=True,
        user_id=user.id,
        outcome="ANONYMIZED_AND_REMOVED",
        reason=(
            f"Preserved {report.historical_cascade_count} historical record(s); "
            "removed roles/access, scrubbed personal data, and invalidated tokens."
        ),
        report=report,
    )


async def permanently_delete_user_by_id(
    db: AsyncSession,
    target_user_id: str,
    *,
    actor_id: str,
) -> DeletionResult:
    """Super Admin permanent deletion for a single user ID (any status).

    Enforces:
    - Self-deletion blocked (raises ValueError with code 'SELF_DELETE').
    - Last active SUPER_ADMIN protected (raises ValueError with code 'LAST_SUPER_ADMIN').
    - Already-deleted accounts treated as not found.
    - Runs atomically inside a PostgreSQL advisory + row lock transaction.
    """
    if target_user_id == actor_id:
        raise ValueError("SELF_DELETE")

    await _acquire_account_lock(db)

    stmt = (
        select(User)
        .where(User.id == target_user_id)
        .options(
            selectinload(User.roles).selectinload(UserRole.role),
            selectinload(User.expert_profile),
        )
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    res = await db.execute(stmt)
    user = res.scalars().first()
    if not user or user.account_status == "DELETED":
        return DeletionResult(email_requested=target_user_id, found=False, outcome="NOT_FOUND")

    report = await inspect_user_dependencies(db, user)

    target_is_active_super = (
        "SUPER_ADMIN" in report.roles
        and bool(user.is_active)
        and user.account_status == "ACTIVE"
    )
    if target_is_active_super:
        active_super_count = await _count_active_super_admins(db)
        if active_super_count <= 1:
            raise ValueError("LAST_SUPER_ADMIN")

    result = await _execute_permanent_deletion_for_user(
        db,
        user,
        report,
        actor_id=actor_id,
        email_label=user.email or target_user_id,
    )
    await db.commit()
    return result
