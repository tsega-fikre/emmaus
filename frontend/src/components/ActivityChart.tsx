import React, { useState } from 'react';
import { BarChart3, ChevronDown } from 'lucide-react';
import { useLanguage } from '../contexts/LanguageContext';

export const ActivityChart: React.FC = () => {
  const { t } = useLanguage();
  const [filterMode, setFilterMode] = useState<'7' | '30'>('7');

  const toggleFilter = () => {
    setFilterMode(filterMode === '7' ? '30' : '7');
  };

  const filterLabel = filterMode === '7' ? t.chart.filter7days : t.chart.filter30days;

  // Activity coordinates matching the visual progression in the reference image
  const days = t.chart.days;
  // Questions submitted (Navy line)
  const questionsData = [55, 105, 95, 125, 102, 124, 135];
  // Questions answered (Gold line)
  const answeredData = [30, 68, 62, 85, 65, 88, 98];

  // SVG dimensions
  const width = 500;
  const height = 180;
  const paddingX = 40;
  const paddingY = 25;
  const maxVal = 150;

  const getX = (index: number) => paddingX + (index * (width - 2 * paddingX)) / (days.length - 1);
  const getY = (val: number) => height - paddingY - (val * (height - 2 * paddingY)) / maxVal;

  const questionsPoints = questionsData.map((d, i) => `${getX(i)},${getY(d)}`).join(' ');
  const answeredPoints = answeredData.map((d, i) => `${getX(i)},${getY(d)}`).join(' ');

  return (
    <div className="bg-white rounded-2xl p-5 shadow-sm border border-slate-200/80 flex flex-col justify-between">
      {/* Chart Header */}
      <div className="flex items-center justify-between pb-3 border-b border-slate-100">
        <div className="flex items-center gap-2">
          <BarChart3 className="w-5 h-5 text-[#183B68]" />
          <h3 className="font-bold text-[#183B68] text-sm">
            {t.chart.title}
          </h3>
        </div>

        {/* Filter Dropdown & Legends */}
        <div className="flex items-center gap-4">
          <div className="hidden sm:flex items-center gap-3 text-xs">
            <span className="flex items-center gap-1.5 font-medium text-slate-700">
              <span className="w-2.5 h-2.5 rounded-full bg-[#183B68]" />
              {t.chart.seriesQuestions}
            </span>
            <span className="flex items-center gap-1.5 font-medium text-slate-700">
              <span className="w-2.5 h-2.5 rounded-full bg-[#F3E900] border border-amber-400" />
              {t.chart.seriesAnswered}
            </span>
          </div>

          <button
            onClick={toggleFilter}
            className="flex items-center gap-1 text-xs font-semibold px-2.5 py-1 bg-slate-50 border border-slate-200 rounded-lg text-slate-700 hover:bg-slate-100"
          >
            <span>{filterLabel}</span>
            <ChevronDown className="w-3.5 h-3.5 text-slate-500" />
          </button>
        </div>
      </div>

      {/* SVG Canvas */}
      <div className="mt-3 relative w-full h-[180px] overflow-hidden">
        <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-full overflow-visible">
          {/* Horizontal grid lines */}
          {[0, 50, 100, 150].map((level) => (
            <g key={level}>
              <line
                x1={paddingX}
                y1={getY(level)}
                x2={width - 10}
                y2={getY(level)}
                stroke="#F1F5F9"
                strokeWidth="1.5"
              />
              <text
                x={paddingX - 10}
                y={getY(level) + 4}
                textAnchor="end"
                className="text-[10px] fill-slate-400 font-sans"
              >
                {level}
              </text>
            </g>
          ))}

          {/* Yellow Line: Questions Answered */}
          <polyline
            fill="none"
            stroke="#F3E900"
            strokeWidth="3.5"
            strokeLinecap="round"
            strokeLinejoin="round"
            points={answeredPoints}
          />
          {answeredData.map((d, i) => (
            <circle
              key={`a-${i}`}
              cx={getX(i)}
              cy={getY(d)}
              r="4"
              className="fill-[#F3E900] stroke-white stroke-2"
            />
          ))}

          {/* Navy Line: Questions Received */}
          <polyline
            fill="none"
            stroke="#183B68"
            strokeWidth="3.5"
            strokeLinecap="round"
            strokeLinejoin="round"
            points={questionsPoints}
          />
          {questionsData.map((d, i) => (
            <circle
              key={`q-${i}`}
              cx={getX(i)}
              cy={getY(d)}
              r="4.5"
              className="fill-[#183B68] stroke-white stroke-2"
            />
          ))}

          {/* X Axis Day Labels */}
          {days.map((day, i) => (
            <text
              key={day}
              x={getX(i)}
              y={height - 5}
              textAnchor="middle"
              className="text-[11px] font-medium fill-slate-600"
            >
              {day}
            </text>
          ))}
        </svg>
      </div>
    </div>
  );
};

