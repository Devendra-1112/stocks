import React, { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../services/api';
import { 
  Plus, 
  Trash2, 
  Search, 
  FolderPlus, 
  Info,
  Eye,
  ShieldAlert
} from 'lucide-react';

interface WatchlistItem {
  id: number;
  name: string;
  symbols: string;
}

interface StockPrice {
  symbol: string;
  name: string;
  price: number;
  change: number;
  pct: number;
  market_cap: number;
  pe: number | null;
  sector: string;
}

export default function Watchlist() {
  const [watchlists, setWatchlists] = useState<WatchlistItem[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [currentWatchlist, setCurrentWatchlist] = useState<any>(null);
  const [prices, setPrices] = useState<StockPrice[]>([]);
  
  const [newListName, setNewListName] = useState('');
  const [newSymbol, setNewSymbol] = useState('');
  const [error, setError] = useState<string | null>(null);
  
  const prevPricesRef = useRef<{ [key: string]: number }>({});
  const [flashClasses, setFlashClasses] = useState<{ [key: string]: 'flash-up' | 'flash-down' | '' }>({});

  const navigate = useNavigate();

  const loadWatchlists = async () => {
    try {
      const res = await api.get('/watchlists');
      setWatchlists(res.data);
      if (res.data.length > 0 && selectedId === null) {
        setSelectedId(res.data[0].id);
      }
    } catch (err) {
      console.error(err);
    }
  };

  const loadWatchlistDetails = async (id: number) => {
    try {
      const res = await api.get(`/watchlists/${id}`);
      setCurrentWatchlist(res.data);
      
      const newPrices = res.data.prices || [];
      const newFlashClasses: typeof flashClasses = {};
      newPrices.forEach((stock: StockPrice) => {
        const prevPrice = prevPricesRef.current[stock.symbol];
        if (prevPrice !== undefined && prevPrice !== stock.price) {
          newFlashClasses[stock.symbol] = stock.price > prevPrice ? 'flash-up' : 'flash-down';
        }
        prevPricesRef.current[stock.symbol] = stock.price;
      });
      
      setPrices(newPrices);
      setFlashClasses(newFlashClasses);
      
      setTimeout(() => {
        setFlashClasses({});
      }, 1000);
      
    } catch (err) {
      console.error(err);
    }
  };

  useEffect(() => {
    loadWatchlists();
  }, []);

  useEffect(() => {
    if (selectedId !== null) {
      loadWatchlistDetails(selectedId);
      const interval = setInterval(() => {
        loadWatchlistDetails(selectedId);
      }, 8000);
      return () => clearInterval(interval);
    }
  }, [selectedId]);

  const handleCreateWatchlist = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newListName.trim()) return;
    try {
      const res = await api.post('/watchlists', { name: newListName, symbols: '' });
      setWatchlists([...watchlists, res.data]);
      setSelectedId(res.data.id);
      setNewListName('');
    } catch (err) {
      setError("Failed to create watchlist.");
    }
  };

  const handleDeleteWatchlist = async (id: number) => {
    if (!window.confirm("Are you sure you want to delete this watchlist?")) return;
    try {
      await api.delete(`/watchlists/${id}`);
      const updated = watchlists.filter(w => w.id !== id);
      setWatchlists(updated);
      setSelectedId(updated.length > 0 ? updated[0].id : null);
      setCurrentWatchlist(null);
      setPrices([]);
    } catch (err) {
      setError("Failed to delete watchlist.");
    }
  };

  const handleAddSymbol = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    const sym = newSymbol.trim().toUpperCase();
    if (!sym || !selectedId || !currentWatchlist) return;
    
    // Check if it is a US stock query
    const international = ["AAPL", "MSFT", "TSLA", "GOOGL", "NVDA", "AMZN", "NFLX", "AMD", "JPM", "V"];
    if (international.includes(sym)) {
      setError("This platform currently supports only NSE and BSE listed companies.");
      return;
    }

    const currentSymbols = currentWatchlist.symbols
      ? currentWatchlist.symbols.split(',').map((s: string) => s.trim().toUpperCase())
      : [];
      
    if (currentSymbols.includes(sym)) {
      setError("Symbol already in watchlist.");
      return;
    }
    
    currentSymbols.push(sym);
    const updatedSymbols = currentSymbols.join(',');
    
    try {
      await api.put(`/watchlists/${selectedId}`, {
        name: currentWatchlist.name,
        symbols: updatedSymbols
      });
      setNewSymbol('');
      loadWatchlistDetails(selectedId);
    } catch (err: any) {
      setError(err.response?.data?.detail || "Failed to add symbol.");
    }
  };

  const handleRemoveSymbol = async (sym: string) => {
    if (!selectedId || !currentWatchlist) return;
    const currentSymbols = currentWatchlist.symbols
      ? currentWatchlist.symbols.split(',').map((s: string) => s.trim().toUpperCase())
      : [];
    const updatedSymbols = currentSymbols.filter((s: string) => s !== sym).join(',');
    
    try {
      await api.put(`/watchlists/${selectedId}`, {
        name: currentWatchlist.name,
        symbols: updatedSymbols
      });
      loadWatchlistDetails(selectedId);
    } catch (err) {
      setError("Failed to remove symbol.");
    }
  };

  return (
    <div className="space-y-6 font-sans">
      
      {/* Watchlist Manager Toolbar */}
      <div className="flex flex-col md:flex-row gap-4 justify-between items-start md:items-center">
        <div className="flex items-center gap-3 w-full md:w-auto">
          <select
            value={selectedId || ''}
            onChange={(e) => setSelectedId(Number(e.target.value))}
            className="bg-[#121420] border border-[#1f2235] focus:border-emerald-500 rounded-xl px-4 py-2.5 text-sm text-slate-200 outline-none w-full md:w-60 transition-colors"
          >
            {watchlists.map((wl) => (
              <option key={wl.id} value={wl.id}>
                {wl.name}
              </option>
            ))}
          </select>
          {selectedId && (
            <button
              onClick={() => handleDeleteWatchlist(selectedId)}
              className="p-3 bg-red-500/10 hover:bg-red-500/20 text-red-400 border border-red-500/20 rounded-xl transition-colors"
              title="Delete Watchlist"
            >
              <Trash2 className="h-4.5 w-4.5" />
            </button>
          )}
        </div>

        <form onSubmit={handleCreateWatchlist} className="flex gap-2 w-full md:w-auto">
          <input
            type="text"
            required
            className="bg-[#121420] border border-[#1f2235] focus:border-emerald-500 rounded-xl px-4 py-2.5 text-xs text-slate-200 placeholder-slate-500 outline-none w-full md:w-48 transition-colors"
            placeholder="Watchlist (e.g. Banking)"
            value={newListName}
            onChange={(e) => setNewListName(e.target.value)}
          />
          <button
            type="submit"
            className="bg-emerald-500 hover:bg-emerald-400 text-slate-900 font-bold px-4 py-2.5 rounded-xl flex items-center gap-1.5 text-xs transition-colors"
          >
            <FolderPlus className="h-4 w-4" />
            Create
          </button>
        </form>
      </div>

      {error && (
        <div className="p-4 bg-red-500/10 border border-red-500/20 text-red-400 rounded-xl text-xs font-semibold flex items-center gap-2">
          <ShieldAlert className="h-4.5 w-4.5 text-red-400" />
          {error}
        </div>
      )}

      {/* Main Grid */}
      <div className="grid grid-cols-1 xl:grid-cols-4 gap-6">
        
        {/* Table View */}
        <div className="xl:col-span-3 glass rounded-2xl overflow-hidden">
          <div className="p-5 border-b border-[#1f2235] flex justify-between items-center bg-[#0c0d15]/40">
            <span className="font-bold text-slate-200 text-sm">Indian Market Components</span>
            
            <form onSubmit={handleAddSymbol} className="flex items-center gap-2">
              <div className="relative">
                <span className="absolute inset-y-0 left-0 pl-3 flex items-center text-slate-500">
                  <Search className="h-3.5 w-3.5" />
                </span>
                <input
                  type="text"
                  required
                  className="bg-[#0c0d15] border border-[#1f2235] focus:border-emerald-500 rounded-lg py-1.5 pl-8 pr-3 text-xs text-slate-200 placeholder-slate-600 outline-none w-28 uppercase transition-colors"
                  placeholder="RELIANCE"
                  value={newSymbol}
                  onChange={(e) => setNewSymbol(e.target.value)}
                />
              </div>
              <button
                type="submit"
                className="bg-[#1f2235] hover:bg-emerald-500 hover:text-slate-900 text-slate-300 p-1.5 rounded-lg text-xs font-bold"
              >
                <Plus className="h-4 w-4" />
              </button>
            </form>
          </div>

          {prices.length === 0 ? (
            <div className="p-12 text-center text-slate-400 text-xs">
              No symbols in this watchlist. Add Indian tickers like 'RELIANCE' or 'TCS' above.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-xs">
                <thead>
                  <tr className="border-b border-[#1f2235] text-slate-400 uppercase text-[10px] tracking-wider bg-[#0c0d15]/10">
                    <th className="p-4 pl-6">Symbol</th>
                    <th className="p-4">Name</th>
                    <th className="p-4 text-right">Price</th>
                    <th className="p-4 text-right">Change</th>
                    <th className="p-4 text-right">Change %</th>
                    <th className="p-4">Sector</th>
                    <th className="p-4 text-right">Market Cap (₹)</th>
                    <th className="p-4 text-center">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#1f2235]/50">
                  {prices.map((stock) => {
                    const isUp = stock.pct >= 0;
                    const flash = flashClasses[stock.symbol] || '';
                    return (
                      <tr 
                        key={stock.symbol} 
                        className={`hover:bg-[#121420]/50 transition-colors duration-200 ${flash}`}
                      >
                        <td className="p-4 pl-6 font-bold text-slate-200">{stock.symbol}</td>
                        <td className="p-4 text-slate-400 font-medium max-w-[150px] truncate">{stock.name}</td>
                        <td className="p-4 text-right font-bold text-slate-100">₹{stock.price.toFixed(2)}</td>
                        <td className={`p-4 text-right font-semibold ${isUp ? 'text-emerald-400' : 'text-red-400'}`}>
                          {isUp ? '+' : ''}{stock.change.toFixed(2)}
                        </td>
                        <td className={`p-4 text-right font-semibold ${isUp ? 'text-emerald-400' : 'text-red-400'}`}>
                          {isUp ? '+' : ''}{stock.pct.toFixed(2)}%
                        </td>
                        <td className="p-4 text-slate-400 font-medium">{stock.sector}</td>
                        <td className="p-4 text-right text-slate-300">
                          ₹{(stock.market_cap / 10000000).toFixed(1)} Cr
                        </td>
                        <td className="p-4 text-center flex items-center justify-center gap-2">
                          <button
                            onClick={() => navigate(`/watchlist?symbol=${stock.symbol}`)}
                            className="p-2 text-slate-400 hover:text-emerald-400 bg-slate-900 border border-[#1f2235] hover:border-emerald-500/20 rounded-lg transition-colors"
                            title="Interactive Chart & AI Analysis"
                          >
                            <Eye className="h-3.5 w-3.5" />
                          </button>
                          <button
                            onClick={() => handleRemoveSymbol(stock.symbol)}
                            className="p-2 text-slate-400 hover:text-red-400 bg-slate-900 border border-[#1f2235] hover:border-red-500/20 rounded-lg transition-colors"
                            title="Remove Symbol"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {/* Info panel */}
        <div className="glass p-5 rounded-2xl flex flex-col justify-between min-h-[400px]">
          <div>
            <div className="flex items-center gap-2 text-emerald-400 mb-4 border-b border-[#1f2235] pb-3">
              <Info className="h-4.5 w-4.5" />
              <h4 className="font-bold text-xs text-slate-200">Indian Market Watch</h4>
            </div>
            
            <p className="text-slate-400 text-xs leading-relaxed">
              This terminal enforces symbols verification. Only valid NSE or BSE listed equities can be added. 
            </p>
            
            <div className="mt-6 space-y-4">
              <div className="bg-[#0c0d15]/50 p-3.5 rounded-xl border border-[#1f2235]">
                <span className="block font-bold text-[10px] text-slate-400 uppercase tracking-wider">Tick Updates</span>
                <span className="block text-xs text-slate-200 mt-1">Updates trace simulated live feeds. Prices are formatted in Rupees (₹).</span>
              </div>
            </div>
          </div>

          <div className="text-[10px] text-slate-500 flex justify-between border-t border-[#1f2235] pt-3">
            <span>Interval: 8s</span>
            <span>Indian Segment</span>
          </div>
        </div>

      </div>

    </div>
  );
}
