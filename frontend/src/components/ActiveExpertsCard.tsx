import React from 'react';
import { Users } from 'lucide-react';
import { useLanguage } from '../contexts/LanguageContext';
import { ExpertProfile } from '../types';
import { getDepartmentName } from '../locales';

interface ActiveExpertsCardProps {
  experts: ExpertProfile[];
  onViewAll?: () => void;
  onSelectExpert?: (expertId: string) => void;
}

export const ActiveExpertsCard: React.FC<ActiveExpertsCardProps> = ({
  experts = [],
  onViewAll,
  onSelectExpert,
}) => {
  const { t, language } = useLanguage();

  // If API returns experts, display them; otherwise fallback to visual match
  const displayExperts = experts.length > 0 ? experts.slice(0, 3) : [
    {
      id: 'exp-1',
      user_full_name: 'ዶ/ር ሚካኤል አለማየሁ',
      dept_name: getDepartmentName('የሥነ-ልቦና ጉዳዮች', language),
      status: t.activeExperts.statusWorking,
      last_active: '2m',
    },
    {
      id: 'exp-2',
      user_full_name: 'ወ/ሮ ሳምሶን ገብሬ',
      dept_name: getDepartmentName('የቤተክርስቲያንና መንፈሳዊ ጉዳዮች', language),
      status: t.activeExperts.statusWorking,
      last_active: '5m',
    },
    {
      id: 'exp-3',
      user_full_name: 'ዶ/ር አማኑኤል ተፈራ',
      dept_name: getDepartmentName('የግንኙነትና ቤተሰብ ጉዳዮች', language),
      status: t.activeExperts.statusWorking,
      last_active: '8m',
    },
  ];

  return (
    <div className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200/80 flex flex-col justify-between">
      {/* Header */}
      <div className="flex items-center gap-2 pb-3 border-b border-slate-100">
        <Users className="w-5 h-5 text-[#183B68]" />
        <h3 className="font-bold text-[#183B68] text-sm">
          {t.activeExperts.title}
        </h3>
      </div>

      {/* Table */}
      <div className="overflow-x-auto mt-2">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="text-slate-600 border-b border-slate-100">
              <th className="pb-2.5 font-bold">{t.activeExperts.colName}</th>
              <th className="pb-2.5 font-bold">{t.activeExperts.colDepartment}</th>
              <th className="pb-2.5 font-bold">{t.activeExperts.colStatus}</th>
              <th className="pb-2.5 font-bold text-right">{t.activeExperts.colLastActive}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-50">
            {displayExperts.map((exp: any) => {
              const name = exp.user_full_name || (language === 'am' ? 'ባለሙያ' : language === 'om' ? 'Ogeessa' : 'Expert');
              const rawDept = exp.dept_name || exp.department_name || (exp.specializations?.[0]?.specialization_name || 'የሥነ-ልቦና ጉዳዮች');
              const dept = getDepartmentName(rawDept, language);
              const lastActive = exp.last_active || '5m';

              return (
                <tr
                  key={exp.id}
                  onClick={() => onSelectExpert && onSelectExpert(exp.id)}
                  className="hover:bg-slate-50/80 transition-colors cursor-pointer"
                  title="ዝርዝር ይመልከቱ"
                >
                  <td className="py-2.5 font-bold text-[#172B4D]">{name}</td>
                  <td className="py-2.5 text-slate-700 font-medium">{dept}</td>
                  <td className="py-2.5">
                    <span className="inline-flex items-center gap-1.5 font-bold text-[#059669]">
                      <span className="w-2 h-2 rounded-full bg-[#10B981] animate-pulse" />
                      {t.activeExperts.statusWorking}
                    </span>
                  </td>
                  <td className="py-2.5 text-right text-slate-600 font-medium">{lastActive}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Footer Link */}
      <div className="pt-3 border-t border-slate-100 text-left">
        <button
          onClick={onViewAll}
          className="text-xs font-bold text-[#183B68] hover:text-[#315F98] inline-flex items-center gap-1 transition-colors"
        >
          <span>{t.activeExperts.viewAll}</span>
          <span>&rarr;</span>
        </button>
      </div>
    </div>
  );
};

