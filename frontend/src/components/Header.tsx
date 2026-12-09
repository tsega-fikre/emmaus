import React, { useState } from 'react';
import { Bell, ChevronDown, User as UserIcon, LogOut, Globe } from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { useLanguage } from '../contexts/LanguageContext';
import { Language } from '../locales';

export const Header: React.FC = () => {
  const { user, logout } = useAuth();
  const { t, language, setLanguage } = useLanguage();
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [langDropdownOpen, setLangDropdownOpen] = useState(false);

  // Determine main role label
  const primaryRole = user?.roles?.[0]?.role_name || 'SUPER_ADMIN';
  const roleLabel = t.roleLabels[primaryRole] || primaryRole;

  const languagesList: { code: Language; label: string; short: string }[] = [
    { code: 'am', label: 'አማርኛ (Amharic)', short: 'አማ' },
    { code: 'en', label: 'English', short: 'EN' },
    { code: 'om', label: 'Afaan Oromoo', short: 'OM' },
  ];

  return (
    <header className="h-16 bg-[#183B68] text-white flex items-center justify-between px-6 border-b border-[#234b7f] shrink-0 z-20">
      {/* Title & Motto */}
      <div className="flex flex-col">
        <h2 className="text-base font-bold text-white tracking-wide">
          {t.topHeaderMotto}
        </h2>
        <span className="text-xs text-[#9EC1E6] font-medium tracking-wider">
          {t.topHeaderSub}
        </span>
      </div>

      {/* Right Controls: Language Selector, Notification & User Pill */}
      <div className="flex items-center gap-4">
        {/* Language Selector Dropdown */}
        <div className="relative">
          <button
            onClick={() => {
              setLangDropdownOpen(!langDropdownOpen);
              setDropdownOpen(false);
            }}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-[#20477a]/70 hover:bg-[#20477a] text-white text-xs font-bold border border-[#2b5791] transition-all"
            title="Change Language / ቋንቋ ቀይር / Afaan Jijjiiri"
          >
            <Globe className="w-4 h-4 text-[#F3E900]" />
            <span>{languagesList.find((l) => l.code === language)?.short || 'አማ'}</span>
            <ChevronDown className="w-3.5 h-3.5 text-[#9EC1E6]" />
          </button>

          {langDropdownOpen && (
            <div className="absolute right-0 mt-2 w-44 bg-white text-[#172B4D] rounded-2xl shadow-2xl border border-slate-100 py-2 z-50 animate-fadeIn">
              <div className="px-3 py-1 border-b border-slate-100 mb-1">
                <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wider">
                  Language / ቋንቋ
                </span>
              </div>
              {languagesList.map((item) => (
                <button
                  key={item.code}
                  onClick={() => {
                    setLanguage(item.code);
                    setLangDropdownOpen(false);
                  }}
                  className={`w-full flex items-center justify-between px-3.5 py-2 text-xs text-left transition-colors font-medium ${
                    language === item.code
                      ? 'bg-[#183B68]/10 text-[#183B68] font-bold'
                      : 'hover:bg-slate-50 text-slate-700'
                  }`}
                >
                  <span>{item.label}</span>
                  {language === item.code && (
                    <span className="w-2 h-2 rounded-full bg-[#183B68]" />
                  )}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Notification Bell */}
        <div className="relative cursor-pointer hover:opacity-90 transition-opacity">
          <div className="p-2 bg-[#20477a] rounded-full border border-[#2b5791]">
            <Bell className="w-4 h-4 text-[#F3E900]" />
          </div>
          <span className="absolute -top-1 -right-1 bg-red-500 text-white text-[10px] font-bold w-4 h-4 rounded-full flex items-center justify-center">
            3
          </span>
        </div>

        <div className="h-6 w-px bg-[#2b5791]" />

        {/* User Profile Pill */}
        <div className="relative">
          <button
            onClick={() => {
              setDropdownOpen(!dropdownOpen);
              setLangDropdownOpen(false);
            }}
            className="flex items-center gap-2.5 bg-[#20477a]/70 hover:bg-[#20477a] transition-colors py-1.5 px-3 rounded-full border border-[#2b5791]"
          >
            <div className="w-7 h-7 rounded-full bg-white text-[#183B68] flex items-center justify-center font-bold">
              <UserIcon className="w-4 h-4" />
            </div>
            <div className="flex flex-col text-left">
              <span className="text-xs font-bold text-white truncate max-w-[120px]">
                {user?.full_name || 'Admin'}
              </span>
              <span className="text-[10px] text-[#F3E900] font-medium">
                {roleLabel}
              </span>
            </div>
            <ChevronDown className="w-3.5 h-3.5 text-[#A0C0E8]" />
          </button>

          {/* Dropdown Menu */}
          {dropdownOpen && (
            <div className="absolute right-0 mt-2 w-48 bg-white text-[#172B4D] rounded-2xl shadow-xl border border-slate-100 py-1.5 z-50 animate-fadeIn">
              <div className="px-4 py-2 border-b border-slate-100">
                <p className="text-[10px] text-slate-400 font-medium">
                  {t.users.accountStatus}
                </p>
                <p className="text-xs font-bold text-[#183B68] truncate">
                  {user?.email || user?.full_name}
                </p>
              </div>
              <button
                onClick={() => {
                  setDropdownOpen(false);
                  logout();
                }}
                className="w-full flex items-center gap-2 px-4 py-2 text-xs text-red-600 hover:bg-red-50 transition-colors font-medium"
              >
                <LogOut className="w-4 h-4" />
                <span>{t.nav.logout}</span>
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  );
};

