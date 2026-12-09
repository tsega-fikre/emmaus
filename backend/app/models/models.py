import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    String,
    Text,
    Boolean,
    BigInteger,
    Integer,
    Float,
    DateTime,
    ForeignKey,
    JSON,
)
from sqlalchemy.orm import relationship
from app.db.session import Base


def generate_uuid():
    return str(uuid.uuid4())


def utc_now():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    telegram_user_id = Column(String(64), unique=True, nullable=True, index=True)
    email = Column(String(255), unique=True, nullable=True, index=True)
    hashed_password = Column(String(255), nullable=True)
    full_name = Column(String(255), nullable=False)
    phone_number = Column(String(64), nullable=True)
    language = Column(String(10), default="am")
    account_status = Column(String(32), default="ACTIVE")
    is_active = Column(Boolean, default=True)
    # Incremented whenever account access is revoked. Access tokens must carry
    # the matching version so deactivation invalidates sessions across workers.
    auth_version = Column(Integer, nullable=False, default=1, server_default="1")
    created_at = Column(DateTime(timezone=True), default=utc_now)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    roles = relationship("UserRole", back_populates="user", cascade="all, delete-orphan", foreign_keys="UserRole.user_id", lazy="selectin")
    expert_profile = relationship("ExpertProfile", back_populates="user", uselist=False, cascade="all, delete-orphan", foreign_keys="ExpertProfile.user_id", lazy="selectin")
    questions = relationship("Question", back_populates="sender", foreign_keys="Question.sender_id")
    notifications = relationship("Notification", back_populates="recipient", foreign_keys="Notification.recipient_id")


class Role(Base):
    __tablename__ = "roles"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    role_name = Column(String(64), unique=True, nullable=False, index=True)
    description = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)

    user_roles = relationship("UserRole", back_populates="role")


class UserRole(Base):
    __tablename__ = "user_roles"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role_id = Column(String(36), ForeignKey("roles.id", ondelete="CASCADE"), nullable=False, index=True)
    department_id = Column(String(36), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True)
    assigned_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    assigned_at = Column(DateTime(timezone=True), default=utc_now)

    user = relationship("User", back_populates="roles", foreign_keys=[user_id])
    assigner = relationship("User", foreign_keys=[assigned_by])
    role = relationship("Role", back_populates="user_roles", lazy="selectin")
    department = relationship("Department", lazy="selectin")


class Department(Base):
    __tablename__ = "departments"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    name_am = Column(String(255), unique=True, nullable=False)
    name_en = Column(String(255), nullable=False)
    name_om = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    description_en = Column(Text, nullable=True)
    description_om = Column(Text, nullable=True)
    department_head_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    deputy_head_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    deputy_can_assign = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)

    head = relationship("User", foreign_keys=[department_head_id], lazy="selectin")
    deputy = relationship("User", foreign_keys=[deputy_head_id], lazy="selectin")
    specializations = relationship("Specialization", back_populates="department", cascade="all, delete-orphan", lazy="selectin")
    members = relationship("DepartmentMember", back_populates="department", cascade="all, delete-orphan")
    questions = relationship("Question", back_populates="primary_department", foreign_keys="Question.primary_department_id")


class Specialization(Base):
    __tablename__ = "specializations"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    department_id = Column(String(36), ForeignKey("departments.id", ondelete="CASCADE"), nullable=False, index=True)
    name_am = Column(String(255), nullable=False)
    name_en = Column(String(255), nullable=True)
    name_om = Column(String(255), nullable=True)
    description = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)

    department = relationship("Department", back_populates="specializations")
    expert_specializations = relationship("ExpertSpecialization", back_populates="specialization")


class DepartmentMember(Base):
    __tablename__ = "department_members"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    department_id = Column(String(36), ForeignKey("departments.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    role_type = Column(String(64), default="MEMBER")
    is_active = Column(Boolean, default=True)
    joined_at = Column(DateTime(timezone=True), default=utc_now)

    department = relationship("Department", back_populates="members")
    user = relationship("User")


class ExpertProfile(Base):
    __tablename__ = "expert_profiles"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    professional_title = Column(String(255), nullable=True)
    qualifications = Column(Text, nullable=True)
    experience = Column(Text, nullable=True)
    maximum_pending_questions = Column(Integer, default=5)
    availability_status = Column(String(32), default="AVAILABLE")
    verification_status = Column(String(32), default="PENDING")
    verified_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    verified_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    user = relationship("User", back_populates="expert_profile", foreign_keys=[user_id], lazy="selectin")
    verifier = relationship("User", foreign_keys=[verified_by])
    specializations = relationship("ExpertSpecialization", back_populates="expert", cascade="all, delete-orphan", lazy="selectin")
    assignments = relationship("Assignment", back_populates="expert")
    answers = relationship("Answer", back_populates="expert")
    availability_schedules = relationship("ExpertAvailability", back_populates="expert", cascade="all, delete-orphan", lazy="selectin")


class ExpertSpecialization(Base):
    __tablename__ = "expert_specializations"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    expert_id = Column(String(36), ForeignKey("expert_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    specialization_id = Column(String(36), ForeignKey("specializations.id", ondelete="CASCADE"), nullable=False, index=True)
    verification_status = Column(String(32), default="VERIFIED")
    verified_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    verified_at = Column(DateTime(timezone=True), default=utc_now)

    expert = relationship("ExpertProfile", back_populates="specializations")
    specialization = relationship("Specialization", back_populates="expert_specializations", lazy="selectin")


class Question(Base):
    __tablename__ = "questions"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    ticket_number = Column(String(32), unique=True, nullable=False, index=True)
    sender_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    question_text = Column(Text, nullable=False)
    question_type = Column(String(32), default="TEXT")
    attachment_reference = Column(String(255), nullable=True)
    primary_department_id = Column(String(36), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True)
    secondary_department_id = Column(String(36), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True)
    approved_specialization_id = Column(String(36), ForeignKey("specializations.id", ondelete="SET NULL"), nullable=True)
    urgency_level = Column(String(32), default="ROUTINE")
    confidentiality_level = Column(String(32), default="NORMAL")
    is_sensitive = Column(Boolean, default=False, nullable=False, server_default="false")
    telegram_update_id = Column(BigInteger, unique=True, nullable=True, index=True)
    status = Column(String(32), default="NEW", index=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, index=True)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    sender = relationship("User", back_populates="questions", foreign_keys=[sender_id], lazy="selectin")
    primary_department = relationship("Department", foreign_keys=[primary_department_id], back_populates="questions", lazy="selectin")
    secondary_department = relationship("Department", foreign_keys=[secondary_department_id], lazy="selectin")
    approved_specialization = relationship("Specialization", lazy="selectin")
    ai_classifications = relationship("AIClassification", back_populates="question", cascade="all, delete-orphan", lazy="selectin")
    assignments = relationship("Assignment", back_populates="question", cascade="all, delete-orphan", lazy="selectin")
    answers = relationship("Answer", back_populates="question", cascade="all, delete-orphan", lazy="selectin")
    messages = relationship("QuestionMessage", back_populates="question", cascade="all, delete-orphan")
    attachments = relationship("Attachment", back_populates="question", cascade="all, delete-orphan")
    escalations = relationship("EscalationEvent", back_populates="question", cascade="all, delete-orphan")
    publication_record = relationship("PublicationRecord", back_populates="question", uselist=False)


class QuestionMessage(Base):
    __tablename__ = "question_messages"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    question_id = Column(String(36), ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    sender_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    message_type = Column(String(32), default="QUESTION")
    content = Column(Text, nullable=False)
    attachment_url = Column(String(255), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)

    question = relationship("Question", back_populates="messages")
    sender = relationship("User")


class Attachment(Base):
    __tablename__ = "attachments"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    question_id = Column(String(36), ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    file_id = Column(String(255), nullable=True)
    file_name = Column(String(255), nullable=False)
    file_type = Column(String(64), nullable=False)
    file_size = Column(Integer, nullable=True)
    file_path = Column(String(500), nullable=False)
    uploaded_at = Column(DateTime(timezone=True), default=utc_now)

    question = relationship("Question", back_populates="attachments")


class AIClassification(Base):
    __tablename__ = "ai_classifications"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    question_id = Column(String(36), ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    suggested_department_id = Column(String(36), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True)
    suggested_specialization_id = Column(String(36), ForeignKey("specializations.id", ondelete="SET NULL"), nullable=True)
    confidence_score = Column(Float, nullable=False)
    urgency_suggestion = Column(String(32), default="ROUTINE")
    sensitivity_flags = Column(JSON, default=list)
    explanation = Column(Text, nullable=True)
    model_version = Column(String(64), default="v1.0")
    is_approved = Column(Boolean, default=False)
    reviewed_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)

    question = relationship("Question", back_populates="ai_classifications")
    suggested_department = relationship("Department", lazy="selectin")
    suggested_specialization = relationship("Specialization", lazy="selectin")


class Assignment(Base):
    __tablename__ = "assignments"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    question_id = Column(String(36), ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    expert_id = Column(String(36), ForeignKey("expert_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    assigned_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    assignment_method = Column(String(32), default="MANUAL")
    assignment_status = Column(String(32), default="PENDING")
    eligibility_snapshot = Column(JSON, nullable=True)
    decline_reason = Column(Text, nullable=True)
    accepted_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)

    question = relationship("Question", back_populates="assignments", lazy="selectin")
    expert = relationship("ExpertProfile", back_populates="assignments", lazy="selectin")


class Answer(Base):
    __tablename__ = "answers"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    question_id = Column(String(36), ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    expert_id = Column(String(36), ForeignKey("expert_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    answer_text = Column(Text, nullable=False)
    answer_status = Column(String(32), default="DRAFT")
    submitted_at = Column(DateTime(timezone=True), nullable=True)
    sent_at = Column(DateTime(timezone=True), nullable=True)
    delivery_status = Column(String(32), default="PENDING", nullable=True, index=True)
    delivery_claimed_at = Column(DateTime(timezone=True), nullable=True)
    delivery_claim_token = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    question = relationship("Question", back_populates="answers", lazy="selectin")
    expert = relationship("ExpertProfile", back_populates="answers", lazy="selectin")
    reviews = relationship("AnswerReview", back_populates="answer", cascade="all, delete-orphan", lazy="selectin")


class AnswerReview(Base):
    __tablename__ = "answer_reviews"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    answer_id = Column(String(36), ForeignKey("answers.id", ondelete="CASCADE"), nullable=False, index=True)
    reviewer_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    review_decision = Column(String(32), nullable=False)
    review_comment = Column(Text, nullable=True)
    reviewed_at = Column(DateTime(timezone=True), default=utc_now)

    answer = relationship("Answer", back_populates="reviews")
    reviewer = relationship("User", lazy="selectin")


class PublicationRecord(Base):
    __tablename__ = "publication_records"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    question_id = Column(String(36), ForeignKey("questions.id", ondelete="CASCADE"), unique=True, nullable=False)
    answer_id = Column(String(36), ForeignKey("answers.id", ondelete="CASCADE"), nullable=False)
    sender_consent = Column(Boolean, default=False)
    anonymization_status = Column(Boolean, default=False)
    anonymized_text = Column(Text, nullable=True)
    approved_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    channel_id = Column(String(128), nullable=True)
    telegram_message_id = Column(String(64), nullable=True)
    published_at = Column(DateTime(timezone=True), nullable=True)
    publication_status = Column(String(32), default="PENDING")

    question = relationship("Question", back_populates="publication_record")
    answer = relationship("Answer")


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    recipient_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = Column(String(36), ForeignKey("questions.id", ondelete="SET NULL"), nullable=True)
    notification_type = Column(String(64), nullable=False)
    message = Column(Text, nullable=False)
    delivery_status = Column(String(32), default="PENDING")
    sent_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)

    recipient = relationship("User", back_populates="notifications")
    question = relationship("Question")


class ConsentRecord(Base):
    __tablename__ = "consent_records"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    question_id = Column(String(36), ForeignKey("questions.id", ondelete="CASCADE"), nullable=True)
    consent_type = Column(String(64), default="PUBLICATION")
    consent_given = Column(Boolean, default=False)
    consent_text = Column(Text, nullable=True)
    recorded_at = Column(DateTime(timezone=True), default=utc_now)

    user = relationship("User")


class ExpertAvailability(Base):
    __tablename__ = "expert_availability"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    expert_id = Column(String(36), ForeignKey("expert_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    day_of_week = Column(Integer, nullable=False)
    start_time = Column(String(8), nullable=False)
    end_time = Column(String(8), nullable=False)
    is_active = Column(Boolean, default=True)
    notes = Column(String(255), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    expert = relationship("ExpertProfile", back_populates="availability_schedules")


class EscalationEvent(Base):
    __tablename__ = "escalation_events"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    question_id = Column(String(36), ForeignKey("questions.id", ondelete="CASCADE"), nullable=False, index=True)
    escalated_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    escalated_to = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    reason = Column(Text, nullable=False)
    severity = Column(String(32), default="HIGH")
    status = Column(String(32), default="OPEN")
    resolved_at = Column(DateTime(timezone=True), nullable=True)
    resolution_notes = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)

    question = relationship("Question", back_populates="escalations")


class SystemSetting(Base):
    __tablename__ = "system_settings"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    setting_key = Column(String(128), unique=True, nullable=False, index=True)
    setting_value = Column(Text, nullable=False)
    description = Column(String(255), nullable=True)
    updated_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at = Column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    actor_id = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    action = Column(String(64), nullable=False, index=True)
    entity_type = Column(String(64), nullable=False, index=True)
    entity_id = Column(String(64), nullable=True, index=True)
    previous_values = Column(JSON, nullable=True)
    new_values = Column(JSON, nullable=True)
    ip_address = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, index=True)

    actor = relationship("User")


class ExpertLinkToken(Base):
    """
    Single-use, time-limited token that lets an expert securely link their
    Telegram account to their existing email/password account.

    Security properties:
    - 48-character cryptographically random token (URL-safe base64 from secrets module).
    - Valid for 24 hours from creation (expires_at).
    - Single-use: consumed_at is set on first use; subsequent uses are rejected.
    - Bound to a specific user_id: the backend verifies the token belongs to the
      expert before writing the telegram_user_id.
    - Generated only by SUPER_ADMIN or SUB_ADMIN; never by the expert themselves.
    - Telegram IDs are written to users.telegram_user_id only after the token is
      validated — never trusting a Telegram ID supplied directly.
    """
    __tablename__ = "expert_link_tokens"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token = Column(String(64), unique=True, nullable=False, index=True)
    created_by = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    consumed_at = Column(DateTime(timezone=True), nullable=True)
    consumed_by_telegram_id = Column(String(64), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now)

    user = relationship("User", foreign_keys=[user_id])
    creator = relationship("User", foreign_keys=[created_by])


class ProcessedTelegramUpdate(Base):
    __tablename__ = "processed_telegram_updates"

    update_id = Column(BigInteger, primary_key=True, autoincrement=False)
    status = Column(String(16), nullable=False, default="PROCESSING")
    processing_token = Column(String(36), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    completed_at = Column(DateTime(timezone=True), nullable=True)
