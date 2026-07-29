import React, { useState, useEffect } from 'react';
import api from '../services/api';
import { 
  Bell, 
  Trash2, 
  RefreshCw, 
  Play, 
  Check, 
  Plus,
  Clock,
  Volume2,
  TrendingUp,
  Sliders,
  DollarSign
} from 'lucide-react';

interface ActiveAlert {
  id: number;
  stock_symbol: string;
  alert_type: string;
  condition: string;
  target_value: number;
  is_active: boolean;
  is_triggered: boolean;
  created_at: string;
}

interface AlertLog {
  id: number;
  timestamp: string;
  details: string;
}

const ALERT_TYPES = [
  { group: 'Price & Change', items: [
    { value: 'TARGET_PRICE_ABOVE', name: 'Target Price Above' },
    { value: 'TARGET_PRICE_BELOW', name: 'Target Price Below' },
    { value: 'PERCENTAGE_GAIN', name: 'Daily Change Gain %' },
    { value: 'PERCENTAGE_LOSS', name: 'Daily Change Loss %' },
    { value: '52W_HIGH', name: '52 Week High' },
    { value: '52W_LOW', name: '52 Week Low' }
  ]},
  { group: 'Technical Indicators', items: [
    { value: 'RSI_ABOVE', name: 'RSI Above' },
    { value: 'RSI_BELOW', name: 'RSI Below' },
    { value: 'MACD_CROSSOVER', name: 'MACD Crossover' },
    { value: 'EMA_CROSSOVER', name: 'EMA Crossover' },
    { value: 'SMA_CROSSOVER', name: 'SMA Crossover' },
    { value: 'SUPERTREND', name: 'Supertrend Boundary' },
    { value: 'VOLUME_SPIKE', name: 'Volume Spike' },
    { value: 'SUPPORT_BREAK', name: 'Support Break' },
    { value: 'RESISTANCE_BREAK', name: 'Resistance Break' }
  ]},
  { group: 'Portfolio Monitoring', items: [
    { value: 'PORTFOLIO_TARGET', name: 'Portfolio Value Target' },
    { value: 'PORTFOLIO_GAIN', name: 'Portfolio Gain %' },
    { value: 'PORTFOLIO_LOSS', name: 'Portfolio Loss %' },
    { value: 'PORTFOLIO_MOVEMENT', name: 'Large Daily Movement' },
    { value: 'PORTFOLIO_ALLOCATION', name: 'Asset Allocation Change' }
  ]}
];

export default function Alerts() {
  const [activeAlerts, setActiveAlerts] = useState<ActiveAlert[]>([]);
  const [logEntries, setLogEntries] = useState<AlertLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);

  // Form states
  const [symbol, setSymbol] = useState('');
  const [alertType, setAlertType] = useState('TARGET_PRICE_ABOVE');
  const [targetVal, setTargetVal] = useState('');
  const [direction, setDirection] = useState('ABOVE');

  const fetchAlertsData = async () => {
    try {
      const activeRes = await api.get('/alerts');
      setActiveAlerts(activeRes.data);
      
      const historyRes = await api.get('/alerts/history');
      setLogEntries(historyRes.data);
      
      setLoading(false);
    } catch (err) {
      console.error(err);
      setError("Failed to fetch alerts system state.");
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchAlertsData();
  }, []);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!symbol) return;
    
    // Some alerts like 52W High/Low or MACD crossover might not require a target value input
    const parsedTarget = targetVal ? parseFloat(targetVal) : 0.0;
    
    try {
      await api.post('/alerts', {
        stock_symbol: symbol.toUpperCase().trim(),
        alert_type: alertType,
        condition: direction,
        target_value: parsedTarget
      });
      
      setSymbol('');
      setTargetVal('');
      setSuccess("Alert monitor rule activated!");
      fetchAlertsData();
      setTimeout(() => setSuccess(null), 3000);
    } catch (err) {
      setError("Failed to configure alert trigger.");
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await api.delete(`/alerts/${id}`);
      fetchAlertsData();
      setSuccess("Alert monitor deleted.");
      setTimeout(() => setSuccess(null), 3000);
    } catch (err) {
      setError("Failed to delete alert.");
    }
  };

  const handleScan = async () => {
    try {
      setLoading(true);
      const res = await api.post('/alerts/trigger-scan');
      setSuccess(res.data.message);
      fetchAlertsData();
      setTimeout(() => setSuccess(null), 3000);
    } catch (err) {
      setError("Alert scan trigger failed.");
      setLoading(false);
    }
  };

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center h-[60vh] gap-4">
        <div className="h-10 w-10 border-4 border-emerald-500 border-t-transparent rounded-full animate-spin" />
        <span className="text-slate-400 text-sm">Evaluating active stock indicators triggers...</span>
      </div>
    );
  }

  // Pre-fill inputs on alert type change
  const handleAlertTypeChange = (val: string) => {
    setAlertType(val);
    if (val.startsWith('PORTFOLIO_')) {
      setSymbol('PORTFOLIO');
    } else if (val === '52W_HIGH' || val === '52W_LOW') {
      setTargetVal('0');
    }
  };

  return (
    <div className="space-y-6 font-sans">
      
      {/* Alert Banner Notifications */}
      {error && (
        <div className="p-4 bg-red-500/10 border border-red-500/20 text-red-400 rounded-xl text-xs font-semibold">
          {error}
        </div>
      )}
      {success && (
        <div className="p-4 bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 rounded-xl text-xs font-semibold flex items-center gap-2">
          <Check className="h-4 w-4" />
          {success}
        </div>
      )}

      {/* Grid: Create Form and Active Alert list */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        
        {/* Creator panel */}
        <div className="glass p-6 rounded-2xl h-fit border border-[#1f2235] bg-[#121420]">
          <div className="flex items-center gap-2 text-emerald-400 mb-4 border-b border-[#1f2235]/40 pb-3">
            <Plus className="h-5 w-5" />
            <h3 className="font-bold text-slate-200">Configure Trigger Rule</h3>
          </div>

          <form onSubmit={handleCreate} className="space-y-4 text-xs text-left">
            <div className="space-y-1.5">
              <label className="text-slate-400 font-semibold block">Symbol / Asset Type</label>
              <input
                type="text"
                required
                className="w-full bg-[#0c0d15] border border-[#1f2235] focus:border-emerald-500 rounded-xl py-3 px-4 text-slate-200 outline-none uppercase font-bold"
                placeholder="e.g. RELIANCE, NIFTY, PORTFOLIO"
                value={symbol}
                onChange={(e) => setSymbol(e.target.value)}
              />
              <span className="text-[10px] text-slate-500 block leading-normal">
                Use index names (<strong>NIFTY</strong>, <strong>SENSEX</strong>) or <strong>PORTFOLIO</strong> for overall status triggers.
              </span>
            </div>

            <div className="space-y-1.5">
              <label className="text-slate-400 font-semibold block">Condition Type</label>
              <select
                className="w-full bg-[#0c0d15] border border-[#1f2235] focus:border-emerald-500 rounded-xl py-3 px-4 text-slate-300 outline-none"
                value={alertType}
                onChange={(e) => handleAlertTypeChange(e.target.value)}
              >
                {ALERT_TYPES.map(g => (
                  <optgroup label={g.group} key={g.group}>
                    {g.items.map(item => (
                      <option value={item.value} key={item.value}>{item.name}</option>
                    ))}
                  </optgroup>
                ))}
              </select>
            </div>

            <div className="space-y-1.5">
              <label className="text-slate-400 font-semibold block">Direction Indicator</label>
              <select
                className="w-full bg-[#0c0d15] border border-[#1f2235] focus:border-emerald-500 rounded-xl py-3 px-4 text-slate-300 outline-none"
                value={direction}
                onChange={(e) => setDirection(e.target.value)}
              >
                <option value="ABOVE">Crosses ABOVE / Target Reached</option>
                <option value="BELOW">Drops BELOW / Threshold Breached</option>
                <option value="CROSSOVER">Crossover (Bullish/Bearish)</option>
              </select>
            </div>

            <div className="space-y-1.5">
              <label className="text-slate-400 font-semibold block">Target Threshold Value</label>
              <input
                type="number"
                step="any"
                required
                placeholder="e.g. 2500.00 or 5.0"
                className="w-full bg-[#0c0d15] border border-[#1f2235] focus:border-emerald-500 rounded-xl py-3 px-4 text-slate-200 outline-none"
                value={targetVal}
                onChange={(e) => setTargetVal(e.target.value)}
              />
            </div>

            <button
              type="submit"
              className="w-full bg-emerald-500 hover:bg-emerald-400 text-slate-900 font-bold py-3.5 rounded-xl transition-all duration-300 mt-2 shadow-lg shadow-emerald-500/10"
            >
              Activate Trigger Rule
            </button>
          </form>
        </div>

        {/* Active triggers list */}
        <div className="xl:col-span-2 glass rounded-2xl overflow-hidden flex flex-col justify-between border border-[#1f2235] bg-[#121420]">
          <div>
            <div className="p-5 border-b border-[#1f2235] bg-[#0c0d15]/40 flex justify-between items-center text-xs">
              <span className="font-bold text-slate-200 flex items-center gap-2">
                <Bell className="h-4.5 w-4.5 text-emerald-400 animate-pulse" />
                Active Alert Monitors
              </span>
              
              {/* Scan runner */}
              <button
                onClick={handleScan}
                className="bg-[#1f2235] hover:bg-[#2e334e] hover:text-emerald-400 text-slate-300 font-bold py-1.5 px-3 rounded-lg flex items-center gap-1.5 transition-colors"
                title="Run manual alerts scan"
              >
                <Play className="h-3 w-3 fill-slate-300 hover:fill-emerald-400" />
                Scan Indicators
              </button>
            </div>

            {activeAlerts.length === 0 ? (
              <div className="p-12 text-center text-slate-400 text-xs">
                No active price or technical alert indicators configured. Load rules via side dashboard.
              </div>
            ) : (
              <div className="overflow-x-auto text-xs">
                <table className="w-full text-left border-collapse">
                  <thead>
                    <tr className="border-b border-[#1f2235] text-slate-400 uppercase text-[10px] tracking-wider bg-[#0c0d15]/10">
                      <th className="p-4 pl-6">Asset</th>
                      <th className="p-4">Condition</th>
                      <th className="p-4 text-right">Target Value</th>
                      <th className="p-4 text-center">Status</th>
                      <th className="p-4 text-center">Cancel</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#1f2235]/40">
                    {activeAlerts.map((a) => (
                      <tr key={a.id} className="hover:bg-[#121420]/30 transition-colors">
                        <td className="p-4 pl-6 font-bold text-slate-200">{a.stock_symbol}</td>
                        <td className="p-4 text-slate-400 font-medium">
                          {a.alert_type.replace(/_/g, ' ')} ({a.condition})
                        </td>
                        <td className="p-4 text-right text-slate-200 font-bold">
                          {a.target_value}
                        </td>
                        <td className="p-4 text-center">
                          <span className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                            a.is_triggered 
                              ? 'bg-red-500/15 text-red-400 border border-red-500/25' 
                              : 'bg-emerald-500/15 text-emerald-400 border border-emerald-500/25'
                          }`}>
                            {a.is_triggered ? 'TRIGGERED' : 'ACTIVE'}
                          </span>
                        </td>
                        <td className="p-4 text-center">
                          <button
                            onClick={() => handleDelete(a.id)}
                            className="p-1.5 text-slate-500 hover:text-red-400 hover:bg-red-500/10 rounded transition-colors"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
          
          <div className="p-4 bg-[#0c0d15]/30 text-[10px] text-slate-500 border-t border-[#1f2235]">
            *Notifications route automatically to system audit logs, email alerts, and real-time dashboard notifications.
          </div>
        </div>

      </div>

      {/* TRIGGER HISTORY LOG */}
      <div className="glass p-6 rounded-2xl space-y-4 border border-[#1f2235] bg-[#121420] text-left">
        <div className="flex items-center gap-2 text-slate-400 border-b border-[#1f2235]/40 pb-2">
          <Clock className="h-4.5 w-4.5" />
          <h4 className="font-bold text-xs text-slate-200 uppercase tracking-wide">Historical Trigger logs</h4>
        </div>
        
        {logEntries.length === 0 ? (
          <span className="text-xs text-slate-500 italic block">No triggered events recorded this session.</span>
        ) : (
          <div className="space-y-3">
            {logEntries.map((log) => (
              <div key={log.id} className="bg-[#0c0d15]/60 border border-[#1f2235] p-3.5 rounded-xl flex gap-3 text-xs">
                <div className="h-8 w-8 bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 rounded-lg flex items-center justify-center flex-shrink-0">
                  <Volume2 className="h-4.5 w-4.5" />
                </div>
                <div>
                  <span className="block font-bold text-slate-200">{log.details}</span>
                  <span className="text-[10px] text-slate-500 mt-1 block">Triggered timestamp: {log.timestamp}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

    </div>
  );
}
