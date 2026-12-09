import React from 'react';
import { BarChart2 } from 'lucide-react';
import { useLanguage } from '../contexts/LanguageContext';

interface HeroBannerProps {
  onViewReports?: () => void;
}

export const HeroBanner: React.FC<HeroBannerProps> = ({ onViewReports }) => {
  const { t } = useLanguage();

  return (
    <div className="relative overflow-hidden bg-gradient-to-r from-[#112A4D] via-[#183B68] to-[#1d467a] rounded-2xl p-6 text-white shadow-sm flex items-center justify-between min-h-[170px]">
      {/* Content */}
      <div className="relative z-10 max-w-lg space-y-2.5">
        <h2 className="text-2xl font-bold tracking-tight text-white">
          {t.hero.title}
        </h2>
        <p className="text-sm text-[#BFD7F2] font-medium leading-relaxed">
          {t.hero.subtitle}
        </p>

        <div className="pt-2">
          <button
            onClick={onViewReports}
            className="inline-flex items-center gap-2 bg-[#F3E900] hover:bg-[#E2D900] text-[#112A4D] font-bold px-4 py-2 rounded-xl text-xs shadow-md transition-transform active:scale-95"
          >
            <BarChart2 className="w-4 h-4 text-[#112A4D]" />
            <span>{t.hero.viewReports} &rarr;</span>
          </button>
        </div>
      </div>

      {/* Decorative Golden Church & Stars Background Silhouette */}
      <div className="absolute right-4 bottom-0 opacity-80 pointer-events-none select-none">
        <svg className="w-64 h-36 text-[#F3E900]" viewBox="0 0 200 120" fill="currentColor">
          {/* Central Church Dome */}
          <path d="M100 10 L102 20 L110 20 L110 23 L102 23 L102 28 L98 28 L98 23 L90 23 L90 20 L98 20 Z" />
          <path d="M100 30 C85 30, 78 45, 78 58 L122 58 C122 45, 115 30, 100 30 Z" />
          <rect x="75" y="58" width="50" height="35" rx="3" fill="#183B68" stroke="#F3E900" strokeWidth="2.5" />
          <rect x="82" y="65" width="8" height="18" rx="4" fill="#F3E900" />
          <rect x="96" y="65" width="8" height="18" rx="4" fill="#F3E900" />
          <rect x="110" y="65" width="8" height="18" rx="4" fill="#F3E900" />
          <rect x="68" y="93" width="64" height="6" fill="#F3E900" />

          {/* Left Side Dome */}
          <path d="M45 45 C35 45, 30 55, 30 65 L60 65 C60 55, 55 45, 45 45 Z" fill="#F3E900" opacity="0.6" />
          <rect x="28" y="65" width="34" height="28" fill="#183B68" stroke="#F3E900" strokeWidth="1.5" opacity="0.6" />

          {/* Right Side Dome */}
          <path d="M155 45 C145 45, 140 55, 140 65 L170 65 C170 55, 165 45, 155 45 Z" fill="#F3E900" opacity="0.6" />
          <rect x="138" y="65" width="34" height="28" fill="#183B68" stroke="#F3E900" strokeWidth="1.5" opacity="0.6" />

          {/* Decorative Stars */}
          <circle cx="25" cy="25" r="2" fill="#F3E900" />
          <circle cx="50" cy="18" r="1.5" fill="#F3E900" />
          <circle cx="150" cy="18" r="1.5" fill="#F3E900" />
          <circle cx="175" cy="25" r="2" fill="#F3E900" />
        </svg>
      </div>
    </div>
  );
};

