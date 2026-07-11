import React, { useState, useEffect } from 'react';
import api from '../services/api';
import { 
  Play, 
  History, 
  TrendingUp, 
  ArrowUpRight, 
  ArrowDownRight, 
  Percent,
  CheckCircle,
  HelpCircle,
  Bookmark
} from 'lucide-react';
import { 
  ResponsiveContainer, 
  AreaChart, 
  Area, 
  XAxis, 
  YAxis, 
  Tooltip, 
  CartesianGrid 
} from 'recharts';

interface Trade {
  buy_date: string;
  buy_price: number;
  sell_date: string;
  sell_price: number;
  shares: number;
  profit_loss: number;
  profit_loss_pct: number;
}

interface EquityPoint {
  date: string;
  value: number;
}

interface BacktestReport {
  symbol: string;
  strategy: string;
  start_date: string;
  end_date: string;
  profit_loss_pct: number;
  win_rate: number;
  max_drawdown: number;
  sharpe_ratio: number;
  equity_curve: EquityPoint[];
  trade_history: Trade[];
}

export default function Backtesting() {
  const [symbol, setSymbol] = useState('RELIANCE');
  const [strategy, setStrategy] = useState('RSI');
  
  const [startDate, setStartDate] = useState('2025-01-01');
  const [endDate, setEndDate] = useState('2026-06-30');
  
  const [report, setReport] = useState<BacktestReport | null>(null);
  const [savedReports, setSavedReports] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saveSuccess, setSaveSuccess] = useState(false);

  const fetchSavedReports = async () => {
    try {
      const res = await api.get('/backtest/reports');
      setSavedReports(res.data);
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    fetchSavedReports();
  }, []);

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setReport(null);
    setSaveSuccess(false);

    const sym = symbol.trim().toUpperCase();
    const international = ["AAPL", "MSFT", "TSLA", "GOOGL", "NVDA", "AMZN", "META", "GOOGLE"];
    if (international.includes(sym)) {
      setError("This platform currently supports only NSE and BSE listed companies. I cannot run strategy simulations on US equities.");
      setLoading(false);
      return;
    }

    try {
      const res = await api.post('/backtest/run', {
        symbol: sym,
        strategy,
        start_date: startDate,
        end_date: endDate
      });
      setReport(res.data);
      setLoading(false);
    } catch (err: any) {
      console.error(err);
      setError(err.response?.data?.detail || "Strategy execution failed. Ensure valid date format and data history.");
      setLoading(false);
    }
  };

  const handleSaveReport = async () => {
    if (!report) return;
    try {
      await api.post('/backtest/reports', report);
      setSaveSuccess(true);
      fetchSavedReports();
    } catch (err) {
      console.error(err);
    }
  };

  const isProfitable = (report?.profit_loss_pct ?? 0) >= 0;

  return (
    <div className="space-y-6 font-sans">
      
      {/* Form Controls */}
      <div className="glass p-6 rounded-2xl">
        <div className="flex items-center gap-2 text-emerald-400 mb-4 border-b border-[#1f2235]/40 pb-3">
          <History className="h-5 w-5" />
          <h3 className="font-bold text-slate-200">Historical Strategy Backtester</h3>
        </div>

        <form onSubmit={handleRun} className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4 text-xs">
          
          <div className="space-y-1.5">
            <label className="text-slate-400 font-semibold block">Symbol</label>
            <input
              type="text"
              required
              className="w-full bg-[#0c0d15] border border-[#1f2235] focus:border-emerald-500 rounded-xl py-2.5 px-4 text-slate-200 outline-none uppercase font-bold"
              placeholder="e.g. RELIANCE"
              value={symbol}
              onChange={(e) => setSymbol(e.target.value)}
            />
          </div>

          <div className="space-y-1.5">
            <label className="text-slate-400 font-semibold block">Strategy Algorithm</label>
            <select
              value={strategy}
              onChange={(e) => setStrategy(e.target.value)}
              className="w-full bg-[#0c0d15] border border-[#1f2235] focus:border-emerald-500 rounded-xl py-2.5 px-4 text-slate-300 outline-none"
            >
              <option value="RSI">RSI Overbought/Oversold</option>
              <option value="Golden Cross">Golden Cross (20/50 SMA)</option>
              <option value="EMA Crossover">EMA Crossover (12/26 EMA)</option>
            </select>
          </div>

          <div className="space-y-1.5">
            <label className="text-slate-400 font-semibold block">Start date</label>
            <input
              type="date"
              required
              className="w-full bg-[#0c0d15] border border-[#1f2235] focus:border-emerald-500 rounded-xl py-2 px-3 text-slate-200 outline-none"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
            />
          </div>

          <div className="space-y-1.5">
            <label className="text-slate-400 font-semibold block">End date</label>
            <input
              type="date"
              required
              className="w-full bg-[#0c0d15] border border-[#1f2235] focus:border-emerald-500 rounded-xl py-2 px-3 text-slate-200 outline-none"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
            />
          </div>

          <div className="flex items-end">
            <button
              type="submit"
              disabled={loading}
              className="w-full bg-emerald-500 hover:bg-emerald-400 text-slate-900 font-bold py-2.5 rounded-xl flex items-center justify-center gap-1.5 transition-colors duration-300 disabled:opacity-50"
            >
              <Play className="h-4 w-4 fill-slate-900" />
              {loading ? 'Running...' : 'Run Simulation'}
            </button>
          </div>

        </form>
      </div>

      {error && (
        <div className="p-4 bg-red-500/10 border border-red-500/20 text-red-400 rounded-xl text-xs font-semibold">
          {error}
        </div>
      )}

      {/* Main Results View */}
      {report && (
        <div className="space-y-6 animate-fade-in">
          
          {/* Summary metrics */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-5">
            
            {/* Total Return */}
            <div className="glass p-5 rounded-2xl">
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wide">Simulation Profit / Loss</span>
              <div className={`text-xl font-black mt-2 flex items-center gap-1 ${isProfitable ? 'text-emerald-400' : 'text-red-400'}`}>
                {isProfitable ? <ArrowUpRight className="h-5 w-5" /> : <ArrowDownRight className="h-5 w-5" />}
                {report.profit_loss_pct}%
              </div>
              <span className="text-[10px] text-slate-500 block mt-1">Starting Capital: ₹10,00,000</span>
            </div>

            {/* Win Rate */}
            <div className="glass p-5 rounded-2xl">
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wide">Strategy Win Rate</span>
              <div className="text-xl font-black text-slate-100 mt-2 flex items-center gap-1">
                <CheckCircle className="h-5 w-5 text-blue-400" />
                {report.win_rate}%
              </div>
              <span className="text-[10px] text-slate-500 block mt-1">{report.trade_history.length} trades closed</span>
            </div>

            {/* Max Drawdown */}
            <div className="glass p-5 rounded-2xl">
              <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wide">Peak Max Drawdown</span>
              <div className="text-xl font-black text-red-400 mt-2">
                -{report.max_drawdown}%
              </div>
              <span className="text-[10px] text-slate-500 block mt-1">Largest peak-to-trough drop</span>
            </div>

            {/* Sharpe Ratio */}
            <div className="glass p-5 rounded-2xl flex flex-col justify-between">
              <div>
                <span className="text-[10px] font-bold text-slate-400 uppercase tracking-wide">Sharpe Efficiency Ratio</span>
                <div className="text-xl font-black text-emerald-400 mt-2">
                  {report.sharpe_ratio}
                </div>
              </div>
              
              {/* Save Report button */}
              <button
                onClick={handleSaveReport}
                disabled={saveSuccess}
                className="mt-2 text-[10px] font-bold text-emerald-400 hover:text-emerald-300 flex items-center gap-1 self-start transition-colors"
              >
                <Bookmark className="h-3 w-3" />
                {saveSuccess ? 'Saved in Ledger' : 'Save Report'}
              </button>
            </div>

          </div>

          {/* Equity Curve Chart */}
          <div className="glass p-6 rounded-2xl space-y-4">
            <h4 className="font-bold text-slate-200 text-xs uppercase tracking-wide">Growth of ₹10L Equity Curve</h4>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={report.equity_curve} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
                  <defs>
                    <linearGradient id="colorEquity" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#10b981" stopOpacity={0.2}/>
                      <stop offset="95%" stopColor="#10b981" stopOpacity={0}/>
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1f2235" opacity={0.3} />
                  <XAxis dataKey="date" stroke="#94a3b8" tick={{ fontSize: 10 }} />
                  <YAxis stroke="#94a3b8" tick={{ fontSize: 10 }} domain={['auto', 'auto']} />
                  <Tooltip 
                    contentStyle={{ backgroundColor: '#121420', border: '1px solid #1f2235', borderRadius: '10px' }}
                    labelStyle={{ fontSize: 10, color: '#94a3b8' }}
                    itemStyle={{ fontSize: 11, color: '#10b981', fontWeight: 'bold' }}
                  />
                  <Area type="monotone" dataKey="value" stroke="#10b981" strokeWidth={2} fillOpacity={1} fill="url(#colorEquity)" />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Trade History table */}
          <div className="glass rounded-2xl overflow-hidden text-xs">
            <div className="p-4 border-b border-[#1f2235] bg-[#0c0d15]/40 font-bold text-slate-200">
              Closed Trade Ledger
            </div>
            
            {report.trade_history.length === 0 ? (
              <div className="p-8 text-center text-slate-500">
                No trades were executed. The indicators did not trigger any buy/sell crossovers.
              </div>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-[#1f2235] text-slate-400 uppercase text-[10px] tracking-wider bg-[#0c0d15]/10">
                      <th className="p-4 pl-6">Buy Date</th>
                      <th className="p-4 text-right">Buy Price</th>
                      <th className="p-4">Sell Date</th>
                      <th className="p-4 text-right">Sell Price</th>
                      <th className="p-4 text-right">Shares</th>
                      <th className="p-4 text-right">Net Return</th>
                      <th className="p-4 text-right">Gain %</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#1f2235]/40">
                    {report.trade_history.map((t, idx) => {
                      const win = t.profit_loss >= 0;
                      return (
                        <tr key={idx} className="hover:bg-[#121420]/30 transition-colors">
                          <td className="p-4 pl-6 text-slate-300 font-semibold">{t.buy_date}</td>
                          <td className="p-4 text-right text-slate-400">₹{t.buy_price.toFixed(2)}</td>
                          <td className="p-4 text-slate-300 font-semibold">{t.sell_date}</td>
                          <td className="p-4 text-right text-slate-400">₹{t.sell_price.toFixed(2)}</td>
                          <td className="p-4 text-right text-slate-300">{t.shares.toFixed(1)}</td>
                          <td className={`p-4 text-right font-bold ${win ? 'text-emerald-400' : 'text-red-400'}`}>
                            {win ? '+' : ''}₹{t.profit_loss.toLocaleString()}
                          </td>
                          <td className={`p-4 text-right font-bold ${win ? 'text-emerald-400' : 'text-red-400'}`}>
                            {win ? '+' : ''}{t.profit_loss_pct}%
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
          </div>

        </div>
      )}

      {/* Saved Reports lists */}
      {savedReports.length > 0 && (
        <div className="glass p-6 rounded-2xl space-y-4">
          <h4 className="font-bold text-slate-200 text-xs uppercase tracking-wide">Saved Simulation Logbook</h4>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {savedReports.slice(0, 6).map((rep) => {
              const win = rep.profit_loss_pct >= 0;
              return (
                <div key={rep.id} className="bg-[#0c0d15]/50 border border-[#1f2235] p-4 rounded-xl text-xs space-y-1.5">
                  <div className="flex justify-between items-center font-bold text-slate-200">
                    <span>{rep.symbol} — {rep.strategy}</span>
                    <span className={win ? 'text-emerald-400' : 'text-red-400'}>{win ? '+' : ''}{rep.profit_loss_pct}%</span>
                  </div>
                  <div className="text-[10px] text-slate-500">
                    Range: {rep.start_date} to {rep.end_date}
                  </div>
                  <div className="flex justify-between text-[11px] text-slate-400 pt-1">
                    <span>Win Rate: {rep.win_rate}%</span>
                    <span>Sharpe: {rep.sharpe_ratio}</span>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

    </div>
  );
}
