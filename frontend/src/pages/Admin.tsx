import React, { useState, useEffect } from 'react';
import api from '../services/api';
import { 
  ShieldAlert, 
  Users, 
  Bell, 
  Server, 
  Cpu, 
  Database,
  Search,
  RefreshCw,
  Clock
} from 'lucide-react';

interface SystemStats {
  users: number;
  watchlists: number;
  total_alerts: number;
  active_alerts: number;
  holdings: number;
  system_health: string;
  api_usage: {
    yfinance_calls: number;
    ai_api_calls: number;
    news_calls: number;
  };
  logs: {
    id: number;
    user_id: number;
    action: string;
    timestamp: string;
    details: string;
  }[];
}

export default function Admin() {
  const [stats, setStats] = useState<SystemStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [syncMessage, setSyncMessage] = useState<string | null>(null);

  const fetchStats = async () => {
    try {
      setLoading(true);
      const res = await api.get('/admin/stats');
      setStats(res.data);
      setLoading(false);
    } catch (err) {
      console.error(err);
      setError("Unauthorized access or API server connection error.");
      setLoading(false);
    }
  };

  const handleSync = async () => {
    try {
      setSyncing(true);
      setSyncMessage(null);
      const res = await api.post('/kite/sync-instruments');
      setSyncMessage(res.data.message || "Sync completed successfully!");
      setSyncing(false);
      fetchStats();
    } catch (err: any) {
      console.error(err);
      const errMsg = err.response?.data?.detail || "Failed to synchronize instruments.";
      setSyncMessage(`Error: ${errMsg}`);
      setSyncing(false);
    }
  };


  useEffect(() => {
    fetchStats();
  }, []);

  if (loading) {
    return (
      <div className="flex flex-col items-center justify-center h-[60vh] gap-4">
        <div className="h-10 w-10 border-4 border-emerald-500 border-t-transparent rounded-full animate-spin" />
        <span className="text-slate-400 text-sm">Querying system audits...</span>
      </div>
    );
  }

  return (
    <div className="space-y-6 font-sans">
      
      {error && (
        <div className="p-4 bg-red-500/10 border border-red-500/20 text-red-400 rounded-xl text-xs font-semibold">
          {error}
        </div>
      )}

      {/* Stats Widgets */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-5">
        
        {/* Total Users */}
        <div className="glass p-5 rounded-2xl flex items-center gap-4">
          <div className="h-11 w-11 rounded-xl bg-blue-500/10 text-blue-400 border border-blue-500/20 flex items-center justify-center">
            <Users className="h-5 w-5" />
          </div>
          <div>
            <span className="text-[10px] font-bold text-slate-500 uppercase">System Accounts</span>
            <div className="text-lg font-black text-slate-100 mt-1">{stats?.users}</div>
          </div>
        </div>

        {/* Active Alerts */}
        <div className="glass p-5 rounded-2xl flex items-center gap-4">
          <div className="h-11 w-11 rounded-xl bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 flex items-center justify-center">
            <Bell className="h-5 w-5" />
          </div>
          <div>
            <span className="text-[10px] font-bold text-slate-500 uppercase">Active Monitors</span>
            <div className="text-lg font-black text-slate-100 mt-1">{stats?.active_alerts} / {stats?.total_alerts}</div>
          </div>
        </div>

        {/* Total Assets Ledger */}
        <div className="glass p-5 rounded-2xl flex items-center gap-4">
          <div className="h-11 w-11 rounded-xl bg-violet-500/10 text-violet-400 border border-violet-500/20 flex items-center justify-center">
            <Database className="h-5 w-5" />
          </div>
          <div>
            <span className="text-[10px] font-bold text-slate-500 uppercase">Holdings Positions</span>
            <div className="text-lg font-black text-slate-100 mt-1">{stats?.holdings}</div>
          </div>
        </div>

        {/* System Health */}
        <div className="glass p-5 rounded-2xl flex items-center gap-4 bg-gradient-to-br from-[#121420] to-[#122320]/20">
          <div className="h-11 w-11 rounded-xl bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 flex items-center justify-center">
            <Server className="h-5 w-5" />
          </div>
          <div>
            <span className="text-[10px] font-bold text-slate-500 uppercase">Server Status</span>
            <div className="text-lg font-black text-emerald-400 mt-1">{stats?.system_health}</div>
          </div>
        </div>

      </div>

      {/* API limits trackers and log ledger */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        
        {/* Logs */}
        <div className="xl:col-span-2 glass rounded-2xl overflow-hidden flex flex-col justify-between">
          <div>
            <div className="p-5 border-b border-[#1f2235] bg-[#0c0d15]/40 flex justify-between items-center text-xs">
              <span className="font-bold text-slate-200 flex items-center gap-2">
                <ShieldAlert className="h-4.5 w-4.5 text-emerald-400" />
                Audit Logs Ledger
              </span>
              <button 
                onClick={fetchStats}
                className="text-slate-400 hover:text-slate-200"
              >
                <RefreshCw className="h-4 w-4" />
              </button>
            </div>

            <div className="overflow-x-auto text-[11px] leading-relaxed">
              <table className="w-full text-left border-collapse">
                <thead>
                  <tr className="border-b border-[#1f2235] text-slate-400 uppercase text-[9px] tracking-wider bg-[#0c0d15]/10">
                    <th className="p-3 pl-5">Timestamp</th>
                    <th className="p-3">User ID</th>
                    <th className="p-3">Action</th>
                    <th className="p-3">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1f2235]/40">
                  {stats?.logs.map((log) => (
                    <tr key={log.id} className="hover:bg-[#121420]/30 transition-colors">
                      <td className="p-3 pl-5 text-slate-500">{log.timestamp}</td>
                      <td className="p-3 text-slate-400 font-bold">User #{log.user_id}</td>
                      <td className="p-3">
                        <span className="px-2 py-0.5 bg-slate-900 border border-[#1f2235] text-slate-300 font-bold rounded">
                          {log.action}
                        </span>
                      </td>
                      <td className="p-3 text-slate-400 max-w-[200px] truncate" title={log.details}>
                        {log.details}
                      </td>
                    </tr>
                  ))}
                  {stats?.logs.length === 0 && (
                    <tr>
                      <td colSpan={4} className="p-8 text-center text-slate-500 italic">No system audit records found.</td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>

          <div className="p-4 bg-[#0c0d15]/30 text-[10px] text-slate-500 border-t border-[#1f2235]">
            *System database queries check index updates and alerts evaluation operations.
          </div>
        </div>

        {/* API Usage Panel */}
        <div className="glass p-5 rounded-2xl space-y-4">
          <div className="border-b border-[#1f2235] pb-3">
            <h4 className="font-bold text-xs text-slate-200 uppercase tracking-wider">Third-Party API Counters</h4>
          </div>
          
          <div className="space-y-4 text-xs">
            <div className="space-y-1">
              <div className="flex justify-between font-semibold">
                <span className="text-slate-400">Yahoo Finance (yfinance)</span>
                <span className="text-slate-200">{stats?.api_usage.yfinance_calls} / 5,000</span>
              </div>
              <div className="h-1.5 bg-slate-950 rounded-full overflow-hidden">
                <div className="h-full bg-emerald-500" style={{ width: `${(stats?.api_usage.yfinance_calls ?? 0) / 5000 * 100}%` }} />
              </div>
            </div>

            <div className="space-y-1">
              <div className="flex justify-between font-semibold">
                <span className="text-slate-400">Gemini/OpenAI AI API</span>
                <span className="text-slate-200">{stats?.api_usage.ai_api_calls} / 1,000</span>
              </div>
              <div className="h-1.5 bg-slate-950 rounded-full overflow-hidden">
                <div className="h-full bg-blue-500" style={{ width: `${(stats?.api_usage.ai_api_calls ?? 0) / 1000 * 100}%` }} />
              </div>
            </div>

            <div className="space-y-1">
              <div className="flex justify-between font-semibold">
                <span className="text-slate-400">News API (NewsAPI/Finnhub)</span>
                <span className="text-slate-200">{stats?.api_usage.news_calls} / 2,000</span>
              </div>
              <div className="h-1.5 bg-slate-950 rounded-full overflow-hidden">
                <div className="h-full bg-violet-500" style={{ width: `${(stats?.api_usage.news_calls ?? 0) / 2000 * 100}%` }} />
              </div>
            </div>
          </div>

          <div className="bg-[#0c0d15]/50 border border-[#1f2235] p-3 rounded-xl text-[10px] text-slate-500 leading-normal flex items-start gap-1.5 mt-6">
            <ShieldAlert className="h-4.5 w-4.5 text-blue-400 flex-shrink-0" />
            <span>Sandbox Mode restricts actual API billing calls, serving simulated caches where environment variables are missing.</span>
          </div>
        </div>

        {/* Zerodha Control */}
        <div className="glass p-5 rounded-2xl space-y-4">
          <div className="border-b border-[#1f2235] pb-3">
            <h4 className="font-bold text-xs text-slate-200 uppercase tracking-wider">Zerodha Kite Connect</h4>
          </div>
          
          <div className="space-y-4 text-xs">
            <button 
              onClick={handleSync}
              disabled={syncing}
              className="w-full flex items-center justify-center gap-2 py-2.5 px-4 bg-emerald-500 hover:bg-emerald-600 disabled:bg-emerald-500/50 text-slate-950 font-black rounded-xl cursor-pointer transition-all"
            >
              {syncing ? 'Syncing...' : 'Sync Instruments Master'}
            </button>
            {syncMessage && (
              <div className="p-3 bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 rounded-xl text-[10px] leading-normal font-semibold">
                {syncMessage}
              </div>
            )}
          </div>
        </div>

      </div>

    </div>
  );
}
