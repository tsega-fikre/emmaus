import React, { useState, useEffect } from 'react';
import { ExpertProfileDetail } from '../types';
import { api } from '../api/client';
import { useLanguage } from '../contexts/LanguageContext';
import { getDepartmentName, getSpecializationName } from '../locales';

interface ExpertDetailModalProps {
  expertId: string | null;
  isOpen: boolean;
  onClose: () => void;
  onUpdate: () => void;
}

export const ExpertDetailModal: React.FC<ExpertDetailModalProps> = ({
  expertId,
  isOpen,
  onClose,
  onUpdate,
}) => {
  const { t, language } = useLanguage();
  const [expert, setExpert] = useState<ExpertProfileDetail | null>(null);
  const [loading, setLoading] = useState(false);
  const [actionLoading, setActionLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [newDay, setNewDay] = useState(0);
  const [newStart, setNewStart] = useState('09:00');
  const [newEnd, setNewEnd] = useState('17:00');

  useEffect(() => {
    if (isOpen && expertId) {
      loadExpert(expertId);
    }
  }, [isOpen, expertId]);

  const loadExpert = async (id: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.getExpertDetail(id);
      setExpert(data);
    } catch (err: any) {
      setError(err.message || t.common.error);
    } finally {
      setLoading(false);
    }
  };

  const handleVerify = async (status: string) => {
    if (!expert) return;
    setActionLoading(true);
    try {
      await api.verifyExpert(expert.id, status, 'Admin verification');
      await loadExpert(expert.id);
      onUpdate();
    } catch (err: any) {
      alert(err.message || t.common.error);
    } finally {
      setActionLoading(false);
    }
  };

  const handleAvailabilityToggle = async (status: string) => {
    if (!expert) return;
    setActionLoading(true);
    try {
      await api.setExpertAvailability(expert.id, status);
      await loadExpert(expert.id);
      onUpdate();
    } catch (err: any) {
      alert(err.message || t.common.error);
    } finally {
      setActionLoading(false);
    }
  };

  const handleAddSchedule = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!expert) return;
    setActionLoading(true);
    try {
      await api.addExpertSchedule(expert.id, {
        day_of_week: Number(newDay),
        start_time: newStart,
        end_time: newEnd,
        is_active: true,
      });
      await loadExpert(expert.id);
    } catch (err: any) {
      alert(err.message || t.common.error);
    } finally {
      setActionLoading(false);
    }
  };

  const handleDeleteSchedule = async (scheduleId: string) => {
    if (!expert) return;
    setActionLoading(true);
    try {
      await api.deleteExpertSchedule(expert.id, scheduleId);
      await loadExpert(expert.id);
    } catch (err: any) {
      alert(err.message || t.common.error);
    } finally {
      setActionLoading(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-navy-950/60 backdrop-blur-sm animate-fade-in">
      <div className="bg-white rounded-2xl shadow-2xl max-w-2xl w-full max-h-[90vh] flex flex-col overflow-hidden border border-slate-100">
        {/* Modal Header */}
        <div className="bg-[#183B68] text-white px-6 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-full bg-[#F3E900] text-[#112A4D] font-bold flex items-center justify-center text-base">
              {expert?.user_full_name ? expert.user_full_name.charAt(0) : 'E'}
            </div>
            <div>
              <h2 className="text-lg font-bold">
                {expert?.user_full_name || t.expertModal.title}
              </h2>
              <p className="text-xs text-slate-200">
                {expert?.professional_title || t.roleLabels.EXPERT} • {getDepartmentName(expert?.department_name, language) || t.expertModal.defaultDept}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="text-slate-300 hover:text-white p-2 rounded-lg hover:bg-white/10 transition-colors"
          >
            ✕
          </button>
        </div>

        {/* Modal Content */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {loading ? (
            <div className="py-12 text-center text-slate-500">
              <div className="w-8 h-8 border-4 border-[#183B68] border-t-[#F3E900] rounded-full animate-spin mx-auto mb-3" />
              {t.common.loading}
            </div>
          ) : error ? (
            <div className="p-4 rounded-xl bg-red-50 text-red-700 text-sm border border-red-200">
              {error}
            </div>
          ) : expert ? (
            <>
              {/* Status and Verification Banner */}
              <div className="grid grid-cols-2 gap-4">
                <div className="p-3.5 bg-slate-50 rounded-xl border border-slate-100">
                  <span className="text-xs text-slate-500 block mb-1">{t.expertModal.verification}</span>
                  <div className="flex items-center gap-2">
                    <span
                      className={`inline-block px-2.5 py-1 rounded-full text-xs font-semibold ${
                        expert.verification_status === 'VERIFIED'
                          ? 'bg-emerald-100 text-emerald-800'
                          : expert.verification_status === 'SUSPENDED'
                          ? 'bg-red-100 text-red-800'
                          : 'bg-amber-100 text-amber-800'
                      }`}
                    >
                      {expert.verification_status}
                    </span>
                  </div>
                </div>

                <div className="p-3.5 bg-slate-50 rounded-xl border border-slate-100">
                  <span className="text-xs text-slate-500 block mb-1">{t.expertModal.availability}</span>
                  <select
                    value={expert.availability_status}
                    onChange={(e) => handleAvailabilityToggle(e.target.value)}
                    disabled={actionLoading}
                    className="w-full text-xs font-semibold rounded-lg border border-slate-200 px-2 py-1.5 bg-white focus:outline-none focus:ring-2 focus:ring-[#183B68]"
                  >
                    <option value="AVAILABLE">AVAILABLE - {t.activeExperts.statusAvailable}</option>
                    <option value="BUSY">BUSY - {t.activeExperts.statusBusy}</option>
                    <option value="AWAY">AWAY - {t.activeExperts.statusAway}</option>
                    <option value="ON_LEAVE">ON_LEAVE</option>
                    <option value="UNAVAILABLE">UNAVAILABLE</option>
                  </select>
                </div>
              </div>

              {/* Dynamic Workload & Capacity Progress */}
              <div className="p-4 bg-slate-50 rounded-xl border border-slate-200">
                <div className="flex items-center justify-between text-xs font-semibold text-slate-900 mb-2">
                  <span>{t.expertModal.workloadCapacity}</span>
                  <span className={expert.workload?.is_at_capacity ? 'text-red-600' : 'text-emerald-700'}>
                    {expert.workload?.active_questions_count || 0} / {expert.maximum_pending_questions} ({expert.workload?.utilization_rate || 0}%)
                  </span>
                </div>
                <div className="w-full bg-slate-200 h-2.5 rounded-full overflow-hidden">
                  <div
                    className={`h-full transition-all duration-300 ${
                      (expert.workload?.utilization_rate || 0) >= 100
                        ? 'bg-red-500'
                        : (expert.workload?.utilization_rate || 0) >= 75
                        ? 'bg-amber-500'
                        : 'bg-emerald-500'
                    }`}
                    style={{ width: `${Math.min(expert.workload?.utilization_rate || 0, 100)}%` }}
                  />
                </div>
              </div>

              {/* Qualifications & Specializations */}
              <div className="space-y-3">
                <h3 className="text-xs font-bold text-slate-900 uppercase tracking-wider">
                  {t.expertModal.credentials}
                </h3>
                {expert.qualifications && (
                  <p className="text-xs text-slate-700 bg-slate-50 p-3 rounded-lg border border-slate-100">
                    {expert.qualifications}
                  </p>
                )}
                {expert.specializations && expert.specializations.length > 0 && (
                  <div className="flex flex-wrap gap-1.5">
                    {expert.specializations.map((s) => (
                      <span
                        key={s.id}
                        className="px-2.5 py-1 rounded-full text-[11px] bg-blue-50 text-blue-800 font-medium border border-blue-200"
                      >
                        {getSpecializationName(s.specialization_name, language)}
                      </span>
                    ))}
                  </div>
                )}
              </div>

              {/* Availability Schedules */}
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-xs font-bold text-slate-900 uppercase tracking-wider">
                    {t.expertModal.weeklySchedule}
                  </h3>
                </div>

                {expert.schedules && expert.schedules.length > 0 ? (
                  <div className="grid grid-cols-2 gap-2">
                    {expert.schedules.map((sch) => (
                      <div
                        key={sch.id}
                        className="flex items-center justify-between p-2 rounded-lg bg-slate-50 border border-slate-100 text-xs"
                      >
                        <div>
                          <span className="font-bold text-slate-900 mr-2">
                            {t.expertModal.days[sch.day_of_week] || sch.day_of_week}
                          </span>
                          <span className="text-slate-600">
                            {sch.start_time} - {sch.end_time}
                          </span>
                        </div>
                        <button
                          onClick={() => handleDeleteSchedule(sch.id)}
                          className="text-red-500 hover:text-red-700 p-1"
                          title={t.common.delete}
                        >
                          ✕
                        </button>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-xs text-slate-400 italic">{t.expertModal.addSchedule}</p>
                )}

                {/* Add schedule form */}
                <form onSubmit={handleAddSchedule} className="flex gap-2 items-center pt-2">
                  <select
                    value={newDay}
                    onChange={(e) => setNewDay(Number(e.target.value))}
                    className="text-xs border border-slate-200 rounded-lg p-1.5 bg-white"
                  >
                    {t.expertModal.days.map((d, idx) => (
                      <option key={idx} value={idx}>
                        {d}
                      </option>
                    ))}
                  </select>
                  <input
                    type="time"
                    value={newStart}
                    onChange={(e) => setNewStart(e.target.value)}
                    className="text-xs border border-slate-200 rounded-lg p-1.5"
                  />
                  <span className="text-xs text-slate-400">-</span>
                  <input
                    type="time"
                    value={newEnd}
                    onChange={(e) => setNewEnd(e.target.value)}
                    className="text-xs border border-slate-200 rounded-lg p-1.5"
                  />
                  <button
                    type="submit"
                    disabled={actionLoading}
                    className="px-3 py-1.5 bg-[#183B68] text-white rounded-lg text-xs font-semibold hover:bg-[#20477a] disabled:opacity-50"
                  >
                    + {t.common.save}
                  </button>
                </form>
              </div>

              {/* Administrative Verification Controls */}
              <div className="pt-4 border-t border-slate-100 flex items-center justify-between">
                <span className="text-xs text-slate-500 font-medium">{t.expertModal.verification}፦</span>
                <div className="flex gap-2">
                  {expert.verification_status !== 'VERIFIED' && (
                    <button
                      onClick={() => handleVerify('VERIFIED')}
                      disabled={actionLoading}
                      className="px-4 py-2 bg-emerald-600 text-white text-xs font-bold rounded-lg hover:bg-emerald-700 transition-colors disabled:opacity-50"
                    >
                      ✓ {t.expertModal.verifyAction} (VERIFIED)
                    </button>
                  )}
                  {expert.verification_status === 'VERIFIED' && (
                    <button
                      onClick={() => handleVerify('SUSPENDED')}
                      disabled={actionLoading}
                      className="px-4 py-2 bg-red-600 text-white text-xs font-bold rounded-lg hover:bg-red-700 transition-colors disabled:opacity-50"
                    >
                      ⚠️ {t.expertModal.suspendAction} (SUSPENDED)
                    </button>
                  )}
                </div>
              </div>
            </>
          ) : null}
        </div>
      </div>
    </div>
  );
};
