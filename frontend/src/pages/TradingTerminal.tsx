import React, { useState, useEffect } from 'react';
import { useParams, useNavigate, useSearchParams } from 'react-router-dom';
import api from '../services/api';

// Components
import DrawingToolbar from '../components/terminal/DrawingToolbar';
import type { DrawingToolType } from '../components/terminal/DrawingToolbar';
import ChartCanvas from '../components/terminal/ChartCanvas';
import type { ChartType } from '../components/terminal/ChartCanvas';
import OrderBookPanel from '../components/terminal/OrderBookPanel';
import CorporateActionsPanel from '../components/terminal/CorporateActionsPanel';
import AIInsightsPanel from '../components/terminal/AIInsightsPanel';
import WatchlistPortfolioWidget from '../components/terminal/WatchlistPortfolioWidget';
import IndicatorConfigModal from '../components/terminal/IndicatorConfigModal';
import type { IndicatorConfig } from '../components/terminal/IndicatorConfigModal';
import TerminalAlertModal from '../components/terminal/TerminalAlertModal';
import TerminalBacktestPanel from '../components/terminal/TerminalBacktestPanel';

import { 
  BarChart2, 
  Layers, 
  Sliders, 
  Maximize2, 
  Moon, 
  Sun, 
  Camera, 
  Play, 
  Bell, 
  Briefcase, 
  Cpu, 
  Calendar, 
  FileText, 
  Grid,
  RefreshCw,
  Search
} from 'lucide-react';

export default function TradingTerminal() {
  const { symbol: routeSymbol } = useParams<{ symbol: string }>();
  const [searchParams] = useSearchParams();
  const querySymbol = searchParams.get('symbol');
  const navigate = useNavigate();
  
  const currentSymbol = (routeSymbol || querySymbol || 'RELIANCE').toUpperCase().trim();

  // Terminal Data State
  const [details, setDetails] = useState<any | null>(null);
  const [chartData, setChartData] = useState<any[]>([]);
  const [loading, setLoading] = useState<boolean>(true);
  const [activeTab, setActiveTab] = useState<'depth' | 'ai' | 'corporate' | 'news' | 'portfolio' | 'backtest'>('depth');

  // Chart Preferences State
  const [chartType, setChartType] = useState<ChartType>('candlestick');
  const [interval, setIntervalVal] = useState<string>('1d');
  const [theme, setTheme] = useState<'dark' | 'light'>('dark');
  const [gridEnabled, setGridEnabled] = useState<boolean>(true);
  const [scaleType, setScaleType] = useState<'regular' | 'log' | 'percentage'>('regular');
  const [layoutGrid, setLayoutGrid] = useState<'1x1' | '1x2' | '2x2'>('1x1');

  // Drawing Tools State
  const [activeDrawingTool, setActiveDrawingTool] = useState<DrawingToolType>('select');
  const [drawingsHistory, setDrawingsHistory] = useState<any[]>([]);
  const [redoStack, setRedoStack] = useState<any[]>([]);

  // Modals State
  const [isIndicatorModalOpen, setIsIndicatorModalOpen] = useState<boolean>(false);
  const [isAlertModalOpen, setIsAlertModalOpen] = useState<boolean>(false);
  const [searchSymbolInput, setSearchSymbolInput] = useState<string>('');

  // Technical Indicators Configuration
  const [indicatorConfig, setIndicatorConfig] = useState<IndicatorConfig>({
    ema20: true,
    ema50: true,
    ema200: true,
    sma20: false,
    sma50: false,
    vwap: true,
    macd: false,
    rsi: false,
    stochRsi: false,
    bollinger: false,
    keltner: false,
    supertrend: true,
    ichimoku: false,
    psar: false,
    adx: false,
    obv: false,
    pivotPoints: false
  });

  // Fetch Terminal aggregated data
  const fetchTerminalData = async () => {
    try {
      setLoading(true);
      const periodMap: Record<string, string> = {
        '1m': '1d', '3m': '1d', '5m': '5d', '10m': '5d', '15m': '5d', '30m': '1mo',
        '45m': '1mo', '1h': '1mo', '2h': '3mo', '4h': '6mo', '1d': '1mo', '1wk': '1y',
        '1mo': '5y'
      };
      const periodVal = periodMap[interval] || '1mo';

      const [detailsRes, chartRes, drawingsRes] = await Promise.all([
        api.get(`/terminal/details/${currentSymbol}`),
        api.get(`/stocks/${currentSymbol}/chart?period=${periodVal}&interval=${interval}`),
        api.get(`/terminal/drawings/${currentSymbol}`)
      ]);
      
      setDetails(detailsRes.data);
      setChartData(chartRes.data || []);
      setDrawingsHistory(drawingsRes.data?.drawings || []);
    } catch (err) {
      console.error("Terminal data fetch error", err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchTerminalData();
  }, [currentSymbol, interval]);

  // Drawing Toolbar Actions
  const handleAddDrawing = (drawing: any) => {
    setDrawingsHistory(prev => [...prev, drawing]);
    setRedoStack([]);
  };

  const handleUndo = () => {
    if (drawingsHistory.length === 0) return;
    const last = drawingsHistory[drawingsHistory.length - 1];
    setDrawingsHistory(prev => prev.slice(0, prev.length - 1));
    setRedoStack(prev => [...prev, last]);
  };

  const handleRedo = () => {
    if (redoStack.length === 0) return;
    const last = redoStack[redoStack.length - 1];
    setRedoStack(prev => prev.slice(0, prev.length - 1));
    setDrawingsHistory(prev => [...prev, last]);
  };

  const handleClearAllDrawings = () => {
    setDrawingsHistory([]);
    setRedoStack([]);
  };

  const handleSaveDrawings = async () => {
    try {
      await api.post(`/terminal/drawings/${currentSymbol}`, {
        layout_name: 'default',
        drawings: drawingsHistory
      });
      alert(`Successfully saved ${drawingsHistory.length} chart drawings to local database!`);
    } catch (err) {
      console.error("Save drawings error", err);
    }
  };

  const handleSymbolSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchSymbolInput.strip()) return;
    navigate(`/stocks/${searchSymbolInput.toUpperCase().strip()}`);
    setSearchSymbolInput('');
  };

  if (loading || !details) {
    return (
      <div className="flex flex-col items-center justify-center h-[75vh] gap-4">
        <div className="h-12 w-12 border-4 border-violet-500 border-t-transparent rounded-full animate-spin" />
        <span className="text-slate-400 text-sm font-semibold tracking-wide">
          Initializing Database-First Trading Terminal ({currentSymbol})...
        </span>
      </div>
    );
  }

  const isUp = details.change >= 0;

  return (
    <div className="space-y-4 font-sans text-slate-100 pb-12">
      
      {/* Top Header Ticker Bar & Search */}
      <div className="bg-slate-900/90 backdrop-blur-md border border-slate-800 rounded-2xl p-4 flex flex-col md:flex-row justify-between items-start md:items-center gap-4 shadow-xl">
        <div className="flex flex-wrap items-center gap-4">
          
          <form onSubmit={handleSymbolSearch} className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-500" />
            <input
              type="text"
              placeholder="Search symbol (e.g. INFY)..."
              value={searchSymbolInput}
              onChange={(e) => setSearchSymbolInput(e.target.value)}
              className="bg-slate-950 border border-slate-800 rounded-xl py-2 pl-9 pr-3 text-xs text-slate-100 placeholder-slate-500 focus:outline-none focus:border-violet-500 w-44"
            />
          </form>

          <div>
            <div className="flex items-center gap-2">
              <span className="text-xl font-black">{details.symbol}</span>
              <span className="text-[10px] bg-slate-950 px-2 py-0.5 rounded border border-slate-800 text-slate-400 font-semibold">
                {details.exchange} • {details.sector}
              </span>
              <span className="px-2 py-0.5 bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-[10px] font-bold rounded-full flex items-center gap-1">
                <span className="w-1.5 h-1.5 bg-emerald-400 rounded-full animate-pulse" />
                Trading Terminal Active
              </span>
            </div>
            <p className="text-xs text-slate-400 font-medium">{details.name}</p>
          </div>

        </div>

        {/* Live Price Stats */}
        <div className="flex items-center gap-6 text-xs font-mono">
          <div>
            <span className="text-[10px] text-slate-500 font-bold block uppercase">LTP</span>
            <span className="text-lg font-extrabold text-slate-100">₹{details.price.toFixed(2)}</span>
            <span className={`text-[10px] font-bold block ${isUp ? 'text-emerald-400' : 'text-red-400'}`}>
              {isUp ? '+' : ''}{details.change.toFixed(2)} ({isUp ? '+' : ''}{details.change_percent.toFixed(2)}%)
            </span>
          </div>

          <div className="hidden sm:block">
            <span className="text-[10px] text-slate-500 font-bold block uppercase">High / Low</span>
            <span className="text-slate-300 font-semibold">₹{details.high.toFixed(2)} / ₹{details.low.toFixed(2)}</span>
          </div>

          <div className="hidden md:block">
            <span className="text-[10px] text-slate-500 font-bold block uppercase">Volume</span>
            <span className="text-slate-300 font-semibold">{details.volume.toLocaleString()}</span>
          </div>
        </div>
      </div>

      {/* Terminal Main Header Control Bar */}
      <div className="bg-slate-900/90 border border-slate-800 rounded-xl p-2.5 flex flex-wrap items-center justify-between gap-3 shadow-lg text-xs">
        
        {/* Intervals */}
        <div className="flex items-center gap-1 bg-slate-950 p-1 rounded-lg border border-slate-800 overflow-x-auto">
          {['1m', '5m', '15m', '1h', '4h', '1d', '1wk', '1mo'].map((tf) => (
            <button
              key={tf}
              onClick={() => setIntervalVal(tf)}
              className={`px-2.5 py-1 rounded font-bold text-[11px] uppercase transition-colors ${
                interval === tf ? 'bg-violet-600 text-white shadow' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              {tf}
            </button>
          ))}
        </div>

        {/* Chart Types */}
        <div className="flex items-center gap-1.5">
          <label className="text-slate-400 font-semibold text-[11px]">Chart Type:</label>
          <select
            value={chartType}
            onChange={(e) => setChartType(e.target.value as ChartType)}
            className="bg-slate-950 border border-slate-800 rounded-lg py-1 px-2.5 text-xs text-slate-200 font-medium focus:outline-none focus:border-violet-500"
          >
            <option value="candlestick">Candlestick</option>
            <option value="line">Line</option>
            <option value="area">Area</option>
            <option value="baseline">Baseline</option>
            <option value="hollow">Hollow Candles</option>
            <option value="bars">Bars</option>
          </select>
        </div>

        {/* Toolbar Tools */}
        <div className="flex items-center gap-2">
          
          <button
            onClick={() => setIsIndicatorModalOpen(true)}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-violet-600/20 hover:bg-violet-600/30 text-violet-300 border border-violet-500/30 rounded-lg font-bold transition-all"
          >
            <Sliders className="w-3.5 h-3.5" /> Indicators Library
          </button>

          <button
            onClick={() => setIsAlertModalOpen(true)}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-amber-500/20 hover:bg-amber-500/30 text-amber-300 border border-amber-500/30 rounded-lg font-bold transition-all"
          >
            <Bell className="w-3.5 h-3.5" /> Create Alert
          </button>

          {/* Scale Type */}
          <button
            onClick={() => setScaleType(prev => prev === 'regular' ? 'log' : prev === 'log' ? 'percentage' : 'regular')}
            className="px-2.5 py-1.5 bg-slate-950 border border-slate-800 hover:bg-slate-800 text-slate-300 font-bold rounded-lg uppercase text-[10px]"
            title="Toggle Regular / Logarithmic / Percentage Scale"
          >
            Scale: {scaleType}
          </button>

          {/* Grid Layout (1x1, 1x2, 2x2) */}
          <div className="flex items-center gap-1 bg-slate-950 p-1 rounded-lg border border-slate-800">
            <button
              onClick={() => setLayoutGrid('1x1')}
              className={`p-1 rounded ${layoutGrid === '1x1' ? 'bg-violet-600 text-white' : 'text-slate-400'}`}
              title="1 Chart"
            >
              <Grid className="w-3.5 h-3.5" />
            </button>
            <button
              onClick={() => setLayoutGrid('1x2')}
              className={`p-1 rounded ${layoutGrid === '1x2' ? 'bg-violet-600 text-white' : 'text-slate-400'}`}
              title="2 Synced Charts Grid"
            >
              <Maximize2 className="w-3.5 h-3.5" />
            </button>
          </div>

          <button
            onClick={() => setTheme(prev => prev === 'dark' ? 'light' : 'dark')}
            className="p-2 bg-slate-950 border border-slate-800 hover:bg-slate-800 rounded-lg text-slate-300"
            title="Toggle Dark / Light Mode"
          >
            {theme === 'dark' ? <Moon className="w-3.5 h-3.5 text-amber-400" /> : <Sun className="w-3.5 h-3.5 text-amber-500" />}
          </button>

        </div>

      </div>

      {/* Main Terminal Workspace Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-start">
        
        {/* Left Drawing Toolbar */}
        <div className="lg:col-span-1 hidden sm:flex flex-col items-center">
          <DrawingToolbar
            activeTool={activeDrawingTool}
            setActiveTool={setActiveDrawingTool}
            onUndo={handleUndo}
            onRedo={handleRedo}
            onClearAll={handleClearAllDrawings}
            onSaveDrawings={handleSaveDrawings}
            savedCount={drawingsHistory.length}
          />
        </div>

        {/* Center Main Chart Area (Single or 2-Grid Layout) */}
        <div className="lg:col-span-8 space-y-4">
          <div className={`grid gap-4 ${layoutGrid === '1x2' ? 'grid-cols-1 md:grid-cols-2' : 'grid-cols-1'}`}>
            
            <ChartCanvas
              symbol={currentSymbol}
              chartData={chartData}
              chartType={chartType}
              interval={interval}
              indicatorConfig={indicatorConfig}
              activeDrawingTool={activeDrawingTool}
              theme={theme}
              gridEnabled={gridEnabled}
              scaleType={scaleType}
              drawings={drawingsHistory}
              onAddDrawing={handleAddDrawing}
            />

            {layoutGrid === '1x2' && (
              <ChartCanvas
                symbol={currentSymbol}
                chartData={chartData}
                chartType="line"
                interval={interval}
                indicatorConfig={{ ...indicatorConfig, rsi: true }}
                activeDrawingTool="select"
                theme={theme}
                gridEnabled={gridEnabled}
                scaleType={scaleType}
                drawings={[]}
                onAddDrawing={() => {}}
              />
            )}

          </div>
        </div>

        {/* Right Sidebar Interactive Panels */}
        <div className="lg:col-span-3 space-y-4">
          
          {/* Panel Selector Tabs */}
          <div className="bg-slate-900 border border-slate-800 rounded-xl p-1 flex items-center gap-1 overflow-x-auto text-[11px]">
            <button
              onClick={() => setActiveTab('depth')}
              className={`flex-1 py-1.5 px-2 rounded-lg font-bold transition-all ${
                activeTab === 'depth' ? 'bg-violet-600 text-white' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Depth
            </button>
            <button
              onClick={() => setActiveTab('ai')}
              className={`flex-1 py-1.5 px-2 rounded-lg font-bold transition-all ${
                activeTab === 'ai' ? 'bg-violet-600 text-white' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              AI Signals
            </button>
            <button
              onClick={() => setActiveTab('corporate')}
              className={`flex-1 py-1.5 px-2 rounded-lg font-bold transition-all ${
                activeTab === 'corporate' ? 'bg-violet-600 text-white' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Actions
            </button>
            <button
              onClick={() => setActiveTab('backtest')}
              className={`flex-1 py-1.5 px-2 rounded-lg font-bold transition-all ${
                activeTab === 'backtest' ? 'bg-violet-600 text-white' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              Backtest
            </button>
          </div>

          {/* Active Tab Panel Container */}
          <div className="bg-slate-900/90 border border-slate-800 rounded-2xl p-4 shadow-xl">
            {activeTab === 'depth' && (
              <OrderBookPanel
                bids={details.market_depth?.bids || []}
                asks={details.market_depth?.asks || []}
                totalBuyQty={details.market_depth?.total_buy_qty || 0}
                totalSellQty={details.market_depth?.total_sell_qty || 0}
                upperCircuit={details.market_depth?.upper_circuit || details.price * 1.1}
                lowerCircuit={details.market_depth?.lower_circuit || details.price * 0.9}
                deliveryPct={details.market_depth?.delivery_pct || 55}
                turnoverCr={details.market_depth?.turnover_cr || 120}
                avgPrice={details.market_depth?.avg_price || details.price}
                tradesCount={details.market_depth?.trades_count || 25000}
              />
            )}

            {activeTab === 'ai' && (
              <AIInsightsPanel aiInsights={details.ai_insights} />
            )}

            {activeTab === 'corporate' && (
              <CorporateActionsPanel actions={details.corporate_actions || []} />
            )}

            {activeTab === 'backtest' && (
              <TerminalBacktestPanel symbol={currentSymbol} />
            )}
          </div>

          {/* Watchlist & User Portfolio Holding Integration */}
          <WatchlistPortfolioWidget
            symbol={currentSymbol}
            portfolioPosition={details.portfolio_position}
          />

        </div>

      </div>

      {/* Modals */}
      <IndicatorConfigModal
        isOpen={isIndicatorModalOpen}
        onClose={() => setIsIndicatorModalOpen(false)}
        config={indicatorConfig}
        onChangeConfig={setIndicatorConfig}
      />

      <TerminalAlertModal
        isOpen={isAlertModalOpen}
        onClose={() => setIsAlertModalOpen(false)}
        symbol={currentSymbol}
        currentPrice={details.price}
      />

    </div>
  );
}
