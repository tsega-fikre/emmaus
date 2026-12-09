import React, { useState } from 'react';
import { X, UserCheck } from 'lucide-react';
import { Question, ExpertProfile } from '../types';
import { api } from '../api/client';
import { useLanguage } from '../contexts/LanguageContext';
import { getDepartmentName } from '../locales';

interface AssignModalProps {
  question: Question | null;
  experts: ExpertProfile[];
  onClose: () => void;
  onSuccess: () => void;
}

export const AssignModal: React.FC<AssignModalProps> = ({
  question,
  experts,
  onClose,
  onSuccess,
}) => {
  if (!question) return null;
  const { t, language } = useLanguage();

  const [selectedExpertId, setSelectedExpertId] = useState<string>(experts[0]?.id || '');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleAssign = async () => {
    if (!selectedExpertId) {
      setError(t.assignModal.errorSelect);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      await api.assignExpert({
        question_id: question.id,
        expert_id: selectedExpertId,
        assignment_method: 'MANUAL',
      });
      onSuccess();
      onClose();
    } catch (err: any) {
      setError(err.message || t.assignModal.errorGeneral);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-xl max-w-md w-full border border-slate-200 overflow-hidden">
        <div className="bg-[#183B68] text-white p-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <UserCheck className="w-5 h-5 text-[#F3E900]" />
            <h3 className="font-bold text-sm">{t.assignModal.title}</h3>
          </div>
          <button onClick={onClose} className="p-1 hover:bg-white/10 rounded-lg text-white">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-6 space-y-4">
          <div>
            <p className="text-xs text-slate-500 font-semibold mb-1">{t.assignModal.submittedQuestion}፦ {question.ticket_number}</p>
            <p className="text-xs text-slate-800 line-clamp-2 bg-slate-50 p-2.5 rounded-lg border border-slate-200">
              {question.question_text}
            </p>
          </div>

          <div>
            <label className="block text-xs font-bold text-[#183B68] mb-1.5">
              {t.assignModal.selectPrompt}
            </label>
            <select
              value={selectedExpertId}
              onChange={(e) => setSelectedExpertId(e.target.value)}
              className="w-full text-xs p-2.5 bg-white border border-slate-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#183B68]"
            >
              {experts.map((exp) => (
                <option key={exp.id} value={exp.id}>
                  {exp.user_full_name} ({exp.professional_title || t.roleLabels.EXPERT}{exp.department_name ? ` • ${getDepartmentName(exp.department_name, language)}` : ''}) - {t.common.status}: {t.statusLabels[exp.availability_status] || exp.availability_status}
                </option>
              ))}
            </select>
          </div>

          {error && (
            <p className="text-xs text-red-600 bg-red-50 p-2.5 rounded-lg border border-red-200 font-medium">
              {error}
            </p>
          )}

          <div className="flex items-center justify-end gap-2 pt-2 border-t border-slate-100">
            <button
              onClick={onClose}
              className="text-xs px-3.5 py-2 font-bold text-slate-600 hover:bg-slate-100 rounded-xl"
            >
              {t.assignModal.btnCancel}
            </button>
            <button
              onClick={handleAssign}
              disabled={loading}
              className="bg-[#F3E900] hover:bg-[#E2D900] text-[#112A4D] text-xs font-bold px-4 py-2 rounded-xl shadow-sm disabled:opacity-50"
            >
              {loading ? t.assignModal.assigning : t.assignModal.btnAssign}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
