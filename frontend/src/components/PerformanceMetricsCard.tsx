import React from 'react';
import { Trophy, CheckCircle, Clock, BarChart2, Star } from 'lucide-react';
import { useLanguage } from '../contexts/LanguageContext';

export const PerformanceMetricsCard: React.FC = () => {
  const { t } = useLanguage();

  return (
    <div className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200/80 flex flex-col justify-between">
      {/* Header */}
      <div className="flex items-center gap-2 pb-3 border-b border-slate-100">
        <Trophy className="w-5 h-5 text-[#F3E900] fill-[#F3E900]" />
        <h3 className="font-bold text-[#183B68] text-sm">
          {t.performance.title}
        </h3>
      </div>

      {/* 4 Metric Tiles matching reference image */}
      <div className="grid grid-cols-4 gap-2.5 mt-3">
        {/* Tile 1: Navy - Response Rate */}
        <div className="bg-[#183B68] text-white p-3 rounded-xl flex flex-col items-center justify-center text-center">
          <CheckCircle className="w-5 h-5 text-[#F3E900] mb-1.5" />
          <span className="text-lg font-bold">98%</span>
          <span className="text-[10px] text-[#A0C0E8] font-medium leading-tight mt-0.5">
            {t.performance.responseRate}
          </span>
        </div>

        {/* Tile 2: Gold - Avg Response Time */}
        <div className="bg-[#F3E900] text-[#112A4D] p-3 rounded-xl flex flex-col items-center justify-center text-center">
          <Clock className="w-5 h-5 text-[#112A4D] mb-1.5" />
          <span className="text-lg font-black">2.5h</span>
          <span className="text-[10px] text-[#112A4D]/80 font-bold leading-tight mt-0.5">
            {t.performance.avgResponseTime}
          </span>
        </div>

        {/* Tile 3: Navy - Total Users */}
        <div className="bg-[#183B68] text-white p-3 rounded-xl flex flex-col items-center justify-center text-center">
          <BarChart2 className="w-5 h-5 text-[#F3E900] mb-1.5" />
          <span className="text-lg font-bold">1,248</span>
          <span className="text-[10px] text-[#A0C0E8] font-medium leading-tight mt-0.5">
            {t.performance.totalUsers}
          </span>
        </div>

        {/* Tile 4: White/Light with border - Avg Rating */}
        <div className="bg-white border border-slate-200 text-[#172B4D] p-3 rounded-xl flex flex-col items-center justify-center text-center">
          <Star className="w-5 h-5 text-[#F3E900] fill-[#F3E900] mb-1.5" />
          <span className="text-lg font-bold text-[#183B68]">4.8/5</span>
          <span className="text-[10px] text-slate-500 font-medium leading-tight mt-0.5">
            {t.performance.avgRating}
          </span>
        </div>
      </div>
    </div>
  );
};

