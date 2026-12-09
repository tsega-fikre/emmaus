import React from 'react';
import { X, User, CheckCircle2, AlertTriangle, Shield } from 'lucide-react';
import { Question } from '../types';
import { useLanguage } from '../contexts/LanguageContext';
import { useAuth } from '../contexts/AuthContext';
import { getDepartmentName } from '../locales';

interface QuestionDetailModalProps {
  question: Question | null;
  onClose: () => void;
  onAssign?: (q: Question) => void;
  onAnswer?: (q: Question) => void;
  onReview?: (q: Question) => void;
}

export const QuestionDetailModal: React.FC<QuestionDetailModalProps> = ({
  question,
  onClose,
  onAssign,
  onAnswer,
  onReview,
}) => {
  if (!question) return null;
  const { t, language } = useLanguage();
  const { hasRole } = useAuth();

  const statusLabel = t.statusLabels[question.status] || question.status;

  return (
    <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-2xl max-w-2xl w-full max-h-[90vh] overflow-y-auto border border-slate-200">
        {/* Header */}
        <div className="bg-[#183B68] text-white p-5 rounded-t-2xl flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="bg-[#F3E900] text-[#112A4D] font-bold text-xs px-2.5 py-1 rounded-lg font-mono">
              {question.ticket_number}
            </span>
            <h3 className="font-bold text-base">{t.questionModal.title}</h3>
          </div>
          <button onClick={onClose} className="p-1 hover:bg-white/10 rounded-lg text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-6 space-y-6">
          {/* Question Meta Badge Row */}
          <div className="flex flex-wrap items-center gap-2 text-xs">
            <span className="bg-blue-50 text-blue-700 font-bold px-3 py-1 rounded-full border border-blue-200">
              {getDepartmentName(question.primary_department_name, language) || t.questionModal.unassignedDept}
            </span>
            <span className="bg-slate-100 text-slate-700 font-medium px-3 py-1 rounded-full">
              {statusLabel}
            </span>
            {(question.urgency_level === 'URGENT' || question.urgency_level === 'EMERGENCY') && (
              <span className="bg-amber-100 text-amber-800 font-bold px-3 py-1 rounded-full flex items-center gap-1">
                <AlertTriangle className="w-3.5 h-3.5" /> {t.urgencyLabels[question.urgency_level] || t.questionModal.urgent}
              </span>
            )}
            {(question.confidentiality_level === 'SENSITIVE' || question.confidentiality_level === 'HIGHLY_CONFIDENTIAL') && (
              <span className="bg-red-100 text-red-800 font-bold px-3 py-1 rounded-full flex items-center gap-1">
                <Shield className="w-3.5 h-3.5" /> {t.confidentialityLabels[question.confidentiality_level] || t.questionModal.sensitive}
              </span>
            )}
          </div>

          {/* Question Text */}
          <div className="bg-[#F3F6FB] p-4 rounded-xl border border-slate-200">
            <p className="text-xs text-slate-500 font-semibold mb-1">
              {t.questionModal.sender}: {question.sender_name || t.questionModal.defaultSender}
            </p>
            <p className="text-sm text-[#172B4D] font-medium leading-relaxed">
              {question.question_text}
            </p>
          </div>

          {/* Assignment Information */}
          <div className="border border-slate-200 rounded-xl p-4">
            <h4 className="text-xs font-bold text-[#183B68] mb-2 flex items-center gap-1.5">
              <User className="w-4 h-4" /> {t.questionModal.expertAssignment}
            </h4>
            {question.current_assignment ? (
              <div className="flex items-center justify-between text-xs">
                <div>
                  <span className="font-bold text-[#172B4D]">{question.current_assignment.expert_name || t.roleLabels.EXPERT}</span>
                  <span className="text-slate-500 ml-2">({question.current_assignment.assignment_method})</span>
                </div>
                <span className="bg-emerald-100 text-emerald-800 font-bold px-2.5 py-0.5 rounded-full">
                  {t.statusLabels[question.current_assignment.assignment_status] || question.current_assignment.assignment_status}
                </span>
              </div>
            ) : (
              <p className="text-xs text-slate-500 italic">{t.questionModal.unassignedExpert}</p>
            )}
          </div>

          {/* Expert Answer Preview */}
          {question.current_answer && (
            <div className="border border-emerald-200 bg-emerald-50/50 rounded-xl p-4">
              <h4 className="text-xs font-bold text-emerald-900 mb-1.5 flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-emerald-600" /> {t.questionModal.expertAnswer} ({t.questionModal.status}: {t.statusLabels[question.current_answer.answer_status] || question.current_answer.answer_status})
              </h4>
              <p className="text-xs text-[#172B4D] font-medium leading-relaxed whitespace-pre-wrap">
                {question.current_answer.answer_text}
              </p>
            </div>
          )}

          {/* Action Buttons */}
          <div className="pt-2 flex flex-wrap items-center justify-end gap-3 border-t border-slate-100">
            {hasRole('SUPER_ADMIN', 'DEPARTMENT_HEAD') && !question.current_assignment && onAssign && (
              <button
                onClick={() => onAssign(question)}
                className="bg-[#F3E900] hover:bg-[#E2D900] text-[#112A4D] font-bold px-4 py-2 rounded-xl text-xs shadow-sm"
              >
                {t.questionModal.btnAssign}
              </button>
            )}
            {hasRole('EXPERT') && onAnswer && (
              <button
                onClick={() => onAnswer(question)}
                className="bg-[#183B68] hover:bg-[#20477a] text-white font-bold px-4 py-2 rounded-xl text-xs"
              >
                {t.questionModal.btnAnswer}
              </button>
            )}
            {hasRole('SUPER_ADMIN', 'DEPARTMENT_HEAD') && question.status === 'ANSWER_REVIEW' && onReview && (
              <button
                onClick={() => onReview(question)}
                className="bg-[#10B981] hover:bg-emerald-600 text-white font-bold px-4 py-2 rounded-xl text-xs shadow-sm"
              >
                {t.questionModal.btnReview}
              </button>
            )}
            <button
              onClick={onClose}
              className="bg-slate-100 hover:bg-slate-200 text-slate-700 font-bold px-4 py-2 rounded-xl text-xs"
            >
              {t.questionModal.btnClose}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
