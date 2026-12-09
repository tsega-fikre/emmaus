import React from 'react';
import { MessageSquare, Users, CheckCircle, Calendar, ArrowUp } from 'lucide-react';
import { useLanguage } from '../contexts/LanguageContext';

interface StatCardsProps {
  totalQuestions?: number;
  totalExperts?: number;
  completedQuestions?: number;
  last24hCount?: number;
}

export const StatCards: React.FC<StatCardsProps> = ({
  totalQuestions = 247,
  totalExperts = 48,
  completedQuestions = 92,
  last24hCount = 56,
}) => {
  const { t } = useLanguage();

  return (
    <div className="grid grid-cols-2 gap-3.5">
      {/* Card 1: Navy card - Daily Questions */}
      <div className="bg-[#183B68] text-white p-4 rounded-2xl shadow-sm flex flex-col justify-between relative overflow-hidden">
        <div className="flex items-center justify-between">
          <div className="w-10 h-10 rounded-xl bg-[#20477a] flex items-center justify-center">
            <MessageSquare className="w-5 h-5 text-[#F3E900]" />
          </div>
          <span className="inline-flex items-center text-xs font-semibold text-[#10B981]">
            <ArrowUp className="w-3.5 h-3.5 mr-0.5" /> 12%
          </span>
        </div>
        <div className="mt-3">
          <div className="text-2xl font-bold tracking-tight text-white">
            {totalQuestions}
          </div>
          <div className="text-xs text-[#A8C7EC] font-medium mt-0.5">
            {t.stats.dailyQuestions}
          </div>
        </div>
      </div>

      {/* Card 2: Golden Card - Experts */}
      <div className="bg-[#F3E900] text-[#112A4D] p-4 rounded-2xl shadow-sm flex flex-col justify-between">
        <div className="flex items-center justify-between">
          <div className="w-10 h-10 rounded-xl bg-white/70 flex items-center justify-center">
            <Users className="w-5 h-5 text-[#112A4D]" />
          </div>
          <span className="inline-flex items-center text-xs font-bold text-[#059669]">
            <ArrowUp className="w-3.5 h-3.5 mr-0.5" /> 8%
          </span>
        </div>
        <div className="mt-3">
          <div className="text-2xl font-black tracking-tight text-[#112A4D]">
            {totalExperts}
          </div>
          <div className="text-xs text-[#112A4D]/80 font-bold mt-0.5">
            {t.stats.experts}
          </div>
        </div>
      </div>

      {/* Card 3: Deep Blue Card - Answered Questions */}
      <div className="bg-[#183B68] text-white p-4 rounded-2xl shadow-sm flex flex-col justify-between">
        <div className="flex items-center justify-between">
          <div className="w-10 h-10 rounded-xl bg-[#20477a] flex items-center justify-center">
            <CheckCircle className="w-5 h-5 text-[#F3E900]" />
          </div>
          <span className="inline-flex items-center text-xs font-semibold text-[#10B981]">
            <ArrowUp className="w-3.5 h-3.5 mr-0.5" /> 3%
          </span>
        </div>
        <div className="mt-3">
          <div className="text-2xl font-bold tracking-tight text-white">
            {completedQuestions}%
          </div>
          <div className="text-xs text-[#A8C7EC] font-medium mt-0.5">
            {t.stats.answeredQuestions}
          </div>
        </div>
      </div>

      {/* Card 4: White Card - In Past 24 Hours */}
      <div className="bg-white border border-slate-200/80 p-4 rounded-2xl shadow-sm flex flex-col justify-between">
        <div className="flex items-center justify-between">
          <div className="w-10 h-10 rounded-xl bg-[#F3F6FB] flex items-center justify-center">
            <Calendar className="w-5 h-5 text-[#183B68]" />
          </div>
        </div>
        <div className="mt-3">
          <div className="text-xs text-slate-500 font-medium">
            {t.stats.last24Hours}
          </div>
          <div className="flex items-baseline gap-1.5 mt-0.5">
            <span className="text-2xl font-bold text-[#183B68]">{last24hCount}</span>
            <span className="text-xs text-slate-600 font-medium">{t.stats.questionsSuffix}</span>
          </div>
        </div>
      </div>
    </div>
  );
};

