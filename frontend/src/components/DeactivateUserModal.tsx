import React, { useEffect } from 'react';
import { AlertTriangle, UserX, X } from 'lucide-react';
import { User } from '../types';
import { useLanguage } from '../contexts/LanguageContext';

interface DeactivateUserModalProps {
  user: User | null;
  isOpen: boolean;
  isSubmitting: boolean;
  error?: string | null;
  onCancel: () => void;
  onConfirm: () => void;
}

export const DeactivateUserModal: React.FC<DeactivateUserModalProps> = ({
  user,
  isOpen,
  isSubmitting,
  error,
  onCancel,
  onConfirm,
}) => {
  const { t } = useLanguage();

  useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !isSubmitting) {
        onCancel();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, isSubmitting, onCancel]);

  if (!isOpen || !user) return null;

  const primaryRole = user.roles?.[0]?.role_name || 'QUESTION_SENDER';
  const roleLabel = t.roleLabels[primaryRole] || primaryRole;
  const identifier = user.email || user.telegram_user_id || '—';

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 backdrop-blur-sm p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="deactivate-user-modal-title"
      onClick={() => {
        if (!isSubmitting) onCancel();
      }}
    >
      <div
        className="w-full max-w-md bg-white rounded-2xl shadow-2xl border border-slate-200 overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="flex items-start justify-between p-5 border-b border-slate-100 bg-red-50/70">
          <div className="flex items-center gap-3">
            <div className="p-2.5 rounded-xl bg-red-100 text-red-600 shrink-0">
              <AlertTriangle className="w-5 h-5" />
            </div>
            <div>
              <h3
                id="deactivate-user-modal-title"
                className="text-sm font-bold text-slate-900"
              >
                {t.users.deactivateTitle}
              </h3>
              <p className="text-xs text-red-700 mt-0.5">{t.users.deactivateUser}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onCancel}
            disabled={isSubmitting}
            className="p-1.5 rounded-lg text-slate-400 hover:text-slate-600 hover:bg-white/80 transition-colors disabled:opacity-50"
            aria-label={t.common.close}
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Body */}
        <div className="p-5 space-y-4">
          <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="text-slate-500">{t.users.fullName}:</span>
              <span className="font-bold text-[#183B68] text-right">{user.full_name}</span>
            </div>
            <div className="flex items-center justify-between gap-2">
              <span className="text-slate-500">{t.users.email}:</span>
              <span className="text-slate-700 font-medium text-right break-all">{identifier}</span>
            </div>
            <div className="flex items-center justify-between gap-2">
              <span className="text-slate-500">{t.users.role}:</span>
              <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-[#183B68]/10 text-[#183B68]">
                {roleLabel}
              </span>
            </div>
          </div>

          <p className="text-xs text-slate-600 leading-relaxed">
            {t.users.deactivateWarning}
          </p>

          {error && (
            <div
              role="alert"
              className="p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700 font-medium"
            >
              {error}
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="flex flex-col-reverse sm:flex-row sm:justify-end gap-2 p-4 bg-slate-50 border-t border-slate-100">
          <button
            type="button"
            onClick={onCancel}
            disabled={isSubmitting}
            className="px-4 py-2 rounded-xl text-xs font-bold text-slate-700 bg-white border border-slate-200 hover:bg-slate-100 transition-colors disabled:opacity-50"
          >
            {t.common.cancel}
          </button>
          <button
            type="button"
            onClick={onConfirm}
            disabled={isSubmitting}
            className="inline-flex items-center justify-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold text-white bg-red-600 hover:bg-red-700 transition-colors shadow-sm disabled:opacity-60 disabled:cursor-not-allowed"
          >
            <UserX className="w-3.5 h-3.5" />
            <span>{isSubmitting ? t.users.deactivating : t.users.deactivateUser}</span>
          </button>
        </div>
      </div>
    </div>
  );
};
