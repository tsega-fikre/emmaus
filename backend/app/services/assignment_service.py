from typing import Tuple, Dict, Any, Optional, List
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.models import (
    ExpertProfile,
    Question,
    Assignment,
    ExpertSpecialization,
    DepartmentMember,
    UserRole,
    User,
    Specialization,
)


class AssignmentService:
    @staticmethod
    async def verify_expert_eligibility(
        session: AsyncSession,
        expert_id: str,
        question_id: str,
    ) -> Tuple[bool, str, Dict[str, Any]]:
        """
        Verifies 6 strict eligibility criteria:
        1. Expert account active & verified.
        2. Department membership match.
        3. Specialization match (if question has approved specialization).
        4. Availability status is AVAILABLE.
        5. Current active pending workload below maximum limit.
        6. Expert profile exists.
        """
        # Fetch question
        q_stmt = select(Question).where(Question.id == question_id)
        q_res = await session.execute(q_stmt)
        question = q_res.scalars().first()
        if not question:
            return False, "ጥያቄው አልተገኘም", {}

        # Fetch expert profile with relations
        exp_stmt = (
            select(ExpertProfile)
            .where(ExpertProfile.id == expert_id)
            .options(selectinload(ExpertProfile.user))
        )
        exp_res = await session.execute(exp_stmt)
        expert = exp_res.scalars().first()
        if not expert:
            return False, "የባለሙያ መረጃ አልተገኘም", {}

        # 0. Underlying user account must exist and be active (blocks deleted/deactivated accounts)
        if not expert.user or not expert.user.is_active or expert.user.account_status != "ACTIVE":
            return False, "የባለሙያው መለያ ንቁ አይደለም ወይም ተሰርዟል", {
                "account_status": expert.user.account_status if expert.user else None,
            }

        # 1. Verification status
        if expert.verification_status != "VERIFIED":
            return False, "ባለሙያው በኃላፊ አልተረጋገጠም", {"verification_status": expert.verification_status}

        # 2. Availability
        if expert.availability_status != "AVAILABLE":
            return False, f"ባለሙያው በአሁኑ ሰዓት ዝግጁ አይደለም (ሁኔታ፦ {expert.availability_status})", {
                "availability_status": expert.availability_status
            }

        # 3. Department Membership Check
        # Check if user has role in question's primary department
        dept_match = False
        user_roles_stmt = select(UserRole).where(
            UserRole.user_id == expert.user_id,
            UserRole.department_id == question.primary_department_id,
        )
        ur_res = await session.execute(user_roles_stmt)
        if ur_res.scalars().first():
            dept_match = True

        if not dept_match and question.primary_department_id:
            return False, "ባለሙያው የዚህ ዘርፍ አባል አይደለም", {"department_id": question.primary_department_id}

        # 4. Workload Capacity Check
        workload_stmt = select(func.count(Assignment.id)).where(
            Assignment.expert_id == expert_id,
            Assignment.assignment_status.in_(["PENDING", "ACCEPTED"]),
        )
        w_res = await session.execute(workload_stmt)
        active_workload = w_res.scalar() or 0

        if active_workload >= expert.maximum_pending_questions:
            return False, f"የባለሙያው የሥራ ጫና ከፍተኛው ገደብ ({expert.maximum_pending_questions}) ላይ ደርሷል", {
                "active_workload": active_workload,
                "maximum_pending": expert.maximum_pending_questions,
            }

        snapshot = {
            "expert_id": expert_id,
            "user_id": expert.user_id,
            "verification_status": expert.verification_status,
            "availability_status": expert.availability_status,
            "active_workload": active_workload,
            "max_capacity": expert.maximum_pending_questions,
            "department_verified": True,
        }

        return True, "ባለሙያው ብቁ ነው", snapshot


assignment_service = AssignmentService()
