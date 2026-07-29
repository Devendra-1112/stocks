import React, { useState, useEffect } from 'react';
import { useSearchParams } from 'react-router-dom';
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
  Clock,
  ExternalLink,
  Key,
  CheckCircle,
  XCircle
} from 'lucide-react';

interface SystemStats {
  users: number;
  watchlists: number;
  total_alerts: number;
  active_alerts: number;
  holdings: number;
  system_health: string;
  logs: {
    id: number;
    user_id: number;
    action: string;
    timestamp: string;
    details: string;
  }[];
}

export default function Admin() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [stats, setStats] = useState<SystemStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [syncing, setSyncing] = useState(false);
  const [syncMessage, setSyncMessage] = useState<string | null>(null);
  const [kiteStatus, setKiteStatus] = useState<{ authenticated: boolean; msg: string } | null>(null);
  const [kiteLoading, setKiteLoading] = useState(false);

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

  const fetchKiteStatus = async () => {
    try {
      const res = await api.get('/kite/status');
      setKiteStatus(res.data);
    } catch (err) {
      console.error("Error fetching Kite status:", err);
      setKiteStatus({ authenticated: false, msg: "Failed to fetch session status." });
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

  const handleKiteLogin = async () => {
    try {
      setKiteLoading(true);
      const redirectUri = window.location.origin + '/admin';
      const res = await api.get(`/kite/login?redirect_uri=${encodeURIComponent(redirectUri)}`);
      if (res.data && res.data.login_url) {
        window.location.href = res.data.login_url;
      } else {
        setError("Could not retrieve Zerodha login URL from server.");
      }
    } catch (err: any) {
      console.error(err);
      setError(err.response?.data?.detail || "Failed to initiate Zerodha login.");
    } finally {
      setKiteLoading(false);
    }
  };

  useEffect(() => {
    fetchStats();
    fetchKiteStatus();

    const authStatus = searchParams.get('kite_auth');
    if (authStatus === 'success') {
      setSyncMessage("Zerodha Kite connected successfully!");
      setSearchParams({}, { replace: true });
    } else if (authStatus === 'failed') {
      setError("Zerodha Kite authentication failed. Please try again.");
      setSearchParams({}, { replace: true });
    }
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



        {/* Zerodha Control */}
        <div className="glass p-5 rounded-2xl space-y-4">
          <div className="border-b border-[#1f2235] pb-3 flex justify-between items-center">
            <h4 className="font-bold text-xs text-slate-200 uppercase tracking-wider">Zerodha Kite Connect</h4>
            {kiteStatus && (
              <span className={`px-2 py-0.5 rounded text-[9px] font-black uppercase flex items-center gap-1 ${
                kiteStatus.authenticated 
                  ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20' 
                  : 'bg-amber-500/10 text-amber-400 border border-amber-500/20'
              }`}>
                {kiteStatus.authenticated ? (
                  <>
                    <CheckCircle className="h-3 w-3" /> Connected
                  </>
                ) : (
                  <>
                    <XCircle className="h-3 w-3" /> Disconnected
                  </>
                )}
              </span>
            )}
          </div>
          
          <div className="space-y-4 text-xs">
            {kiteStatus && (
              <p className="text-[11px] text-slate-400 leading-normal">
                {kiteStatus.msg}
              </p>
            )}

            {!kiteStatus?.authenticated ? (
              <button 
                onClick={handleKiteLogin}
                disabled={kiteLoading}
                className="w-full flex items-center justify-center gap-2 py-2.5 px-4 bg-blue-600 hover:bg-blue-700 disabled:bg-blue-600/50 text-white font-black rounded-xl cursor-pointer transition-all shadow-lg shadow-blue-950/20"
              >
                <Key className="h-4 w-4" />
                {kiteLoading ? 'Connecting...' : 'Connect Zerodha Account'}
                <ExternalLink className="h-3.5 w-3.5" />
              </button>
            ) : (
              <button 
                onClick={handleSync}
                disabled={syncing}
                className="w-full flex items-center justify-center gap-2 py-2.5 px-4 bg-emerald-500 hover:bg-emerald-600 disabled:bg-emerald-500/50 text-slate-950 font-black rounded-xl cursor-pointer transition-all shadow-lg shadow-emerald-950/20"
              >
                <RefreshCw className={`h-4 w-4 ${syncing ? 'animate-spin' : ''}`} />
                {syncing ? 'Syncing...' : 'Sync Instruments Master'}
              </button>
            )}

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
