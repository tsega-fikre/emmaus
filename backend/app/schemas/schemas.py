from typing import Optional, List, Any, Union, Dict
from datetime import datetime
from pydantic import BaseModel, EmailStr, Field


# ==============================================================================
# Authentication & Token Schemas
# ==============================================================================
class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    full_name: str
    email: Optional[str] = None
    roles: List[str]
    departments: List[str] = []


class TokenPayload(BaseModel):
    sub: Optional[str] = None
    exp: Optional[int] = None


class LoginRequest(BaseModel):
    username: str  # email or telegram_id
    password: str


# ==============================================================================
# User Schemas
# ==============================================================================
class UserRoleResponse(BaseModel):
    id: str
    role_id: str
    role_name: str
    department_id: Optional[str] = None
    department_name: Optional[str] = None

    class Config:
        from_attributes = True


class UserBase(BaseModel):
    email: Optional[EmailStr] = None
    full_name: str
    phone_number: Optional[str] = None
    telegram_user_id: Optional[str] = None
    language: str = "am"
    account_status: str = "ACTIVE"
    is_active: bool = True


class UserCreate(UserBase):
    password: Optional[str] = None
    role_names: List[str] = ["QUESTION_SENDER"]
    department_ids: List[str] = []


class UserUpdate(BaseModel):
    full_name: Optional[str] = None
    phone_number: Optional[str] = None
    language: Optional[str] = None
    account_status: Optional[str] = None
    is_active: Optional[bool] = None
    password: Optional[str] = None
    role_names: Optional[List[str]] = None
    department_ids: Optional[List[str]] = None


class UserResponse(BaseModel):
    id: str
    email: Optional[EmailStr] = None
    full_name: str
    phone_number: Optional[str] = None
    language: str = "am"
    account_status: str = "ACTIVE"
    is_active: bool = True
    created_at: datetime
    updated_at: datetime
    roles: List[UserRoleResponse] = []

    class Config:
        from_attributes = True


class UserProfileResponse(BaseModel):
    id: str
    email: Optional[EmailStr] = None
    full_name: str
    phone_number: Optional[str] = None
    language: str = "am"
    account_status: str = "ACTIVE"
    is_active: bool = True
    roles: List[UserRoleResponse] = []
    expert_profile_id: Optional[str] = None

    class Config:
        from_attributes = True


# ==============================================================================
# Department & Specialization Schemas
# ==============================================================================
class SpecializationBase(BaseModel):
    name_am: str
    name_en: Optional[str] = None
    name_om: Optional[str] = None
    description: Optional[str] = None
    is_active: bool = True


class SpecializationCreate(SpecializationBase):
    department_id: str


class SpecializationResponse(SpecializationBase):
    id: str
    department_id: str
    created_at: datetime

    class Config:
        from_attributes = True


class DepartmentBase(BaseModel):
    name_am: str
    name_en: str
    name_om: Optional[str] = None
    description: Optional[str] = None
    description_en: Optional[str] = None
    description_om: Optional[str] = None
    department_head_id: Optional[str] = None
    deputy_head_id: Optional[str] = None
    deputy_can_assign: bool = False
    is_active: bool = True


class DepartmentCreate(DepartmentBase):
    pass


class DepartmentUpdate(BaseModel):
    name_am: Optional[str] = None
    name_en: Optional[str] = None
    name_om: Optional[str] = None
    description: Optional[str] = None
    description_en: Optional[str] = None
    description_om: Optional[str] = None
    department_head_id: Optional[str] = None
    deputy_head_id: Optional[str] = None
    deputy_can_assign: Optional[bool] = None
    is_active: Optional[bool] = None


class DepartmentResponse(DepartmentBase):
    id: str
    created_at: datetime
    deputy_can_assign: bool = False
    specializations: List[SpecializationResponse] = []

    class Config:
        from_attributes = True


# ==============================================================================
# Expert Profile Schemas
# ==============================================================================
class ExpertSpecializationResponse(BaseModel):
    id: str
    specialization_id: str
    specialization_name: str
    verification_status: str

    class Config:
        from_attributes = True


class ExpertProfileBase(BaseModel):
    professional_title: Optional[str] = None
    qualifications: Optional[str] = None
    experience: Optional[str] = None
    maximum_pending_questions: int = 5
    availability_status: str = "AVAILABLE"  # AVAILABLE, BUSY, AWAY, UNAVAILABLE


class ExpertProfileCreate(ExpertProfileBase):
    user_id: str
    specialization_ids: List[str] = []


class ExpertProfileUpdate(BaseModel):
    professional_title: Optional[str] = None
    qualifications: Optional[str] = None
    experience: Optional[str] = None
    maximum_pending_questions: Optional[int] = None
    availability_status: Optional[str] = None
    verification_status: Optional[str] = None


class ExpertProfileResponse(ExpertProfileBase):
    id: str
    user_id: str
    verification_status: str
    verified_at: Optional[datetime] = None
    user_full_name: Optional[str] = None
    department_name: Optional[str] = None
    specializations: List[ExpertSpecializationResponse] = []
    active_assignments_count: int = 0

    class Config:
        from_attributes = True


class ExpertAvailabilityScheduleCreate(BaseModel):
    day_of_week: int  # 0 = Monday, 6 = Sunday
    start_time: str  # "09:00"
    end_time: str  # "17:00"
    is_active: bool = True
    notes: Optional[str] = None


class ExpertAvailabilityScheduleResponse(BaseModel):
    id: str
    expert_id: str
    day_of_week: int
    start_time: str
    end_time: str
    is_active: bool
    notes: Optional[str] = None
    updated_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class ExpertVerificationRequest(BaseModel):
    verification_status: str  # VERIFIED, REJECTED, SUSPENDED
    notes: Optional[str] = None


class ExpertSpecializationAssignRequest(BaseModel):
    specialization_ids: List[str]


class ExpertWorkloadResponse(BaseModel):
    expert_id: str
    expert_name: str
    department_id: Optional[str] = None
    department_name: Optional[str] = None
    availability_status: str
    verification_status: str
    maximum_pending_questions: int
    active_questions_count: int
    utilization_rate: float
    is_at_capacity: bool
    assigned_tickets: List[str] = []


class ExpertProfileDetailResponse(ExpertProfileResponse):
    email: Optional[str] = None
    phone_number: Optional[str] = None
    department_id: Optional[str] = None
    schedules: List[ExpertAvailabilityScheduleResponse] = []
    workload: Optional[ExpertWorkloadResponse] = None


# ==============================================================================
# Question & Ticket Schemas
# ==============================================================================
class QuestionCreate(BaseModel):
    question_text: str
    question_type: str = "TEXT"  # TEXT, VOICE, DOCUMENT
    attachment_reference: Optional[str] = None
    sender_telegram_id: Optional[Union[str, int]] = None
    sender_name: Optional[str] = "ቴሌግራም ተጠቃሚ"
    topic_hint: Optional[str] = None
    primary_department_id: Optional[str] = None
    telegram_update_id: Optional[int] = None


class QuestionClassificationUpdate(BaseModel):
    primary_department_id: str
    secondary_department_id: Optional[str] = None
    approved_specialization_id: Optional[str] = None
    urgency_level: Optional[str] = "ROUTINE"
    confidentiality_level: Optional[str] = "NORMAL"
    notes: Optional[str] = None


class QuestionStatusUpdate(BaseModel):
    status: str
    reason: Optional[str] = None


class AssignmentResponse(BaseModel):
    id: str
    question_id: str
    expert_id: str
    expert_name: Optional[str] = None
    assigned_by: Optional[str] = None
    assignment_method: str
    assignment_status: str
    decline_reason: Optional[str] = None
    accepted_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    created_at: datetime

    class Config:
        from_attributes = True


class AnswerResponse(BaseModel):
    id: str
    question_id: str
    expert_id: str
    expert_name: Optional[str] = None
    answer_text: str
    answer_status: str
    submitted_at: Optional[datetime] = None
    sent_at: Optional[datetime] = None
    delivery_status: Optional[str] = "PENDING"
    created_at: datetime

    class Config:
        from_attributes = True


class QuestionResponse(BaseModel):
    id: str
    ticket_number: str
    question_text: str
    question_type: str
    attachment_reference: Optional[str] = None
    telegram_update_id: Optional[int] = None
    primary_department_id: Optional[str] = None
    primary_department_name: Optional[str] = None
    secondary_department_id: Optional[str] = None
    approved_specialization_id: Optional[str] = None
    approved_specialization_name: Optional[str] = None
    urgency_level: str
    confidentiality_level: str
    status: str
    created_at: datetime
    updated_at: datetime
    current_assignment: Optional[AssignmentResponse] = None
    current_answer: Optional[AnswerResponse] = None

    class Config:
        from_attributes = True


# ==============================================================================
# Assignment Request Schemas
# ==============================================================================
class AssignmentCreate(BaseModel):
    question_id: str
    expert_id: str
    assignment_method: str = "MANUAL"


class AssignmentActionRequest(BaseModel):
    action: str  # ACCEPT, DECLINE
    reason: Optional[str] = None


# ==============================================================================
# Answer & Review Schemas
# ==============================================================================
class AnswerCreate(BaseModel):
    question_id: str
    answer_text: str
    submit_for_review: bool = False


class ReviewCreate(BaseModel):
    review_decision: str  # APPROVED, REJECTED, CHANGES_REQUESTED
    review_comment: Optional[str] = None


class ReviewResponse(BaseModel):
    id: str
    answer_id: str
    reviewer_id: Optional[str] = None
    reviewer_name: Optional[str] = None
    review_decision: str
    review_comment: Optional[str] = None
    reviewed_at: datetime

    class Config:
        from_attributes = True


# ==============================================================================
# Publication Schemas
# ==============================================================================
class PublicationCreate(BaseModel):
    question_id: str
    answer_id: str
    sender_consent: bool = True
    anonymization_status: bool = True
    anonymized_text: str
    channel_id: Optional[str] = None


class PublicationResponse(BaseModel):
    id: str
    question_id: str
    answer_id: str
    sender_consent: bool
    anonymization_status: bool
    anonymized_text: Optional[str] = None
    publication_status: str
    published_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ==============================================================================
# Audit & System Settings Schemas
# ==============================================================================
class AuditLogResponse(BaseModel):
    id: str
    actor_id: Optional[str] = None
    actor_name: Optional[str] = None
    action: str
    entity_type: str
    entity_id: Optional[str] = None
    previous_values: Optional[Any] = None
    new_values: Optional[Any] = None
    ip_address: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class SystemSettingResponse(BaseModel):
    id: str
    setting_key: str
    setting_value: str
    description: Optional[str] = None
    updated_at: datetime

    class Config:
        from_attributes = True


class SystemSettingUpdate(BaseModel):
    setting_value: str


# ==============================================================================
# Phase 6: Answer Delivery Schemas
# ==============================================================================
class AnswerDeliveryRequest(BaseModel):
    force_redeliver: bool = False


class AnswerDeliveryResponse(BaseModel):
    answer_id: str
    question_id: str
    delivery_status: str  # DELIVERED, PENDING_BOT, SKIPPED_NO_TELEGRAM, FAILED
    message: str


class PublicationApprovalRequest(BaseModel):
    approve: bool
    comment: Optional[str] = None


class ConsentUpdateRequest(BaseModel):
    sender_consent: bool


# ==============================================================================
# Telegram Bot Management Schemas (Super Admin)
# ==============================================================================
class BotConfigResponse(BaseModel):
    bot_name: str
    bot_username: str
    support_contact: str
    maintenance_mode: bool
    welcome_message: Dict[str, str]
    main_menu_message: Dict[str, str]
    about_text: Dict[str, str]
    contact_support_text: Dict[str, str]
    maintenance_message: Dict[str, str]
    masked_token: str
    updated_at: Optional[datetime] = None


class BotConfigUpdate(BaseModel):
    bot_name: Optional[str] = None
    bot_username: Optional[str] = None
    support_contact: Optional[str] = None
    maintenance_mode: Optional[bool] = None
    welcome_message: Optional[Dict[str, str]] = None
    main_menu_message: Optional[Dict[str, str]] = None
    about_text: Optional[Dict[str, str]] = None
    contact_support_text: Optional[Dict[str, str]] = None
    maintenance_message: Optional[Dict[str, str]] = None


class TopicItem(BaseModel):
    code: str
    labels: Dict[str, str]
    descriptions: Dict[str, str]
    target_department_name: str
    is_active: bool = True


class TopicListResponse(BaseModel):
    topics: List[TopicItem]


class TopicListUpdate(BaseModel):
    topics: List[TopicItem]


class TopicMappingUpdateRequest(BaseModel):
    topic_code: str
    new_target_department_name: str
    confirm_mapping_change: bool
    reason: str


class BotTokenUpdateRequest(BaseModel):
    new_token: str


class BotTokenUpdateResponse(BaseModel):
    success: bool
    masked_token: str
    restart_required: bool
    message: str


class BotMonitoringError(BaseModel):
    id: str
    ticket_number: Optional[str] = None
    message: str
    type: str
    created_at: Optional[str] = None


class BotMonitoringStatusResponse(BaseModel):
    connection_status: str
    polling_status: str
    last_connection: Optional[datetime] = None
    registered_users: int
    total_questions_received: int
    delivery_failures: int
    recent_errors: List[BotMonitoringError] = []
    bot_info: Dict[str, Any] = {}


# ==============================================================================
# Consent Schemas — Stage 1: Telegram Sender Consent
# ==============================================================================

class TelegramConsentRequest(BaseModel):
    """Body for POST /consent/telegram — record explicit sender consent or decline."""
    question_id: str
    consent_given: bool
    language: str = "am"  # "am" | "en" | "om" — determines consent wording presented


class TelegramConsentWithdrawRequest(BaseModel):
    """Body for POST /consent/telegram/withdraw — sender revokes a prior grant."""
    question_id: str
    reason: Optional[str] = None


class ConsentStatusResponse(BaseModel):
    """Response for GET /consent/telegram/status/{question_id}."""
    question_id: str
    has_consent: bool
    has_any_record: bool
    recorded_at: Optional[datetime] = None

    class Config:
        from_attributes = True


