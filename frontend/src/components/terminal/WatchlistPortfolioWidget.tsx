import React, { useState } from 'react';
import { Briefcase, Star, Plus, Check } from 'lucide-react';
import api from '../../services/api';

interface PortfolioPosition {
  quantity: number;
  buy_price: number;
  cost_basis: number;
  current_value: number;
  unrealized_pnl: number;
  unrealized_pnl_pct: number;
}

interface WatchlistWidgetProps {
  symbol: string;
  portfolioPosition: PortfolioPosition | null;
}

export default function WatchlistPortfolioWidget({ symbol, portfolioPosition }: WatchlistWidgetProps) {
  const [isSavedInWatchlist, setIsSavedInWatchlist] = useState<boolean>(false);
  const [loading, setLoading] = useState<boolean>(false);

  const toggleWatchlist = async () => {
    setLoading(true);
    try {
      if (!isSavedInWatchlist) {
        // Add to default watchlist
        await api.post('/watchlists', { name: 'My Watchlist', symbols: symbol });
        setIsSavedInWatchlist(true);
      } else {
        setIsSavedInWatchlist(false);
      }
    } catch (err) {
      console.error("Watchlist toggle error", err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-3 font-sans text-xs">
      
      {/* Quick Watchlist Toggle */}
      <div className="flex items-center justify-between bg-slate-900/80 p-3 rounded-xl border border-slate-800">
        <div className="flex items-center gap-2">
          <Star className={`w-4 h-4 ${isSavedInWatchlist ? 'text-amber-400 fill-amber-400' : 'text-slate-500'}`} />
          <span className="font-semibold text-slate-200">{symbol} Watchlist Status</span>
        </div>
        <button
          onClick={toggleWatchlist}
          disabled={loading}
          className={`px-3 py-1.5 rounded-lg text-[11px] font-bold flex items-center gap-1.5 transition-all ${
            isSavedInWatchlist
              ? 'bg-amber-500/20 text-amber-300 border border-amber-500/30'
              : 'bg-violet-600 hover:bg-violet-500 text-white shadow-lg shadow-violet-600/20'
          }`}
        >
          {isSavedInWatchlist ? <Check className="w-3.5 h-3.5" /> : <Plus className="w-3.5 h-3.5" />}
          {isSavedInWatchlist ? 'Saved in Watchlist' : 'Add to Watchlist'}
        </button>
      </div>

      {/* User Portfolio Holding Card */}
      {portfolioPosition ? (
        <div className="bg-slate-950 p-3.5 rounded-xl border border-slate-800 space-y-3">
          <div className="flex items-center justify-between border-b border-slate-800 pb-2">
            <span className="font-bold text-slate-200 uppercase tracking-wider flex items-center gap-1.5">
              <Briefcase className="w-3.5 h-3.5 text-violet-400" />
              Your Portfolio Holding
            </span>
            <span className="text-[10px] text-violet-400 font-bold bg-violet-500/10 px-2 py-0.5 rounded border border-violet-500/20">
              Active Position
            </span>
          </div>

          <div className="grid grid-cols-2 gap-3 text-slate-300">
            <div>
              <span className="text-slate-500 text-[10px] uppercase font-bold block">Qty Owned</span>
              <span className="font-extrabold text-slate-100 text-sm">{portfolioPosition.quantity} shares</span>
            </div>
            <div>
              <span className="text-slate-500 text-[10px] uppercase font-bold block">Avg Buy Price</span>
              <span className="font-extrabold text-slate-100 text-sm">₹{portfolioPosition.buy_price.toFixed(2)}</span>
            </div>
            <div>
              <span className="text-slate-500 text-[10px] uppercase font-bold block">Total Investment</span>
              <span className="font-semibold">₹{portfolioPosition.cost_basis.toLocaleString()}</span>
            </div>
            <div>
              <span className="text-slate-500 text-[10px] uppercase font-bold block">Current Value</span>
              <span className="font-semibold">₹{portfolioPosition.current_value.toLocaleString()}</span>
            </div>
          </div>

          <div className="bg-slate-900/90 p-2.5 rounded-lg border border-slate-800 flex justify-between items-center">
            <span className="text-slate-400 font-medium">Unrealized P&L:</span>
            <span className={`font-extrabold text-xs ${portfolioPosition.unrealized_pnl >= 0 ? 'text-emerald-400' : 'text-red-400'}`}>
              {portfolioPosition.unrealized_pnl >= 0 ? '+' : ''}₹{portfolioPosition.unrealized_pnl.toFixed(2)} ({portfolioPosition.unrealized_pnl_pct >= 0 ? '+' : ''}{portfolioPosition.unrealized_pnl_pct.toFixed(2)}%)
            </span>
          </div>
        </div>
      ) : (
        <div className="p-3.5 bg-slate-900/40 rounded-xl border border-slate-800/60 text-center text-slate-500 text-xs">
          You currently hold 0 shares of {symbol} in your portfolio.
        </div>
      )}

    </div>
  );
}
