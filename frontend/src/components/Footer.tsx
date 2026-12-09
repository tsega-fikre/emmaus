import React from 'react';
import { useLanguage } from '../contexts/LanguageContext';

export const Footer: React.FC = () => {
  const { t } = useLanguage();

  return (
    <footer className="h-10 bg-[#112A4D] text-[#A0B8D8] text-xs px-6 flex items-center justify-between border-t border-[#1e3a63] shrink-0">
      <div>
        <span>{t.footer.copyright}</span>
      </div>

      <div className="flex items-center gap-4">
        <span className="flex items-center gap-1.5 text-emerald-400 font-medium">
          <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
          {t.footer.statusOperational}
        </span>
        <span className="text-slate-500 font-mono">
          {t.footer.version}
        </span>
      </div>
    </footer>
  );
};

