import React from 'react';
import { Sliders, X, Check } from 'lucide-react';

export interface IndicatorConfig {
  ema20: boolean;
  ema50: boolean;
  ema200: boolean;
  sma20: boolean;
  sma50: boolean;
  vwap: boolean;
  macd: boolean;
  rsi: boolean;
  stochRsi: boolean;
  bollinger: boolean;
  keltner: boolean;
  supertrend: boolean;
  ichimoku: boolean;
  psar: boolean;
  adx: boolean;
  obv: boolean;
  pivotPoints: boolean;
}

interface IndicatorModalProps {
  isOpen: boolean;
  onClose: () => void;
  config: IndicatorConfig;
  onChangeConfig: (newConfig: IndicatorConfig) => void;
}

export default function IndicatorConfigModal({ isOpen, onClose, config, onChangeConfig }: IndicatorModalProps) {
  if (!isOpen) return null;

  const toggleIndicator = (key: keyof IndicatorConfig) => {
    onChangeConfig({
      ...config,
      [key]: !config[key]
    });
  };

  const indicatorList: { key: keyof IndicatorConfig; name: string; category: string; description: string }[] = [
    { key: 'ema20', name: 'EMA 20', category: 'Moving Averages', description: 'Exponential Moving Average 20' },
    { key: 'ema50', name: 'EMA 50', category: 'Moving Averages', description: 'Exponential Moving Average 50' },
    { key: 'ema200', name: 'EMA 200', category: 'Moving Averages', description: 'Exponential Moving Average 200 (Long term)' },
    { key: 'sma20', name: 'SMA 20', category: 'Moving Averages', description: 'Simple Moving Average 20' },
    { key: 'sma50', name: 'SMA 50', category: 'Moving Averages', description: 'Simple Moving Average 50' },
    { key: 'vwap', name: 'VWAP', category: 'Volume', description: 'Volume Weighted Average Price' },
    { key: 'bollinger', name: 'Bollinger Bands', category: 'Volatility', description: '20-Period 2-Std Dev Upper/Lower Bands' },
    { key: 'keltner', name: 'Keltner Channels', category: 'Volatility', description: 'EMA 20 & ATR Multiplier Channels' },
    { key: 'supertrend', name: 'Supertrend', category: 'Trend', description: '7-Period 3-ATR Trend Line Overlay' },
    { key: 'ichimoku', name: 'Ichimoku Cloud', category: 'Trend', description: 'Tenkan, Kijun & Senkou Span Cloud' },
    { key: 'psar', name: 'Parabolic SAR', category: 'Trend', description: 'Stop & Reverse Dots' },
    { key: 'pivotPoints', name: 'Pivot Points', category: 'Support/Resistance', description: 'Floor Trader Support & Resistance Levels' },
    { key: 'macd', name: 'MACD (12, 26, 9)', category: 'Momentum Oscillators', description: 'Moving Average Convergence Divergence' },
    { key: 'rsi', name: 'RSI 14', category: 'Momentum Oscillators', description: 'Relative Strength Index (30/70 thresholds)' },
    { key: 'stochRsi', name: 'Stochastic RSI', category: 'Momentum Oscillators', description: 'Stochastic Oscillator applied to RSI' },
    { key: 'adx', name: 'ADX (Trend Strength)', category: 'Trend', description: 'Average Directional Index' },
    { key: 'obv', name: 'On-Balance Volume (OBV)', category: 'Volume', description: 'Cumulative Volume Flow Oscillator' },
  ];

  return (
    <div className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm flex items-center justify-center z-50 p-4">
      <div className="bg-slate-900 border border-slate-800 rounded-2xl w-full max-w-xl shadow-2xl overflow-hidden flex flex-col max-h-[85vh]">
        
        {/* Modal Header */}
        <div className="p-4 border-b border-slate-800 flex items-center justify-between bg-slate-950">
          <div className="flex items-center gap-2">
            <Sliders className="w-5 h-5 text-violet-400" />
            <h3 className="font-extrabold text-slate-100 text-base">Technical Indicators Library</h3>
          </div>
          <button onClick={onClose} className="p-1.5 text-slate-400 hover:text-slate-200 rounded-lg hover:bg-slate-800">
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* Modal Body / Indicator Checkboxes */}
        <div className="p-4 overflow-y-auto space-y-2 divide-y divide-slate-800/60">
          {indicatorList.map((item) => {
            const isActive = config[item.key];
            return (
              <div 
                key={item.key}
                onClick={() => toggleIndicator(item.key)}
                className={`pt-2.5 flex items-center justify-between cursor-pointer group p-2 rounded-xl transition-colors ${
                  isActive ? 'bg-violet-600/10' : 'hover:bg-slate-800/40'
                }`}
              >
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-slate-200 text-sm">{item.name}</span>
                    <span className="text-[10px] text-slate-400 bg-slate-950 px-2 py-0.5 rounded border border-slate-800">
                      {item.category}
                    </span>
                  </div>
                  <p className="text-xs text-slate-400 mt-0.5">{item.description}</p>
                </div>

                <div className={`w-6 h-6 rounded-lg border flex items-center justify-center transition-colors ${
                  isActive ? 'bg-violet-600 border-violet-500 text-white' : 'border-slate-700 bg-slate-950'
                }`}>
                  {isActive && <Check className="w-4 h-4" />}
                </div>
              </div>
            );
          })}
        </div>

        {/* Modal Footer */}
        <div className="p-4 border-t border-slate-800 bg-slate-950 flex justify-end">
          <button
            onClick={onClose}
            className="px-6 py-2.5 bg-violet-600 hover:bg-violet-500 text-white font-bold text-xs rounded-xl shadow-lg shadow-violet-600/20"
          >
            Apply Indicators
          </button>
        </div>

      </div>
    </div>
  );
}
