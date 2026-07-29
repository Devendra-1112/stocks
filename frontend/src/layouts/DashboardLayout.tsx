import React, { useEffect, useState, useRef } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
import api from '../services/api';
import { 
  LayoutDashboard, 
  ListIcon, 
  Briefcase, 
  LineChart, 
  Cpu, 
  History, 
  Bell, 
  User, 
  ShieldAlert, 
  LogOut,
  TrendingUp,
  Newspaper,
  Check,
  Trash2
} from 'lucide-react';

interface LayoutProps {
  children: React.ReactNode;
}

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

export default function DashboardLayout({ children }: LayoutProps) {
  const { user, logout, isAuthenticated, loadUserFromStorage } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  // Notification State
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [showDropdown, setShowDropdown] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    loadUserFromStorage();
  }, []);

  useEffect(() => {
    const token = localStorage.getItem('token');
    if (!token) {
      navigate('/login');
    } else {
      fetchNotifications();
      // Poll notifications every 10 seconds
      const interval = setInterval(fetchNotifications, 10000);
      return () => clearInterval(interval);
    }
  }, [isAuthenticated, navigate]);

  // Close dropdown on outside click
  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setShowDropdown(false);
      }
    }
    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, []);

  const fetchNotifications = async () => {
    try {
      const res = await api.get('/notifications');
      const data: NotificationItem[] = res.data;
      setNotifications(data);
      setUnreadCount(data.filter(n => !n.is_read).length);
    } catch (err) {
      console.error("Error fetching notifications:", err);
    }
  };

  const handleMarkAllRead = async () => {
    try {
      await api.put('/notifications/read');
      await fetchNotifications();
    } catch (err) {
      console.error("Error marking all read:", err);
    }
  };

  const handleMarkSingleRead = async (id: number) => {
    try {
      await api.put('/notifications/read', [id]);
      await fetchNotifications();
    } catch (err) {
      console.error("Error marking single read:", err);
    }
  };

  const menuItems = [
    { name: 'Dashboard', path: '/', icon: LayoutDashboard },
    { name: 'All Stocks', path: '/all-stocks', icon: LineChart },
    { name: 'Watchlist', path: '/watchlist', icon: ListIcon },
    { name: 'News Section', path: '/news-section', icon: Newspaper },
    { name: 'Portfolio', path: '/portfolio', icon: Briefcase },
    { name: 'Strategy Backtest', path: '/backtest', icon: History },
    { name: 'Alerts', path: '/alerts', icon: Bell },
    { name: 'AI Chat Assistant', path: '/ai-chat', icon: Cpu },
    { name: 'User Profile', path: '/profile', icon: User },
  ];

  if (user?.role === 'admin') {
    menuItems.push({ name: 'Admin Control', path: '/admin', icon: ShieldAlert });
  }

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  // Format category badge styling
  const getBadgeStyles = (type: string) => {
    switch (type.toUpperCase()) {
      case 'SECURITY':
        return 'bg-red-500/10 text-red-400 border border-red-500/20';
      case 'STOCK_ALERT':
        return 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20';
      case 'PORTFOLIO':
        return 'bg-blue-500/10 text-blue-400 border border-blue-500/20';
      case 'MARKET':
        return 'bg-amber-500/10 text-amber-400 border border-amber-500/20';
      default:
        return 'bg-slate-500/10 text-slate-400 border border-slate-500/20';
    }
  };

  return (
    <div className="flex h-screen bg-[#090a0f] overflow-hidden text-slate-100 font-sans">
      {/* Sidebar */}
      <aside className="w-64 bg-[#121420] border-r border-[#1f2235] flex flex-col justify-between flex-shrink-0">
        <div>
          {/* Logo */}
          <div className="p-6 border-b border-[#1f2235] flex items-center gap-3">
            <div className="p-2 bg-emerald-500/10 rounded-lg text-emerald-500">
              <TrendingUp className="h-6 w-6" />
            </div>
            <div>
              <span className="font-bold text-xs tracking-tight bg-gradient-to-r from-emerald-400 to-blue-500 bg-clip-text text-transparent block uppercase">
                AI-Powered Stock Intelligence
              </span>
            </div>
          </div>

          {/* Navigation Links */}
          <nav className="p-4 space-y-1.5 overflow-y-auto max-h-[calc(100vh-180px)]">
            {menuItems.map((item) => {
              const isActive = location.pathname === item.path;
              const Icon = item.icon;
              return (
                <Link
                  key={item.name}
                  to={item.path}
                  className={`flex items-center gap-3 px-4 py-3 rounded-xl transition-all duration-300 group ${
                    isActive
                      ? 'bg-emerald-500/10 text-emerald-400 font-medium border-l-2 border-emerald-400'
                      : 'text-slate-400 hover:bg-[#1f2235] hover:text-slate-200'
                  }`}
                >
                  <Icon className={`h-5 w-5 ${isActive ? 'text-emerald-400' : 'text-slate-400 group-hover:text-slate-200'}`} />
                  <span className="text-sm">{item.name}</span>
                </Link>
              );
            })}
          </nav>
        </div>

        {/* Footer User Card */}
        <div className="p-4 border-t border-[#1f2235] bg-[#0c0d15]/50 flex flex-col gap-3">
          <div className="flex items-center gap-3">
            <div className="h-10 w-10 rounded-full bg-blue-500/10 border border-blue-500/30 flex items-center justify-center text-blue-400 font-bold uppercase">
              {user?.full_name ? user.full_name.charAt(0) : user?.email.charAt(0)}
            </div>
            <div className="overflow-hidden">
              <span className="block text-sm font-semibold text-slate-200 truncate">{user?.full_name || 'User Profile'}</span>
              <span className="block text-xs text-slate-400 truncate capitalize">{user?.role || 'Investor'} Account</span>
            </div>
          </div>
          <button
            onClick={handleLogout}
            className="w-full flex items-center justify-center gap-2 py-2 px-3 bg-red-500/10 hover:bg-red-500/20 text-red-400 rounded-lg text-xs font-semibold transition-colors duration-300"
          >
            <LogOut className="h-3.5 w-3.5" />
            Logout
          </button>
        </div>
      </aside>

      {/* Main Panel */}
      <div className="flex-1 flex flex-col overflow-hidden">
        {/* Top Navbar */}
        <header className="h-16 border-b border-[#1f2235] bg-[#121420]/80 backdrop-blur-md flex items-center justify-between px-8 z-10">
          <div className="flex items-center gap-3">
            <h1 className="text-lg font-bold text-slate-100 capitalize">
              {location.pathname === '/' ? 'Market Dashboard' : location.pathname.substring(1).replace('-', ' ')}
            </h1>
          </div>
          <div className="flex items-center gap-6">
            <div className="text-right text-xs text-slate-400 border-r border-[#1f2235] pr-6">
              <span className="block">Market Hours (EST)</span>
              <span className="text-slate-200 font-medium">9:10 AM - 3:30 PM</span>
            </div>

            {/* Notification Bell */}
            <div className="relative" ref={dropdownRef}>
              <button 
                onClick={() => setShowDropdown(!showDropdown)}
                className="relative p-2.5 bg-[#171926] hover:bg-[#202336] text-slate-300 hover:text-slate-100 rounded-xl border border-[#24273d] transition-all duration-300"
              >
                <Bell className="h-4.5 w-4.5" />
                {unreadCount > 0 && (
                  <span className="absolute -top-1 -right-1 flex h-4.5 w-4.5 items-center justify-center rounded-full bg-red-500 text-[9px] font-extrabold text-white animate-pulse">
                    {unreadCount}
                  </span>
                )}
              </button>

              {/* Dropdown Card */}
              {showDropdown && (
                <div className="absolute right-0 mt-3 w-80 bg-[#161824] border border-[#24273d] rounded-2xl shadow-2xl overflow-hidden z-50">
                  <div className="p-4 border-b border-[#24273d] flex items-center justify-between">
                    <span className="text-xs font-bold text-slate-200">Recent Notifications</span>
                    {unreadCount > 0 && (
                      <button 
                        onClick={handleMarkAllRead}
                        className="text-[10px] font-bold text-emerald-400 hover:text-emerald-300 transition-colors"
                      >
                        Mark all read
                      </button>
                    )}
                  </div>

                  <div className="max-h-64 overflow-y-auto divide-y divide-[#202336]/40">
                    {notifications.length === 0 ? (
                      <div className="p-6 text-center text-xs text-slate-500">
                        No notifications yet.
                      </div>
                    ) : (
                      notifications.slice(0, 5).map((n) => (
                        <div 
                          key={n.id} 
                          className={`p-3.5 text-left transition-colors duration-200 hover:bg-[#1d2030] ${!n.is_read ? 'bg-[#1b2230]/40' : ''}`}
                        >
                          <div className="flex justify-between items-start gap-2 mb-1">
                            <span className={`px-1.5 py-0.5 text-[8px] font-bold uppercase rounded ${getBadgeStyles(n.type)}`}>
                              {n.type}
                            </span>
                            {!n.is_read && (
                              <button 
                                onClick={() => handleMarkSingleRead(n.id)}
                                className="text-[10px] text-slate-500 hover:text-emerald-400 transition-colors"
                                title="Mark as read"
                              >
                                <Check className="h-3 w-3" />
                              </button>
                            )}
                          </div>
                          <span className="block text-xs font-bold text-slate-200 mb-0.5">{n.title}</span>
                          <span className="block text-[11px] text-slate-400 line-clamp-2 leading-relaxed">{n.message}</span>
                        </div>
                      ))
                    )}
                  </div>

                  <Link 
                    to="/notifications" 
                    onClick={() => setShowDropdown(false)}
                    className="block p-3 text-center text-xs font-bold text-slate-400 hover:text-slate-200 bg-[#121420] border-t border-[#24273d] transition-colors"
                  >
                    View All Notifications
                  </Link>
                </div>
              )}
            </div>

          </div>
        </header>

        {/* Content View */}
        <main className="flex-1 overflow-y-auto p-8">
          {children}
        </main>
      </div>
    </div>
  );
}
