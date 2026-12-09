import React, { useState } from 'react';
import { Lock, Mail, ArrowRight } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { useLanguage } from '../contexts/LanguageContext';
import { Language } from '../locales';

export const LoginPage: React.FC = () => {
  const { login, error } = useAuth();
  const { t, language, setLanguage } = useLanguage();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [localError, setLocalError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!username || !password) {
      setLocalError(t.login.emptyError);
      return;
    }
    setLoading(true);
    setLocalError(null);
    try {
      await login(username, password);
    } catch (err: any) {
      setLocalError(err.message || t.common.error);
    } finally {
      setLoading(false);
    }
  };



  return (
    <div className="min-h-screen bg-gradient-to-br from-[#112A4D] via-[#183B68] to-[#1e4475] flex items-center justify-center p-4 selection:bg-[#F3E900] selection:text-[#112A4D]">
      <div className="max-w-md w-full bg-white rounded-3xl shadow-2xl overflow-hidden border border-slate-100/20">
        {/* Card Header with Church Emblem & Language Switcher */}
        <div className="bg-[#112A4D] p-8 text-center text-white relative">
          {/* Top-Right Language Pills */}
          <div className="absolute top-4 right-4 flex items-center gap-1 bg-white/10 p-1 rounded-full border border-white/20">
            {(['am', 'en', 'om'] as Language[]).map((code) => (
              <button
                key={code}
                type="button"
                onClick={() => setLanguage(code)}
                className={`px-2 py-0.5 rounded-full text-[11px] font-bold transition-all ${
                  language === code
                    ? 'bg-[#F3E900] text-[#112A4D] shadow-sm'
                    : 'text-white/80 hover:text-white hover:bg-white/10'
                }`}
              >
                {code.toUpperCase()}
              </button>
            ))}
          </div>

          <div className="relative mb-3 flex items-center justify-center">
            <svg
              className="w-16 h-16 text-[#F3E900] drop-shadow-[0_2px_8px_rgba(243,233,0,0.3)]"
              viewBox="0 0 100 100"
              fill="currentColor"
            >
              <path d="M50 4 L53 14 L62 14 L62 17 L53 17 L53 23 L47 23 L47 17 L38 17 L38 14 L47 14 Z" />
              <path d="M50 25 C34 25, 26 38, 26 50 L74 50 C74 38, 66 25, 50 25 Z" />
              <rect x="22" y="50" width="56" height="35" rx="3" fill="#183B68" stroke="#F3E900" strokeWidth="3" />
              <rect x="30" y="58" width="10" height="20" rx="5" fill="#F3E900" />
              <rect x="45" y="58" width="10" height="20" rx="5" fill="#F3E900" />
              <rect x="60" y="58" width="10" height="20" rx="5" fill="#F3E900" />
              <rect x="15" y="85" width="70" height="8" rx="2" fill="#F3E900" />
            </svg>
          </div>
          <h1 className="text-xl font-bold text-white">
            {t.appName}
          </h1>
          <p className="text-xs text-[#F3E900] font-medium mt-1">
            {t.topHeaderSub}
          </p>
        </div>

        {/* Login Form */}
        <div className="p-8 space-y-6">
          <div className="text-center">
            <h2 className="text-base font-bold text-[#183B68]">
              {t.login.subtitle}
            </h2>
            <p className="text-xs text-slate-500 mt-1">
              {t.topHeaderMotto}
            </p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1.5">
                {t.login.emailLabel}
              </label>
              <div className="relative">
                <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-3.5" />
                <input
                  type="text"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder={t.login.emailPlaceholder}
                  className="w-full text-xs pl-10 pr-3 py-3 bg-[#F8FAFC] border border-slate-200 rounded-xl focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#183B68] transition-all"
                />
              </div>
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1.5">
                {t.login.passwordLabel}
              </label>
              <div className="relative">
                <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-3.5" />
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder={t.login.passwordPlaceholder}
                  className="w-full text-xs pl-10 pr-3 py-3 bg-[#F8FAFC] border border-slate-200 rounded-xl focus:bg-white focus:outline-none focus:ring-2 focus:ring-[#183B68] transition-all"
                />
              </div>
            </div>

            {(localError || error) && (
              <div className="p-3 bg-red-50 text-red-600 border border-red-200 rounded-xl text-xs font-medium">
                {localError || error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="w-full bg-[#F3E900] hover:bg-[#E2D900] text-[#112A4D] font-black text-sm py-3.5 rounded-xl shadow-md transition-all flex items-center justify-center gap-2 active:scale-98 disabled:opacity-50"
            >
              <span>{loading ? t.login.submitting : t.login.submitButton}</span>
              {!loading && <ArrowRight className="w-4 h-4" />}
            </button>
          </form>


        </div>
      </div>
    </div>
  );
};
