export interface UserRole {
  id: string;
  role_id: string;
  role_name: string;
  department_id?: string | null;
  department_name?: string | null;
}

export interface User {
  id: string;
  email?: string | null;
  full_name: string;
  phone_number?: string | null;
  telegram_user_id?: string | null;
  language: string;
  account_status: string;
  is_active: boolean;
  roles: UserRole[];
  created_at: string;
}

export interface Specialization {
  id: string;
  department_id: string;
  name_am: string;
  name_en?: string | null;
  name_om?: string | null;
  description?: string | null;
  is_active: boolean;
  created_at: string;
}

export interface Department {
  id: string;
  name_am: string;
  name_en: string;
  name_om?: string | null;
  description?: string | null;
  description_en?: string | null;
  description_om?: string | null;
  department_head_id?: string | null;
  deputy_head_id?: string | null;
  is_active: boolean;
  created_at: string;
  specializations: Specialization[];
}

export interface ExpertAvailabilitySchedule {
  id: string;
  expert_id: string;
  day_of_week: number;
  start_time: string;
  end_time: string;
  is_active: boolean;
  notes?: string | null;
  updated_at?: string | null;
}

export interface ExpertWorkload {
  expert_id: string;
  expert_name: string;
  department_id?: string | null;
  department_name?: string | null;
  availability_status: string;
  verification_status: string;
  maximum_pending_questions: number;
  active_questions_count: number;
  utilization_rate: number;
  is_at_capacity: boolean;
  assigned_tickets: string[];
}

export interface ExpertProfile {
  id: string;
  user_id: string;
  user_full_name?: string | null;
  department_name?: string | null;
  professional_title?: string | null;
  qualifications?: string | null;
  experience?: string | null;
  maximum_pending_questions: number;
  availability_status: 'AVAILABLE' | 'BUSY' | 'AWAY' | 'ON_LEAVE' | 'UNAVAILABLE';
  verification_status: 'PENDING' | 'VERIFIED' | 'REJECTED' | 'SUSPENDED';
  verified_at?: string | null;
  active_assignments_count?: number;
  specializations: {
    id: string;
    specialization_id: string;
    specialization_name: string;
    verification_status: string;
  }[];
}

export interface ExpertProfileDetail extends ExpertProfile {
  email?: string | null;
  phone_number?: string | null;
  department_id?: string | null;
  schedules: ExpertAvailabilitySchedule[];
  workload?: ExpertWorkload | null;
}

export interface Question {
  id: string;
  ticket_number: string;
  sender_id?: string;
  sender_name?: string | null;
  question_text: string;
  question_type: string;
  attachment_reference?: string | null;
  primary_department_id?: string | null;
  primary_department_name?: string | null;
  secondary_department_id?: string | null;
  approved_specialization_id?: string | null;
  approved_specialization_name?: string | null;
  urgency_level: 'ROUTINE' | 'URGENT' | 'EMERGENCY';
  confidentiality_level: 'NORMAL' | 'SENSITIVE' | 'HIGHLY_CONFIDENTIAL';
  status: string;
  created_at: string;
  updated_at: string;
  current_assignment?: Assignment | null;
  current_answer?: Answer | null;
}

export interface Assignment {
  id: string;
  question_id: string;
  expert_id: string;
  expert_name?: string | null;
  assigned_by?: string | null;
  assignment_method: string;
  assignment_status: 'PENDING' | 'ACCEPTED' | 'DECLINED' | 'REASSIGNED' | 'COMPLETED';
  decline_reason?: string | null;
  accepted_at?: string | null;
  completed_at?: string | null;
  created_at: string;
}

export interface Answer {
  id: string;
  question_id: string;
  expert_id: string;
  expert_name?: string | null;
  answer_text: string;
  answer_status: 'DRAFT' | 'SUBMITTED_FOR_REVIEW' | 'APPROVED' | 'REJECTED' | 'SENT';
  submitted_at?: string | null;
  sent_at?: string | null;
  /** Telegram delivery state: PENDING | CLAIMED | DELIVERED | FAILED | UNCERTAIN */
  delivery_status?: string | null;
  created_at: string;
}

export interface DashboardMetrics {
  total_questions: number;
  pending_classification: number;
  waiting_assignment: number;
  in_progress: number;
  in_review: number;
  completed: number;
  total_experts: number;
  department_stats: {
    department_id: string;
    department_name: string;
    question_count: number;
  }[];
}

export interface AuditLog {
  id: string;
  actor_id?: string | null;
  actor_name?: string | null;
  action: string;
  entity_type: string;
  entity_id?: string | null;
  previous_values?: any;
  new_values?: any;
  ip_address?: string | null;
  created_at: string;
}

export interface BotConfig {
  bot_name: string;
  bot_username: string;
  support_contact: string;
  maintenance_mode: boolean;
  welcome_message: Record<string, string>;
  main_menu_message: Record<string, string>;
  about_text: Record<string, string>;
  contact_support_text: Record<string, string>;
  maintenance_message: Record<string, string>;
  masked_token: string;
  updated_at?: string | null;
}

export interface BotTopicItem {
  code: string;
  labels: Record<string, string>;
  descriptions: Record<string, string>;
  target_department_name: string;
  is_active: boolean;
}

export interface BotMonitoringStatus {
  connection_status: string;
  polling_status: string;
  last_connection?: string | null;
  registered_users: number;
  total_questions_received: number;
  delivery_failures: number;
  recent_errors: {
    id: string;
    recipient_id: string;
    message: string;
    type: string;
    created_at?: string | null;
  }[];
  bot_info: {
    bot_name?: string;
    bot_username?: string;
    masked_token?: string;
    maintenance_mode?: boolean;
  };
}
