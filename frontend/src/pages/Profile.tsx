import React, { useState, useEffect } from 'react';
import { useAuth } from '../hooks/useAuth';
import { 
  User as UserIcon, 
  Settings, 
  Check, 
  Mail, 
  Globe, 
  Currency, 
  Clock, 
  Monitor,
  Sparkles
} from 'lucide-react';

export default function Profile() {
  const { user, updatePreferences, isLoading, error } = useAuth();
  const [success, setSuccess] = useState(false);

  // Profile preferences
  const [theme, setTheme] = useState('dark');
  const [currency, setCurrency] = useState('USD');
  const [market, setMarket] = useState('US');
  const [timezone, setTimezone] = useState('UTC');
  const [notifyEmail, setNotifyEmail] = useState(true);
  const [notifyPush, setNotifyPush] = useState(false);

  useEffect(() => {
    if (user?.preferences) {
      setTheme(user.preferences.theme || 'dark');
      setCurrency(user.preferences.preferred_currency || 'USD');
      setMarket(user.preferences.preferred_market || 'US');
      setTimezone(user.preferences.timezone || 'UTC');
      setNotifyEmail(user.preferences.notify_email !== false);
      setNotifyPush(!!user.preferences.notify_push);
    }
  }, [user]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSuccess(false);

    const success = await updatePreferences({
      theme,
      preferred_currency: currency,
      preferred_market: market,
      timezone,
      notify_email: notifyEmail,
      notify_push: notifyPush
    });

    if (success) {
      setSuccess(true);
      setTimeout(() => setSuccess(false), 3000);
    }
  };

  return (
    <div className="max-w-3xl mx-auto space-y-6 font-sans">
      
      {/* Notifications */}
      {error && (
        <div className="p-4 bg-red-500/10 border border-red-500/20 text-red-400 rounded-xl text-xs font-semibold">
          {error}
        </div>
      )}
      {success && (
        <div className="p-4 bg-emerald-500/10 border border-emerald-500/20 text-emerald-400 rounded-xl text-xs font-semibold flex items-center gap-2">
          <Check className="h-4 w-4" />
          User profile settings synced successfully!
        </div>
      )}

      {/* Grid container */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
        
        {/* User Card */}
        <div className="glass p-6 rounded-2xl text-center space-y-4 flex flex-col justify-center items-center">
          <div className="h-20 w-20 rounded-full bg-emerald-500/10 border border-emerald-500/20 text-emerald-500 flex items-center justify-center text-3xl font-bold uppercase shadow-lg">
            {user?.full_name ? user.full_name.charAt(0) : user?.email.charAt(0)}
          </div>
          <div>
            <h3 className="font-bold text-slate-100 text-sm">{user?.full_name || 'Stock Investor'}</h3>
            <span className="text-[10px] text-slate-500 block truncate max-w-[180px]">{user?.email}</span>
          </div>
          <span className="px-2.5 py-1 bg-slate-900 border border-[#1f2235] text-[10px] font-bold text-slate-400 rounded-lg uppercase">
            {user?.role || 'User'} Privileges
          </span>
        </div>

        {/* Configurations Forms */}
        <div className="md:col-span-2 glass p-6 rounded-2xl">
          <div className="flex items-center gap-2 text-emerald-400 mb-5 border-b border-[#1f2235]/40 pb-3">
            <Settings className="h-5 w-5" />
            <h3 className="font-bold text-slate-200">System Preferences</h3>
          </div>

          <form onSubmit={handleSave} className="space-y-5 text-xs">
            
            {/* Preferred market and currency */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="space-y-1.5">
                <label className="text-slate-400 font-semibold flex items-center gap-1">
                  <Globe className="h-4 w-4" /> Preferred Exchange
                </label>
                <select
                  value={market}
                  onChange={(e) => setMarket(e.target.value)}
                  className="w-full bg-[#0c0d15] border border-[#1f2235] focus:border-emerald-500 rounded-xl py-3 px-4 text-slate-300 outline-none"
                >
                  <option value="US">US Market (NASDAQ/NYSE)</option>
                  <option value="IN">Indian Market (NSE/BSE)</option>
                  <option value="UK">UK Market (LSE)</option>
                  <option value="EU">European Market (Euronext)</option>
                </select>
              </div>

              <div className="space-y-1.5">
                <label className="text-slate-400 font-semibold flex items-center gap-1">
                  <Currency className="h-4 w-4" /> Default Currency
                </label>
                <select
                  value={currency}
                  onChange={(e) => setCurrency(e.target.value)}
                  className="w-full bg-[#0c0d15] border border-[#1f2235] focus:border-emerald-500 rounded-xl py-3 px-4 text-slate-300 outline-none"
                >
                  <option value="USD">USD ($)</option>
                  <option value="INR">INR (₹)</option>
                  <option value="EUR">EUR (€)</option>
                  <option value="GBP">GBP (£)</option>
                </select>
              </div>
            </div>

            {/* Timezone and Theme */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="space-y-1.5">
                <label className="text-slate-400 font-semibold flex items-center gap-1">
                  <Clock className="h-4 w-4" /> Timezone
                </label>
                <select
                  value={timezone}
                  onChange={(e) => setTimezone(e.target.value)}
                  className="w-full bg-[#0c0d15] border border-[#1f2235] focus:border-emerald-500 rounded-xl py-3 px-4 text-slate-300 outline-none"
                >
                  <option value="UTC">UTC (Universal Time)</option>
                  <option value="EST">EST (Eastern Standard)</option>
                  <option value="IST">IST (Indian Standard)</option>
                  <option value="GMT">GMT (Greenwich Mean)</option>
                </select>
              </div>

              <div className="space-y-1.5">
                <label className="text-slate-400 font-semibold flex items-center gap-1">
                  <Monitor className="h-4 w-4" /> Layout Theme
                </label>
                <select
                  value={theme}
                  onChange={(e) => setTheme(e.target.value)}
                  className="w-full bg-[#0c0d15] border border-[#1f2235] focus:border-emerald-500 rounded-xl py-3 px-4 text-slate-300 outline-none"
                >
                  <option value="dark">Dark Theme (Bloomberg default)</option>
                  <option value="light">Light Theme (Groww Slate)</option>
                </select>
              </div>
            </div>

            {/* Notifications switches */}
            <div className="pt-4 border-t border-[#1f2235] space-y-3">
              <span className="block font-bold text-slate-400 uppercase tracking-widest text-[10px] mb-2">Notification Channels</span>
              
              <div className="flex items-center justify-between">
                <div className="space-y-0.5">
                  <span className="block font-bold text-slate-200">Email Alerts</span>
                  <span className="block text-[10px] text-slate-500">Receive reports summaries and price triggers warnings.</span>
                </div>
                <input
                  type="checkbox"
                  className="h-4.5 w-4.5 rounded border-[#1f2235] text-emerald-500 bg-[#0c0d15]"
                  checked={notifyEmail}
                  onChange={(e) => setNotifyEmail(e.target.checked)}
                />
              </div>

              <div className="flex items-center justify-between">
                <div className="space-y-0.5">
                  <span className="block font-bold text-slate-200">Push Notifications</span>
                  <span className="block text-[10px] text-slate-500">Trigger instantaneous browser alert updates.</span>
                </div>
                <input
                  type="checkbox"
                  className="h-4.5 w-4.5 rounded border-[#1f2235] text-emerald-500 bg-[#0c0d15]"
                  checked={notifyPush}
                  onChange={(e) => setNotifyPush(e.target.checked)}
                />
              </div>
            </div>

            {/* Save */}
            <button
              type="submit"
              disabled={isLoading}
              className="w-full bg-emerald-500 hover:bg-emerald-400 text-slate-900 font-bold py-3.5 rounded-xl transition-all duration-300"
            >
              {isLoading ? 'Updating Settings...' : 'Save Preferences'}
            </button>

          </form>
        </div>

      </div>

    </div>
  );
}
