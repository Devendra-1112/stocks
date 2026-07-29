import React from 'react';
import { Cpu, ShieldCheck, Target, AlertTriangle, ArrowUpRight, Zap } from 'lucide-react';

interface AIInsightsProps {
  aiInsights: {
    trend_strength: string;
    trend_score: number;
    support: number;
    resistance: number;
    entry_zone: string;
    exit_zone: string;
    stop_loss: number;
    risk_score: number;
    ai_confidence: string;
  };
}

export default function AIInsightsPanel({ aiInsights }: AIInsightsProps) {
  if (!aiInsights) return null;

  const score = aiInsights.trend_score || 50;
  const isBullish = score >= 50;

  return (
    <div className="space-y-4 font-sans text-xs">
      
      {/* Header */}
      <div className="flex items-center justify-between border-b border-slate-800 pb-2">
        <span className="font-bold text-slate-200 uppercase tracking-wider flex items-center gap-1.5">
          <Cpu className="w-4 h-4 text-violet-400 animate-pulse" />
          AI Technical Signal Engine
        </span>
        <span className="text-[10px] text-emerald-400 font-bold bg-emerald-500/10 px-2 py-0.5 rounded border border-emerald-500/20 flex items-center gap-1">
          <ShieldCheck className="w-3 h-3" /> {aiInsights.ai_confidence} Confidence
        </span>
      </div>

      {/* Bullish / Bearish Meter Gauge */}
      <div className="bg-slate-950 p-3.5 rounded-xl border border-slate-800 space-y-2">
        <div className="flex justify-between items-center text-xs">
          <span className="text-slate-400 font-medium">Market Signal:</span>
          <span className={`font-extrabold ${isBullish ? 'text-emerald-400' : 'text-red-400'}`}>
            {aiInsights.trend_strength} ({score.toFixed(0)}/100)
          </span>
        </div>

        <div className="w-full h-2.5 bg-slate-800 rounded-full overflow-hidden flex">
          <div 
            className={`h-full transition-all duration-500 ${
              score >= 70 ? 'bg-gradient-to-r from-emerald-500 to-teal-400' :
              score >= 50 ? 'bg-emerald-500' :
              score >= 30 ? 'bg-amber-500' : 'bg-red-500'
            }`}
            style={{ width: `${score}%` }}
          />
        </div>
      </div>

      {/* Trade Execution Zones */}
      <div className="grid grid-cols-2 gap-2">
        <div className="bg-slate-900/80 p-2.5 rounded-xl border border-slate-800 space-y-1">
          <span className="text-slate-400 text-[10px] uppercase font-bold tracking-wider flex items-center gap-1">
            <Target className="w-3 h-3 text-emerald-400" /> Optimal Entry Zone
          </span>
          <div className="text-emerald-400 font-extrabold text-xs">{aiInsights.entry_zone}</div>
        </div>

        <div className="bg-slate-900/80 p-2.5 rounded-xl border border-slate-800 space-y-1">
          <span className="text-slate-400 text-[10px] uppercase font-bold tracking-wider flex items-center gap-1">
            <ArrowUpRight className="w-3 h-3 text-cyan-400" /> Profit Exit Zone
          </span>
          <div className="text-cyan-400 font-extrabold text-xs">{aiInsights.exit_zone}</div>
        </div>
      </div>

      {/* Stop Loss & Risk Score */}
      <div className="grid grid-cols-2 gap-2 text-slate-300">
        <div className="bg-slate-900/60 p-2.5 rounded-xl border border-slate-800 space-y-1">
          <span className="text-slate-500 text-[10px] uppercase font-bold tracking-wider flex items-center gap-1">
            <AlertTriangle className="w-3 h-3 text-red-400" /> Calculated Stop Loss
          </span>
          <div className="text-red-400 font-extrabold text-xs">₹{aiInsights.stop_loss}</div>
        </div>

        <div className="bg-slate-900/60 p-2.5 rounded-xl border border-slate-800 space-y-1">
          <span className="text-slate-500 text-[10px] uppercase font-bold tracking-wider flex items-center gap-1">
            <Zap className="w-3 h-3 text-amber-400" /> Volatility Risk Score
          </span>
          <div className="text-amber-400 font-extrabold text-xs">{aiInsights.risk_score} / 10</div>
        </div>
      </div>

      {/* Support & Resistance Summary */}
      <div className="bg-slate-900/50 p-3 rounded-xl border border-slate-800 flex justify-between items-center text-xs">
        <div>
          <span className="text-slate-500 text-[10px] uppercase font-bold block">Key Support (S1)</span>
          <span className="font-bold text-slate-200">₹{aiInsights.support}</span>
        </div>
        <div className="h-6 w-px bg-slate-800" />
        <div>
          <span className="text-slate-500 text-[10px] uppercase font-bold block">Key Resistance (R1)</span>
          <span className="font-bold text-slate-200">₹{aiInsights.resistance}</span>
        </div>
      </div>

    </div>
  );
}
