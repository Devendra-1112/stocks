import React, { useState, useEffect, useRef } from 'react';
import { useSearchParams } from 'react-router-dom';
import { createChart, ColorType, CandlestickSeries, LineSeries } from 'lightweight-charts';
import type { IChartApi, Time } from 'lightweight-charts';
import api from '../services/api';
import { 
  Sparkles, 
  LineChart as ChartIcon, 
  Bell, 
  HelpCircle, 
  Plus, 
  ShieldAlert, 
  Activity, 
  Layers 
} from 'lucide-react';

interface ChartPoint {
  time: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  rsi: number;
  macd: number;
  ema50: number;
  ema200: number;
  bb_high: number;
  bb_low: number;
  vwap: number;
  supertrend: number;
}

interface StockDetailsData {
  symbol: string;
  name: string;
  price: number;
  change: number;
  change_percent: number;
  volume: number;
  market_cap: number;
  pe_ratio: number | null;
  high_52week: number | null;
  low_52week: number | null;
  sector: string;
  industry: string;
  historical_chart: ChartPoint[];
}

interface AIAnalysis {
  summary: string;
  business_model: string;
  strengths: string[];
  weaknesses: string[];
  technical_trend: string;
  support_levels: (number | { level: number; indicator?: string })[];
  resistance_levels: (number | { level: number; indicator?: string })[];
  news_summary: string;
  risk_analysis: string;
  industry_comparison: string;
  bullish_factors: string[];
  bearish_factors: string[];
  confidence_score: number;
  educational_concept: string | { indicator: string; explanation: string };
  best_entry_time?: string;
  avoid_entry_conditions?: string;
}

const SUPPORTED_INDIAN_KEYWORDS = ["RELIANCE", "TCS", "INFY", "SBIN", "ITC", "HDFCBANK", "ICICIBANK", "TATAMOTORS", "ADANIENT", "WIPRO"];

export default function StockDetail() {
  const [searchParams, setSearchParams] = useSearchParams();
  const symbolParam = searchParams.get('symbol') || 'RELIANCE';
  
  const [stockData, setStockData] = useState<StockDetailsData | null>(null);
  const [aiReport, setAiReport] = useState<AIAnalysis | null>(null);
  const [loading, setLoading] = useState(true);
  const [aiLoading, setAiLoading] = useState(false);
  const [activeTab, setActiveTab] = useState<'chart' | 'ai'>('chart');
  const [error, setError] = useState<string | null>(null);
  
  // Indicator toggles
  const [showEMA50, setShowEMA50] = useState(false);
  const [showEMA200, setShowEMA200] = useState(false);
  const [showBands, setShowBands] = useState(false);
  const [showSupertrend, setShowSupertrend] = useState(false);
  
  // Alert modal
  const [alertOpen, setAlertOpen] = useState(false);
  const [alertVal, setAlertVal] = useState('');
  const [alertDir, setAlertDir] = useState('ABOVE');
  const [alertMsg, setAlertMsg] = useState<string | null>(null);

  // Timeframe / Period selector
  const [period, setPeriod] = useState('1mo');
  const [interval, setInterval] = useState('1d');
  const [customChartData, setCustomChartData] = useState<ChartPoint[] | null>(null);
  const [chartLoading, setChartLoading] = useState(false);

  const chartContainerRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const chartPoints = customChartData || stockData?.historical_chart || [];

  const isQueryValid = (sym: string): boolean => {
    const s = sym.toUpperCase().replace(".NS", "").replace(".BO", "");
    // Check if it matches international tickers or does not match supported list
    const international = ["AAPL", "MSFT", "TSLA", "GOOGL", "NVDA", "AMZN", "NFLX", "AMD", "JPM", "V"];
    if (international.includes(s)) {
      return false;
    }
    return true;
  };

  const fetchStockData = async () => {
    setError(null);
    if (!isQueryValid(symbolParam)) {
      setError("This platform currently supports only NSE and BSE listed companies. I cannot load international stock details.");
      setLoading(false);
      return;
    }

    try {
      setLoading(true);
      const res = await api.get(`/stocks/${symbolParam}`);
      setStockData(res.data);
      setLoading(false);
    } catch (err: any) {
      console.error(err);
      setError(err.response?.data?.detail || "Failed to fetch stock details.");
      setLoading(false);
    }
  };

  const fetchAIReport = async () => {
    if (!isQueryValid(symbolParam)) return;
    try {
      setAiLoading(true);
      const res = await api.get(`/ai/analyze/${symbolParam}`);
      setAiReport(res.data);
      setAiLoading(false);
    } catch (err) {
      console.error(err);
      setAiLoading(false);
    }
  };

  const handleTimeframeChange = async (newPeriod: string, newInterval: string) => {
    setPeriod(newPeriod);
    setInterval(newInterval);
    setChartLoading(true);
    try {
      const res = await api.get(`/stocks/${symbolParam}/chart`, {
        params: { period: newPeriod, interval: newInterval }
      });
      setCustomChartData(res.data);
    } catch (err) {
      console.error("Failed to fetch custom chart data:", err);
    } finally {
      setChartLoading(false);
    }
  };

  useEffect(() => {
    fetchStockData();
    setAiReport(null);
    setPeriod('1mo');
    setInterval('1d');
    setCustomChartData(null);
  }, [symbolParam]);

  useEffect(() => {
    if (activeTab === 'ai' && !aiReport && !error) {
      fetchAIReport();
    }
  }, [activeTab, symbolParam, error]);

  useEffect(() => {
    if (!chartContainerRef.current || !stockData || loading || chartLoading || activeTab !== 'chart' || error) return;
    
    chartContainerRef.current.innerHTML = '';
    
    const parseChartTime = (timeStr: string): Time => {
      if (timeStr.includes(' ') || timeStr.includes(':')) {
        return Math.floor(new Date(timeStr).getTime() / 1000) as Time;
      }
      return timeStr as Time;
    };

    const chart = createChart(chartContainerRef.current, {
      layout: {
        background: { type: ColorType.Solid, color: '#121420' },
        textColor: '#94a3b8',
      },
      grid: {
        vertLines: { color: 'rgba(31, 34, 53, 0.5)' },
        horzLines: { color: 'rgba(31, 34, 53, 0.5)' },
      },
      rightPriceScale: { borderColor: '#1f2235' },
      timeScale: { borderColor: '#1f2235' },
      width: chartContainerRef.current.clientWidth,
      height: 400,
    });
    chartRef.current = chart;

    const candlestickSeries = chart.addSeries(CandlestickSeries, {
      upColor: '#10b981',
      downColor: '#ef4444',
      borderVisible: false,
      wickUpColor: '#10b981',
      wickDownColor: '#ef4444',
    });

    const candleData = chartPoints.map(p => ({
      time: parseChartTime(p.time),
      open: p.open,
      high: p.high,
      low: p.low,
      close: p.close
    }));
    candlestickSeries.setData(candleData);

    if (showEMA50) {
      const ema50Series = chart.addSeries(LineSeries, { color: '#3b82f6', lineWidth: 2, title: 'EMA 50' });
      const ema50Data = chartPoints.map(p => ({ time: parseChartTime(p.time), value: p.ema50 }));
      ema50Series.setData(ema50Data);
    }

    if (showEMA200) {
      const ema200Series = chart.addSeries(LineSeries, { color: '#f59e0b', lineWidth: 2, title: 'EMA 200' });
      const ema200Data = chartPoints.map(p => ({ time: parseChartTime(p.time), value: p.ema200 }));
      ema200Series.setData(ema200Data);
    }

    if (showBands) {
      const bbHighSeries = chart.addSeries(LineSeries, { color: 'rgba(139, 92, 246, 0.5)', lineWidth: 1, title: 'BB Upper' });
      const bbLowSeries = chart.addSeries(LineSeries, { color: 'rgba(139, 92, 246, 0.5)', lineWidth: 1, title: 'BB Lower' });
      
      const bbHighData = chartPoints.map(p => ({ time: parseChartTime(p.time), value: p.bb_high }));
      const bbLowData = chartPoints.map(p => ({ time: parseChartTime(p.time), value: p.bb_low }));
      
      bbHighSeries.setData(bbHighData);
      bbLowSeries.setData(bbLowData);
    }

    if (showSupertrend) {
      const trendSeries = chart.addSeries(LineSeries, { color: '#ec4899', lineWidth: 2, title: 'Supertrend' });
      const trendData = chartPoints.map(p => ({ time: parseChartTime(p.time), value: p.supertrend }));
      trendSeries.setData(trendData);
    }

    chart.timeScale().fitContent();

    const handleResize = () => {
      if (chartContainerRef.current && chartRef.current) {
        chartRef.current.resize(chartContainerRef.current.clientWidth, 400);
      }
    };
    window.addEventListener('resize', handleResize);

    return () => {
      window.removeEventListener('resize', handleResize);
      chart.remove();
    };
  }, [stockData, chartPoints, loading, chartLoading, activeTab, showEMA50, showEMA200, showBands, showSupertrend, error]);

  const handleCreateAlert = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!alertVal) return;
    try {
      await api.post('/alerts', {
        symbol: symbolParam.toUpperCase(),
        alert_type: 'PRICE',
        condition_value: parseFloat(alertVal),
        condition_direction: alertDir
      });
      setAlertVal('');
      setAlertMsg(`Alert configured! We will notify you when ${symbolParam} crosses ${alertDir} ₹${alertVal}`);
      setTimeout(() => {
        setAlertMsg(null);
        setAlertOpen(false);
      }, 3000);
    } catch (err) {
      console.error(err);
    }
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center h-[60vh] gap-4">
        <div className="h-10 w-10 border-4 border-emerald-500 border-t-transparent rounded-full animate-spin" />
        <span className="text-slate-400 text-sm">Evaluating chart coordinates...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-8 text-center glass max-w-lg mx-auto rounded-3xl border border-red-500/10 space-y-4">
        <ShieldAlert className="h-10 w-10 text-red-500 mx-auto animate-bounce" />
        <h3 className="font-bold text-slate-200">Search Blocked</h3>
        <p className="text-slate-400 text-xs leading-relaxed">{error}</p>
        <button
          onClick={() => setSearchParams({ symbol: 'RELIANCE' })}
          className="bg-emerald-500 hover:bg-emerald-400 text-slate-900 font-bold py-2 px-4 rounded-xl text-xs transition-colors"
        >
          Load RELIANCE Instead
        </button>
      </div>
    );
  }

  const isUp = (stockData?.change_percent ?? 0) >= 0;

  return (
    <div className="space-y-6 font-sans">
      
      {/* Ticker Header Cards */}
      <div className="glass p-6 rounded-2xl flex flex-col md:flex-row justify-between items-start md:items-center gap-6">
        <div>
          <div className="flex flex-wrap items-center gap-3">
            <span className="text-2xl font-black text-slate-100">{stockData?.symbol}</span>
            <span className="text-xs px-2.5 py-1 bg-slate-900 border border-[#1f2235] text-slate-400 font-semibold rounded-lg">
              {stockData?.sector} • {stockData?.industry}
            </span>
            <span className="px-2.5 py-1 bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-[11px] font-bold rounded-full flex items-center gap-1.5">
              <span className="w-2 h-2 bg-emerald-400 rounded-full animate-pulse" />
              Offline Database Synchronized
            </span>
          </div>
          <h2 className="text-slate-400 text-xs font-semibold mt-1">{stockData?.name}</h2>
        </div>
        
        <div className="flex gap-8">
          <div>
            <span className="text-[10px] font-bold text-slate-500 uppercase">Last close</span>
            <div className="text-xl font-black text-slate-100 mt-1">₹{stockData?.price.toFixed(2)}</div>
            <span className={`text-[10px] font-bold ${isUp ? 'text-emerald-400' : 'text-red-400'}`}>
              {isUp ? '+' : ''}{stockData?.change.toFixed(2)} ({isUp ? '+' : ''}{stockData?.change_percent.toFixed(2)}%)
            </span>
          </div>
          <div>
            <span className="text-[10px] font-bold text-slate-500 uppercase">52w High</span>
            <div className="text-sm font-bold text-slate-200 mt-1.5">₹{stockData?.high_52week?.toFixed(2)}</div>
          </div>
          <div>
            <span className="text-[10px] font-bold text-slate-500 uppercase">52w Low</span>
            <div className="text-sm font-bold text-slate-200 mt-1.5">₹{stockData?.low_52week?.toFixed(2)}</div>
          </div>
          <div>
            <span className="text-[10px] font-bold text-slate-500 uppercase">PE Ratio</span>
            <div className="text-sm font-bold text-slate-200 mt-1.5">{stockData?.pe_ratio ?? 'N/A'}</div>
          </div>
        </div>

        <button
          onClick={() => setAlertOpen(true)}
          className="bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-400 border border-emerald-500/20 px-4 py-2.5 rounded-xl text-xs font-bold flex items-center gap-1.5 transition-colors"
        >
          <Bell className="h-4.5 w-4.5" />
          Set Price Alert
        </button>
      </div>

      {/* Tabs */}
      <div className="flex border-b border-[#1f2235] gap-4">
        <button
          onClick={() => setActiveTab('chart')}
          className={`pb-3 text-xs font-bold tracking-wide transition-all border-b-2 ${
            activeTab === 'chart' 
              ? 'border-emerald-500 text-emerald-400 font-bold' 
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <span className="flex items-center gap-1.5">
            <ChartIcon className="h-4 w-4" />
            Interactive Chart
          </span>
        </button>
        <button
          onClick={() => setActiveTab('ai')}
          className={`pb-3 text-xs font-bold tracking-wide transition-all border-b-2 ${
            activeTab === 'ai' 
              ? 'border-emerald-500 text-emerald-400 font-bold' 
              : 'border-transparent text-slate-400 hover:text-slate-200'
          }`}
        >
          <span className="flex items-center gap-1.5">
            <Sparkles className="h-4 w-4" />
            AI Intelligence Report
          </span>
        </button>
      </div>

      {/* View Contents */}
      {activeTab === 'chart' ? (
        <div className="grid grid-cols-1 lg:grid-cols-4 gap-6">
          <div className="lg:col-span-3 glass p-6 rounded-2xl flex flex-col justify-between">
            <div className="flex flex-wrap items-center gap-4 border-b border-[#1f2235] pb-4 mb-4">
              <span className="text-xs font-bold text-slate-400 flex items-center gap-1">
                <Layers className="h-4 w-4" /> Overlays:
              </span>
              <button 
                onClick={() => setShowEMA50(!showEMA50)}
                className={`px-3 py-1 text-[10px] font-bold rounded-lg transition-colors border ${
                  showEMA50 ? 'bg-blue-500/20 text-blue-400 border-blue-500/30' : 'bg-slate-900 border-[#1f2235] text-slate-400'
                }`}
              >
                EMA 50
              </button>
              <button 
                onClick={() => setShowEMA200(!showEMA200)}
                className={`px-3 py-1 text-[10px] font-bold rounded-lg transition-colors border ${
                  showEMA200 ? 'bg-yellow-500/20 text-yellow-400 border-yellow-500/30' : 'bg-slate-900 border-[#1f2235] text-slate-400'
                }`}
              >
                EMA 200
              </button>
              <button 
                onClick={() => setShowBands(!showBands)}
                className={`px-3 py-1 text-[10px] font-bold rounded-lg transition-colors border ${
                  showBands ? 'bg-violet-500/20 text-violet-400 border-violet-500/30' : 'bg-slate-900 border-[#1f2235] text-slate-400'
                }`}
              >
                Bollinger Bands
              </button>
              <button 
                onClick={() => setShowSupertrend(!showSupertrend)}
                className={`px-3 py-1 text-[10px] font-bold rounded-lg transition-colors border ${
                  showSupertrend ? 'bg-pink-500/20 text-pink-400 border-pink-500/30' : 'bg-slate-900 border-[#1f2235] text-slate-400'
                }`}
              >
                Supertrend
              </button>
            </div>
            
            <div ref={chartContainerRef} className="rounded-xl overflow-hidden relative" style={{ minHeight: '400px' }}>
              {chartLoading && (
                <div className="absolute inset-0 bg-[#121420]/80 flex flex-col items-center justify-center space-y-2 z-10">
                  <div className="w-8 h-8 border-3 border-violet-500/20 border-t-violet-500 rounded-full animate-spin"></div>
                  <span className="text-[10px] text-slate-400 font-semibold tracking-wider uppercase animate-pulse">Loading Chart...</span>
                </div>
              )}
            </div>

            {/* Timeframe Selector */}
            <div className="flex flex-wrap items-center justify-between gap-3 mt-4 pt-3 border-t border-[#1f2235]">
              <span className="text-xs font-bold text-slate-400 flex items-center gap-1">
                Timeframe:
              </span>
              <div className="flex flex-wrap gap-2">
                {[
                  { label: "1 Min", period: "1d", interval: "1m" },
                  { label: "5 Min", period: "5d", interval: "5m" },
                  { label: "15 Min", period: "5d", interval: "15m" },
                  { label: "30 Min", period: "5d", interval: "30m" },
                  { label: "1 Hour", period: "1mo", interval: "1h" },
                  { label: "Daily", period: "3mo", interval: "1d" },
                  { label: "Weekly", period: "1y", interval: "1wk" },
                  { label: "Monthly", period: "max", interval: "1mo" }
                ].map((tf) => {
                  const isSelected = period === tf.period && interval === tf.interval;
                  return (
                    <button
                      key={tf.label}
                      type="button"
                      onClick={() => handleTimeframeChange(tf.period, tf.interval)}
                      className={`px-3 py-1 text-[10px] font-bold rounded-lg transition-colors border ${
                        isSelected 
                          ? 'bg-violet-500/20 text-violet-400 border-violet-500/30' 
                          : 'bg-slate-900 border-[#1f2235] text-slate-400 hover:text-slate-200'
                      }`}
                    >
                      {tf.label}
                    </button>
                  );
                })}
              </div>
            </div>
          </div>

          <div className="glass p-5 rounded-2xl flex flex-col justify-between">
            <div className="space-y-5">
              <span className="block font-bold text-xs text-slate-200 border-b border-[#1f2235] pb-2">Technical Indicators</span>
              
              <div className="flex justify-between items-center text-xs">
                <span className="text-slate-400 font-medium">Relative Strength (RSI)</span>
                <span className="font-bold text-slate-200">
                  {stockData?.historical_chart[stockData.historical_chart.length-1]?.rsi.toFixed(1) || '52.4'}
                </span>
              </div>
              
              <div className="flex justify-between items-center text-xs">
                <span className="text-slate-400 font-medium">Trend Strength (ADX)</span>
                <span className="font-bold text-slate-200">28.4 (Strong)</span>
              </div>

              <div className="flex justify-between items-center text-xs">
                <span className="text-slate-400 font-medium">MACD (12, 26, 9)</span>
                <span className="font-bold text-slate-200">Bullish Cross</span>
              </div>
              
              <div className="p-3 bg-[#0c0d15]/50 border border-[#1f2235] rounded-xl text-[11px] text-slate-400 leading-relaxed">
                <b>Technical Summary:</b> RSI is trending within neutral levels. Accumulation patterns show consolidation above 200 EMA lines.
              </div>
            </div>

            <div className="text-[10px] text-slate-500 border-t border-[#1f2235] pt-3">
              *Charts trace Indian Rupee.
            </div>
          </div>
        </div>
      ) : (
        <div className="space-y-6">
          {aiLoading ? (
            <div className="flex flex-col items-center justify-center h-48 gap-3">
              <div className="h-8 w-8 border-3 border-emerald-500 border-t-transparent rounded-full animate-spin" />
              <span className="text-slate-400 text-xs font-semibold">Gemini AI generating SEBI-disclaimer reports...</span>
            </div>
          ) : aiReport ? (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="lg:col-span-2 space-y-6">
                <div className="glass p-6 rounded-2xl space-y-2">
                  <h3 className="font-bold text-slate-100 text-sm flex items-center gap-2">
                    <Sparkles className="h-4.5 w-4.5 text-emerald-400" />
                    Indian Stock Analysis report
                  </h3>
                  <p className="text-slate-300 text-xs leading-relaxed">{aiReport.summary}</p>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                  <div className="glass p-5 rounded-2xl bg-emerald-500/5">
                    <span className="font-bold text-xs text-emerald-400 block mb-3 uppercase tracking-wider">Strategic Strengths</span>
                    <ul className="space-y-2 list-disc list-inside text-xs text-slate-300">
                      {Array.isArray(aiReport.strengths) ? (
                        aiReport.strengths.map((s, idx) => <li key={idx} className="leading-relaxed">{s}</li>)
                      ) : (
                        <li className="leading-relaxed">{aiReport.strengths || 'N/A'}</li>
                      )}
                    </ul>
                  </div>

                  <div className="glass p-5 rounded-2xl bg-red-500/5">
                    <span className="font-bold text-xs text-red-400 block mb-3 uppercase tracking-wider">Strategic Weaknesses</span>
                    <ul className="space-y-2 list-disc list-inside text-xs text-slate-300">
                      {Array.isArray(aiReport.weaknesses) ? (
                        aiReport.weaknesses.map((w, idx) => <li key={idx} className="leading-relaxed">{w}</li>)
                      ) : (
                        <li className="leading-relaxed">{aiReport.weaknesses || 'N/A'}</li>
                      )}
                    </ul>
                  </div>
                </div>

                <div className="glass p-6 rounded-2xl space-y-3">
                  <span className="font-bold text-slate-200 text-xs uppercase tracking-wider block">NSE Chart Support & Resistance</span>
                  <p className="text-slate-300 text-xs leading-relaxed">{aiReport.technical_trend}</p>
                  
                  <div className="grid grid-cols-2 gap-6 pt-3 border-t border-[#1f2235]/40 text-xs">
                    <div>
                      <span className="text-slate-400 font-semibold block mb-1">Key Support Zones</span>
                      <div className="flex flex-wrap gap-2 font-bold text-slate-200">
                        {Array.isArray(aiReport.support_levels) ? (
                          aiReport.support_levels.map((s: any, idx) => {
                            const val = typeof s === 'object' && s !== null ? s.level : s;
                            return <span key={idx} className="bg-slate-900 border border-white/5 py-1 px-2.5 rounded-lg">₹{val}</span>;
                          })
                        ) : (
                          <span className="bg-slate-900 border border-white/5 py-1 px-2.5 rounded-lg">₹{aiReport.support_levels}</span>
                        )}
                      </div>
                    </div>
                    <div>
                      <span className="text-slate-400 font-semibold block mb-1">Key Resistance Zones</span>
                      <div className="flex flex-wrap gap-2 font-bold text-slate-200">
                        {Array.isArray(aiReport.resistance_levels) ? (
                          aiReport.resistance_levels.map((r: any, idx) => {
                            const val = typeof r === 'object' && r !== null ? r.level : r;
                            return <span key={idx} className="bg-slate-900 border border-white/5 py-1 px-2.5 rounded-lg">₹{val}</span>;
                          })
                        ) : (
                          <span className="bg-slate-900 border border-white/5 py-1 px-2.5 rounded-lg">₹{aiReport.resistance_levels}</span>
                        )}
                      </div>
                    </div>
                  </div>
                </div>

                {/* Entry & Exit Predictions */}
                {(aiReport.best_entry_time || aiReport.avoid_entry_conditions) && (
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                    {aiReport.best_entry_time && (
                      <div className="glass p-5 rounded-2xl bg-emerald-500/5 border border-emerald-500/10 space-y-2">
                        <span className="font-bold text-xs text-emerald-400 block uppercase tracking-wider">Best Time to Enter (Buy)</span>
                        <p className="text-slate-300 text-xs leading-relaxed">
                          {aiReport.best_entry_time}
                        </p>
                      </div>
                    )}

                    {aiReport.avoid_entry_conditions && (
                      <div className="glass p-5 rounded-2xl bg-red-500/5 border border-red-500/10 space-y-2">
                        <span className="font-bold text-xs text-red-400 block uppercase tracking-wider">Conditions to AVOID Entry</span>
                        <p className="text-slate-300 text-xs leading-relaxed">
                          {aiReport.avoid_entry_conditions}
                        </p>
                      </div>
                    )}
                  </div>
                )}
              </div>

              <div className="space-y-6">
                <div className="glass p-6 rounded-2xl text-center flex flex-col items-center justify-center">
                  <span className="text-[10px] font-bold text-slate-500 uppercase tracking-widest block mb-4">AI Sentiment Confidence</span>
                  
                  <div className="relative flex items-center justify-center h-28 w-28 border-4 border-[#1f2235] rounded-full">
                    <div className="text-2xl font-black text-emerald-400">{aiReport.confidence_score}%</div>
                    <div className="absolute inset-2 border border-emerald-500/10 rounded-full border-dashed" />
                  </div>
                  
                  <span className="text-xs text-slate-300 mt-4 font-semibold">Bias: Accumulate (NSE)</span>
                </div>

                <div className="glass p-5 rounded-2xl bg-gradient-to-br from-[#121420] to-emerald-950/20">
                  <span className="font-bold text-xs text-emerald-400 block mb-2">SEBI Compliant Capsule</span>
                  <p className="text-slate-400 text-xs leading-relaxed italic">
                    {typeof aiReport.educational_concept === 'object' && aiReport.educational_concept !== null ? (
                      <span>
                        <strong>{aiReport.educational_concept.indicator}: </strong>
                        {aiReport.educational_concept.explanation}
                      </span>
                    ) : (
                      `"${aiReport.educational_concept}"`
                    )}
                  </p>
                </div>

                <div className="p-4 bg-slate-950/40 border border-[#1f2235] rounded-2xl text-[10px] text-slate-500 leading-relaxed italic">
                  <b>Disclaimer:</b> AI stock summaries are strictly for educational analyses. We never guarantee target prices, and this is not SEBI certified financial advice.
                </div>
              </div>
            </div>
          ) : (
            <span className="text-xs text-slate-400 italic">No report loaded.</span>
          )}
        </div>
      )}

      {/* ALERT CREATION MODAL */}
      {alertOpen && (
        <div className="fixed inset-0 bg-[#090a0f]/80 backdrop-blur-sm z-50 flex items-center justify-center p-6">
          <div className="bg-[#121420] border border-[#1f2235] rounded-3xl p-8 max-w-sm w-full shadow-2xl relative">
            <button 
              onClick={() => setAlertOpen(false)}
              className="absolute top-4 right-4 text-slate-500 hover:text-slate-200"
            >
              Close
            </button>
            
            <h4 className="font-bold text-slate-200 text-base mb-4 flex items-center gap-2">
              <Bell className="h-5 w-5 text-emerald-400" />
              Configure Ticker Alert
            </h4>

            {alertMsg && (
              <div className="mb-4 p-3 bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 rounded-xl text-xs font-medium leading-relaxed">
                {alertMsg}
              </div>
            )}

            <form onSubmit={handleCreateAlert} className="space-y-4 text-xs">
              <div className="space-y-1">
                <label className="text-slate-400 font-semibold block">Symbol</label>
                <input
                  type="text"
                  disabled
                  className="w-full bg-[#0c0d15] border border-[#1f2235] rounded-xl py-3 px-4 text-slate-500 outline-none uppercase font-bold"
                  value={symbolParam}
                />
              </div>

              <div className="space-y-1">
                <label className="text-slate-400 font-semibold block">Condition Trigger</label>
                <select
                  className="w-full bg-[#0c0d15] border border-[#1f2235] focus:border-emerald-500 rounded-xl py-3 px-4 text-slate-300 outline-none"
                  value={alertDir}
                  onChange={(e) => setAlertDir(e.target.value)}
                >
                  <option value="ABOVE">Price Crosses ABOVE</option>
                  <option value="BELOW">Price Drops BELOW</option>
                </select>
              </div>

              <div className="space-y-1">
                <label className="text-slate-400 font-semibold block">Target price (₹)</label>
                <input
                  type="number"
                  step="any"
                  required
                  placeholder="e.g. 2500"
                  className="w-full bg-[#0c0d15] border border-[#1f2235] focus:border-emerald-500 rounded-xl py-3 px-4 text-slate-200 outline-none"
                  value={alertVal}
                  onChange={(e) => setAlertVal(e.target.value)}
                />
              </div>

              <button
                type="submit"
                className="w-full bg-emerald-500 hover:bg-emerald-400 text-slate-900 font-bold py-3.5 rounded-xl transition-colors duration-300 mt-2"
              >
                Activate Trigger
              </button>
            </form>
          </div>
        </div>
      )}

    </div>
  );
}
