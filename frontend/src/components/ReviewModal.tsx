import React, { useState } from 'react';
import { X, Check, XCircle, RotateCcw } from 'lucide-react';
import { Question } from '../types';
import { api } from '../api/client';
import { useLanguage } from '../contexts/LanguageContext';

interface ReviewModalProps {
  question: Question | null;
  onClose: () => void;
  onSuccess: () => void;
}

export const ReviewModal: React.FC<ReviewModalProps> = ({
  question,
  onClose,
  onSuccess,
}) => {
  if (!question || !question.current_answer) return null;
  const { t } = useLanguage();

  const [decision, setDecision] = useState<'APPROVED' | 'REJECTED' | 'CHANGES_REQUESTED'>('APPROVED');
  const [comment, setComment] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleReview = async () => {
    setLoading(true);
    setError(null);
    try {
      await api.reviewAnswer(question.current_answer!.id, {
        review_decision: decision,
        review_comment: comment || undefined,
      });
      onSuccess();
      onClose();
    } catch (err: any) {
      setError(err.message || t.reviewModal.errorGeneral);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-xl max-w-xl w-full border border-slate-200 overflow-hidden">
        <div className="bg-[#183B68] text-white p-4 flex items-center justify-between">
          <h3 className="font-bold text-sm">{t.reviewModal.title}</h3>
          <button onClick={onClose} className="p-1 hover:bg-white/10 rounded-lg text-white">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-6 space-y-4">
          <div className="bg-[#F3F6FB] p-3 rounded-xl border border-slate-200">
            <span className="text-[11px] font-bold text-slate-500 block mb-0.5">
              {t.reviewModal.questionPrompt} ({question.ticket_number})፦
            </span>
            <p className="text-xs text-[#172B4D] font-medium leading-relaxed">
              {question.question_text}
            </p>
          </div>

          <div className="bg-amber-50/70 p-3.5 rounded-xl border border-amber-200/80">
            <span className="text-[11px] font-bold text-amber-900 block mb-1">
              {t.reviewModal.draftPrompt} ({question.current_answer.expert_name || t.roleLabels.EXPERT})፦
            </span>
            <p className="text-xs text-[#172B4D] font-medium leading-relaxed whitespace-pre-wrap">
              {question.current_answer.answer_text}
            </p>
          </div>

          <div>
            <label className="block text-xs font-bold text-[#183B68] mb-1.5">
              {t.reviewModal.decisionLabel}
            </label>
            <div className="grid grid-cols-3 gap-2">
              <button
                type="button"
                onClick={() => setDecision('APPROVED')}
                className={`py-2 px-3 rounded-xl text-xs font-bold flex items-center justify-center gap-1.5 border transition-all ${
                  decision === 'APPROVED'
                    ? 'bg-emerald-600 text-white border-emerald-600 shadow-sm'
                    : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                }`}
              >
                <Check className="w-3.5 h-3.5" /> {t.reviewModal.approve}
              </button>
              <button
                type="button"
                onClick={() => setDecision('CHANGES_REQUESTED')}
                className={`py-2 px-3 rounded-xl text-xs font-bold flex items-center justify-center gap-1.5 border transition-all ${
                  decision === 'CHANGES_REQUESTED'
                    ? 'bg-amber-500 text-white border-amber-500 shadow-sm'
                    : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                }`}
              >
                <RotateCcw className="w-3.5 h-3.5" /> {t.reviewModal.requestChanges}
              </button>
              <button
                type="button"
                onClick={() => setDecision('REJECTED')}
                className={`py-2 px-3 rounded-xl text-xs font-bold flex items-center justify-center gap-1.5 border transition-all ${
                  decision === 'REJECTED'
                    ? 'bg-red-600 text-white border-red-600 shadow-sm'
                    : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
                }`}
              >
                <XCircle className="w-3.5 h-3.5" /> {t.reviewModal.reject}
              </button>
            </div>
          </div>

          <div>
            <label className="block text-xs font-bold text-[#183B68] mb-1.5">
              {t.reviewModal.commentLabel}
            </label>
            <textarea
              rows={3}
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              placeholder={t.reviewModal.commentPlaceholder}
              className="w-full text-xs p-2.5 bg-white border border-slate-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#183B68]"
            />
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
              {t.common.cancel}
            </button>
            <button
              onClick={handleReview}
              disabled={loading}
              className="bg-[#183B68] hover:bg-[#20477a] text-white text-xs font-bold px-4 py-2 rounded-xl shadow-sm disabled:opacity-50"
            >
              {loading ? t.reviewModal.submitting : t.reviewModal.confirmDecision}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
