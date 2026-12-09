import React from 'react';
import {
  Home,
  MessageSquare,
  UserCheck,
  FolderTree,
  BarChart3,
  Users,
  Settings,
  ShieldCheck,
  Bot,
} from 'lucide-react';
import { useAuth } from '../contexts/AuthContext';
import { useLanguage } from '../contexts/LanguageContext';

interface SidebarProps {
  activeTab: string;
  setActiveTab: (tab: string) => void;
}

export const Sidebar: React.FC<SidebarProps> = ({ activeTab, setActiveTab }) => {
  const { hasRole } = useAuth();
  const { t } = useLanguage();

  const navItems = [
    { id: 'home', label: t.nav.home, icon: Home, visible: true },
    { id: 'questions', label: t.nav.questions, icon: MessageSquare, visible: true },
    { id: 'experts', label: t.nav.experts, icon: UserCheck, visible: hasRole('SUPER_ADMIN', 'SUB_ADMIN', 'DEPARTMENT_HEAD') },
    { id: 'departments', label: t.nav.departments, icon: FolderTree, visible: hasRole('SUPER_ADMIN', 'SUB_ADMIN', 'DEPARTMENT_HEAD') },
    { id: 'reports', label: t.nav.reports, icon: BarChart3, visible: hasRole('SUPER_ADMIN', 'DEPARTMENT_HEAD') },
    { id: 'users', label: t.nav.users, icon: Users, visible: hasRole('SUPER_ADMIN', 'SUB_ADMIN') },
    { id: 'settings', label: t.nav.settings, icon: Settings, visible: hasRole('SUPER_ADMIN') },
    { id: 'bot', label: t.nav.bot, icon: Bot, visible: hasRole('SUPER_ADMIN') },
    { id: 'audit', label: t.nav.audit, icon: ShieldCheck, visible: hasRole('SUPER_ADMIN') },
  ];

  return (
    <aside className="w-64 bg-[#112A4D] text-white flex flex-col justify-between shrink-0 min-h-screen select-none border-r border-[#1e3a63]">
      {/* Brand Header */}
      <div>
        <div className="pt-6 pb-6 px-4 flex flex-col items-center text-center border-b border-[#1f3f6e]/50">
          {/* Church Dome Emblem */}
          <div className="relative mb-3 flex items-center justify-center">
            <svg
              className="w-16 h-16 text-[#F3E900] drop-shadow-[0_2px_8px_rgba(243,233,0,0.3)]"
              viewBox="0 0 100 100"
              fill="currentColor"
            >
              {/* Church Dome Silhouette with Cross */}
              <path d="M50 4 L53 14 L62 14 L62 17 L53 17 L53 23 L47 23 L47 17 L38 17 L38 14 L47 14 Z" />
              {/* Main Dome Arch */}
              <path d="M50 25 C34 25, 26 38, 26 50 L74 50 C74 38, 66 25, 50 25 Z" />
              {/* Base and Arches */}
              <rect x="22" y="50" width="56" height="35" rx="3" fill="#183B68" stroke="#F3E900" strokeWidth="3" />
              <rect x="30" y="58" width="10" height="20" rx="5" fill="#F3E900" />
              <rect x="45" y="58" width="10" height="20" rx="5" fill="#F3E900" />
              <rect x="60" y="58" width="10" height="20" rx="5" fill="#F3E900" />
              {/* Foundation */}
              <rect x="15" y="85" width="70" height="8" rx="2" fill="#F3E900" />
              {/* Decorative Stars */}
              <circle cx="16" cy="22" r="3" fill="#F3E900" />
              <circle cx="84" cy="22" r="3" fill="#F3E900" />
              <circle cx="20" cy="38" r="2.5" fill="#F3E900" />
              <circle cx="80" cy="38" r="2.5" fill="#F3E900" />
            </svg>
          </div>

          <h1 className="text-lg font-bold tracking-wide text-white">
            {t.appName}
          </h1>
          <p className="text-[11px] text-[#A0B8D8] tracking-wider font-sans mt-0.5">
            {t.appSubtitle}
          </p>
        </div>

        {/* Navigation Items */}
        <nav className="p-3 space-y-1.5 mt-2">
          {navItems.filter(item => item.visible).map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className={`w-full flex items-center gap-3.5 px-4 py-2.5 rounded-xl font-medium transition-all text-sm ${
                  isActive
                    ? 'bg-[#F3E900] text-[#112A4D] font-bold shadow-md shadow-[#F3E900]/20'
                    : 'text-[#D0DFEF] hover:bg-[#183B68]/70 hover:text-white'
                }`}
              >
                <Icon className={`w-5 h-5 shrink-0 ${isActive ? 'text-[#112A4D]' : 'text-[#8DAACD]'}`} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>
      </div>

      {/* Subtle Church Watermark at bottom */}
      <div className="p-4 opacity-15 pointer-events-none flex justify-center">
        <svg className="w-24 h-20 text-white" viewBox="0 0 100 100" fill="currentColor">
          <path d="M50 10 L50 30 M40 20 L60 20 M50 30 C30 30, 20 50, 20 70 L80 70 C80 50, 70 30, 50 30 Z" stroke="currentColor" strokeWidth="4" fill="none" />
          <rect x="25" y="70" width="50" height="25" fill="currentColor" />
        </svg>
      </div>
    </aside>
  );
};

