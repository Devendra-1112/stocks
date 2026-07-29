import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../services/api';
import { TrendingUp, TrendingDown, RefreshCw, AlertTriangle } from 'lucide-react';

interface IndexData {
  name: string;
  symbol: string;
  price: number;
  change: number;
  pct: number;
  high: number;
  low: number;
  prev_close: number;
  market_status: string;
  last_updated: string;
}

interface StockData {
  name: string;
  symbol: string;
  price: number;
  change: number;
  pct: number;
  open: number;
  high: number;
  low: number;
  prev_close: number;
  volume: number;
  mcap: number;
  last_updated: string;
}

export default function Dashboard() {
  const navigate = useNavigate();
  const [indices, setIndices] = useState<IndexData[]>([]);
  const [stocks, setStocks] = useState<StockData[]>([]);
  const [refreshInterval, setRefreshInterval] = useState<number>(10000);
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [flashStates, setFlashStates] = useState<{ [symbol: string]: 'up' | 'down' | null }>({});

  const fetchDashboardData = async (isFirstLoad = false) => {
    if (isFirstLoad) setLoading(true);
    try {
      const res = await api.get('/stocks/market/dashboard-live');
      const data = res.data;
      
      const newIndices = data.indices || [];
      const newStocks = data.stocks || [];
      const newInterval = data.refresh_interval || 10000;
      
      // Calculate flashing updates for stocks
      setStocks(prevStocks => {
        if (prevStocks.length > 0) {
          const newFlashes: { [symbol: string]: 'up' | 'down' | null } = {};
          newStocks.forEach((s: StockData) => {
            const prev = prevStocks.find(p => p.symbol === s.symbol);
            if (prev && prev.price !== s.price) {
              if (s.price > prev.price) {
                newFlashes[s.symbol] = 'up';
              } else if (s.price < prev.price) {
                newFlashes[s.symbol] = 'down';
              }
            }
          });
          
          if (Object.keys(newFlashes).length > 0) {
            setFlashStates(prevFlashes => ({ ...prevFlashes, ...newFlashes }));
            
            // Clear flashes after 1 second
            setTimeout(() => {
              setFlashStates(prevFlashes => {
                const updated = { ...prevFlashes };
                Object.keys(newFlashes).forEach(sym => {
                  updated[sym] = null;
                });
                return updated;
              });
            }, 1000);
          }
        }
        return newStocks;
      });
      
      setIndices(newIndices);
      setRefreshInterval(newInterval);
      setError(null);
    } catch (err) {
      console.error("Dashboard live load error", err);
      setError("Failed to fetch real-time market data. Retrying...");
    } finally {
      if (isFirstLoad) setLoading(false);
    }
  };

  useEffect(() => {
    fetchDashboardData(true);
  }, []);

  useEffect(() => {
    const interval = setInterval(() => {
      fetchDashboardData(false);
    }, refreshInterval);

    return () => clearInterval(interval);
  }, [refreshInterval]);

  const formatMarketCap = (mcap: number) => {
    if (!mcap) return 'N/A';
    // Format market cap in Indian Crores (Cr) - 1 Crore = 10,000,000
    if (mcap >= 10000000) {
      return `₹${(mcap / 10000000).toLocaleString(undefined, { maximumFractionDigits: 2 })} Cr`;
    }
    return `₹${mcap.toLocaleString()}`;
  };

  const formatVolume = (vol: number) => {
    if (!vol) return '0';
    return vol.toLocaleString();
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center h-[60vh] gap-4">
        <div className="h-10 w-10 border-4 border-emerald-500 border-t-transparent rounded-full animate-spin" />
        <span className="text-slate-400 text-sm font-semibold tracking-wide">Connecting to Live Indian Markets...</span>
      </div>
    );
  }

  return (
    <div className="space-y-8 font-sans pb-12">
      
      {/* Rate limit status alert if refresh interval scales down */}
      {refreshInterval > 10000 && (
        <div className="flex items-center gap-3 bg-amber-500/10 border border-amber-500/20 p-4 rounded-xl text-amber-400 text-xs">
          <AlertTriangle className="h-4 w-4 flex-shrink-0" />
          <span>
            API rate limits detected. The dashboard has safely switched to a <strong>{refreshInterval / 1000}s</strong> auto-refresh interval.
          </span>
          <button 
            onClick={() => fetchDashboardData(false)}
            className="ml-auto flex items-center gap-1 px-2.5 py-1 bg-amber-500/20 hover:bg-amber-500/30 transition rounded text-[10px] font-bold uppercase"
          >
            <RefreshCw className="h-3 w-3" /> Refresh
          </button>
        </div>
      )}

      {/* Header Info */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-[#1f2235]/40 pb-4">
        <div>
          <div className="flex items-center gap-3">
            <h2 className="text-xl font-black text-slate-100 tracking-tight flex items-center gap-2">
              Live Market Feed
            </h2>
            <span className="px-2.5 py-1 bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-[11px] font-bold rounded-full flex items-center gap-1.5">
              <span className="w-2 h-2 bg-emerald-400 rounded-full animate-pulse" />
              Database Synchronized (Offline Ready)
            </span>
          </div>
          <p className="text-slate-400 text-xs mt-1">
            Curated major indices and top 20 leading stocks stored in local database. Updating live.
          </p>
        </div>
        
        <div className="flex items-center gap-4 text-xs font-semibold">
          <div className="bg-[#121420]/80 px-4 py-2.5 rounded-xl border border-[#1f2235] text-slate-400 flex items-center gap-2">
            <span className="inline-block w-2.5 h-2.5 bg-emerald-500 rounded-full animate-pulse" />
            <span>Auto-Refresh: <strong className="text-slate-200">{refreshInterval / 1000}s</strong></span>
          </div>
          
          <button 
            onClick={() => fetchDashboardData(false)}
            className="flex items-center gap-1.5 px-4.5 py-2.5 bg-[#121420] border border-[#1f2235] hover:bg-[#1a1c2d] text-slate-300 rounded-xl transition duration-300 cursor-pointer"
          >
            <RefreshCw className="h-4 w-4" />
            <span>Force Update</span>
          </button>
        </div>
      </div>

      {/* 8 Curated Index Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4">
        {indices.map((ind) => {
          const isUp = ind.change >= 0;
          return (
            <div 
              key={ind.name} 
              className="glass p-5 rounded-2xl flex flex-col justify-between hover:border-slate-700 transition-all duration-300 relative overflow-hidden group"
            >
              {/* Subtle hover background glow */}
              <div className={`absolute -right-4 -top-4 w-12 h-12 rounded-full blur-xl opacity-0 group-hover:opacity-15 transition-all duration-500 ${isUp ? 'bg-emerald-500' : 'bg-red-500'}`} />
              
              <div className="flex items-center justify-between">
                <span className="text-[11px] font-bold text-slate-300 tracking-wider">{ind.name}</span>
                <span className={`px-2 py-0.5 text-[9px] font-bold rounded ${
                  ind.market_status === 'OPEN' 
                    ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' 
                    : 'bg-slate-500/10 text-slate-400 border border-slate-500/20'
                }`}>
                  {ind.market_status}
                </span>
              </div>
              
              <div className="mt-4 flex items-baseline gap-2">
                <span className="text-xl font-extrabold text-slate-100 tracking-tight">
                  {ind.price.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                </span>
                <span className={`text-xs font-bold flex items-center gap-0.5 ${isUp ? 'text-emerald-400' : 'text-red-400'}`}>
                  {isUp ? <TrendingUp className="h-3 w-3" /> : <TrendingDown className="h-3 w-3" />}
                  {isUp ? '+' : ''}{ind.pct.toFixed(2)}%
                </span>
              </div>
              
              <div className="mt-1 text-[10px] font-bold text-slate-400">
                {isUp ? '+' : ''}{ind.change.toFixed(2)} Today
              </div>
              
              <div className="mt-4 grid grid-cols-3 gap-2 border-t border-[#1f2235]/40 pt-3 text-[10px] text-slate-400">
                <div>
                  <span className="block text-[8px] text-slate-500 uppercase font-semibold">High</span>
                  <span className="font-bold text-slate-200">{ind.high.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</span>
                </div>
                <div>
                  <span className="block text-[8px] text-slate-500 uppercase font-semibold">Low</span>
                  <span className="font-bold text-slate-200">{ind.low.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</span>
                </div>
                <div>
                  <span className="block text-[8px] text-slate-500 uppercase font-semibold">Prev Close</span>
                  <span className="font-bold text-slate-200">{ind.prev_close.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</span>
                </div>
              </div>
              
              <div className="mt-3 text-[8px] text-slate-500 text-right">
                Updated: {ind.last_updated}
              </div>
            </div>
          );
        })}
      </div>

      {/* Stock Table Section */}
      <div className="space-y-4">
        <div className="flex items-center justify-between border-b border-[#1f2235]/40 pb-2">
          <h3 className="text-sm font-bold text-slate-300 uppercase tracking-wider">
            Curated Leaders (Top 20 NSE/BSE)
          </h3>
        </div>

        {/* Scrollable Container with Sticky Header */}
        <div className="overflow-x-auto rounded-2xl border border-[#1f2235] bg-[#121420]/50 backdrop-blur-md">
          <div className="max-h-[60vh] overflow-y-auto">
            <table className="w-full text-left border-collapse">
              {/* Sticky Table Header */}
              <thead className="sticky top-0 bg-[#121420] border-b border-[#1f2235] z-10">
                <tr>
                  <th className="px-6 py-4 text-xs font-bold text-slate-400 uppercase tracking-wider">Company</th>
                  <th className="px-4 py-4 text-xs font-bold text-slate-400 uppercase tracking-wider">Symbol</th>
                  <th className="px-4 py-4 text-xs font-bold text-slate-400 uppercase tracking-wider text-right">Price</th>
                  <th className="px-4 py-4 text-xs font-bold text-slate-400 uppercase tracking-wider text-right">Change</th>
                  <th className="px-4 py-4 text-xs font-bold text-slate-400 uppercase tracking-wider text-right">% Change</th>
                  <th className="px-4 py-4 text-xs font-bold text-slate-400 uppercase tracking-wider text-right">Open</th>
                  <th className="px-4 py-4 text-xs font-bold text-slate-400 uppercase tracking-wider text-right">High</th>
                  <th className="px-4 py-4 text-xs font-bold text-slate-400 uppercase tracking-wider text-right">Low</th>
                  <th className="px-4 py-4 text-xs font-bold text-slate-400 uppercase tracking-wider text-right">Prev Close</th>
                  <th className="px-4 py-4 text-xs font-bold text-slate-400 uppercase tracking-wider text-right">Volume</th>
                  <th className="px-4 py-4 text-xs font-bold text-slate-400 uppercase tracking-wider text-right">Market Cap</th>
                  <th className="px-6 py-4 text-xs font-bold text-slate-400 uppercase tracking-wider text-right">Last Updated</th>
                </tr>
              </thead>
              
              {/* Table Body */}
              <tbody className="divide-y divide-[#1f2235]/40">
                {stocks.map((stock) => {
                  const isUp = stock.change >= 0;
                  const isFlashed = flashStates[stock.symbol];
                  
                  return (
                    <tr 
                      key={stock.symbol}
                      onClick={() => navigate(`/stocks/${stock.symbol}`)}
                      className={`border-b border-[#1f2235]/40 hover:bg-violet-950/20 cursor-pointer transition-all duration-300 ${
                        isFlashed === 'up' 
                          ? 'flash-up' 
                          : isFlashed === 'down' 
                            ? 'flash-down' 
                            : ''
                      }`}
                    >
                      <td className="px-6 py-4 text-sm font-semibold text-slate-200">
                        {stock.name}
                      </td>
                      <td className="px-4 py-4 text-sm font-bold text-blue-400">
                        {stock.symbol}
                      </td>
                      <td className="px-4 py-4 text-sm font-bold text-slate-100 text-right">
                        ₹{stock.price.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                      </td>
                      <td className={`px-4 py-4 text-sm font-bold text-right ${isUp ? 'text-emerald-400' : 'text-red-400'}`}>
                        {isUp ? '+' : ''}{stock.change.toFixed(2)}
                      </td>
                      <td className={`px-4 py-4 text-sm font-bold text-right ${isUp ? 'text-emerald-400' : 'text-red-400'}`}>
                        <span className={`inline-flex items-center gap-0.5 px-2 py-0.5 rounded text-xs font-extrabold ${
                          isUp ? 'bg-emerald-500/10 text-emerald-400' : 'bg-red-500/10 text-red-400'
                        }`}>
                          {isUp ? '+' : ''}{stock.pct.toFixed(2)}%
                        </span>
                      </td>
                      <td className="px-4 py-4 text-sm text-slate-300 text-right">
                        ₹{stock.open.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                      </td>
                      <td className="px-4 py-4 text-sm text-slate-300 text-right">
                        ₹{stock.high.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                      </td>
                      <td className="px-4 py-4 text-sm text-slate-300 text-right">
                        ₹{stock.low.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                      </td>
                      <td className="px-4 py-4 text-sm text-slate-400 text-right">
                        ₹{stock.prev_close.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                      </td>
                      <td className="px-4 py-4 text-sm text-slate-300 text-right">
                        {formatVolume(stock.volume)}
                      </td>
                      <td className="px-4 py-4 text-sm text-slate-300 font-medium text-right">
                        {formatMarketCap(stock.mcap)}
                      </td>
                      <td className="px-6 py-4 text-xs text-slate-500 text-right">
                        {stock.last_updated}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
