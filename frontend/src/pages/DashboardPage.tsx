import React, { useState, useEffect } from 'react';
import { Sidebar } from '../components/Sidebar';
import { Header } from '../components/Header';
import { Footer } from '../components/Footer';
import { HeroBanner } from '../components/HeroBanner';
import { StatCards } from '../components/StatCards';
import { ActivityChart } from '../components/ActivityChart';
import { RecentQuestionsCard } from '../components/RecentQuestionsCard';
import { ActiveExpertsCard } from '../components/ActiveExpertsCard';
import { PerformanceMetricsCard } from '../components/PerformanceMetricsCard';
import { QuestionDetailModal } from '../components/QuestionDetailModal';
import { AssignModal } from '../components/AssignModal';
import { AnswerModal } from '../components/AnswerModal';
import { ReviewModal } from '../components/ReviewModal';
import { ExpertDetailModal } from '../components/ExpertDetailModal';
import { UserModal } from '../components/UserModal';
import { DeactivateUserModal } from '../components/DeactivateUserModal';
import { BotManagementSection } from '../components/BotManagementSection';
import { api } from '../api/client';
import { Question, Department, ExpertProfile, DashboardMetrics, AuditLog, User } from '../types';
import { useLanguage } from '../contexts/LanguageContext';
import { useAuth } from '../contexts/AuthContext';
import { getDepartmentName, getDepartmentDescription, getSpecializationName } from '../locales';
import {
  Search,
  RefreshCw,
  UserPlus,
  UserX,
} from 'lucide-react';

export const DashboardPage: React.FC = () => {
  const { t, language } = useLanguage();
  const { hasRole, user } = useAuth();

  const isExpertOnly = hasRole('EXPERT') && !hasRole('SUPER_ADMIN', 'SUB_ADMIN', 'DEPARTMENT_HEAD');
  const [activeTab, setActiveTab] = useState<string>(isExpertOnly ? 'questions' : 'home');

  // Live Data States
  const [metrics, setMetrics] = useState<DashboardMetrics | null>(null);
  const [questions, setQuestions] = useState<Question[]>([]);
  const [departments, setDepartments] = useState<Department[]>([]);
  const [experts, setExperts] = useState<ExpertProfile[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([]);
  const [usersList, setUsersList] = useState<User[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [userActionMessage, setUserActionMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  // Filters for Questions Tab
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedDeptFilter, setSelectedDeptFilter] = useState('');
  const [selectedStatusFilter, setSelectedStatusFilter] = useState('');

  // Filters for Users Tab
  const [userRoleFilter, setUserRoleFilter] = useState('');
  const [userSearchTerm, setUserSearchTerm] = useState('');

  // Modals States
  const [selectedQuestion, setSelectedQuestion] = useState<Question | null>(null);
  const [assignModalQuestion, setAssignModalQuestion] = useState<Question | null>(null);
  const [answerModalQuestion, setAnswerModalQuestion] = useState<Question | null>(null);
  const [reviewModalQuestion, setReviewModalQuestion] = useState<Question | null>(null);
  const [selectedExpertId, setSelectedExpertId] = useState<string | null>(null);
  const [isExpertModalOpen, setIsExpertModalOpen] = useState<boolean>(false);
  const [isUserModalOpen, setIsUserModalOpen] = useState<boolean>(false);
  const [userToEdit, setUserToEdit] = useState<User | null>(null);
  const [userToDeactivate, setUserToDeactivate] = useState<User | null>(null);
  const [isDeactivatingUser, setIsDeactivatingUser] = useState<boolean>(false);
  const [deactivateUserError, setDeactivateUserError] = useState<string | null>(null);
  const [selectedQuestionIds, setSelectedQuestionIds] = useState<string[]>([]);
  const [exportingPdf, setExportingPdf] = useState<boolean>(false);
  const [deptFormOpen, setDeptFormOpen] = useState<boolean>(false);
  const [editingDept, setEditingDept] = useState<Department | null>(null);
  const [deptFormData, setDeptFormData] = useState({ name_am: '', name_en: '', description: '' });

  const isSuperAdmin = hasRole('SUPER_ADMIN');
  const isSubAdmin = hasRole('SUB_ADMIN');
  const isDeptHead = hasRole('DEPARTMENT_HEAD');

  const fetchData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [m, q, d, e] = await Promise.all([
        api.getDashboardMetrics().catch(() => null),
        api.getQuestions({ limit: 50 }).catch(() => []),
        api.getDepartments(isSuperAdmin).catch(() => []),
        api.getExperts().catch(() => []),
      ]);
      setMetrics(m);
      setQuestions(q);
      setDepartments(d);
      setExperts(e);

      if (activeTab === 'audit') {
        const logs = await api.getAuditLogs().catch(() => []);
        setAuditLogs(logs);
      } else if (activeTab === 'users') {
        const users = await api.getUsers().catch(() => []);
        setUsersList(users);
      }
    } catch (err: any) {
      setError(err.message || t.common.error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, [activeTab]);

  // Toggle user active / suspended status
  const handleToggleUserStatus = async (targetUser: User) => {
    setUserActionMessage(null);
    try {
      const newStatus = targetUser.is_active ? 'SUSPENDED' : 'ACTIVE';
      await api.updateUser(targetUser.id, {
        is_active: !targetUser.is_active,
        account_status: newStatus,
      });
      // Refresh users list
      const updated = await api.getUsers();
      setUsersList(updated);
      setUserActionMessage({ type: 'success', text: t.users.successUpdated });
    } catch (err: any) {
      setUserActionMessage({ type: 'error', text: err.message || t.common.error });
    }
  };

  // Open confirmation dialog to deactivate user — Super Admin only
  const handleRequestDeactivateUser = (targetUser: User) => {
    setUserActionMessage(null);
    setDeactivateUserError(null);
    setUserToDeactivate(targetUser);
  };

  // Deactivate user via existing DELETE /users/{id} soft-deactivation endpoint
  const handleConfirmDeactivateUser = async () => {
    if (!userToDeactivate) return;
    setIsDeactivatingUser(true);
    setDeactivateUserError(null);
    setUserActionMessage(null);
    const targetName = userToDeactivate.full_name;
    try {
      await api.deleteUser(userToDeactivate.id);
      const updated = await api.getUsers();
      setUsersList(updated);
      setUserToDeactivate(null);
      setUserActionMessage({
        type: 'success',
        text: `${targetName} — ${t.users.successDeactivated}`,
      });
    } catch (err: any) {
      const msg = err.message || t.common.error;
      setDeactivateUserError(msg);
      setUserActionMessage({
        type: 'error',
        text: msg,
      });
    } finally {
      setIsDeactivatingUser(false);
    }
  };

  // Filtered questions for questions tab
  const filteredQuestions = questions.filter((q) => {
    // If expert-only role, only show questions assigned to this expert (or all if unassigned in demo)
    const matchesSearch =
      q.question_text.toLowerCase().includes(searchTerm.toLowerCase()) ||
      q.ticket_number.toLowerCase().includes(searchTerm.toLowerCase()) ||
      (q.sender_name && q.sender_name.toLowerCase().includes(searchTerm.toLowerCase()));
    const matchesDept = !selectedDeptFilter || q.primary_department_id === selectedDeptFilter;
    const matchesStatus = !selectedStatusFilter || q.status === selectedStatusFilter;
    return matchesSearch && matchesDept && matchesStatus;
  });

  // Filtered users for users tab
  const filteredUsers = usersList.filter((u) => {
    const matchesSearch =
      u.full_name.toLowerCase().includes(userSearchTerm.toLowerCase()) ||
      (u.email && u.email.toLowerCase().includes(userSearchTerm.toLowerCase())) ||
      (u.phone_number && u.phone_number.includes(userSearchTerm));
    const matchesRole =
      !userRoleFilter || u.roles?.some((r) => r.role_name === userRoleFilter);
    return matchesSearch && matchesRole;
  });

  // Departments visible according to role permissions (Department Head sees their authorized departments)
  const visibleDepartments = departments.filter((dept) => {
    if (hasRole('SUPER_ADMIN', 'SUB_ADMIN')) return true;
    if (hasRole('DEPARTMENT_HEAD')) {
      return user?.roles?.some((r) => r.department_id === dept.id);
    }
    return true;
  });

  const canDeleteQuestions = isSuperAdmin || isSubAdmin;
  const canExportPdf = isDeptHead || isSuperAdmin || isSubAdmin;

  const handleToggleQuestionSelect = (id: string) => {
    setSelectedQuestionIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handleSelectAllQuestions = () => {
    if (selectedQuestionIds.length === filteredQuestions.length) {
      setSelectedQuestionIds([]);
    } else {
      setSelectedQuestionIds(filteredQuestions.map((q) => q.id));
    }
  };

  const handleDeleteQuestion = async (id: string) => {
    if (!window.confirm('Are you sure you want to archive this question? It will be removed from normal question management.')) {
      return;
    }
    try {
      await api.archiveQuestion(id);
      setSelectedQuestionIds((prev) => prev.filter((item) => item !== id));
      await fetchData();
    } catch (err: any) {
      alert(err.message || 'Failed to archive question');
    }
  };

  const handleBulkDeleteQuestions = async () => {
    if (selectedQuestionIds.length === 0) return;
    if (!window.confirm(`Archive ${selectedQuestionIds.length} selected question(s)? They will be removed from normal question management.`)) {
      return;
    }
    try {
      await api.bulkArchiveQuestions(selectedQuestionIds);
      setSelectedQuestionIds([]);
      await fetchData();
    } catch (err: any) {
      alert(err.message || 'Failed to archive selected questions');
    }
  };

  const handleExportPdf = async (selectedOnly: boolean) => {
    const ids = selectedOnly ? selectedQuestionIds : filteredQuestions.map((q) => q.id);
    if (ids.length === 0) {
      alert('No eligible questions available to export.');
      return;
    }
    setExportingPdf(true);
    try {
      const blob = await api.exportQuestionsPdf({
        question_ids: selectedOnly ? ids : undefined,
        department_id: selectedDeptFilter || undefined,
      });
      const deptObj = departments.find((d) => d.id === selectedDeptFilter);
      const deptSlug = (deptObj ? getDepartmentName(deptObj, language) : 'department')
        .toLowerCase()
        .replace(/[^a-z0-9\u1200-\u137f]+/gi, '-')
        .replace(/^-|-$/g, '') || 'department';
      const dateStr = new Date().toISOString().slice(0, 10);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `emmaus-${deptSlug}-${dateStr}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
    } catch (err: any) {
      setError(err.message || 'Failed to export PDF');
    } finally {
      setExportingPdf(false);
    }
  };

  const handleSaveDepartment = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      if (editingDept) {
        await api.updateDepartment(editingDept.id, deptFormData);
      } else {
        await api.createDepartment(deptFormData);
      }
      setDeptFormOpen(false);
      setEditingDept(null);
      setDeptFormData({ name_am: '', name_en: '', description: '' });
      await fetchData();
    } catch (err: any) {
      alert(err.message || 'Failed to save department');
    }
  };

  const handleToggleDeptActive = async (dept: Department) => {
    try {
      await api.updateDepartment(dept.id, { is_active: !dept.is_active });
      await fetchData();
    } catch (err: any) {
      alert(err.message || 'Failed to update department status');
    }
  };

  const handleDeleteOrArchiveDept = async (dept: Department) => {
    if (!window.confirm(`Remove or archive department "${getDepartmentName(dept, language)}"? Historical records will be preserved.`)) {
      return;
    }
    try {
      const res = await api.deleteOrArchiveDepartment(dept.id);
      alert(res.detail);
      await fetchData();
    } catch (err: any) {
      alert(err.message || 'Failed to remove department');
    }
  };

  return (
    <div className="flex h-screen bg-[#F3F6FB] overflow-hidden">
      {/* Navy Left Sidebar */}
      <Sidebar activeTab={activeTab} setActiveTab={setActiveTab} />

      {/* Main Layout Area */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        {/* Top Navy Header */}
        <Header />

        {/* Scrollable Dashboard Body */}
        <main className="flex-1 overflow-y-auto p-6 space-y-6">
          {error && (
            <div className="max-w-7xl mx-auto p-4 bg-red-50 text-red-700 border border-red-200 rounded-xl text-xs font-medium">
              {error}
            </div>
          )}

          {/* TAB 1: HOME (OVERVIEW) */}
          {activeTab === 'home' && (
            <div className="space-y-6 max-w-7xl mx-auto">
              {/* Row 1: Hero Banner (Left) & Top Stat Cards (Right) */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                <div className="lg:col-span-7">
                  <HeroBanner onViewReports={() => setActiveTab('reports')} />
                </div>
                <div className="lg:col-span-5">
                  <StatCards
                    totalQuestions={metrics?.total_questions || 247}
                    totalExperts={metrics?.total_experts || 48}
                    completedQuestions={metrics?.completed ? Math.round((metrics.completed / (metrics.total_questions || 1)) * 100) : 92}
                    last24hCount={questions.length > 0 ? questions.length : 56}
                  />
                </div>
              </div>

              {/* Row 2: 7-Day Activity Trends Chart */}
              <ActivityChart />

              {/* Row 3: Recent Questions List & Active Experts List */}
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                <div className="lg:col-span-7">
                  <RecentQuestionsCard
                    questions={questions.slice(0, 5)}
                    onViewAll={() => setActiveTab('questions')}
                    onSelectQuestion={(q) => setSelectedQuestion(q)}
                  />
                </div>
                <div className="lg:col-span-5">
                  <ActiveExpertsCard
                    experts={experts.slice(0, 5)}
                    onViewAll={() => setActiveTab('experts')}
                    onSelectExpert={(expId) => {
                      setSelectedExpertId(expId);
                      setIsExpertModalOpen(true);
                    }}
                  />
                </div>
              </div>

              {/* Row 4: Performance Metric Tiles */}
              <PerformanceMetricsCard />
            </div>
          )}

          {/* TAB 2: QUESTIONS (ጥያቄዎች) */}
          {activeTab === 'questions' && (
            <div className="max-w-7xl mx-auto space-y-5">
              {/* Filter Bar */}
              <div className="bg-white p-5 rounded-2xl shadow-sm border border-slate-200 flex flex-wrap items-center justify-between gap-4">
                <div className="flex items-center gap-3 flex-1 min-w-[280px]">
                  <div className="relative flex-1">
                    <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                    <input
                      type="text"
                      value={searchTerm}
                      onChange={(e) => setSearchTerm(e.target.value)}
                      placeholder={t.questions.searchPlaceholder}
                      className="w-full text-xs pl-10 pr-3 py-2.5 bg-slate-50 border border-slate-200 rounded-xl focus:outline-none focus:ring-1 focus:ring-[#183B68]"
                    />
                  </div>
                  <select
                    value={selectedDeptFilter}
                    onChange={(e) => setSelectedDeptFilter(e.target.value)}
                    className="text-xs bg-slate-50 border border-slate-200 rounded-xl px-3 py-2.5 outline-none font-medium"
                  >
                    <option value="">{t.questions.allDepartments}</option>
                    {departments.map((d) => (
                      <option key={d.id} value={d.id}>
                        {getDepartmentName(d, language)}
                      </option>
                    ))}
                  </select>
                  <select
                    value={selectedStatusFilter}
                    onChange={(e) => setSelectedStatusFilter(e.target.value)}
                    className="text-xs bg-slate-50 border border-slate-200 rounded-xl px-3 py-2.5 outline-none font-medium"
                  >
                    <option value="">{t.questions.allStatuses}</option>
                    {Object.entries(t.statusLabels).map(([code, label]) => (
                      <option key={code} value={code}>
                        {label}
                      </option>
                    ))}
                  </select>
                </div>

                <div className="flex items-center gap-2 flex-wrap">
                  {canDeleteQuestions && selectedQuestionIds.length > 0 && (
                    <button
                      onClick={handleBulkDeleteQuestions}
                      className="px-3.5 py-2.5 bg-red-600 text-white rounded-xl text-xs font-bold hover:bg-red-700 transition-colors"
                    >
                      Delete Selected ({selectedQuestionIds.length})
                    </button>
                  )}
                  {canExportPdf && selectedQuestionIds.length > 0 && (
                    <button
                      onClick={() => handleExportPdf(true)}
                      disabled={exportingPdf}
                      className="px-3.5 py-2.5 bg-emerald-600 text-white rounded-xl text-xs font-bold hover:bg-emerald-700 transition-colors disabled:opacity-50"
                    >
                      {exportingPdf ? 'Exporting...' : `Export Selected PDF (${selectedQuestionIds.length})`}
                    </button>
                  )}
                  {canExportPdf && (
                    <button
                      onClick={() => handleExportPdf(false)}
                      disabled={exportingPdf || filteredQuestions.length === 0}
                      className="px-3.5 py-2.5 bg-slate-700 text-white rounded-xl text-xs font-bold hover:bg-slate-800 transition-colors disabled:opacity-50"
                    >
                      {exportingPdf ? 'Exporting...' : 'Export All PDF'}
                    </button>
                  )}
                  <button
                    onClick={fetchData}
                    className="flex items-center gap-2 px-4 py-2.5 bg-[#183B68] text-white rounded-xl text-xs font-bold hover:bg-[#112A4D] transition-colors"
                  >
                    <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
                    <span>{t.common.refresh}</span>
                  </button>
                </div>
              </div>

              {/* Questions Table */}
              <div className="bg-white rounded-2xl shadow-sm border border-slate-200 overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="bg-slate-50 border-b border-slate-100 text-slate-500 font-bold">
                        {(canDeleteQuestions || canExportPdf) && (
                          <th className="py-3 px-4 w-10">
                            <input
                              type="checkbox"
                              checked={filteredQuestions.length > 0 && selectedQuestionIds.length === filteredQuestions.length}
                              onChange={handleSelectAllQuestions}
                            />
                          </th>
                        )}
                        <th className="py-3 px-4">{t.questions.ticketNumber}</th>
                        <th className="py-3 px-4">{t.questions.department}</th>
                        <th className="py-3 px-4">{t.questions.questionContent}</th>
                        <th className="py-3 px-4">{t.questions.urgency}</th>
                        <th className="py-3 px-4">{t.questions.status}</th>
                        <th className="py-3 px-4 text-right">{t.questions.actions}</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {filteredQuestions.length === 0 ? (
                        <tr>
                          <td colSpan={6} className="py-10 text-center text-slate-400">
                            {t.questions.empty}
                          </td>
                        </tr>
                      ) : (
                        filteredQuestions.map((q) => {
                          const statusLabel = t.statusLabels[q.status] || q.status;
                          const urgencyLabel = t.urgencyLabels[q.urgency_level] || q.urgency_level;

                          return (
                              <tr
                                key={q.id}
                                className="hover:bg-slate-50/70 transition-colors cursor-pointer"
                                onClick={() => setSelectedQuestion(q)}
                              >
                                {(canDeleteQuestions || canExportPdf) && (
                                  <td className="py-3 px-4" onClick={(e) => e.stopPropagation()}>
                                    <input
                                      type="checkbox"
                                      checked={selectedQuestionIds.includes(q.id)}
                                      onChange={() => handleToggleQuestionSelect(q.id)}
                                    />
                                  </td>
                                )}
                                <td className="py-3 px-4 font-bold text-[#183B68]">
                                {q.ticket_number}
                              </td>
                              <td className="py-3 px-4 font-medium text-slate-700">
                                {getDepartmentName(q.primary_department_name, language) || '—'}
                              </td>
                              <td className="py-3 px-4 text-slate-600 max-w-xs truncate">
                                {q.question_text}
                              </td>
                              <td className="py-3 px-4">
                                <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                                  q.urgency_level === 'EMERGENCY' || q.urgency_level === 'URGENT'
                                    ? 'bg-red-50 text-red-600'
                                    : 'bg-slate-100 text-slate-600'
                                }`}>
                                  {urgencyLabel}
                                </span>
                              </td>
                              <td className="py-3 px-4">
                                <span className={`px-2.5 py-1 rounded-full text-[10px] font-bold ${
                                  q.status === 'COMPLETED'
                                    ? 'bg-emerald-50 text-emerald-700'
                                    : q.status === 'IN_PROGRESS'
                                    ? 'bg-amber-50 text-amber-700'
                                    : 'bg-blue-50 text-blue-700'
                                }`}>
                                  {statusLabel}
                                </span>
                              </td>
                              <td className="py-3 px-4 text-right space-x-3">
                                <button
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    setSelectedQuestion(q);
                                  }}
                                  className="text-xs font-bold text-[#183B68] hover:underline"
                                >
                                  {t.common.details}
                                </button>
                                {canDeleteQuestions && (
                                  <button
                                    onClick={(e) => {
                                      e.stopPropagation();
                                      handleDeleteQuestion(q.id);
                                    }}
                                    className="text-xs font-bold text-red-600 hover:underline"
                                  >
                                    Delete
                                  </button>
                                )}
                              </td>
                            </tr>
                          );
                        })
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>
          )}

          {/* TAB 3: EXPERTS (ባለሙያዎች) */}
          {activeTab === 'experts' && (
            <div className="max-w-7xl mx-auto space-y-5">
              <div className="bg-white p-5 rounded-2xl shadow-sm border border-slate-200 flex items-center justify-between">
                <div>
                  <h3 className="text-base font-bold text-[#183B68]">{t.activeExperts.title}</h3>
                  <p className="text-xs text-slate-500">{t.performance.title} &amp; {t.activeExperts.colDepartment}</p>
                </div>
                <button
                  onClick={fetchData}
                  className="flex items-center gap-2 px-3.5 py-2 bg-slate-100 text-slate-700 rounded-xl text-xs font-bold hover:bg-slate-200 transition-colors"
                >
                  <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
                  <span>{t.common.refresh}</span>
                </button>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
                {experts.map((exp) => (
                  <div
                    key={exp.id}
                    onClick={() => {
                      setSelectedExpertId(exp.id);
                      setIsExpertModalOpen(true);
                    }}
                    className="bg-white p-5 rounded-2xl shadow-sm border border-slate-200 hover:shadow-md transition-all cursor-pointer flex flex-col justify-between"
                  >
                    <div>
                      <div className="flex items-center justify-between mb-3">
                        <span className="w-9 h-9 rounded-full bg-[#183B68] text-white flex items-center justify-center font-bold text-xs">
                          {(exp.user_full_name || 'ባ').slice(0, 1)}
                        </span>
                        <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                          exp.availability_status === 'AVAILABLE'
                            ? 'bg-emerald-50 text-emerald-700'
                            : 'bg-amber-50 text-amber-700'
                        }`}>
                          {(t.activeExperts as Record<string, string>)[`status${exp.availability_status.charAt(0) + exp.availability_status.slice(1).toLowerCase()}`] || exp.availability_status}
                        </span>
                      </div>
                      <h4 className="font-bold text-sm text-[#183B68]">{exp.user_full_name}</h4>
                      <p className="text-xs text-slate-500 mt-0.5">{exp.professional_title}</p>
                    </div>

                    <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-500">
                      <span>{t.activeExperts.colLastActive}: {exp.active_assignments_count || 0}/{exp.maximum_pending_questions}</span>
                      <span className="font-bold text-[#183B68]">{t.common.details} &rarr;</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* TAB 4: DEPARTMENTS (የክፍል አስተዳደር) */}
          {activeTab === 'departments' && (
            <div className="max-w-7xl mx-auto space-y-5">
              <div className="bg-white p-5 rounded-2xl shadow-sm border border-slate-200 flex items-center justify-between">
                <div>
                  <h3 className="text-base font-bold text-[#183B68]">
                    {t.nav.departments}
                  </h3>
                  <p className="text-xs text-slate-500">
                    {t.departmentsTab.subtitle}
                  </p>
                </div>
                {isSuperAdmin && (
                  <button
                    onClick={() => {
                      setEditingDept(null);
                      setDeptFormData({ name_am: '', name_en: '', description: '' });
                      setDeptFormOpen(true);
                    }}
                    className="px-4 py-2 bg-[#183B68] text-white rounded-xl text-xs font-bold hover:bg-[#112A4D]"
                  >
                    + Create Department
                  </button>
                )}
              </div>

              {isSuperAdmin && deptFormOpen && (
                <form onSubmit={handleSaveDepartment} className="bg-white p-5 rounded-2xl shadow-sm border border-slate-200 space-y-3">
                  <h4 className="text-sm font-bold text-[#183B68]">
                    {editingDept ? 'Edit Department' : 'Create New Department'}
                  </h4>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    <input
                      type="text"
                      required
                      placeholder="Department Name (Amharic)"
                      value={deptFormData.name_am}
                      onChange={(e) => setDeptFormData({ ...deptFormData, name_am: e.target.value })}
                      className="text-xs px-3 py-2 border border-slate-200 rounded-xl"
                    />
                    <input
                      type="text"
                      required
                      placeholder="Department Name (English)"
                      value={deptFormData.name_en}
                      onChange={(e) => setDeptFormData({ ...deptFormData, name_en: e.target.value })}
                      className="text-xs px-3 py-2 border border-slate-200 rounded-xl"
                    />
                  </div>
                  <textarea
                    placeholder="Description"
                    value={deptFormData.description}
                    onChange={(e) => setDeptFormData({ ...deptFormData, description: e.target.value })}
                    className="w-full text-xs px-3 py-2 border border-slate-200 rounded-xl"
                    rows={2}
                  />
                  <div className="flex gap-2 justify-end">
                    <button
                      type="button"
                      onClick={() => setDeptFormOpen(false)}
                      className="px-3 py-1.5 text-xs font-bold text-slate-600 bg-slate-100 rounded-lg"
                    >
                      Cancel
                    </button>
                    <button
                      type="submit"
                      className="px-4 py-1.5 text-xs font-bold text-white bg-[#183B68] rounded-lg"
                    >
                      Save
                    </button>
                  </div>
                </form>
              )}

              <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                {visibleDepartments.map((dept, index) => (
                  <div key={dept.id} className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200 flex flex-col justify-between">
                    <div>
                      <div className="flex items-center justify-between">
                        <span className="w-7 h-7 rounded-lg bg-[#F3E900] text-[#112A4D] font-black text-xs flex items-center justify-center">
                          {index + 1}
                        </span>
                        <span className={`text-xs font-bold px-2 py-0.5 rounded ${
                          dept.is_active !== false
                            ? 'text-emerald-700 bg-emerald-50'
                            : 'text-slate-500 bg-slate-100'
                        }`}>
                          {dept.is_active !== false ? t.users.active : 'Inactive'}
                        </span>
                      </div>

                      <h4 className="text-base font-bold text-[#183B68] mt-2">
                        {getDepartmentName(dept, language)}
                      </h4>
                      {language !== 'en' && dept.name_en && (
                        <span className="text-[11px] text-slate-400 font-sans block mb-2">{dept.name_en}</span>
                      )}
                      <p className="text-xs text-slate-600 leading-relaxed font-medium mb-3">
                        {getDepartmentDescription(dept, language)}
                      </p>

                      <div className="space-y-1.5">
                        <span className="text-[11px] font-bold text-slate-500">{t.expertModal.specializations}፦</span>
                        <div className="flex flex-wrap gap-1.5">
                          {dept.specializations.map((spec) => (
                            <span key={spec.id} className="bg-slate-100 text-slate-700 text-[11px] font-medium px-2 py-0.5 rounded-md">
                              {getSpecializationName(spec, language)}
                            </span>
                          ))}
                        </div>
                      </div>
                    </div>

                    {isSuperAdmin && (
                      <div className="flex items-center gap-2 mt-4 pt-3 border-t border-slate-100">
                        <button
                          onClick={() => {
                            setEditingDept(dept);
                            setDeptFormData({
                              name_am: dept.name_am || '',
                              name_en: dept.name_en || '',
                              description: dept.description || '',
                            });
                            setDeptFormOpen(true);
                          }}
                          className="text-xs font-bold text-[#183B68] hover:underline"
                        >
                          Edit
                        </button>
                        <button
                          onClick={() => handleToggleDeptActive(dept)}
                          className="text-xs font-bold text-amber-700 hover:underline"
                        >
                          {dept.is_active !== false ? 'Deactivate' : 'Activate'}
                        </button>
                        <button
                          onClick={() => handleDeleteOrArchiveDept(dept)}
                          className="text-xs font-bold text-red-600 hover:underline ml-auto"
                        >
                          Remove
                        </button>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* TAB 5: USER MANAGEMENT (ተጠቃሚዎች) */}
          {activeTab === 'users' && (
            <div className="max-w-7xl mx-auto space-y-5">
              <div className="bg-white p-5 rounded-2xl shadow-sm border border-slate-200 flex flex-wrap items-center justify-between gap-4">
                <div>
                  <h3 className="text-base font-bold text-[#183B68]">{t.users.title}</h3>
                  <p className="text-xs text-slate-500">{t.users.subtitle}</p>
                </div>
                <div className="flex items-center gap-3">
                  <button
                    onClick={() => {
                      setUserToEdit(null);
                      setIsUserModalOpen(true);
                    }}
                    className="flex items-center gap-2 px-4 py-2 bg-[#F3E900] text-[#112A4D] rounded-xl text-xs font-black shadow-md hover:bg-[#E2D900] transition-colors"
                  >
                    <UserPlus className="w-4 h-4" />
                    <span>{t.users.addUser}</span>
                  </button>
                  <button
                    onClick={fetchData}
                    className="p-2 bg-slate-100 text-slate-700 rounded-xl hover:bg-slate-200 transition-colors"
                  >
                    <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
                  </button>
                </div>
              </div>

              {/* Users Action Feedback */}
              {userActionMessage && (
                <div
                  className={`p-3 rounded-xl text-xs font-medium border flex items-center justify-between ${
                    userActionMessage.type === 'success'
                      ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                      : 'bg-red-50 text-red-700 border-red-200'
                  }`}
                >
                  <span>{userActionMessage.text}</span>
                  <button
                    type="button"
                    onClick={() => setUserActionMessage(null)}
                    className="ml-3 font-bold hover:opacity-75"
                  >
                    ×
                  </button>
                </div>
              )}

              {/* User Filters */}
              <div className="bg-white p-4 rounded-2xl shadow-sm border border-slate-200 flex flex-wrap items-center gap-3">
                <div className="relative flex-1 min-w-[240px]">
                  <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                  <input
                    type="text"
                    value={userSearchTerm}
                    onChange={(e) => setUserSearchTerm(e.target.value)}
                    placeholder={t.users.searchPlaceholder}
                    className="w-full text-xs pl-10 pr-3 py-2 bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:outline-none"
                  />
                </div>
                <select
                  value={userRoleFilter}
                  onChange={(e) => setUserRoleFilter(e.target.value)}
                  className="text-xs bg-slate-50 border border-slate-200 rounded-xl px-3 py-2 outline-none font-medium"
                >
                  <option value="">{t.users.allRoles}</option>
                  {Object.entries(t.roleLabels).map(([code, label]) => (
                    <option key={code} value={code}>
                      {label}
                    </option>
                  ))}
                </select>
              </div>

              {/* Users Table (Desktop) & Cards (Mobile) */}
              <div className="bg-white rounded-2xl shadow-sm border border-slate-200 overflow-hidden">
                {/* Desktop Table */}
                <div className="hidden md:block overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="bg-slate-50 border-b border-slate-100 text-slate-500 font-bold">
                        <th className="py-3 px-4">{t.users.fullName}</th>
                        <th className="py-3 px-4">{t.users.email}</th>
                        <th className="py-3 px-4">{t.users.role}</th>
                        <th className="py-3 px-4">{t.users.department}</th>
                        <th className="py-3 px-4">{t.users.accountStatus}</th>
                        <th className="py-3 px-4 text-right">{t.common.actions}</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {filteredUsers.length === 0 ? (
                        <tr>
                          <td colSpan={6} className="py-8 text-center text-slate-400">
                            {t.questions.empty}
                          </td>
                        </tr>
                      ) : (
                        filteredUsers.map((u) => {
                          const primaryRole = u.roles?.[0]?.role_name || 'QUESTION_SENDER';
                          const primaryDept = u.roles?.[0]?.department_name || '—';
                          const roleLabel = t.roleLabels[primaryRole] || primaryRole;
                          const isSuperAdminCaller = hasRole('SUPER_ADMIN');
                          const canManageTargetUser = isSuperAdminCaller || (!['SUPER_ADMIN', 'SUB_ADMIN'].includes(primaryRole));
                          const isUserDeactivated = !u.is_active && u.account_status === 'DEACTIVATED';
                          const isUserActive = u.is_active && u.account_status === 'ACTIVE';
                          const canDeactivateUser = isSuperAdminCaller && u.id !== user?.id && !isUserDeactivated;
                          const statusBadgeClass = isUserActive
                            ? 'bg-emerald-50 text-emerald-700'
                            : isUserDeactivated
                              ? 'bg-slate-100 text-slate-600'
                              : 'bg-amber-50 text-amber-700';
                          const statusLabel = isUserActive
                            ? t.users.active
                            : isUserDeactivated
                              ? t.users.deactivated
                              : t.users.suspended;

                          return (
                            <tr key={u.id} className="hover:bg-slate-50/70 transition-colors">
                              <td className="py-3 px-4 font-bold text-[#183B68]">
                                {u.full_name}
                              </td>
                              <td className="py-3 px-4 text-slate-600">
                                {u.email || u.telegram_user_id || '—'}
                              </td>
                              <td className="py-3 px-4">
                                <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-[#183B68]/10 text-[#183B68]">
                                  {roleLabel}
                                </span>
                              </td>
                              <td className="py-3 px-4 text-slate-600">
                                {primaryDept === '—' ? '—' : getDepartmentName(primaryDept, language)}
                              </td>
                              <td className="py-3 px-4">
                                <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold whitespace-nowrap ${statusBadgeClass}`}>
                                  {statusLabel}
                                </span>
                              </td>
                              <td className="py-3 px-4 text-right">
                                {canManageTargetUser ? (
                                  <div className="inline-flex flex-wrap items-center justify-end gap-1.5">
                                    <button
                                      type="button"
                                      onClick={() => {
                                        setUserToEdit(u);
                                        setIsUserModalOpen(true);
                                      }}
                                      className="px-2.5 py-1 rounded-lg text-xs font-bold text-[#183B68] bg-slate-100 hover:bg-slate-200 transition-colors whitespace-nowrap"
                                    >
                                      {t.common.edit}
                                    </button>
                                    {primaryRole !== 'SUPER_ADMIN' && (
                                      <button
                                        type="button"
                                        onClick={() => handleToggleUserStatus(u)}
                                        className={`px-2.5 py-1 rounded-lg text-xs font-bold transition-colors whitespace-nowrap ${
                                          u.is_active
                                            ? 'text-amber-700 bg-amber-50 hover:bg-amber-100'
                                            : 'text-emerald-700 bg-emerald-50 hover:bg-emerald-100'
                                        }`}
                                      >
                                        {u.is_active ? t.users.suspended : t.users.active}
                                      </button>
                                    )}
                                    {canDeactivateUser && (
                                      <button
                                        type="button"
                                        onClick={() => handleRequestDeactivateUser(u)}
                                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-bold text-red-700 bg-red-50 hover:bg-red-100 border border-red-200 transition-colors whitespace-nowrap"
                                      >
                                        <UserX className="w-3.5 h-3.5" />
                                        <span>{t.users.deactivateUser}</span>
                                      </button>
                                    )}
                                  </div>
                                ) : (
                                  <span className="text-[11px] text-slate-400 italic font-mono">—</span>
                                )}
                              </td>
                            </tr>
                          );
                        })
                      )}
                    </tbody>
                  </table>
                </div>

                {/* Mobile Card List */}
                <div className="md:hidden divide-y divide-slate-100">
                  {filteredUsers.length === 0 ? (
                    <div className="py-8 px-4 text-center text-xs text-slate-400">
                      {t.questions.empty}
                    </div>
                  ) : (
                    filteredUsers.map((u) => {
                      const primaryRole = u.roles?.[0]?.role_name || 'QUESTION_SENDER';
                      const primaryDept = u.roles?.[0]?.department_name || '—';
                      const roleLabel = t.roleLabels[primaryRole] || primaryRole;
                      const isSuperAdminCaller = hasRole('SUPER_ADMIN');
                      const canManageTargetUser = isSuperAdminCaller || (!['SUPER_ADMIN', 'SUB_ADMIN'].includes(primaryRole));
                      const isUserDeactivated = !u.is_active && u.account_status === 'DEACTIVATED';
                      const isUserActive = u.is_active && u.account_status === 'ACTIVE';
                      const canDeactivateUser = isSuperAdminCaller && u.id !== user?.id && !isUserDeactivated;
                      const statusBadgeClass = isUserActive
                        ? 'bg-emerald-50 text-emerald-700'
                        : isUserDeactivated
                          ? 'bg-slate-100 text-slate-600'
                          : 'bg-amber-50 text-amber-700';
                      const statusLabel = isUserActive
                        ? t.users.active
                        : isUserDeactivated
                          ? t.users.deactivated
                          : t.users.suspended;

                      return (
                        <div key={u.id} className="p-4 space-y-3">
                          <div className="flex items-start justify-between gap-2">
                            <div className="min-w-0">
                              <p className="text-sm font-bold text-[#183B68] truncate">{u.full_name}</p>
                              <p className="text-xs text-slate-500 break-all">{u.email || u.telegram_user_id || '—'}</p>
                            </div>
                            <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold whitespace-nowrap shrink-0 ${statusBadgeClass}`}>
                              {statusLabel}
                            </span>
                          </div>
                          <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600">
                            <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-[#183B68]/10 text-[#183B68]">
                              {roleLabel}
                            </span>
                            <span>{primaryDept === '—' ? '—' : getDepartmentName(primaryDept, language)}</span>
                          </div>
                          {canManageTargetUser && (
                            <div className="flex flex-wrap items-center gap-2 pt-1">
                              <button
                                type="button"
                                onClick={() => {
                                  setUserToEdit(u);
                                  setIsUserModalOpen(true);
                                }}
                                className="px-3 py-1.5 rounded-lg text-xs font-bold text-[#183B68] bg-slate-100 hover:bg-slate-200 transition-colors"
                              >
                                {t.common.edit}
                              </button>
                              {primaryRole !== 'SUPER_ADMIN' && (
                                <button
                                  type="button"
                                  onClick={() => handleToggleUserStatus(u)}
                                  className={`px-3 py-1.5 rounded-lg text-xs font-bold transition-colors ${
                                    u.is_active
                                      ? 'text-amber-700 bg-amber-50 hover:bg-amber-100'
                                      : 'text-emerald-700 bg-emerald-50 hover:bg-emerald-100'
                                  }`}
                                >
                                  {u.is_active ? t.users.suspended : t.users.active}
                                </button>
                              )}
                              {canDeactivateUser && (
                                <button
                                  type="button"
                                  onClick={() => handleRequestDeactivateUser(u)}
                                  className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-bold text-red-700 bg-red-50 hover:bg-red-100 border border-red-200 transition-colors"
                                >
                                  <UserX className="w-3.5 h-3.5" />
                                  <span>{t.users.deactivateUser}</span>
                                </button>
                              )}
                            </div>
                          )}
                        </div>
                      );
                    })
                  )}
                </div>
              </div>
            </div>
          )}

          {/* TAB 6: REPORTS & AUDIT */}
          {(activeTab === 'reports' || activeTab === 'audit') && (
            <div className="max-w-7xl mx-auto space-y-5">
              <div className="bg-white p-5 rounded-2xl shadow-sm border border-slate-200">
                <h3 className="text-base font-bold text-[#183B68]">
                  {activeTab === 'reports' ? t.nav.reports : t.nav.audit}
                </h3>
                <p className="text-xs text-slate-500">
                  {activeTab === 'reports' ? t.reportsTab.subtitle : t.auditTab.subtitle}
                </p>
              </div>

              {activeTab === 'reports' ? (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                  <ActivityChart />
                  <PerformanceMetricsCard />
                </div>
              ) : (
                <div className="bg-white rounded-2xl shadow-sm border border-slate-200 overflow-hidden p-4">
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead>
                        <tr className="border-b border-slate-100 text-slate-500 font-bold">
                          <th className="py-2.5 px-3">{t.auditTab.colActor}</th>
                          <th className="py-2.5 px-3">{t.auditTab.colAction}</th>
                          <th className="py-2.5 px-3">{t.auditTab.colDetails}</th>
                          <th className="py-2.5 px-3 text-right">{t.auditTab.colTimestamp}</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-50">
                        {auditLogs.length === 0 ? (
                          <tr>
                            <td colSpan={4} className="py-6 text-center text-slate-400">
                              {t.auditTab.empty}
                            </td>
                          </tr>
                        ) : (
                          auditLogs.map((log) => (
                            <tr key={log.id} className="hover:bg-slate-50/60">
                              <td className="py-2.5 px-3 font-bold text-[#183B68]">{log.actor_name || 'System'}</td>
                              <td className="py-2.5 px-3 font-medium text-slate-700">{log.action}</td>
                              <td className="py-2.5 px-3 text-slate-500">{log.entity_type}</td>
                              <td className="py-2.5 px-3 text-slate-400 text-right">{new Date(log.created_at).toLocaleString()}</td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* TAB 7: SETTINGS */}
          {activeTab === 'settings' && (
            <div className="max-w-4xl mx-auto space-y-5">
              <div className="bg-white p-5 rounded-2xl shadow-sm border border-slate-200">
                <h3 className="text-base font-bold text-[#183B68]">
                  {t.settingsTab.title}
                </h3>
                <p className="text-xs text-slate-500">
                  {t.settingsTab.subtitle}
                </p>
              </div>

              <div className="bg-white p-6 rounded-2xl shadow-sm border border-slate-200 space-y-6">
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1.5">
                    {t.settingsTab.botStatus}
                  </label>
                  <div className="p-3 bg-emerald-50 border border-emerald-200 rounded-xl flex items-center justify-between">
                    <span className="text-xs font-bold text-emerald-800 flex items-center gap-2">
                      <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse" />
                      {t.settingsTab.botRunning}
                    </span>
                    <span className="text-xs text-emerald-700">
                      {t.settingsTab.botPolling}
                    </span>
                  </div>
                </div>

                <div className="pt-2">
                  <button
                    type="button"
                    onClick={() => alert(t.users.successUpdated)}
                    className="px-5 py-2.5 bg-[#F3E900] text-[#112A4D] font-black rounded-xl text-xs hover:bg-[#E2D900] shadow-sm transition-colors"
                  >
                    {t.settingsTab.saveSettings}
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* TAB 8: TELEGRAM BOT MANAGEMENT (SUPER_ADMIN ONLY) */}
          {activeTab === 'bot' && (
            <BotManagementSection departments={departments} />
          )}
        </main>

        {/* Dark Navy Footer */}
        <Footer />
      </div>

      {/* Interactive Modals */}
      <QuestionDetailModal
        question={selectedQuestion}
        onClose={() => setSelectedQuestion(null)}
        onAssign={(q) => {
          setSelectedQuestion(null);
          setAssignModalQuestion(q);
        }}
        onAnswer={(q) => {
          setSelectedQuestion(null);
          setAnswerModalQuestion(q);
        }}
        onReview={(q) => {
          setSelectedQuestion(null);
          setReviewModalQuestion(q);
        }}
      />

      <AssignModal
        question={assignModalQuestion}
        experts={experts}
        onClose={() => setAssignModalQuestion(null)}
        onSuccess={fetchData}
      />

      <AnswerModal
        question={answerModalQuestion}
        onClose={() => setAnswerModalQuestion(null)}
        onSuccess={fetchData}
      />

      <ReviewModal
        question={reviewModalQuestion}
        onClose={() => setReviewModalQuestion(null)}
        onSuccess={fetchData}
      />

      <ExpertDetailModal
        expertId={selectedExpertId}
        isOpen={isExpertModalOpen}
        onClose={() => {
          setIsExpertModalOpen(false);
          setSelectedExpertId(null);
        }}
        onUpdate={fetchData}
      />

      <UserModal
        isOpen={isUserModalOpen}
        onClose={() => {
          setIsUserModalOpen(false);
          setUserToEdit(null);
        }}
        onSuccess={() => {
          fetchData();
        }}
        userToEdit={userToEdit}
        departments={departments}
      />

      <DeactivateUserModal
        user={userToDeactivate}
        isOpen={!!userToDeactivate}
        isSubmitting={isDeactivatingUser}
        error={deactivateUserError}
        onCancel={() => {
          if (!isDeactivatingUser) {
            setUserToDeactivate(null);
            setDeactivateUserError(null);
          }
        }}
        onConfirm={handleConfirmDeactivateUser}
      />
    </div>
  );
};
