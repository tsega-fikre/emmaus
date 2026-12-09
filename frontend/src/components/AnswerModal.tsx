import React, { useState } from 'react';
import { X, Send, Save } from 'lucide-react';
import { Question } from '../types';
import { api } from '../api/client';
import { useLanguage } from '../contexts/LanguageContext';

interface AnswerModalProps {
  question: Question | null;
  onClose: () => void;
  onSuccess: () => void;
}

export const AnswerModal: React.FC<AnswerModalProps> = ({
  question,
  onClose,
  onSuccess,
}) => {
  if (!question) return null;
  const { t } = useLanguage();

  const [answerText, setAnswerText] = useState(question.current_answer?.answer_text || '');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (submitForReview: boolean) => {
    if (!answerText.trim() || answerText.trim().length < 10) {
      setError(t.answerModal.errorMinLength);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      await api.submitAnswer({
        question_id: question.id,
        answer_text: answerText,
        submit_for_review: submitForReview,
      });
      onSuccess();
      onClose();
    } catch (err: any) {
      setError(err.message || t.answerModal.errorGeneral);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/60 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="bg-white rounded-2xl shadow-xl max-w-xl w-full border border-slate-200 overflow-hidden">
        <div className="bg-[#183B68] text-white p-4 flex items-center justify-between">
          <h3 className="font-bold text-sm">{t.answerModal.title}</h3>
          <button onClick={onClose} className="p-1 hover:bg-white/10 rounded-lg text-white">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-6 space-y-4">
          <div className="bg-[#F3F6FB] p-3 rounded-xl border border-slate-200">
            <span className="text-[11px] font-bold text-slate-500 block mb-0.5">
              {t.answerModal.questionPrompt} ({question.ticket_number})፦
            </span>
            <p className="text-xs text-[#172B4D] font-medium leading-relaxed">
              {question.question_text}
            </p>
          </div>

          <div>
            <label className="block text-xs font-bold text-[#183B68] mb-1.5">
              {t.answerModal.answerLabel}
            </label>
            <textarea
              rows={6}
              value={answerText}
              onChange={(e) => setAnswerText(e.target.value)}
              placeholder={t.answerModal.placeholder}
              className="w-full text-xs p-3 bg-white border border-slate-300 rounded-xl focus:outline-none focus:ring-2 focus:ring-[#183B68] leading-relaxed"
            />
          </div>

          {error && (
            <p className="text-xs text-red-600 bg-red-50 p-2.5 rounded-lg border border-red-200 font-medium">
              {error}
            </p>
          )}

          <div className="flex items-center justify-between pt-2 border-t border-slate-100">
            <button
              onClick={() => handleSubmit(false)}
              disabled={loading}
              className="inline-flex items-center gap-1.5 text-xs px-3.5 py-2 font-bold text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-xl"
            >
              <Save className="w-3.5 h-3.5" />
              <span>{t.answerModal.saveDraft}</span>
            </button>

            <div className="flex items-center gap-2">
              <button
                onClick={onClose}
                className="text-xs px-3.5 py-2 font-bold text-slate-600 hover:bg-slate-100 rounded-xl"
              >
                {t.common.cancel}
              </button>
              <button
                onClick={() => handleSubmit(true)}
                disabled={loading}
                className="inline-flex items-center gap-1.5 bg-[#F3E900] hover:bg-[#E2D900] text-[#112A4D] text-xs font-bold px-4 py-2 rounded-xl shadow-sm disabled:opacity-50"
              >
                <Send className="w-3.5 h-3.5 text-[#112A4D]" />
                <span>{loading ? t.answerModal.submitting : t.answerModal.approveAndSend}</span>
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
