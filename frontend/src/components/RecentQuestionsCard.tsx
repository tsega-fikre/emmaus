import React from 'react';
import { Star, MessageSquare } from 'lucide-react';
import { useLanguage } from '../contexts/LanguageContext';
import { Question } from '../types';

interface RecentQuestionsCardProps {
  questions: Question[];
  onViewAll?: () => void;
  onSelectQuestion?: (q: Question) => void;
}

export const RecentQuestionsCard: React.FC<RecentQuestionsCardProps> = ({
  questions = [],
  onViewAll,
  onSelectQuestion,
}) => {
  const { t, language } = useLanguage();

  // If no questions from API yet, show the showcase questions matching reference image in active language
  const demoTexts: Record<string, string[]> = {
    am: [
      'የጾም ግንዛቤ ምንድን ነው?',
      'በህይወት ውስጥ እንዴት እንደምንቋቋም?',
      'የእምነት እውነት ትርጉም ምንድነው?',
      'የቤተክርስቲያን አስተዳደር ምን ይከተላል?',
    ],
    en: [
      'What is the true understanding of fasting?',
      'How do we cope with challenges in life?',
      'What is the authentic meaning of faith?',
      'What principles govern church administration?',
    ],
    om: [
      'Hubannoon soomaa dhugaa maali?',
      'Jireenya keessatti qorumsa akkamiin dandeenya?',
      'Hiikti dhugaa amantii maali?',
      'Bulchiinsi waldaa maaliin gaggeeffama?',
    ],
  };

  const currentDemos = demoTexts[language] || demoTexts.am;

  const displayQuestions = questions.length > 0 ? questions.slice(0, 4) : [
    {
      id: 'demo-1',
      ticket_number: 'TKT-2026-1001',
      question_text: currentDemos[0],
      time_ago: '2m',
      status_pill: t.recentQuestions.statusAnswered,
      pill_color: 'bg-[#DCFCE7] text-[#15803D]',
    },
    {
      id: 'demo-2',
      ticket_number: 'TKT-2026-1002',
      question_text: currentDemos[1],
      time_ago: '5m',
      status_pill: t.recentQuestions.statusInProgress,
      pill_color: 'bg-[#E0F2FE] text-[#0369A1]',
    },
    {
      id: 'demo-3',
      ticket_number: 'TKT-2026-1003',
      question_text: currentDemos[2],
      time_ago: '10m',
      status_pill: t.recentQuestions.statusAnswered,
      pill_color: 'bg-[#DCFCE7] text-[#15803D]',
    },
    {
      id: 'demo-4',
      ticket_number: 'TKT-2026-1004',
      question_text: currentDemos[3],
      time_ago: '15m',
      status_pill: t.recentQuestions.statusInProgress,
      pill_color: 'bg-[#E0F2FE] text-[#0369A1]',
    },
  ];

  return (
    <div className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200/80 flex flex-col justify-between">
      {/* Header */}
      <div className="flex items-center gap-2 pb-3 border-b border-slate-100">
        <Star className="w-5 h-5 text-[#F3E900] fill-[#F3E900]" />
        <h3 className="font-bold text-[#183B68] text-sm">
          {t.recentQuestions.title}
        </h3>
      </div>

      {/* Questions List */}
      <div className="divide-y divide-slate-100 mt-1">
        {displayQuestions.map((q: any) => {
          const isReal = !!q.status;
          const statusText = isReal
            ? (['APPROVED', 'COMPLETED'].includes(q.status) ? t.recentQuestions.statusAnswered : t.recentQuestions.statusInProgress)
            : q.status_pill;
          const pillClass = isReal
            ? (['APPROVED', 'COMPLETED'].includes(q.status) ? 'bg-[#DCFCE7] text-[#15803D]' : 'bg-[#E0F2FE] text-[#0369A1]')
            : q.pill_color;

          return (
            <div
              key={q.id}
              onClick={() => onSelectQuestion && onSelectQuestion(q)}
              className="py-3 flex items-center justify-between gap-3 hover:bg-slate-50/80 rounded-xl px-2 transition-colors cursor-pointer"
            >
              <div className="flex items-center gap-3 overflow-hidden">
                <div className="w-8 h-8 rounded-full bg-[#183B68] text-white flex items-center justify-center shrink-0">
                  <MessageSquare className="w-4 h-4 text-white" />
                </div>
                <span className="text-xs font-bold text-[#172B4D] truncate max-w-[200px] sm:max-w-xs">
                  {q.question_text}
                </span>
              </div>

              <div className="flex items-center gap-3 shrink-0">
                <span className="text-[11px] text-slate-600 font-medium whitespace-nowrap">
                  {q.time_ago || '5m'}
                </span>
                <span className={`text-[11px] font-bold px-2.5 py-1 rounded-full whitespace-nowrap ${pillClass}`}>
                  {statusText}
                </span>
              </div>
            </div>
          );
        })}
      </div>

      {/* Footer Link */}
      <div className="pt-3 border-t border-slate-100 text-right">
        <button
          onClick={onViewAll}
          className="text-xs font-bold text-[#183B68] hover:text-[#315F98] inline-flex items-center gap-1 transition-colors"
        >
          <span>{t.recentQuestions.viewAll}</span>
          <span>&rarr;</span>
        </button>
      </div>
    </div>
  );
};

