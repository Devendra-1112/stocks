import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import api from '../services/api';
import { 
  Search, 
  ChevronLeft, 
  ChevronRight, 
  SlidersHorizontal, 
  ArrowUpDown,
  ExternalLink,
  DollarSign,
  TrendingUp,
  LineChart
} from 'lucide-react';

interface StockItem {
  symbol: string;
  name: string;
  sector: string;
  industry: string;
  price: number;
  pct: number;
  change: number;
  volume: number;
  market_cap: number;
}

const SECTORS = [
  "Energy",
  "Technology",
  "Financial Services",
  "Telecommunication",
  "Consumer Goods",
  "Automobile",
  "Industrials",
  "Healthcare",
  "Materials",
  "Real Estate",
  "Utilities"
];

export default function AllStocks() {
  const navigate = useNavigate();
  const [stocks, setStocks] = useState<StockItem[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Filter States
  const [search, setSearch] = useState('');
  const [sector, setSector] = useState('');
  const [industry, setIndustry] = useState('');
  const [priceMin, setPriceMin] = useState('');
  const [priceMax, setPriceMax] = useState('');
  const [marketCapMin, setMarketCapMin] = useState('');
  const [marketCapMax, setMarketCapMax] = useState('');
  
  // Sort States
  const [sortBy, setSortBy] = useState('name');
  const [sortOrder, setSortOrder] = useState<'asc' | 'desc'>('asc');

  // Pagination States
  const [page, setPage] = useState(1);
  const limit = 12;

  const fetchStocks = async () => {
    setLoading(true);
    setError(null);
    try {
      const params: any = {
        page,
        limit,
        sort_by: sortBy,
        sort_order: sortOrder
      };

      if (search) params.search = search;
      if (sector) params.sector = sector;
      if (industry) params.industry = industry;
      if (priceMin) params.price_min = parseFloat(priceMin);
      if (priceMax) params.price_max = parseFloat(priceMax);
      if (marketCapMin) params.market_cap_min = parseFloat(marketCapMin) * 10000000;
      if (marketCapMax) params.market_cap_max = parseFloat(marketCapMax) * 10000000;

      const res = await api.get('/stocks', { params });
      setStocks(res.data.stocks);
      setTotal(res.data.total);
    } catch (err: any) {
      console.error(err);
      setError('Failed to fetch stock directory. Please try again.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStocks();
  }, [page, sortBy, sortOrder, sector]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    setPage(1);
    fetchStocks();
  };

  const handleResetFilters = () => {
    setSearch('');
    setSector('');
    setIndustry('');
    setPriceMin('');
    setPriceMax('');
    setMarketCapMin('');
    setMarketCapMax('');
    setSortBy('name');
    setSortOrder('asc');
    setPage(1);
  };

  const totalPages = Math.ceil(total / limit) || 1;

  const formatMarketCap = (mcap: number) => {
    if (mcap >= 1e7) {
      return `₹${(mcap / 1e7).toFixed(2)} Cr`;
    }
    return `₹${mcap.toLocaleString()}`;
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-4">
        <div>
          <div className="flex items-center gap-3">
            <h1 className="text-3xl font-extrabold tracking-tight bg-gradient-to-r from-violet-400 via-indigo-200 to-cyan-400 bg-clip-text text-transparent">
              Indian Equities Directory
            </h1>
            <span className="px-2.5 py-1 bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-[11px] font-bold rounded-full flex items-center gap-1.5">
              <span className="w-2 h-2 bg-emerald-400 rounded-full animate-pulse" />
              Offline Database Supported
            </span>
          </div>
          <p className="text-slate-400 mt-1">
            Browse and filter through local database synchronized NSE & BSE stocks
          </p>
        </div>
      </div>

      {/* Filters & Control Panel */}
      <div className="bg-slate-900/60 backdrop-blur-md border border-slate-800 rounded-2xl p-6 shadow-xl space-y-4">
        <form onSubmit={handleSearchSubmit} className="flex flex-col md:flex-row gap-4">
          <div className="relative flex-1">
            <Search className="absolute left-4 top-1/2 -translate-y-1/2 w-5 h-5 text-slate-500" />
            <input
              type="text"
              placeholder="Search by symbol or company name (e.g. RELIANCE, Tata)..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full bg-slate-950 border border-slate-800 rounded-xl py-3 pl-12 pr-4 text-slate-100 placeholder-slate-500 focus:outline-none focus:border-violet-500 transition-colors"
            />
          </div>
          <div className="flex gap-2">
            <button
              type="submit"
              className="px-6 py-3 bg-violet-600 hover:bg-violet-700 active:bg-violet-800 text-white font-medium rounded-xl transition-colors shadow-lg shadow-violet-900/30 flex items-center gap-2"
            >
              Search
            </button>
            <button
              type="button"
              onClick={handleResetFilters}
              className="px-4 py-3 bg-slate-800 hover:bg-slate-700 text-slate-300 font-medium rounded-xl transition-colors border border-slate-700"
            >
              Reset
            </button>
          </div>
        </form>

        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-4 pt-2">
          {/* Sector */}
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-400 uppercase tracking-wider flex items-center gap-1.5">
              <SlidersHorizontal className="w-3.5 h-3.5" /> Sector
            </label>
            <select
              value={sector}
              onChange={(e) => {
                setSector(e.target.value);
                setPage(1);
              }}
              className="w-full bg-slate-950 border border-slate-800 rounded-xl p-2.5 text-slate-200 focus:outline-none focus:border-violet-500 transition-colors"
            >
              <option value="">All Sectors</option>
              {SECTORS.map((sec) => (
                <option key={sec} value={sec}>{sec}</option>
              ))}
            </select>
          </div>

          {/* Sort By */}
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-400 uppercase tracking-wider flex items-center gap-1.5">
              <ArrowUpDown className="w-3.5 h-3.5" /> Sort By
            </label>
            <select
              value={sortBy}
              onChange={(e) => {
                setSortBy(e.target.value);
                setPage(1);
              }}
              className="w-full bg-slate-950 border border-slate-800 rounded-xl p-2.5 text-slate-200 focus:outline-none focus:border-violet-500 transition-colors"
            >
              <option value="name">Company Name</option>
              <option value="symbol">Ticker Symbol</option>
              <option value="price">Share Price</option>
              <option value="pct">% Day Change</option>
              <option value="market_cap">Market Capitalization</option>
              <option value="volume">Trading Volume</option>
            </select>
          </div>

          {/* Sort Order */}
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-400 uppercase tracking-wider flex items-center gap-1.5">
              Order
            </label>
            <select
              value={sortOrder}
              onChange={(e) => {
                setSortOrder(e.target.value as any);
                setPage(1);
              }}
              className="w-full bg-slate-950 border border-slate-800 rounded-xl p-2.5 text-slate-200 focus:outline-none focus:border-violet-500 transition-colors"
            >
              <option value="asc">Ascending</option>
              <option value="desc">Descending</option>
            </select>
          </div>

          {/* Price Range */}
          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-400 uppercase tracking-wider flex items-center gap-1.5">
              <DollarSign className="w-3.5 h-3.5" /> Price Range (₹)
            </label>
            <div className="flex items-center gap-2">
              <input
                type="number"
                placeholder="Min"
                value={priceMin}
                onChange={(e) => setPriceMin(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 rounded-xl p-2 text-slate-200 focus:outline-none focus:border-violet-500 transition-colors"
              />
              <span className="text-slate-600">-</span>
              <input
                type="number"
                placeholder="Max"
                value={priceMax}
                onChange={(e) => setPriceMax(e.target.value)}
                className="w-full bg-slate-950 border border-slate-800 rounded-xl p-2 text-slate-200 focus:outline-none focus:border-violet-500 transition-colors"
              />
            </div>
          </div>
        </div>
      </div>

      {error && (
        <div className="bg-red-950/40 border border-red-800/80 rounded-xl p-4 text-red-300 text-sm">
          {error}
        </div>
      )}

      {/* Stock Cards Grid */}
      {loading ? (
        <div className="flex flex-col items-center justify-center py-16 space-y-4">
          <div className="w-12 h-12 border-4 border-violet-500/20 border-t-violet-500 rounded-full animate-spin"></div>
          <p className="text-slate-400 animate-pulse text-sm">Fetching stock metrics...</p>
        </div>
      ) : stocks.length === 0 ? (
        <div className="bg-slate-900/40 border border-slate-850 rounded-2xl p-12 text-center">
          <p className="text-slate-400 text-lg">No equities found matching filters.</p>
          <button
            onClick={handleResetFilters}
            className="mt-4 px-5 py-2 bg-slate-800 hover:bg-slate-700 text-white rounded-lg transition-colors font-medium text-sm"
          >
            Clear Filters
          </button>
        </div>
      ) : (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {stocks.map((stock) => {
              const isPositive = stock.change >= 0;
              return (
                <div
                  key={stock.symbol}
                  onClick={() => navigate(`/stocks/${stock.symbol}`)}
                  className="group bg-gradient-to-b from-slate-900/80 to-slate-950/90 hover:from-slate-900 hover:to-slate-900 border border-slate-850 hover:border-violet-600/40 rounded-2xl p-5 cursor-pointer shadow-lg hover:shadow-violet-950/20 transition-all duration-300 transform hover:-translate-y-0.5 flex flex-col justify-between"
                >
                  <div className="space-y-3">
                    <div className="flex justify-between items-start">
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-extrabold text-lg text-slate-100 group-hover:text-violet-400 transition-colors">
                            {stock.symbol}
                          </span>
                          <span className="px-2 py-0.5 bg-slate-800/80 text-[10px] text-slate-400 rounded font-semibold uppercase">
                            NSE
                          </span>
                        </div>
                        <h3 className="text-sm font-semibold text-slate-300 mt-1 line-clamp-1">
                          {stock.name}
                        </h3>
                      </div>
                      
                      <div className="text-right">
                        <div className="font-extrabold text-lg text-slate-50">
                          ₹{stock.price ? stock.price.toFixed(2) : '0.00'}
                        </div>
                        <div className={`text-xs font-bold mt-0.5 flex items-center justify-end gap-1 ${
                          isPositive ? 'text-emerald-400' : 'text-rose-400'
                        }`}>
                          <TrendingUp className={`w-3.5 h-3.5 transition-transform ${
                            isPositive ? '' : 'rotate-180'
                          }`} />
                          {isPositive ? '+' : ''}{stock.pct ? stock.pct.toFixed(2) : '0.00'}%
                        </div>
                      </div>
                    </div>

                    <div className="flex flex-wrap gap-1.5 pt-1">
                      <span className="text-[10px] bg-slate-900 border border-slate-800 px-2 py-0.5 rounded text-slate-400">
                        {stock.sector}
                      </span>
                      <span className="text-[10px] bg-slate-900 border border-slate-800 px-2 py-0.5 rounded text-slate-400">
                        {stock.industry}
                      </span>
                    </div>
                  </div>

                  <div className="border-t border-slate-900 mt-4 pt-3 flex justify-between items-center text-xs text-slate-400">
                    <div>
                      <span className="block text-[10px] text-slate-500 uppercase tracking-wider font-medium">Market Cap</span>
                      <span className="font-semibold text-slate-300">{formatMarketCap(stock.market_cap)}</span>
                    </div>
                    <div>
                      <span className="block text-[10px] text-slate-500 uppercase tracking-wider font-medium">Vol</span>
                      <span className="font-semibold text-slate-300">{stock.volume ? stock.volume.toLocaleString() : '-'}</span>
                    </div>
                    <div className="opacity-0 group-hover:opacity-100 transition-opacity flex items-center gap-1 text-violet-400 font-semibold">
                      Analyze <ExternalLink className="w-3.5 h-3.5" />
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Pagination */}
          <div className="flex justify-between items-center bg-slate-900/40 border border-slate-850 rounded-xl p-4 mt-6">
            <span className="text-sm text-slate-400">
              Showing <span className="font-semibold text-slate-200">{(page-1)*limit + 1}</span> to{' '}
              <span className="font-semibold text-slate-200">{Math.min(page*limit, total)}</span> of{' '}
              <span className="font-semibold text-slate-200">{total}</span> assets
            </span>

            <div className="flex gap-2">
              <button
                onClick={() => setPage((p) => Math.max(p - 1, 1))}
                disabled={page === 1}
                className="p-2 bg-slate-850 hover:bg-slate-850/80 disabled:opacity-40 disabled:hover:bg-slate-850 text-slate-300 rounded-lg transition-colors border border-slate-800"
              >
                <ChevronLeft className="w-5 h-5" />
              </button>
              <button
                onClick={() => setPage((p) => Math.min(p + 1, totalPages))}
                disabled={page === totalPages}
                className="p-2 bg-slate-850 hover:bg-slate-850/80 disabled:opacity-40 disabled:hover:bg-slate-850 text-slate-300 rounded-lg transition-colors border border-slate-800"
              >
                <ChevronRight className="w-5 h-5" />
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
