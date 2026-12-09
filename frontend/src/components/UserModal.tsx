import React, { useState, useEffect } from 'react';
import { X, UserPlus, Save, ShieldAlert, CheckCircle, AlertCircle } from 'lucide-react';
import { api } from '../api/client';
import { User, Department } from '../types';
import { useLanguage } from '../contexts/LanguageContext';
import { useAuth } from '../contexts/AuthContext';
import { getDepartmentName } from '../locales';

interface UserModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSuccess: () => void;
  userToEdit: User | null;
  departments: Department[];
}

export const UserModal: React.FC<UserModalProps> = ({
  isOpen,
  onClose,
  onSuccess,
  userToEdit,
  departments,
}) => {
  const { t, language } = useLanguage();
  const { hasRole } = useAuth();

  const isSuperAdmin = hasRole('SUPER_ADMIN');
  const isEditing = !!userToEdit;

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [phoneNumber, setPhoneNumber] = useState('');
  const [password, setPassword] = useState('');
  const [selectedRole, setSelectedRole] = useState('EXPERT');
  const [selectedDepartmentId, setSelectedDepartmentId] = useState('');
  const [userLang, setUserLang] = useState('am');
  const [accountStatus, setAccountStatus] = useState('ACTIVE');

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  // Available roles based on caller permissions
  const availableRoles = isSuperAdmin
    ? ['SUPER_ADMIN', 'SUB_ADMIN', 'DEPARTMENT_HEAD', 'DEPUTY_HEAD', 'EXPERT', 'QUESTION_SENDER']
    : ['DEPARTMENT_HEAD', 'DEPUTY_HEAD', 'EXPERT', 'QUESTION_SENDER'];

  useEffect(() => {
    if (userToEdit) {
      setFullName(userToEdit.full_name || '');
      setEmail(userToEdit.email || '');
      setPhoneNumber(userToEdit.phone_number || '');
      setPassword('');
      const primaryRole = userToEdit.roles?.[0]?.role_name || 'EXPERT';
      setSelectedRole(primaryRole);
      const primaryDept = userToEdit.roles?.[0]?.department_id || '';
      setSelectedDepartmentId(primaryDept);
      setUserLang(userToEdit.language || 'am');
      setAccountStatus(userToEdit.account_status || 'ACTIVE');
    } else {
      setFullName('');
      setEmail('');
      setPhoneNumber('');
      setPassword('');
      setSelectedRole(isSuperAdmin ? 'SUB_ADMIN' : 'EXPERT');
      setSelectedDepartmentId(departments[0]?.id || '');
      setUserLang(language);
      setAccountStatus('ACTIVE');
    }
    setError(null);
    setSuccess(null);
  }, [userToEdit, isOpen, isSuperAdmin, departments, language]);

  if (!isOpen) return null;

  const requiresDepartment = ['DEPARTMENT_HEAD', 'DEPUTY_HEAD', 'EXPERT'].includes(selectedRole);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!fullName.trim()) {
      setError(t.common.error);
      return;
    }
    if (!isEditing && !email.trim()) {
      setError(t.users.email + ' is required');
      return;
    }
    if (!isEditing && !password.trim()) {
      setError(t.users.password + ' is required');
      return;
    }

    setLoading(true);
    setError(null);
    setSuccess(null);

    try {
      const departmentIds = requiresDepartment && selectedDepartmentId ? [selectedDepartmentId] : [];

      if (isEditing && userToEdit) {
        await api.updateUser(userToEdit.id, {
          full_name: fullName.trim(),
          phone_number: phoneNumber.trim() || undefined,
          password: password.trim() ? password.trim() : undefined,
          role_names: [selectedRole],
          department_ids: departmentIds,
          language: userLang,
          account_status: accountStatus,
          is_active: accountStatus === 'ACTIVE',
        });
        setSuccess(t.users.successUpdated);
      } else {
        await api.createUser({
          full_name: fullName.trim(),
          email: email.trim(),
          phone_number: phoneNumber.trim() || undefined,
          password: password.trim(),
          role_names: [selectedRole],
          department_ids: departmentIds,
          language: userLang,
          account_status: accountStatus,
          is_active: accountStatus === 'ACTIVE',
        });
        setSuccess(t.users.successCreated);
      }

      setTimeout(() => {
        onSuccess();
        onClose();
      }, 1000);
    } catch (err: any) {
      setError(err.message || t.common.error);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/60 backdrop-blur-sm animate-fadeIn">
      <div className="relative w-full max-w-lg bg-white rounded-3xl shadow-2xl overflow-hidden border border-slate-100">
        {/* Header */}
        <div className="bg-[#112A4D] px-6 py-5 text-white flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="p-2 bg-[#F3E900] text-[#112A4D] rounded-xl font-bold">
              <UserPlus className="w-5 h-5" />
            </div>
            <div>
              <h3 className="font-bold text-base tracking-wide">
                {isEditing ? t.users.editUser : t.users.addUser}
              </h3>
              <p className="text-xs text-[#A0B8D8]">
                {t.users.subtitle}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-full hover:bg-white/10 text-white/80 transition-colors"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Content Form */}
        <form onSubmit={handleSubmit} className="p-6 space-y-4 max-h-[80vh] overflow-y-auto">
          {error && (
            <div className="flex items-center gap-2 p-3 bg-red-50 text-red-700 text-xs rounded-xl border border-red-200">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          {success && (
            <div className="flex items-center gap-2 p-3 bg-emerald-50 text-emerald-700 text-xs rounded-xl border border-emerald-200">
              <CheckCircle className="w-4 h-4 shrink-0" />
              <span>{success}</span>
            </div>
          )}

          {!isSuperAdmin && (
            <div className="flex items-start gap-2 p-3 bg-blue-50 text-blue-800 text-xs rounded-xl border border-blue-200">
              <ShieldAlert className="w-4 h-4 shrink-0 mt-0.5 text-blue-600" />
              <span>{t.users.subAdminNotice}</span>
            </div>
          )}

          {/* Full Name */}
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">
              {t.users.fullName} <span className="text-red-500">*</span>
            </label>
            <input
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="e.g. ዮሴፍ ተስፋዬ"
              className="w-full px-3.5 py-2.5 text-xs bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:border-[#183B68] focus:ring-1 focus:ring-[#183B68] outline-none transition-all"
            />
          </div>

          {/* Email */}
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">
              {t.users.email} {!isEditing && <span className="text-red-500">*</span>}
            </label>
            <input
              type="email"
              required={!isEditing}
              disabled={isEditing}
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="e.g. expert@church.et"
              className="w-full px-3.5 py-2.5 text-xs bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:border-[#183B68] focus:ring-1 focus:ring-[#183B68] outline-none transition-all disabled:opacity-60 disabled:cursor-not-allowed"
            />
          </div>

          {/* Phone */}
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">
              {t.users.phone}
            </label>
            <input
              type="text"
              value={phoneNumber}
              onChange={(e) => setPhoneNumber(e.target.value)}
              placeholder="+251 91 123 4567"
              className="w-full px-3.5 py-2.5 text-xs bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:border-[#183B68] focus:ring-1 focus:ring-[#183B68] outline-none transition-all"
            />
          </div>

          {/* Password */}
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">
              {t.users.password} {!isEditing && <span className="text-red-500">*</span>}{' '}
              {isEditing && <span className="text-[11px] font-normal text-slate-400">{t.users.passwordHelp}</span>}
            </label>
            <input
              type="password"
              required={!isEditing}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
              className="w-full px-3.5 py-2.5 text-xs bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:border-[#183B68] focus:ring-1 focus:ring-[#183B68] outline-none transition-all"
            />
          </div>

          {/* Role and Department row */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">
                {t.users.role} <span className="text-red-500">*</span>
              </label>
              <select
                value={selectedRole}
                onChange={(e) => setSelectedRole(e.target.value)}
                className="w-full px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:border-[#183B68] outline-none"
              >
                {availableRoles.map((r) => (
                  <option key={r} value={r}>
                    {t.roleLabels[r] || r}
                  </option>
                ))}
              </select>
            </div>

            {requiresDepartment && (
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">
                  {t.users.department} <span className="text-red-500">*</span>
                </label>
                <select
                  value={selectedDepartmentId}
                  onChange={(e) => setSelectedDepartmentId(e.target.value)}
                  className="w-full px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:border-[#183B68] outline-none"
                >
                  <option value="">{t.questions.allDepartments}</option>
                  {departments.map((d) => (
                    <option key={d.id} value={d.id}>
                      {getDepartmentName(d, language)}
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>

          {/* Language Preference & Account Status */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">
                {t.users.language}
              </label>
              <select
                value={userLang}
                onChange={(e) => setUserLang(e.target.value)}
                className="w-full px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:border-[#183B68] outline-none"
              >
                <option value="am">አማርኛ (Amharic)</option>
                <option value="en">English</option>
                <option value="om">Afaan Oromoo</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">
                {t.users.accountStatus}
              </label>
              <select
                value={accountStatus}
                onChange={(e) => setAccountStatus(e.target.value)}
                className="w-full px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-xl focus:bg-white focus:border-[#183B68] outline-none"
              >
                <option value="ACTIVE">{t.users.active}</option>
                <option value="SUSPENDED">{t.users.suspended}</option>
              </select>
            </div>
          </div>

          {/* Buttons */}
          <div className="pt-4 flex items-center justify-end gap-3 border-t border-slate-100">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 text-xs font-bold text-slate-600 hover:bg-slate-100 rounded-xl transition-colors"
            >
              {t.common.cancel}
            </button>
            <button
              type="submit"
              disabled={loading}
              className="flex items-center gap-2 px-5 py-2 text-xs font-bold bg-[#183B68] text-white hover:bg-[#112A4D] rounded-xl shadow-md transition-all disabled:opacity-50"
            >
              <Save className="w-4 h-4 text-[#F3E900]" />
              <span>{loading ? t.users.saving : t.users.save}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
