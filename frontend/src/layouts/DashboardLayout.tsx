import React, { useEffect } from 'react';
import { Link, useNavigate, useLocation } from 'react-router-dom';
import { useAuth } from '../hooks/useAuth';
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
  TrendingUp
} from 'lucide-react';

interface LayoutProps {
  children: React.ReactNode;
}

export default function DashboardLayout({ children }: LayoutProps) {
  const { user, logout, isAuthenticated, loadUserFromStorage } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  useEffect(() => {
    loadUserFromStorage();
  }, []);

  useEffect(() => {
    const token = localStorage.getItem('token');
    if (!token) {
      navigate('/login');
    }
  }, [isAuthenticated, navigate]);

  const menuItems = [
    { name: 'Dashboard', path: '/', icon: LayoutDashboard },
    { name: 'All Stocks', path: '/all-stocks', icon: LineChart },
    { name: 'Watchlist', path: '/watchlist', icon: ListIcon },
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
              <span className="font-bold text-lg tracking-tight bg-gradient-to-r from-emerald-400 to-blue-500 bg-clip-text text-transparent">
                ANTIGRAVITY
              </span>
              <span className="block text-[10px] text-slate-400 font-semibold tracking-wider uppercase">
                Stock Intel Platform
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
            <span className="px-2 py-0.5 bg-emerald-500/15 text-emerald-400 text-[10px] font-bold rounded">
              SANDBOX STABLE
            </span>
          </div>
          <div className="flex items-center gap-4">
            <div className="text-right text-xs text-slate-400">
              <span className="block">Market Hours (EST)</span>
              <span className="text-slate-200 font-medium">9:30 AM - 4:00 PM</span>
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
