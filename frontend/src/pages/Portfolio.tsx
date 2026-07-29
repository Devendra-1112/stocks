import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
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
  ShieldAlert,
  CheckCircle2,
  AlertTriangle,
  Percent,
  Activity,
  ArrowRight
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
  sector?: string;
  industry?: string;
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
  const navigate = useNavigate();
  const [holdings, setHoldings] = useState<Holding[]>([]);
  const [summary, setSummary] = useState<PortfolioSummary | null>(null);
  const [aiReport, setAiReport] = useState<AIAnalysis | null>(null);
  const [loading, setLoading] = useState(true);
  const [aiLoading, setAiLoading] = useState(false);

  // Rebalancing Calculator States
  const [activeTab, setActiveTab] = useState<'ledger' | 'calculator'>('ledger');
  const [targetAllocations, setTargetAllocations] = useState<Record<string, string>>({});
  const [extraCash, setExtraCash] = useState<string>('0');
  const [rebalanceResults, setRebalanceResults] = useState<any[]>([]);
  const [rebalanceTotalTarget, setRebalanceTotalTarget] = useState<number>(0);

  // Forms
  const [symbol, setSymbol] = useState('');
  const [quantity, setQuantity] = useState('');
  const [buyPrice, setBuyPrice] = useState('');
  const [error, setError] = useState<string | null>(null);

  // Inline Editing State
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editQuantity, setEditQuantity] = useState('');
  const [editBuyPrice, setEditBuyPrice] = useState('');

  const loadPortfolioData = async () => {
    try {
      const holdingsRes = await api.get('/portfolios/holdings');
      const fetchedHoldings = holdingsRes.data;
      setHoldings(fetchedHoldings);
      
      // Auto-initialize target allocations (equal distribution) if not set
      if (fetchedHoldings.length > 0) {
        const equalPct = Math.floor(100 / fetchedHoldings.length);
        const remainder = 100 - (equalPct * fetchedHoldings.length);
        
        setTargetAllocations(prev => {
          const updated = { ...prev };
          fetchedHoldings.forEach((h: Holding, index: number) => {
            if (updated[h.symbol] === undefined) {
              updated[h.symbol] = String(equalPct + (index === 0 ? remainder : 0));
            }
          });
          return updated;
        });
      }
      
      const summaryRes = await api.get('/portfolios/summary');
      setSummary(summaryRes.data);
      setLoading(false);
    } catch (err) {
      console.error(err);
      setLoading(false);
    }
  };

  const handleCalculateRebalance = () => {
    const cash = parseFloat(extraCash) || 0;
    const totalCurrentVal = summary?.current_value || 0;
    const targetTotalVal = totalCurrentVal + cash;
    
    let sumTargets = 0;
    const parsedTargets: Record<string, number> = {};
    
    holdings.forEach(h => {
      const val = parseFloat(targetAllocations[h.symbol] || '0') || 0;
      parsedTargets[h.symbol] = val;
      sumTargets += val;
    });
    
    setRebalanceTotalTarget(sumTargets);
    
    const results = holdings.map(h => {
      const targetPct = parsedTargets[h.symbol] || 0;
      const targetVal = targetTotalVal * (targetPct / 100);
      const targetQty = h.current_price > 0 ? targetVal / h.current_price : 0;
      const qtyDiff = targetQty - h.quantity;
      const valDiff = qtyDiff * h.current_price;
      
      let action: 'BUY' | 'SELL' | 'HOLD' = 'HOLD';
      if (qtyDiff > 0.01) action = 'BUY';
      else if (qtyDiff < -0.01) action = 'SELL';
      
      return {
        symbol: h.symbol,
        currentQty: h.quantity,
        currentVal: h.current_value,
        currentPct: totalCurrentVal > 0 ? (h.current_value / totalCurrentVal * 100) : 0,
        targetPct,
        targetQty: Math.round(targetQty * 100) / 100,
        targetVal: Math.round(targetVal * 100) / 100,
        qtyDiff: Math.round(qtyDiff * 100) / 100,
        valDiff: Math.round(valDiff * 100) / 100,
        action
      };
    });
    
    setRebalanceResults(results);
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

  const startEditing = (holding: Holding) => {
    setEditingId(holding.id);
    setEditQuantity(holding.quantity.toString());
    setEditBuyPrice(holding.buy_price.toString());
  };

  const cancelEditing = () => {
    setEditingId(null);
    setEditQuantity('');
    setEditBuyPrice('');
  };

  const handleSaveEdit = async (id: number) => {
    setError(null);
    const q = parseFloat(editQuantity);
    const p = parseFloat(editBuyPrice);
    if (isNaN(q) || q <= 0 || isNaN(p) || p <= 0) {
      setError("Quantity and buy price must be positive numbers.");
      return;
    }

    try {
      await api.put(`/portfolios/holdings/${id}`, {
        quantity: q,
        buy_price: p
      });
      setEditingId(null);
      setEditQuantity('');
      setEditBuyPrice('');
      loadPortfolioData();
      setAiReport(null); // invalidate AI
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to update holding.");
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

  const renderSectorExposure = (summary: any) => {
    if (!summary) return "N/A";
    if (typeof summary === 'string') return summary;
    if (typeof summary === 'object') {
      return Object.entries(summary)
        .map(([sector, val]) => `${sector}: ${typeof val === 'number' ? val.toFixed(1) + '%' : val}`)
        .join(', ');
    }
    return String(summary);
  };

  const renderRebalancingTips = (tips: any) => {
    if (!tips) return "N/A";
    if (typeof tips === 'string') return tips;
    if (Array.isArray(tips)) return tips.join(' ');
    return String(tips);
  };

  const handleExportCSV = async () => {
    setError(null);
    try {
      const response = await api.get('/portfolios/export', {
        responseType: 'blob'
      });
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', 'portfolio_holdings.csv');
      document.body.appendChild(link);
      link.click();
      link.parentNode?.removeChild(link);
    } catch (err) {
      console.error(err);
      setError("Failed to export holdings CSV.");
    }
  };

  const handleImportCSV = async (e: React.ChangeEvent<HTMLInputElement>) => {
    setError(null);
    const file = e.target.files?.[0];
    if (!file) return;
    
    const formData = new FormData();
    formData.append('file', file);
    
    try {
      setLoading(true);
      const res = await api.post('/portfolios/import', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });
      
      if (res.data.errors && res.data.errors.length > 0) {
        const errMsgs = res.data.errors.join("\n");
        alert(`${res.data.message}\n\nSome rows were skipped/failed:\n${errMsgs}`);
      } else {
        alert(res.data.message);
      }
      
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
        
        {/* Holdings Ledger & Rebalancing Calculator Tabs */}
        <div className="w-full xl:w-3/4 glass rounded-2xl overflow-hidden">
          <div className="border-b border-[#1f2235] bg-[#0c0d15]/40 flex flex-col md:flex-row justify-between items-stretch md:items-center p-3 md:px-5 flex-wrap gap-4">
            <div className="flex items-center gap-1 bg-[#121420]/85 p-1 rounded-xl border border-[#1f2235]">
              <button
                type="button"
                onClick={() => setActiveTab('ledger')}
                className={`px-4 py-2 text-xs font-bold rounded-lg transition-all cursor-pointer ${
                  activeTab === 'ledger'
                    ? 'bg-emerald-500 text-slate-950 shadow-md shadow-emerald-500/10'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                Holdings Ledger
              </button>
              <button
                type="button"
                onClick={() => {
                  setActiveTab('calculator');
                  if (holdings.length > 0) {
                    setTimeout(() => handleCalculateRebalance(), 50);
                  }
                }}
                className={`px-4 py-2 text-xs font-bold rounded-lg transition-all cursor-pointer ${
                  activeTab === 'calculator'
                    ? 'bg-emerald-500 text-slate-950 shadow-md shadow-emerald-500/10'
                    : 'text-slate-400 hover:text-slate-200'
                }`}
              >
                Rebalancing Calculator
              </button>
            </div>
            
            {activeTab === 'ledger' && (
              <div className="flex items-center gap-3">
                <button
                  type="button"
                  onClick={handleExportCSV}
                  className="bg-[#1f2235] hover:bg-slate-800 text-slate-300 font-bold px-3 py-1.5 rounded-lg text-xs flex items-center gap-1 transition-colors cursor-pointer"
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
            )}
          </div>

          {activeTab === 'calculator' ? (
            <div className="p-6 space-y-6 text-xs text-slate-300">
              <div className="bg-gradient-to-r from-emerald-950/20 to-[#121420]/50 border border-emerald-500/10 p-4 rounded-xl space-y-2">
                <h4 className="font-bold text-slate-200 text-sm flex items-center gap-1.5">
                  <Sparkles className="h-4 w-4 text-emerald-400 animate-pulse" />
                  Portfolio Rebalancing Engine
                </h4>
                <p className="text-[11px] leading-relaxed text-slate-400">
                  Rebalancing realigns your portfolio's assets with your target target-mix to minimize risks and capture systematic gains.
                  Set your desired percentage allocation weights, optional investment cash to inject, and click calculate.
                </p>
              </div>

              <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
                {/* Inputs card */}
                <div className="lg:col-span-1 bg-[#0c0d15]/30 border border-[#1f2235]/60 p-4 rounded-xl space-y-4">
                  <span className="font-bold text-slate-200 block text-xs border-b border-[#1f2235] pb-2 uppercase tracking-wider">Configuration</span>
                  
                  <div className="space-y-1.5">
                    <label className="text-slate-400 font-semibold block text-[10px] uppercase tracking-wider">Additional Cash to Add/Withdraw (₹)</label>
                    <input
                      type="number"
                      className="w-full bg-[#0c0d15] border border-[#1f2235] focus:border-emerald-500 rounded-lg py-2 px-3 text-slate-200 outline-none text-xs font-bold"
                      placeholder="e.g. 50000"
                      value={extraCash}
                      onChange={(e) => setExtraCash(e.target.value)}
                    />
                  </div>

                  <div className="space-y-3 pt-2">
                    <span className="text-slate-400 font-bold block text-[10px] uppercase tracking-wider">Target Allocation Weights</span>
                    <div className="space-y-2.5 max-h-[220px] overflow-y-auto pr-1">
                      {holdings.map(h => (
                        <div key={h.id} className="flex justify-between items-center gap-3 bg-[#121420]/30 p-2 rounded-lg border border-[#1f2235]/40">
                          <div className="flex flex-col">
                            <span className="font-bold text-slate-200">{h.symbol}</span>
                            <span className="text-[9px] text-slate-500 font-semibold">{h.sector || "Unclassified"}</span>
                          </div>
                          <div className="flex items-center gap-2">
                            <input
                              type="number"
                              className="bg-[#0c0d15] border border-[#1f2235] focus:border-emerald-500 rounded-lg py-1.5 px-2 text-slate-200 w-16 text-right text-xs outline-none font-semibold"
                              value={targetAllocations[h.symbol] || '0'}
                              onChange={(e) => {
                                const val = e.target.value;
                                setTargetAllocations(prev => ({ ...prev, [h.symbol]: val }));
                              }}
                            />
                            <span className="text-slate-500 text-[10px] font-bold">%</span>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="pt-2 flex flex-col gap-2 border-t border-[#1f2235]/60">
                    <div className="flex justify-between text-[11px] font-semibold">
                      <span>Total Targets:</span>
                      <span className={rebalanceTotalTarget === 100 ? 'text-emerald-400 font-bold' : 'text-yellow-500 font-bold'}>
                        {rebalanceTotalTarget}%
                      </span>
                    </div>
                    {rebalanceTotalTarget !== 100 && (
                      <span className="text-[10px] text-yellow-500 italic block leading-snug">
                        ⚠ Target weights sum to {rebalanceTotalTarget}%. Rebalancing is optimized when targets sum to exactly 100%.
                      </span>
                    )}
                    <button
                      type="button"
                      onClick={handleCalculateRebalance}
                      className="w-full bg-emerald-500 hover:bg-emerald-400 text-slate-900 font-bold py-2.5 rounded-xl text-xs transition-all cursor-pointer shadow-md shadow-emerald-500/10 active:scale-98"
                    >
                      Recalculate Allocation
                    </button>
                  </div>
                </div>

                {/* Outputs card */}
                <div className="lg:col-span-2 space-y-4">
                  <div className="flex justify-between items-center border-b border-[#1f2235] pb-2">
                    <span className="font-bold text-slate-200 block text-xs uppercase tracking-wider">Rebalancing Recommendations</span>
                    <span className="text-[10px] text-slate-400 font-semibold bg-[#121420] border border-[#1f2235] px-2 py-0.5 rounded-lg">
                      Suggested Trades
                    </span>
                  </div>

                  {rebalanceResults.length === 0 ? (
                    <div className="p-12 text-center text-slate-500 bg-[#0c0d15]/20 border border-dashed border-[#1f2235] rounded-xl">
                      Click "Recalculate Allocation" to generate recommended actions.
                    </div>
                  ) : (
                    <div className="overflow-x-auto rounded-xl border border-[#1f2235] bg-[#0c0d15]/10">
                      <table className="w-full text-left border-collapse text-xs">
                        <thead>
                          <tr className="border-b border-[#1f2235] text-slate-400 uppercase text-[9px] tracking-wider bg-[#0c0d15]/30">
                            <th className="p-3 pl-4">Asset</th>
                            <th className="p-3 text-right">Current Weight</th>
                            <th className="p-3 text-right">Target Weight</th>
                            <th className="p-3 text-right">Target Value</th>
                            <th className="p-3 text-center">Action</th>
                            <th className="p-3 text-right pr-4">Trade Value (₹)</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[#1f2235]/40">
                          {rebalanceResults.map(r => {
                            const isBuy = r.action === 'BUY';
                            const isSell = r.action === 'SELL';
                            return (
                              <tr key={r.symbol} className="hover:bg-[#121420]/30 transition-colors">
                                <td className="p-3 pl-4 font-bold text-slate-200">{r.symbol}</td>
                                <td className="p-3 text-right text-slate-400">{r.currentPct.toFixed(1)}%</td>
                                <td className="p-3 text-right text-slate-300 font-medium">{r.targetPct}%</td>
                                <td className="p-3 text-right text-slate-300">₹{r.targetVal.toLocaleString(undefined, { maximumFractionDigits: 1 })}</td>
                                <td className="p-3 text-center">
                                  {isBuy && (
                                    <span className="px-2 py-0.5 rounded-full text-[9px] font-bold bg-emerald-950/60 text-emerald-400 border border-emerald-500/20">
                                      BUY {r.qtyDiff > 0 ? r.qtyDiff : ''} shrs
                                    </span>
                                  )}
                                  {isSell && (
                                    <span className="px-2 py-0.5 rounded-full text-[9px] font-bold bg-red-950/60 text-red-400 border border-red-500/20">
                                      SELL {r.qtyDiff < 0 ? Math.abs(r.qtyDiff) : ''} shrs
                                    </span>
                                  )}
                                  {r.action === 'HOLD' && (
                                    <span className="px-2 py-0.5 rounded-full text-[9px] font-bold bg-slate-900 text-slate-500 border border-[#1f2235]">
                                      HOLD
                                    </span>
                                  )}
                                </td>
                                <td className={`p-3 text-right font-bold pr-4 ${isBuy ? 'text-emerald-400' : isSell ? 'text-red-400' : 'text-slate-400'}`}>
                                  {r.action !== 'HOLD' ? `${isBuy ? '+' : '-'}₹${Math.abs(r.valDiff).toLocaleString(undefined, { maximumFractionDigits: 1 })}` : '₹0'}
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
            </div>
          ) : (
            <>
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
                        const isEditing = h.id === editingId;
                        return (
                          <tr key={h.id} className="hover:bg-[#121420]/30 transition-colors">
                            <td className="p-4 pl-6 font-bold text-slate-200">
                              <div className="flex flex-col">
                                <span 
                                  onClick={() => navigate(`/stocks/${h.symbol}`)}
                                  className="cursor-pointer hover:text-emerald-400 font-extrabold text-blue-400 hover:underline flex items-center gap-1"
                                >
                                  {h.symbol}
                                </span>
                                <span className="text-[9px] text-slate-500 font-semibold">{h.sector || "Unclassified"}</span>
                              </div>
                            </td>
                            
                            <td className="p-4 text-right font-medium text-slate-300">
                              {isEditing ? (
                                <input
                                  type="number"
                                  step="any"
                                  className="bg-[#0c0d15] border border-[#1f2235] rounded px-2 py-1 text-slate-200 w-20 text-right text-xs focus:border-emerald-500 outline-none"
                                  value={editQuantity}
                                  onChange={(e) => setEditQuantity(e.target.value)}
                                />
                              ) : (
                                h.quantity
                              )}
                            </td>
                            
                            <td className="p-4 text-right text-slate-400">
                              {isEditing ? (
                                <input
                                  type="number"
                                  step="any"
                                  className="bg-[#0c0d15] border border-[#1f2235] rounded px-2 py-1 text-slate-200 w-24 text-right text-xs focus:border-emerald-500 outline-none"
                                  value={editBuyPrice}
                                  onChange={(e) => setEditBuyPrice(e.target.value)}
                                />
                              ) : (
                                `₹${h.buy_price.toFixed(2)}`
                              )}
                            </td>
                            
                            <td className="p-4 text-right font-semibold text-slate-200">₹{h.current_price.toFixed(2)}</td>
                            
                            <td className="p-4 text-right text-slate-400">
                              {isEditing ? (
                                `₹${(parseFloat(editQuantity || "0") * parseFloat(editBuyPrice || "0")).toFixed(2)}`
                              ) : (
                                `₹${h.cost_basis.toFixed(2)}`
                              )}
                            </td>
                            
                            <td className="p-4 text-right font-bold text-slate-200">
                              {isEditing ? (
                                `₹${(parseFloat(editQuantity || "0") * h.current_price).toFixed(2)}`
                              ) : (
                                `₹${h.current_value.toFixed(2)}`
                              )}
                            </td>
                            
                            <td className={`p-4 text-right font-bold ${isUp ? 'text-emerald-400' : 'text-red-400'}`}>
                              {isEditing ? (
                                "-"
                              ) : (
                                `₹${h.gain_loss.toFixed(2)} (${isUp ? '+' : ''}${h.gain_loss_percent.toFixed(2)}%)`
                              )}
                            </td>
                            
                            <td className="p-4 text-center">
                              {isEditing ? (
                                <div className="flex items-center justify-center gap-1.5">
                                  <button
                                    onClick={() => handleSaveEdit(h.id)}
                                    className="px-2.5 py-1 text-emerald-400 hover:text-emerald-300 bg-emerald-950/20 hover:bg-emerald-950/40 border border-emerald-500/20 hover:border-emerald-500/40 rounded-lg transition-colors font-bold text-[10px] cursor-pointer"
                                  >
                                    Save
                                  </button>
                                  <button
                                    onClick={cancelEditing}
                                    className="px-2.5 py-1 text-slate-400 hover:text-slate-300 bg-[#1f2235]/40 hover:bg-[#1f2235]/60 border border-[#1f2235] rounded-lg transition-colors font-bold text-[10px] cursor-pointer"
                                  >
                                    Cancel
                                  </button>
                                </div>
                              ) : (
                                <div className="flex items-center justify-center gap-1.5">
                                  <button
                                    onClick={() => startEditing(h)}
                                    className="px-2 py-1.5 text-xs text-blue-400 hover:text-blue-300 bg-blue-950/20 hover:bg-blue-950/40 border border-blue-500/20 hover:border-blue-500/40 rounded-lg transition-colors font-bold cursor-pointer"
                                    title="Edit Position"
                                  >
                                    Edit
                                  </button>
                                  <button
                                    onClick={() => handleDeleteHolding(h.id)}
                                    className="p-1.5 text-slate-400 hover:text-red-400 bg-slate-900 border border-[#1f2235] hover:border-red-500/20 rounded-lg transition-colors cursor-pointer"
                                    title="Delete Position"
                                  >
                                    <Trash2 className="h-3.5 w-3.5" />
                                  </button>
                                </div>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </>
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
            <h3 className="font-bold text-slate-200 text-sm tracking-wide">AI Portfolio Audit & Security Insights</h3>
          </div>
          {holdings.length > 0 && (
            <button
              type="button"
              onClick={handleAIAnalyze}
              disabled={aiLoading}
              className="bg-emerald-500 hover:bg-emerald-400 text-slate-900 font-bold px-4 py-2.5 rounded-xl text-xs flex items-center gap-1.5 transition-all cursor-pointer shadow-md shadow-emerald-500/10 active:scale-98"
            >
              {aiLoading ? "Analyzing assets..." : "Perform AI Rebalancing Audit"}
            </button>
          )}
        </div>

        {aiLoading ? (
          <div className="flex flex-col items-center justify-center py-16 gap-3">
            <div className="h-10 w-10 border-4 border-emerald-500 border-t-transparent rounded-full animate-spin" />
            <span className="text-slate-400 text-xs font-semibold animate-pulse">AI evaluating portfolio correlations and SEBI compliance guidelines...</span>
          </div>
        ) : aiReport ? (
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 text-xs leading-relaxed text-slate-300">
            
            {/* Column 1: Core Metrics */}
            <div className="space-y-4">
              <div className="bg-[#0c0d15]/50 p-4 border border-[#1f2235] rounded-xl space-y-3">
                <div className="flex justify-between items-center">
                  <span className="font-bold text-slate-400 uppercase tracking-wider text-[10px]">Asset Diversity Score</span>
                  <span className={`text-lg font-black ${
                    aiReport.diversification_score >= 70 ? 'text-emerald-400' :
                    aiReport.diversification_score >= 40 ? 'text-yellow-400' : 'text-red-400'
                  }`}>
                    {aiReport.diversification_score}/100
                  </span>
                </div>
                {/* Horizontal Progress Bar */}
                <div className="h-2 bg-[#121420] rounded-full overflow-hidden border border-[#1f2235]">
                  <div 
                    className={`h-full rounded-full transition-all duration-1000 ${
                      aiReport.diversification_score >= 70 ? 'bg-emerald-500' :
                      aiReport.diversification_score >= 40 ? 'bg-yellow-500' : 'bg-red-500'
                    }`} 
                    style={{ width: `${aiReport.diversification_score}%` }} 
                  />
                </div>
              </div>

              <div className="bg-[#0c0d15]/50 p-4 border border-[#1f2235] rounded-xl flex items-center justify-between">
                <span className="font-bold text-slate-400 uppercase tracking-wider text-[10px]">Risk Profiling</span>
                <span className={`px-2.5 py-1 rounded-lg text-[10px] font-bold flex items-center gap-1 border ${
                  aiReport.risk_level.toLowerCase() === 'low' 
                    ? 'bg-emerald-950/40 text-emerald-400 border-emerald-500/20' 
                    : aiReport.risk_level.toLowerCase() === 'high'
                    ? 'bg-red-950/40 text-red-400 border-red-500/20'
                    : 'bg-yellow-950/40 text-yellow-400 border-yellow-500/20'
                }`}>
                  <Activity className="h-3 w-3" />
                  {aiReport.risk_level} Risk
                </span>
              </div>

              <div className="p-4 bg-slate-950/40 border border-white/5 text-slate-400 rounded-xl leading-relaxed flex gap-2.5 items-start">
                <Briefcase className="h-4.5 w-4.5 text-slate-500 shrink-0 mt-0.5" />
                <p className="text-[11px]">
                  <strong className="text-slate-300 font-bold">Exposure Focus:</strong> {renderSectorExposure(aiReport.sector_exposure_summary)}
                </p>
              </div>
            </div>

            {/* Column 2: Strengths & Weaknesses */}
            <div className="grid grid-cols-1 gap-4">
              <div className="bg-[#0c0d15]/30 border border-[#1f2235]/60 p-4 rounded-xl space-y-2.5">
                <span className="font-bold text-emerald-400 flex items-center gap-1.5 text-xs">
                  <CheckCircle2 className="h-4 w-4" />
                  Strengths Identified
                </span>
                <ul className="space-y-2 text-[11px] text-slate-400">
                  {aiReport.strengths && aiReport.strengths.length > 0 ? (
                    aiReport.strengths.map((s, idx) => (
                      <li key={idx} className="flex items-start gap-1.5">
                        <span className="text-emerald-400 font-bold">•</span>
                        <span>{s}</span>
                      </li>
                    ))
                  ) : (
                    <li className="italic text-slate-500">No particular strengths recognized.</li>
                  )}
                </ul>
              </div>

              <div className="bg-[#0c0d15]/30 border border-[#1f2235]/60 p-4 rounded-xl space-y-2.5">
                <span className="font-bold text-red-400 flex items-center gap-1.5 text-xs">
                  <AlertTriangle className="h-4 w-4" />
                  Vulnerabilities & Concentrators
                </span>
                <ul className="space-y-2 text-[11px] text-slate-400">
                  {aiReport.weaknesses && aiReport.weaknesses.length > 0 ? (
                    aiReport.weaknesses.map((w, idx) => (
                      <li key={idx} className="flex items-start gap-1.5">
                        <span className="text-red-400 font-bold">•</span>
                        <span>{w}</span>
                      </li>
                    ))
                  ) : (
                    <li className="italic text-slate-500">No structural weaknesses detected.</li>
                  )}
                </ul>
              </div>
            </div>

            {/* Column 3: Recommendations & SEBI Rules */}
            <div className="bg-gradient-to-br from-[#121420] to-emerald-950/20 border border-emerald-500/10 p-5 rounded-xl space-y-4 flex flex-col justify-between">
              <div className="space-y-3">
                <span className="font-bold text-emerald-400 flex items-center gap-1.5 text-xs border-b border-[#1f2235]/60 pb-2">
                  <Sparkles className="h-4 w-4 text-emerald-400" />
                  AI Rebalancing Suggestions
                </span>
                <ul className="space-y-2">
                  {aiReport.suggestions && aiReport.suggestions.map((s, idx) => (
                    <li key={idx} className="flex gap-2 items-start text-[11px]">
                      <span className="text-emerald-400 font-bold shrink-0">✓</span>
                      <span className="text-slate-300 leading-snug">{s}</span>
                    </li>
                  ))}
                </ul>
              </div>
              <div className="border-t border-[#1f2235] pt-3 text-[10px] text-slate-400 italic flex gap-1.5 items-start">
                <ShieldAlert className="h-3.5 w-3.5 text-emerald-500/60 shrink-0 mt-0.5" />
                <p>
                  <strong className="text-slate-300 not-italic font-bold">SEBI Tip:</strong> {renderRebalancingTips(aiReport.rebalancing_tips)}
                </p>
              </div>
            </div>

          </div>
        ) : (
          <div className="text-center text-slate-400 py-8 text-xs border border-dashed border-[#1f2235]/60 rounded-xl">
            Trigger the AI Audit above to check diversification coefficients and regulatory suggestions.
          </div>
        )}
      </div>

    </div>
  );
}
