import React, { useState, useEffect } from 'react';
import api from '../services/api';
import { 
  Plus, 
  Trash2, 
  Sparkles, 
  Briefcase, 
  Download, 
  Upload, 
  PieChart as ChartIcon, 
  ArrowUpRight, 
  TrendingUp, 
  ShieldAlert 
} from 'lucide-react';
import { ResponsiveContainer, PieChart, Pie, Cell, Tooltip } from 'recharts';

interface Holding {
  id: number;
  symbol: string;
  quantity: number;
  buy_price: number;
  purchase_date: string;
  current_price: number;
  current_value: number;
  cost_basis: number;
  gain_loss: number;
  gain_loss_percent: number;
}

interface PortfolioSummary {
  total_investment: number;
  current_value: number;
  total_gain_loss: number;
  total_gain_loss_percent: number;
}

interface AIAnalysis {
  diversification_score: number;
  risk_level: string;
  sector_exposure_summary: string;
  strengths: string[];
  weaknesses: string[];
  suggestions: string[];
  rebalancing_tips: string;
}

export default function Portfolio() {
  const [holdings, setHoldings] = useState<Holding[]>([]);
  const [summary, setSummary] = useState<PortfolioSummary | null>(null);
  const [aiReport, setAiReport] = useState<AIAnalysis | null>(null);
  const [loading, setLoading] = useState(true);
  const [aiLoading, setAiLoading] = useState(false);

  // Forms
  const [symbol, setSymbol] = useState('');
  const [quantity, setQuantity] = useState('');
  const [buyPrice, setBuyPrice] = useState('');
  const [error, setError] = useState<string | null>(null);

  const loadPortfolioData = async () => {
    try {
      const holdingsRes = await api.get('/portfolios/holdings');
      setHoldings(holdingsRes.data);
      
      const summaryRes = await api.get('/portfolios/summary');
      setSummary(summaryRes.data);
      setLoading(false);
    } catch (err) {
      console.error(err);
      setLoading(false);
    }
  };

  useEffect(() => {
    loadPortfolioData();
    const interval = setInterval(() => {
      loadPortfolioData();
    }, 8000);
    return () => clearInterval(interval);
  }, []);

  const handleAddHolding = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const sym = symbol.trim().toUpperCase();
    if (!sym || !quantity || !buyPrice) return;
    
    // Check if it is a US stock query
    const international = ["AAPL", "MSFT", "TSLA", "GOOGL", "NVDA", "AMZN", "NFLX", "AMD", "JPM", "V"];
    if (international.includes(sym)) {
      setError("This platform currently supports only NSE and BSE listed companies.");
      return;
    }

    try {
      await api.post('/portfolios/holdings', {
        symbol: sym,
        quantity: parseFloat(quantity),
        buy_price: parseFloat(buyPrice)
      });
      setSymbol('');
      setQuantity('');
      setBuyPrice('');
      loadPortfolioData();
      setAiReport(null); // invalidate AI
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to add holding.");
    }
  };

  const handleDeleteHolding = async (id: number) => {
    if (!window.confirm("Delete this portfolio holding?")) return;
    try {
      await api.delete(`/portfolios/holdings/${id}`);
      loadPortfolioData();
      setAiReport(null); // invalidate AI
    } catch (err) {
      setError("Failed to delete holding.");
    }
  };

  const handleAIAnalyze = async () => {
    try {
      setAiLoading(true);
      const res = await api.get('/portfolios/analyze');
      setAiReport(res.data);
      setAiLoading(false);
    } catch (err) {
      console.error(err);
      setAiLoading(false);
    }
  };

  const handleExportCSV = () => {
    window.open(`${api.defaults.baseURL}/portfolios/export`, '_blank');
  };

  const handleImportCSV = async (e: React.ChangeEvent<HTMLInputElement>) => {
    setError(null);
    const file = e.target.files?.[0];
    if (!file) return;
    
    const formData = new FormData();
    formData.append('file', file);
    
    try {
      setLoading(true);
      await api.post('/portfolios/import', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });
      loadPortfolioData();
      setAiReport(null); // invalidate
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to import CSV portfolio.");
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center h-[60vh] gap-4">
        <div className="h-10 w-10 border-4 border-emerald-500 border-t-transparent rounded-full animate-spin" />
        <span className="text-slate-400 text-sm">Collating investment registry...</span>
      </div>
    );
  }

  // Pre-calculate Pie chart data
  const pieData = holdings.map(h => ({
    name: h.symbol,
    value: h.current_value
  }));

  const COLORS = ['#10b981', '#3b82f6', '#8b5cf6', '#ec4899', '#f59e0b', '#14b8a6', '#6366f1'];

  return (
    <div className="space-y-6 font-sans">
      
      {/* Portfolio Header details */}
      {summary && (
        <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
          <div className="glass p-5 rounded-2xl flex flex-col justify-between">
            <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">Current Portfolio Net Asset Value</span>
            <span className="text-2xl font-black text-slate-100 mt-2">₹{summary.current_value.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</span>
            <span className="text-[10px] text-slate-400 mt-1">Simulated valuation</span>
          </div>

          <div className="glass p-5 rounded-2xl flex flex-col justify-between">
            <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">Total Investment Cost Basis</span>
            <span className="text-2xl font-black text-slate-100 mt-2">₹{summary.total_investment.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}</span>
            <span className="text-[10px] text-slate-400 mt-1">Book value</span>
          </div>

          <div className="glass p-5 rounded-2xl flex flex-col justify-between">
            <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider">Cumulative Returns</span>
            <span className={`text-2xl font-black mt-2 ${(summary.total_gain_loss >= 0) ? 'text-emerald-400' : 'text-red-400'}`}>
              ₹{summary.total_gain_loss.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
            </span>
            <span className={`text-[10px] font-bold ${(summary.total_gain_loss >= 0) ? 'text-emerald-400' : 'text-red-400'} mt-1`}>
              {(summary.total_gain_loss >= 0) ? '+' : ''}{summary.total_gain_loss_percent.toFixed(2)}%
            </span>
          </div>

          <div className="glass p-5 rounded-2xl flex flex-col justify-between items-center text-center">
            <span className="text-[10px] font-bold text-slate-500 uppercase tracking-wider block mb-2">Portfolio Allocation chart</span>
            <div className="h-16 w-16">
              {pieData.length > 0 ? (
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={pieData}
                      dataKey="value"
                      cx="50%"
                      cy="50%"
                      innerRadius={15}
                      outerRadius={30}
                    >
                      {pieData.map((entry, index) => (
                        <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                      ))}
                    </Pie>
                  </PieChart>
                </ResponsiveContainer>
              ) : (
                <span className="text-slate-500 text-[10px] font-semibold">Empty</span>
              )}
            </div>
          </div>
        </div>
      )}

      {error && (
        <div className="p-4 bg-red-500/10 border border-red-500/20 text-red-400 rounded-xl text-xs font-semibold flex items-center gap-2">
          <ShieldAlert className="h-4.5 w-4.5" />
          {error}
        </div>
      )}

      {/* Control panel and Add Position Forms */}
      <div className="flex flex-col xl:flex-row gap-6 items-start">
        
        {/* Holdings Table */}
        <div className="w-full xl:w-3/4 glass rounded-2xl overflow-hidden">
          <div className="p-5 border-b border-[#1f2235] flex justify-between items-center bg-[#0c0d15]/40 flex-wrap gap-4">
            <span className="font-bold text-slate-200 text-sm">Holdings Ledger</span>
            
            <div className="flex items-center gap-3">
              <button
                onClick={handleExportCSV}
                className="bg-[#1f2235] hover:bg-slate-800 text-slate-300 font-bold px-3 py-1.5 rounded-lg text-xs flex items-center gap-1 transition-colors"
              >
                <Download className="h-3.5 w-3.5" />
                Export CSV
              </button>
              
              <label className="bg-[#1f2235] hover:bg-slate-800 text-slate-300 font-bold px-3 py-1.5 rounded-lg text-xs flex items-center gap-1 cursor-pointer transition-colors">
                <Upload className="h-3.5 w-3.5" />
                Import CSV
                <input
                  type="file"
                  accept=".csv"
                  className="hidden"
                  onChange={handleImportCSV}
                />
              </label>
            </div>
          </div>

          {holdings.length === 0 ? (
            <div className="p-12 text-center text-slate-400 text-xs">
              No holdings registered yet. Fill in the NSE/BSE purchase form on the right.
            </div>
          ) : (
            <div className="overflow-x-auto text-xs">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-[#1f2235] text-slate-400 uppercase text-[10px] tracking-wider bg-[#0c0d15]/10">
                    <th className="p-4 pl-6">Ticker</th>
                    <th className="p-4 text-right">Quantity</th>
                    <th className="p-4 text-right">Avg buy (₹)</th>
                    <th className="p-4 text-right">Current price (₹)</th>
                    <th className="p-4 text-right">Net cost (₹)</th>
                    <th className="p-4 text-right">Net Value (₹)</th>
                    <th className="p-4 text-right">Returns</th>
                    <th className="p-4 text-center">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1f2235]/40">
                  {holdings.map((h) => {
                    const isUp = h.gain_loss >= 0;
                    return (
                      <tr key={h.id} className="hover:bg-[#121420]/30 transition-colors">
                        <td className="p-4 pl-6 font-bold text-slate-200">{h.symbol}</td>
                        <td className="p-4 text-right font-medium text-slate-300">{h.quantity}</td>
                        <td className="p-4 text-right text-slate-400">₹{h.buy_price.toFixed(2)}</td>
                        <td className="p-4 text-right font-semibold text-slate-200">₹{h.current_price.toFixed(2)}</td>
                        <td className="p-4 text-right text-slate-400">₹{h.cost_basis.toFixed(2)}</td>
                        <td className="p-4 text-right font-bold text-slate-200">₹{h.current_value.toFixed(2)}</td>
                        <td className={`p-4 text-right font-bold ${isUp ? 'text-emerald-400' : 'text-red-400'}`}>
                          ₹{h.gain_loss.toFixed(2)} ({isUp ? '+' : ''}{h.gain_loss_percent.toFixed(2)}%)
                        </td>
                        <td className="p-4 text-center">
                          <button
                            onClick={() => handleDeleteHolding(h.id)}
                            className="p-2 text-slate-400 hover:text-red-400 bg-slate-900 border border-[#1f2235] hover:border-red-500/20 rounded-lg transition-colors"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Purchase Form */}
        <div className="w-full xl:w-1/4 glass p-5 rounded-2xl space-y-4">
          <span className="font-bold text-xs text-slate-200 block border-b border-[#1f2235] pb-2">Record Transaction</span>
          
          <form onSubmit={handleAddHolding} className="space-y-3.5 text-xs">
            <div className="space-y-1">
              <label className="text-slate-400 font-semibold block">Symbol</label>
              <input
                type="text"
                required
                className="w-full bg-[#0c0d15] border border-[#1f2235] focus:border-emerald-500 rounded-xl py-3 px-4 text-slate-200 outline-none uppercase font-bold"
                placeholder="RELIANCE"
                value={symbol}
                onChange={(e) => setSymbol(e.target.value)}
              />
            </div>
            
            <div className="space-y-1">
              <label className="text-slate-400 font-semibold block">Quantity</label>
              <input
                type="number"
                step="any"
                required
                className="w-full bg-[#0c0d15] border border-[#1f2235] focus:border-emerald-500 rounded-xl py-3 px-4 text-slate-200 outline-none"
                placeholder="10"
                value={quantity}
                onChange={(e) => setQuantity(e.target.value)}
              />
            </div>

            <div className="space-y-1">
              <label className="text-slate-400 font-semibold block">Buy Price (₹)</label>
              <input
                type="number"
                step="any"
                required
                className="w-full bg-[#0c0d15] border border-[#1f2235] focus:border-emerald-500 rounded-xl py-3 px-4 text-slate-200 outline-none"
                placeholder="2450.50"
                value={buyPrice}
                onChange={(e) => setBuyPrice(e.target.value)}
              />
            </div>

            <button
              type="submit"
              className="w-full bg-emerald-500 hover:bg-emerald-400 text-slate-900 font-bold py-3 rounded-xl transition-colors mt-2"
            >
              Add Holding
            </button>
          </form>
        </div>

      </div>

      {/* AI Analysis Panels */}
      <div className="glass p-6 rounded-2xl space-y-4">
        <div className="flex justify-between items-center flex-wrap gap-4 border-b border-[#1f2235] pb-4">
          <div className="flex items-center gap-2 text-emerald-400">
            <Sparkles className="h-5 w-5 animate-pulse" />
            <h3 className="font-bold text-slate-200 text-sm">Portfolio Rebalancing & AI Audit</h3>
          </div>
          {holdings.length > 0 && (
            <button
              onClick={handleAIAnalyze}
              disabled={aiLoading}
              className="bg-emerald-500 hover:bg-emerald-400 text-slate-900 font-bold px-4 py-2.5 rounded-xl text-xs flex items-center gap-1.5 transition-all"
            >
              {aiLoading ? "Re-optimizing ledger..." : "Perform AI Rebalancing Audit"}
            </button>
          )}
        </div>

        {aiLoading ? (
          <div className="flex flex-col items-center justify-center py-12 gap-3">
            <div className="h-8 w-8 border-3 border-emerald-500 border-t-transparent rounded-full animate-spin" />
            <span className="text-slate-400 text-xs">AI analyzing portfolio correlation matrices...</span>
          </div>
        ) : aiReport ? (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 text-xs leading-relaxed text-slate-300">
            <div className="space-y-4">
              <div className="bg-[#0c0d15]/50 p-4 border border-[#1f2235] rounded-xl flex items-center justify-between">
                <span className="font-bold text-slate-400 uppercase tracking-wider">Asset Diversity</span>
                <span className="text-xl font-bold text-emerald-400">{aiReport.diversification_score}/100</span>
              </div>
              <div className="bg-[#0c0d15]/50 p-4 border border-[#1f2235] rounded-xl flex items-center justify-between">
                <span className="font-bold text-slate-400 uppercase tracking-wider">Risk Profiling</span>
                <span className="text-sm font-bold text-yellow-400">{aiReport.risk_level}</span>
              </div>
              <p className="p-3.5 bg-slate-950 border border-white/5 text-slate-400 rounded-xl leading-relaxed">
                <b>Exposure Focus:</b> {aiReport.sector_exposure_summary}
              </p>
            </div>

            <div className="space-y-4">
              <div>
                <span className="font-bold text-emerald-400 block mb-2">Strengths Identified</span>
                <ul className="space-y-1.5 list-disc list-inside">
                  {aiReport.strengths.map((s, idx) => <li key={idx}>{s}</li>)}
                </ul>
              </div>
              <div>
                <span className="font-bold text-red-400 block mb-2">Vulnerabilities</span>
                <ul className="space-y-1.5 list-disc list-inside">
                  {aiReport.weaknesses.map((w, idx) => <li key={idx}>{w}</li>)}
                </ul>
              </div>
            </div>

            <div className="glass p-5 rounded-2xl bg-gradient-to-br from-[#121420] to-emerald-950/20 border-emerald-500/10 space-y-3.5">
              <span className="font-bold text-emerald-400 block">Rebalancing Actions & SEBI Tips</span>
              <ul className="space-y-2 list-none">
                {aiReport.suggestions.map((s, idx) => (
                  <li key={idx} className="flex gap-2 items-start">
                    <span className="text-emerald-400 mt-1 font-bold">✓</span>
                    <span>{s}</span>
                  </li>
                ))}
              </ul>
              <div className="border-t border-[#1f2235] pt-3 text-[10px] text-slate-400 italic">
                <b>SEBI Tip:</b> {aiReport.rebalancing_tips}
              </div>
            </div>
          </div>
        ) : (
          <div className="text-center text-slate-400 py-6 text-xs">
            Trigger the AI Audit above to check diversification coefficients.
          </div>
        )}
      </div>

    </div>
  );
}
