import React from 'react';
import { Calendar, Award, TrendingUp, DollarSign, FileText, BellRing } from 'lucide-react';

interface CorporateActionItem {
  id: number;
  type: string;
  title: string;
  description: string;
  amount_or_ratio: string;
  ex_date: string;
}

interface CorporateActionsProps {
  actions: CorporateActionItem[];
}

export default function CorporateActionsPanel({ actions }: CorporateActionsProps) {
  const getActionBadge = (type: string) => {
    switch (type.toUpperCase()) {
      case 'DIVIDEND':
        return { bg: 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20', icon: <DollarSign className="w-3 h-3" /> };
      case 'BONUS':
        return { bg: 'bg-violet-500/10 text-violet-400 border-violet-500/20', icon: <Award className="w-3 h-3" /> };
      case 'SPLIT':
        return { bg: 'bg-amber-500/10 text-amber-400 border-amber-500/20', icon: <TrendingUp className="w-3 h-3" /> };
      default:
        return { bg: 'bg-cyan-500/10 text-cyan-400 border-cyan-500/20', icon: <FileText className="w-3 h-3" /> };
    }
  };

  return (
    <div className="space-y-3 font-sans text-xs">
      <div className="flex items-center justify-between border-b border-slate-800 pb-2">
        <span className="font-bold text-slate-200 uppercase tracking-wider flex items-center gap-1.5">
          <Calendar className="w-3.5 h-3.5 text-indigo-400" />
          Corporate Actions & Announcements
        </span>
      </div>

      {!actions || actions.length === 0 ? (
        <div className="p-4 text-center text-slate-500 text-xs">
          No corporate actions recorded for this stock.
        </div>
      ) : (
        <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
          {actions.map((act) => {
            const badge = getActionBadge(act.type);
            return (
              <div 
                key={act.id} 
                className="bg-slate-900/70 p-3 rounded-xl border border-slate-800 flex flex-col gap-1.5 hover:border-slate-700 transition-colors"
              >
                <div className="flex items-center justify-between">
                  <span className={`px-2 py-0.5 rounded text-[10px] font-bold border flex items-center gap-1 ${badge.bg}`}>
                    {badge.icon}
                    {act.type}
                  </span>
                  <span className="text-[10px] text-slate-400 font-mono">Ex-Date: {act.ex_date}</span>
                </div>

                <div className="font-semibold text-slate-200 text-xs">{act.title}</div>
                <div className="text-[11px] text-slate-400 leading-relaxed">{act.description}</div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
