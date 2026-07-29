import React, { useState } from 'react';
import { Bell, X, Check } from 'lucide-react';
import api from '../../services/api';

interface AlertModalProps {
  isOpen: boolean;
  onClose: () => void;
  symbol: str;
  currentPrice: number;
}

export default function TerminalAlertModal({ isOpen, onClose, symbol, currentPrice }: AlertModalProps) {
  const [alertType, setAlertType] = useState<string>('PRICE_ABOVE');
  const [targetValue, setTargetValue] = useState<string>(currentPrice ? (currentPrice * 1.02).toFixed(2) : '1000');
  const [loading, setLoading] = useState<boolean>(false);
  const [success, setSuccess] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      await api.post('/alerts', {
        stock_symbol: symbol,
        alert_type: alertType,
        condition: alertType.includes('ABOVE') ? 'ABOVE' : 'BELOW',
        target_value: parseFloat(targetValue)
      });
      setSuccess(true);
      setTimeout(() => {
        setSuccess(false);
        onClose();
      }, 1200);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to set alert.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 bg-slate-950/80 backdrop-blur-sm flex items-center justify-center z-50 p-4 font-sans text-xs">
      <div className="bg-slate-900 border border-slate-800 rounded-2xl w-full max-w-md shadow-2xl overflow-hidden">
        
        <div className="p-4 border-b border-slate-800 flex items-center justify-between bg-slate-950">
          <div className="flex items-center gap-2">
            <Bell className="w-5 h-5 text-amber-400" />
            <h3 className="font-extrabold text-slate-100 text-sm">Create Price & Indicator Alert ({symbol})</h3>
          </div>
          <button onClick={onClose} className="p-1 text-slate-400 hover:text-slate-200">
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-4 space-y-4">
          {success && (
            <div className="p-3 bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 rounded-xl font-bold flex items-center gap-2">
              <Check className="w-4 h-4" /> Alert configured successfully!
            </div>
          )}

          {error && (
            <div className="p-3 bg-red-500/10 border border-red-500/30 text-red-400 rounded-xl">
              {error}
            </div>
          )}

          <div>
            <label className="block text-slate-400 font-semibold mb-1">Trigger Condition</label>
            <select
              value={alertType}
              onChange={(e) => setAlertType(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded-xl p-2.5 text-slate-100 focus:outline-none focus:border-amber-500"
            >
              <option value="PRICE_ABOVE">Price Rises Above (₹)</option>
              <option value="PRICE_BELOW">Price Falls Below (₹)</option>
              <option value="EMA_CROSS">EMA 50 / 200 Golden Cross</option>
              <option value="RSI_ABOVE">RSI Overbought (&gt; 70)</option>
              <option value="RSI_BELOW">RSI Oversold (&lt; 30)</option>
              <option value="MACD_CROSS">MACD Bullish Signal Crossover</option>
              <option value="VOLUME_SPIKE">Volume Spike (&gt; 2x Avg)</option>
              <option value="HIGH_52WEEK">52-Week High Breakout</option>
              <option value="LOW_52WEEK">52-Week Low Breakdown</option>
            </select>
          </div>

          <div>
            <label className="block text-slate-400 font-semibold mb-1">Target Price / Threshold</label>
            <input
              type="number"
              step="0.05"
              value={targetValue}
              onChange={(e) => setTargetValue(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded-xl p-2.5 text-slate-100 font-mono focus:outline-none focus:border-amber-500"
              required
            />
            <span className="text-[10px] text-slate-500 mt-1 block">Current Price: ₹{currentPrice?.toFixed(2)}</span>
          </div>

          <div className="pt-2 flex justify-end gap-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 bg-slate-800 hover:bg-slate-700 text-slate-300 rounded-xl font-semibold"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              className="px-5 py-2 bg-amber-500 hover:bg-amber-400 text-slate-950 rounded-xl font-bold shadow-lg shadow-amber-500/20"
            >
              {loading ? 'Configuring...' : 'Set Alert'}
            </button>
          </div>

        </form>

      </div>
    </div>
  );
}
