import React, { useEffect, useState } from 'react';
import api from '../services/api';
import { 
  Check, 
  Trash2, 
  Bell, 
  Shield, 
  TrendingUp, 
  Briefcase, 
  Activity, 
  Cpu, 
  RefreshCw,
  Eye,
  AlertCircle
} from 'lucide-react';

interface NotificationItem {
  id: number;
  user_id: number;
  title: string;
  message: string;
  type: string;
  priority: string;
  is_read: boolean;
  created_at: string;
}

const TABS = [
  { name: 'All', value: 'ALL', icon: Bell },
  { name: 'Security', value: 'SECURITY', icon: Shield },
  { name: 'Stock Alerts', value: 'STOCK_ALERT', icon: TrendingUp },
  { name: 'Portfolio', value: 'PORTFOLIO', icon: Briefcase },
  { name: 'Market', value: 'MARKET', icon: Activity },
  { name: 'AI Insights', value: 'AI', icon: Cpu }
];

export default function NotificationsPage() {
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [activeTab, setActiveTab] = useState('ALL');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchNotifications();
  }, [activeTab]);

  const fetchNotifications = async () => {
    setLoading(true);
    setError(null);
    try {
      const typeParam = activeTab === 'ALL' ? '' : `?type=${activeTab}`;
      const res = await api.get(`/notifications${typeParam}`);
      setNotifications(res.data);
    } catch (err) {
      console.error("Error loading notifications:", err);
      setError("Failed to fetch notifications list.");
    } finally {
      setLoading(false);
    }
  };

  const handleMarkRead = async (id: number) => {
    try {
      await api.put('/notifications/read', [id]);
      setNotifications(prev => prev.map(n => n.id === id ? { ...n, is_read: true } : n));
    } catch (err) {
      console.error("Error marking as read:", err);
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await api.put('/notifications/read');
      setNotifications(prev => prev.map(n => ({ ...n, is_read: true })));
    } catch (err) {
      console.error("Error marking all read:", err);
    }
  };

  const handleDelete = async (id: number) => {
    try {
      await api.delete('/notifications', { data: [id] });
      setNotifications(prev => prev.filter(n => n.id !== id));
    } catch (err) {
      console.error("Error deleting notification:", err);
    }
  };

  const getPriorityColor = (p: string) => {
    switch (p.toLowerCase()) {
      case 'high':
        return 'text-red-400 bg-red-400/10 border-red-500/20';
      case 'medium':
        return 'text-amber-400 bg-amber-400/10 border-amber-500/20';
      default:
        return 'text-blue-400 bg-blue-400/10 border-blue-500/20';
    }
  };

  const getTypeIcon = (type: string) => {
    switch (type.toUpperCase()) {
      case 'SECURITY': return Shield;
      case 'STOCK_ALERT': return TrendingUp;
      case 'PORTFOLIO': return Briefcase;
      case 'MARKET': return Activity;
      default: return Cpu;
    }
  };

  const formatTime = (isoString: string) => {
    try {
      const date = new Date(isoString);
      return date.toLocaleString('en-IN', {
        day: '2-digit',
        month: 'short',
        hour: '2-digit',
        minute: '2-digit',
        hour12: true
      });
    } catch {
      return isoString;
    }
  };

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      {/* Header section */}
      <div className="flex items-center justify-between border-b border-[#1f2235] pb-5">
        <div>
          <span className="text-[10px] text-emerald-400 font-extrabold tracking-wider uppercase mb-1 block">
            Security & Alerts Log
          </span>
          <h1 className="text-2xl font-bold text-slate-100 tracking-tight">Notification Center</h1>
        </div>
        <div className="flex items-center gap-3">
          <button 
            onClick={fetchNotifications}
            className="p-2.5 bg-[#121420] hover:bg-[#1a1d2e] border border-[#1f2235] text-slate-400 hover:text-slate-200 rounded-xl transition-all duration-300"
            title="Refresh logs"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
          <button
            onClick={handleMarkAllRead}
            disabled={notifications.filter(n => !n.is_read).length === 0}
            className="flex items-center gap-2 py-2 px-4 bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-400 disabled:opacity-50 disabled:pointer-events-none border border-emerald-500/20 rounded-xl text-xs font-bold transition-all duration-300"
          >
            <Check className="h-4 w-4" />
            Mark All Read
          </button>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-2 p-1 bg-[#121420] border border-[#1f2235] rounded-xl overflow-x-auto">
        {TABS.map(tab => {
          const Icon = tab.icon;
          const isActive = activeTab === tab.value;
          return (
            <button
              key={tab.value}
              onClick={() => setActiveTab(tab.value)}
              className={`flex items-center gap-2 px-4 py-2 text-xs font-bold rounded-lg transition-all duration-300 ${
                isActive
                  ? 'bg-emerald-500 text-white shadow-lg shadow-emerald-500/20'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-[#1b2235]/40'
              }`}
            >
              <Icon className="h-4 w-4" />
              {tab.name}
            </button>
          );
        })}
      </div>

      {/* Main logs display list */}
      {error && (
        <div className="p-4 bg-red-500/15 border border-red-500/20 text-red-400 rounded-xl flex items-center gap-3">
          <AlertCircle className="h-5 w-5" />
          <span className="text-xs font-medium">{error}</span>
        </div>
      )}

      {loading ? (
        <div className="flex flex-col items-center justify-center p-20 space-y-4">
          <div className="h-8 w-8 border-4 border-emerald-500/20 border-t-emerald-500 rounded-full animate-spin"></div>
          <span className="text-xs text-slate-500 font-medium">Fetching secure notification logs...</span>
        </div>
      ) : notifications.length === 0 ? (
        <div className="p-20 text-center bg-[#121420]/40 border border-[#1f2235]/50 rounded-2xl">
          <Bell className="h-10 w-10 text-slate-600 mx-auto mb-3" />
          <p className="text-sm font-bold text-slate-400">No Notifications Found</p>
          <p className="text-xs text-slate-500 mt-1">We couldn't find any alert logs in this category.</p>
        </div>
      ) : (
        <div className="bg-[#121420] border border-[#1f2235] rounded-2xl overflow-hidden shadow-xl">
          <div className="divide-y divide-[#1f2235]/45">
            {notifications.map(n => {
              const TypeIcon = getTypeIcon(n.type);
              return (
                <div 
                  key={n.id} 
                  className={`p-5 flex gap-4 transition-all duration-300 hover:bg-[#181b2b] ${
                    !n.is_read ? 'bg-[#151c2d]/50 border-l-2 border-emerald-500' : ''
                  }`}
                >
                  {/* Category icon */}
                  <div className={`p-2.5 rounded-xl flex-shrink-0 self-start ${
                    !n.is_read ? 'bg-emerald-500/10 text-emerald-400' : 'bg-slate-800 text-slate-500'
                  }`}>
                    <TypeIcon className="h-4.5 w-4.5" />
                  </div>

                  {/* Body text details */}
                  <div className="flex-1 space-y-1.5 text-left">
                    <div className="flex items-center gap-2.5 flex-wrap">
                      <span className="text-xs font-bold text-slate-200">{n.title}</span>
                      <span className={`px-2 py-0.5 text-[9px] font-bold rounded border ${getPriorityColor(n.priority)}`}>
                        {n.priority.toUpperCase()}
                      </span>
                      <span className="text-[10px] text-slate-500 font-medium ml-auto">
                        {formatTime(n.created_at)}
                      </span>
                    </div>
                    <p className="text-xs text-slate-400 leading-relaxed font-normal">{n.message}</p>
                  </div>

                  {/* Actions buttons */}
                  <div className="flex items-center gap-2 self-center">
                    {!n.is_read && (
                      <button
                        onClick={() => handleMarkRead(n.id)}
                        className="p-2 bg-[#1b2235]/50 hover:bg-[#10b981]/15 text-slate-400 hover:text-emerald-400 rounded-lg border border-[#243049] transition-all duration-300"
                        title="Mark as read"
                      >
                        <Check className="h-3.5 w-3.5" />
                      </button>
                    )}
                    <button
                      onClick={() => handleDelete(n.id)}
                      className="p-2 bg-[#1b2235]/50 hover:bg-red-500/15 text-slate-400 hover:text-red-400 rounded-lg border border-[#243049] transition-all duration-300"
                      title="Delete log"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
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
