from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime, timezone
from sqlalchemy import select, func, and_
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status

from app.models.models import (
    ExpertProfile,
    ExpertSpecialization,
    ExpertAvailability,
    User,
    UserRole,
    Department,
    Specialization,
    Assignment,
    Question,
    AuditLog,
)
from app.schemas.schemas import (
    ExpertProfileUpdate,
    ExpertAvailabilityScheduleCreate,
    ExpertWorkloadResponse,
)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ExpertService:
    @staticmethod
    async def get_expert_or_404(session: AsyncSession, expert_id: str) -> ExpertProfile:
        stmt = (
            select(ExpertProfile)
            .where(ExpertProfile.id == expert_id)
            .options(
                selectinload(ExpertProfile.user),
                selectinload(ExpertProfile.specializations).selectinload(ExpertSpecialization.specialization),
                selectinload(ExpertProfile.availability_schedules),
            )
        )
        res = await session.execute(stmt)
        expert = res.scalars().first()
        if not expert:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="ባለሙያው አልተገኘም (Expert not found)",
            )
        return expert

    @staticmethod
    async def get_expert_workload_metrics(session: AsyncSession, expert: ExpertProfile) -> Dict[str, Any]:
        """Calculates active workload, utilization rate, and active tickets."""
        active_assignments_stmt = (
            select(Assignment, Question)
            .join(Question, Assignment.question_id == Question.id)
            .where(
                Assignment.expert_id == expert.id,
                Assignment.assignment_status.in_(["PENDING", "ACCEPTED"]),
            )
        )
        res = await session.execute(active_assignments_stmt)
        rows = res.all()
        active_count = len(rows)
        active_tickets = [row[1].ticket_number for row in rows if row[1]]

        max_pending = expert.maximum_pending_questions if expert.maximum_pending_questions > 0 else 5
        utilization = round((active_count / max_pending) * 100, 1)
        is_at_capacity = active_count >= max_pending

        # Find department name from user roles
        dept_name = None
        dept_id = None
        role_stmt = (
            select(UserRole, Department)
            .join(Department, UserRole.department_id == Department.id)
            .where(UserRole.user_id == expert.user_id)
        )
        role_res = await session.execute(role_stmt)
        first_role = role_res.first()
        if first_role:
            dept_id = first_role[0].department_id
            dept_name = first_role[1].name_am if first_role[1] else None

        return {
            "expert_id": expert.id,
            "expert_name": expert.user.full_name if expert.user else "ባለሙያ",
            "department_id": dept_id,
            "department_name": dept_name,
            "availability_status": expert.availability_status,
            "verification_status": expert.verification_status,
            "maximum_pending_questions": max_pending,
            "active_questions_count": active_count,
            "utilization_rate": utilization,
            "is_at_capacity": is_at_capacity,
            "assigned_tickets": active_tickets,
        }

    @staticmethod
    async def update_expert_profile(
        session: AsyncSession,
        expert_id: str,
        update_data: ExpertProfileUpdate,
        current_user: User,
    ) -> ExpertProfile:
        expert = await ExpertService.get_expert_or_404(session, expert_id)

        # Update allowed fields
        if update_data.professional_title is not None:
            expert.professional_title = update_data.professional_title
        if update_data.qualifications is not None:
            expert.qualifications = update_data.qualifications
        if update_data.experience is not None:
            expert.experience = update_data.experience
        if update_data.availability_status is not None:
            expert.availability_status = update_data.availability_status

        # Capacity update requires Admin or Head
        if update_data.maximum_pending_questions is not None:
            expert.maximum_pending_questions = max(1, update_data.maximum_pending_questions)

        expert.updated_at = utc_now()
        await session.commit()
        await session.refresh(expert)
        return expert

    @staticmethod
    async def verify_expert(
        session: AsyncSession,
        expert_id: str,
        new_status: str,
        current_user: User,
        notes: Optional[str] = None,
    ) -> ExpertProfile:
        expert = await ExpertService.get_expert_or_404(session, expert_id)

        valid_statuses = ["VERIFIED", "REJECTED", "SUSPENDED", "PENDING"]
        if new_status not in valid_statuses:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"ልክ ያልሆነ የማረጋገጫ ሁኔታ። ከእነዚህ አንዱን ይጠቀሙ፦ {', '.join(valid_statuses)}",
            )

        expert.verification_status = new_status
        expert.verified_by = current_user.id
        expert.verified_at = utc_now()
        expert.updated_at = utc_now()

        # Audit log
        audit = AuditLog(
            actor_id=current_user.id,
            action=f"EXPERT_VERIFICATION_{new_status}",
            entity_type="ExpertProfile",
            entity_id=expert.id,
            new_values={"status": new_status, "notes": notes or "None"},
        )
        session.add(audit)

        await session.commit()
        await session.refresh(expert)
        return expert

    @staticmethod
    async def toggle_availability(
        session: AsyncSession,
        expert_id: str,
        new_status: str,
        current_user: User,
    ) -> ExpertProfile:
        expert = await ExpertService.get_expert_or_404(session, expert_id)

        valid_statuses = ["AVAILABLE", "BUSY", "AWAY", "ON_LEAVE", "UNAVAILABLE"]
        if new_status not in valid_statuses:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"ልክ ያልሆነ የዝግጁነት ሁኔታ። ከእነዚህ አንዱን ይጠቀሙ፦ {', '.join(valid_statuses)}",
            )

        expert.availability_status = new_status
        expert.updated_at = utc_now()
        await session.commit()
        await session.refresh(expert)
        return expert

    @staticmethod
    async def add_schedule(
        session: AsyncSession,
        expert_id: str,
        schedule_in: ExpertAvailabilityScheduleCreate,
    ) -> ExpertAvailability:
        await ExpertService.get_expert_or_404(session, expert_id)

        if not (0 <= schedule_in.day_of_week <= 6):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="የሳምንቱ ቀን ከ 0 እስከ 6 መሆን አለበት (0 = ሰኞ፣ 6 = እሁድ)",
            )

        schedule = ExpertAvailability(
            expert_id=expert_id,
            day_of_week=schedule_in.day_of_week,
            start_time=schedule_in.start_time,
            end_time=schedule_in.end_time,
            is_active=schedule_in.is_active,
            notes=schedule_in.notes,
        )
        session.add(schedule)
        await session.commit()
        await session.refresh(schedule)
        return schedule

    @staticmethod
    async def delete_schedule(session: AsyncSession, expert_id: str, schedule_id: str) -> bool:
        stmt = select(ExpertAvailability).where(
            ExpertAvailability.id == schedule_id,
            ExpertAvailability.expert_id == expert_id,
        )
        res = await session.execute(stmt)
        schedule = res.scalars().first()
        if not schedule:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="የጊዜ ሠሌዳው አልተገኘም (Schedule not found)",
            )
        await session.delete(schedule)
        await session.commit()
        return True

    @staticmethod
    async def assign_specializations(
        session: AsyncSession,
        expert_id: str,
        specialization_ids: List[str],
        current_user: User,
    ) -> List[Dict[str, Any]]:
        expert = await ExpertService.get_expert_or_404(session, expert_id)

        # Check existing
        existing_stmt = select(ExpertSpecialization).where(ExpertSpecialization.expert_id == expert_id)
        existing_res = await session.execute(existing_stmt)
        existing_spec_ids = {s.specialization_id for s in existing_res.scalars().all()}

        added = []
        for spec_id in specialization_ids:
            if spec_id not in existing_spec_ids:
                # verify specialization exists
                s_check = await session.execute(select(Specialization).where(Specialization.id == spec_id))
                spec_obj = s_check.scalars().first()
                if spec_obj:
                    exp_spec = ExpertSpecialization(
                        expert_id=expert_id,
                        specialization_id=spec_id,
                        verification_status="VERIFIED",
                        verified_by=current_user.id,
                        verified_at=utc_now(),
                    )
                    session.add(exp_spec)
                    added.append(exp_spec)

        await session.commit()

        # Reload expert specializations
        await session.refresh(expert)
        return [
            {
                "id": s.id,
                "specialization_id": s.specialization_id,
                "specialization_name": s.specialization.name_am if s.specialization else "",
                "verification_status": s.verification_status,
            }
            for s in expert.specializations
        ]

    @staticmethod
    async def delete_specialization(session: AsyncSession, expert_id: str, spec_id: str) -> bool:
        stmt = select(ExpertSpecialization).where(
            ExpertSpecialization.id == spec_id,
            ExpertSpecialization.expert_id == expert_id,
        )
        res = await session.execute(stmt)
        exp_spec = res.scalars().first()
        if not exp_spec:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="የባለሙያ ሙያ ዘርፍ አልተገኘም (Specialization assignment not found)",
            )
        await session.delete(exp_spec)
        await session.commit()
        return True


expert_service = ExpertService()
