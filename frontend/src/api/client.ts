import {
  Question,
  Department,
  ExpertProfile,
  ExpertProfileDetail,
  ExpertWorkload,
  ExpertAvailabilitySchedule,
  DashboardMetrics,
  User,
  AuditLog,
  BotConfig,
  BotTopicItem,
  BotMonitoringStatus,
} from '../types';

export function resolveApiBase(envBase?: string): string {
  const trimmed = envBase?.trim().replace(/\/+$/, '');
  return trimmed ? `${trimmed}/api/v1` : '/api/v1';
}

const API_BASE = resolveApiBase(import.meta.env.VITE_API_BASE_URL);

export class ApiError extends Error {
  status: number;
  data: any;

  constructor(status: number, message: string, data?: any) {
    super(message);
    this.status = status;
    this.data = data;
  }
}

function getAuthHeader(): Record<string, string> {
  const token = localStorage.getItem('expert_platform_token');
  if (token) {
    return { Authorization: `Bearer ${token}` };
  }
  return {};
}

async function request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
  const headers = {
    'Content-Type': 'application/json',
    ...getAuthHeader(),
    ...options.headers,
  };

  const response = await fetch(`${API_BASE}${endpoint}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let errorDetail = 'የኔትወርክ ወይም የአገልግሎት ስህተት አጋጥሟል';
    let errorData = null;
    try {
      errorData = await response.json();
      if (errorData.detail) {
        errorDetail = typeof errorData.detail === 'string' ? errorData.detail : JSON.stringify(errorData.detail);
      }
    } catch {
      // Non-JSON response
    }
    if (response.status === 401) {
      localStorage.removeItem('expert_platform_token');
      localStorage.removeItem('expert_platform_user');
      window.dispatchEvent(new Event('auth-expired'));
    }
    throw new ApiError(response.status, errorDetail, errorData);
  }

  if (response.status === 204 || response.status === 205) {
    return undefined as T;
  }

  const contentLength = response.headers?.get?.('content-length');
  if (contentLength === '0') {
    return undefined as T;
  }

  const text = await response.text();
  if (!text.trim()) {
    return undefined as T;
  }

  return JSON.parse(text) as T;
}

export const api = {
  // Auth
  async login(username: string, password: string) {
    const data = await request<{
      access_token: string;
      user_id: string;
      full_name: string;
      email: string;
      roles: string[];
      departments: string[];
    }>('/auth/login/json', {
      method: 'POST',
      body: JSON.stringify({ username, password }),
    });
    localStorage.setItem('expert_platform_token', data.access_token);
    return data;
  },

  async getMe(): Promise<User> {
    return request<User>('/auth/me');
  },

  logout() {
    localStorage.removeItem('expert_platform_token');
    localStorage.removeItem('expert_platform_user');
  },

  // Dashboard & Analytics
  async getDashboardMetrics(): Promise<DashboardMetrics> {
    return request<DashboardMetrics>('/analytics/dashboard');
  },

  // Questions
  async getQuestions(params?: { status?: string; department_id?: string; urgency?: string; limit?: number; offset?: number }): Promise<Question[]> {
    const query = new URLSearchParams();
    if (params?.status) query.append('status', params.status);
    if (params?.department_id) query.append('department_id', params.department_id);
    if (params?.urgency) query.append('urgency', params.urgency);
    if (params?.limit) query.append('limit', params.limit.toString());
    if (params?.offset) query.append('offset', params.offset.toString());
    const qs = query.toString() ? `?${query.toString()}` : '';
    return request<Question[]>(`/questions${qs}`);
  },

  async getQuestion(id: string): Promise<Question> {
    return request<Question>(`/questions/${id}`);
  },

  async classifyQuestion(id: string, payload: { primary_department_id: string; secondary_department_id?: string; approved_specialization_id?: string; urgency_level?: string; confidentiality_level?: string }) {
    return request<Question>(`/questions/${id}/classify`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  },

  async updateQuestionStatus(id: string, status: string, reason?: string) {
    return request<Question>(`/questions/${id}/status`, {
      method: 'PUT',
      body: JSON.stringify({ status, reason }),
    });
  },

  // Departments
  async getDepartments(includeInactive = false): Promise<Department[]> {
    const qs = includeInactive ? '?include_inactive=true' : '';
    return request<Department[]>(`/departments${qs}`);
  },

  async createDepartment(payload: { name_am: string; name_en: string; description?: string }) {
    return request<Department>('/departments', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  async updateDepartment(id: string, payload: { name_am?: string; name_en?: string; description?: string; is_active?: boolean }) {
    return request<Department>(`/departments/${id}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  },

  async deleteOrArchiveDepartment(id: string): Promise<{ status: string; id: string; detail: string }> {
    return request<{ status: string; id: string; detail: string }>(`/departments/${id}`, {
      method: 'DELETE',
    });
  },

  async archiveQuestion(id: string): Promise<{ status: string; id: string }> {
    return request<{ status: string; id: string }>(`/questions/${id}`, {
      method: 'DELETE',
    });
  },

  async bulkArchiveQuestions(questionIds: string[]): Promise<{ archived_count: number }> {
    return request<{ archived_count: number }>('/questions/bulk-delete', {
      method: 'POST',
      body: JSON.stringify({ question_ids: questionIds }),
    });
  },

  async exportQuestionsPdf(payload: { question_ids?: string[]; department_id?: string }): Promise<Blob> {
    const res = await fetch(`${API_BASE}/questions/export-pdf`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...getAuthHeader(),
      },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: 'PDF export failed' }));
      throw new Error(err.detail || 'PDF export failed');
    }
    return res.blob();
  },

  // Experts & Users
  async getExperts(department_id?: string): Promise<ExpertProfile[]> {
    const qs = department_id ? `?department_id=${department_id}` : '';
    return request<ExpertProfile[]>(`/users/experts${qs}`);
  },

  async getExpertDetail(expert_id: string): Promise<ExpertProfileDetail> {
    return request<ExpertProfileDetail>(`/users/experts/${expert_id}`);
  },

  async updateExpertProfile(expert_id: string, payload: Partial<ExpertProfile>): Promise<ExpertProfile> {
    return request<ExpertProfile>(`/users/experts/${expert_id}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  },

  async verifyExpert(expert_id: string, verification_status: string, notes?: string): Promise<ExpertProfile> {
    return request<ExpertProfile>(`/users/experts/${expert_id}/verify`, {
      method: 'POST',
      body: JSON.stringify({ verification_status, notes }),
    });
  },

  async setExpertAvailability(expert_id: string, status: string): Promise<ExpertProfile> {
    return request<ExpertProfile>(`/users/experts/${expert_id}/availability?status_str=${status}`, {
      method: 'PUT',
    });
  },

  async getExpertWorkload(expert_id: string): Promise<ExpertWorkload> {
    return request<ExpertWorkload>(`/users/experts/${expert_id}/workload`);
  },

  async getWorkloadSummary(department_id?: string): Promise<ExpertWorkload[]> {
    const qs = department_id ? `?department_id=${department_id}` : '';
    return request<ExpertWorkload[]>(`/users/experts/workload-summary${qs}`);
  },

  async addExpertSchedule(expert_id: string, schedule: Omit<ExpertAvailabilitySchedule, 'id' | 'expert_id' | 'updated_at'>): Promise<ExpertAvailabilitySchedule> {
    return request<ExpertAvailabilitySchedule>(`/users/experts/${expert_id}/schedules`, {
      method: 'POST',
      body: JSON.stringify(schedule),
    });
  },

  async deleteExpertSchedule(expert_id: string, schedule_id: string): Promise<{ status: string; message: string }> {
    return request<{ status: string; message: string }>(`/users/experts/${expert_id}/schedules/${schedule_id}`, {
      method: 'DELETE',
    });
  },

  async assignExpertSpecializations(expert_id: string, specialization_ids: string[]) {
    return request<any>(`/users/experts/${expert_id}/specializations`, {
      method: 'POST',
      body: JSON.stringify({ specialization_ids }),
    });
  },

  async deleteExpertSpecialization(expert_id: string, spec_id: string) {
    return request<any>(`/users/experts/${expert_id}/specializations/${spec_id}`, {
      method: 'DELETE',
    });
  },

  async getUsers(role_name?: string): Promise<User[]> {
    const qs = role_name ? `?role_name=${role_name}` : '';
    return request<User[]>(`/users${qs}`);
  },

  async getUser(user_id: string): Promise<User> {
    return request<User>(`/users/${user_id}`);
  },

  async createUser(payload: {
    email?: string;
    full_name: string;
    phone_number?: string;
    password?: string;
    role_names: string[];
    department_ids?: string[];
    language?: string;
    account_status?: string;
    is_active?: boolean;
  }): Promise<User> {
    return request<User>('/users', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  async updateUser(
    user_id: string,
    payload: {
      full_name?: string;
      phone_number?: string;
      password?: string;
      role_names?: string[];
      department_ids?: string[];
      language?: string;
      account_status?: string;
      is_active?: boolean;
    }
  ): Promise<User> {
    return request<User>(`/users/${user_id}`, {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  },

  async deleteUser(user_id: string): Promise<void> {
    return request<void>(`/users/${user_id}`, {
      method: 'DELETE',
    });
  },

  async permanentlyDeleteUser(user_id: string): Promise<{
    user_id: string;
    outcome: string;
    historical_records_preserved: number;
    detail: string;
  }> {
    return request(`/users/${user_id}/permanent`, {
      method: 'DELETE',
    });
  },

  // Assignments
  async assignExpert(payload: { question_id: string; expert_id: string; assignment_method?: string }) {
    return request<any>('/assignments', {
      method: 'POST',
      body: JSON.stringify({
        ...payload,
        assignment_method: payload.assignment_method || 'MANUAL',
      }),
    });
  },

  async respondAssignment(assignment_id: string, action: 'ACCEPT' | 'DECLINE', reason?: string) {
    return request<any>(`/assignments/${assignment_id}/respond`, {
      method: 'POST',
      body: JSON.stringify({ action, reason }),
    });
  },

  // Answers
  async submitAnswer(payload: { question_id: string; answer_text: string; submit_for_review: boolean }) {
    return request<any>('/answers', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  // Reviews
  async reviewAnswer(answer_id: string, payload: { review_decision: 'APPROVED' | 'REJECTED' | 'CHANGES_REQUESTED'; review_comment?: string }) {
    return request<any>(`/reviews/answer/${answer_id}`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  // Audit Logs
  async getAuditLogs(entity_type?: string): Promise<AuditLog[]> {
    const qs = entity_type ? `?entity_type=${entity_type}` : '';
    return request<AuditLog[]>(`/audit${qs}`);
  },

  // Telegram Bot Management (Super Admin)
  async getBotConfig(): Promise<BotConfig> {
    return request<BotConfig>('/bot-management/config');
  },

  async updateBotConfig(payload: Partial<BotConfig>): Promise<BotConfig> {
    return request<BotConfig>('/bot-management/config', {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  },

  async getBotTopics(): Promise<{ topics: BotTopicItem[] }> {
    return request<{ topics: BotTopicItem[] }>('/bot-management/topics');
  },

  async updateBotTopics(topics: BotTopicItem[]): Promise<{ topics: BotTopicItem[] }> {
    return request<{ topics: BotTopicItem[] }>('/bot-management/topics', {
      method: 'PUT',
      body: JSON.stringify({ topics }),
    });
  },

  async updateBotTopicMapping(payload: {
    topic_code: string;
    new_target_department_name: string;
    confirm_mapping_change: boolean;
    reason: string;
  }): Promise<{ topics: BotTopicItem[] }> {
    return request<{ topics: BotTopicItem[] }>('/bot-management/topics/mapping', {
      method: 'PUT',
      body: JSON.stringify(payload),
    });
  },

  async updateBotToken(newToken: string): Promise<{
    success: boolean;
    masked_token: string;
    restart_required: boolean;
    message: string;
  }> {
    return request<any>('/bot-management/token', {
      method: 'POST',
      body: JSON.stringify({ new_token: newToken }),
    });
  },

  async getBotStatus(): Promise<BotMonitoringStatus> {
    return request<BotMonitoringStatus>('/bot-management/status');
  },
};

