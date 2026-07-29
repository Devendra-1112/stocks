import React, { useState, useEffect } from 'react';
import api from '../services/api';
import { 
  Newspaper, 
  Search, 
  ArrowUpRight, 
  TrendingUp, 
  TrendingDown, 
  Activity, 
  AlertCircle, 
  Calendar, 
  Bookmark, 
  Globe, 
  Cpu, 
  Sparkles,
  RefreshCw,
  Layers
} from 'lucide-react';
import { motion, AnimatePresence } from 'framer-motion';

interface Article {
  title: string;
  url: string;
  summary: string;
  sentiment: 'POSITIVE' | 'NEGATIVE' | 'NEUTRAL';
  sentiment_score?: number;
  impact: 'HIGH' | 'MEDIUM' | 'LOW';
  published_at: string;
  source: string;
  entities?: string[];
  category?: string;
}

export default function NewsSection() {
  const [articles, setArticles] = useState<Article[]>([]);
  const [searchSymbol, setSearchSymbol] = useState<string>('');
  const [loading, setLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  
  // AI summary states
  const [aiSummary, setAiSummary] = useState<string | null>(null);
  const [aiLoading, setAiLoading] = useState<boolean>(false);
  const [aiError, setAiError] = useState<string | null>(null);

  const fetchNews = async (symbolFilter = '') => {
    setLoading(true);
    setError(null);
    try {
      const params = symbolFilter 
        ? { symbol: symbolFilter.trim().toUpperCase(), limit: 24 } 
        : { limit: 24 };
      const res = await api.get('/news', { params });
      setArticles(res.data || []);
      setAiSummary(null); // Clear previous AI summaries when feed changes
    } catch (err: any) {
      console.error("Error loading news feed", err);
      setError("Failed to retrieve real-time news articles. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchNews();
  }, []);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    fetchNews(searchSymbol);
  };

  const handleResetSearch = () => {
    setSearchSymbol('');
    fetchNews('');
  };

  // Trigger AI news synthesizer
  const synthesizeNewsWithAI = async () => {
    if (articles.length === 0) return;
    setAiLoading(true);
    setAiError(null);
    setAiSummary(null);

    const newsListText = articles
      .slice(0, 5)
      .map((a, i) => `${i + 1}. Title: "${a.title}" (Source: ${a.source}, Sentiment: ${a.sentiment})\n   Summary: ${a.summary}`)
      .join('\n\n');

    const prompt = `You are a Senior Investment Analyst. Synthesize the following stock market news articles into a highly concise, professional 3-sentence executive summary. Then, list exactly 3 bullet points showing key strategic impact/implications for Indian retail investors:\n\n${newsListText}`;

    try {
      const res = await api.post('/ai/chat', { prompt });
      setAiSummary(res.data.response || 'Synthesis completed. Please check your market parameters.');
    } catch (err) {
      console.error("AI synthesis failed", err);
      setAiError("Unable to synthesize news summary. Gemini API might be rate-limited or credentials missing.");
    } finally {
      setAiLoading(false);
    }
  };

  // Calculations for news feed metrics
  const totalArticles = articles.length;
  const positiveArticles = articles.filter(a => a.sentiment === 'POSITIVE').length;
  const negativeArticles = articles.filter(a => a.sentiment === 'NEGATIVE').length;
  const highImpactArticles = articles.filter(a => a.impact === 'HIGH').length;

  const avgSentimentScore = totalArticles
    ? articles.reduce((acc, a) => acc + (a.sentiment_score || 0), 0) / totalArticles
    : 0;

  const bullishRatio = totalArticles 
    ? Math.round((positiveArticles / totalArticles) * 100) 
    : 50;

  const bearishRatio = totalArticles 
    ? Math.round((negativeArticles / totalArticles) * 100) 
    : 50;

  const highImpactPercentage = totalArticles 
    ? Math.round((highImpactArticles / totalArticles) * 100) 
    : 0;

  const getImpactColor = (impact: string) => {
    switch (impact) {
      case 'HIGH': return 'bg-red-500/10 text-red-400 border border-red-500/25 shadow-[0_0_8px_rgba(239,68,68,0.1)]';
      case 'MEDIUM': return 'bg-violet-500/10 text-violet-400 border border-violet-500/25';
      default: return 'bg-slate-500/10 text-slate-400 border border-slate-500/20';
    }
  };

  const getSentimentColor = (sent: string) => {
    switch (sent) {
      case 'POSITIVE': return 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 shadow-[0_0_8px_rgba(16,185,129,0.08)]';
      case 'NEGATIVE': return 'bg-red-500/10 text-red-400 border border-red-500/20 shadow-[0_0_8px_rgba(239,68,68,0.08)]';
      default: return 'bg-slate-500/10 text-slate-400 border border-slate-500/15';
    }
  };

  const formatDate = (dateStr: string) => {
    try {
      const dt = new Date(dateStr);
      return dt.toLocaleDateString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' });
    } catch {
      return dateStr;
    }
  };

  return (
    <div className="space-y-8 font-sans pb-12">
      
      {/* Header Info */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 border-b border-[#1f2235]/40 pb-4">
        <div>
          <h2 className="text-xl font-black text-slate-100 tracking-tight flex items-center gap-2">
            <Newspaper className="h-5 w-5 text-blue-400" />
            Market News & Impact Section
          </h2>
          <p className="text-slate-400 text-xs mt-1">
            Real-time corporate news feeds integrated with sentiment tracking and market impact calculators.
          </p>
        </div>
        
        {/* Search Bar */}
        <form onSubmit={handleSearchSubmit} className="flex items-center gap-2 w-full md:w-auto">
          <div className="relative flex-1 md:w-64">
            <Search className="absolute left-3.5 top-3 h-4 w-4 text-slate-500" />
            <input
              type="text"
              placeholder="Filter by stock symbol (e.g. INFY)..."
              value={searchSymbol}
              onChange={(e) => setSearchSymbol(e.target.value)}
              className="w-full bg-[#121420] border border-[#1f2235] rounded-xl py-2.5 pl-10 pr-4 text-sm text-slate-200 focus:outline-none focus:border-blue-500 transition-colors duration-300"
            />
          </div>
          <button
            type="submit"
            className="px-4 py-2.5 bg-blue-600 hover:bg-blue-700 text-slate-100 text-sm font-semibold rounded-xl transition duration-300 cursor-pointer"
          >
            Filter
          </button>
          {searchSymbol && (
            <button
              type="button"
              onClick={handleResetSearch}
              className="px-3 py-2.5 bg-[#121420] border border-[#1f2235] hover:bg-[#1a1c2d] text-slate-400 rounded-xl text-xs transition duration-300"
            >
              Clear
            </button>
          )}
        </form>
      </div>

      {/* Metrics Row Grid (4 Columns) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6">
        
        {/* Metric 1: Average Sentiment Score */}
        <div className="glass p-5 rounded-2xl border border-[#1f2235] flex flex-col justify-between min-h-[120px]">
          <span className="block text-[10px] text-slate-500 uppercase font-semibold">Average Sentiment Score</span>
          <div className="mt-2 flex items-baseline justify-between">
            <span className={`text-2xl font-black ${
              avgSentimentScore > 0.05 ? 'text-emerald-400' : avgSentimentScore < -0.05 ? 'text-red-400' : 'text-slate-300'
            }`}>
              {avgSentimentScore > 0 ? '+' : ''}{avgSentimentScore.toFixed(3)}
            </span>
            <span className="inline-flex items-center gap-1 text-[10px] font-extrabold text-slate-200">
              {avgSentimentScore > 0.05 ? (
                <TrendingUp className="h-3.5 w-3.5 text-emerald-400" />
              ) : avgSentimentScore < -0.05 ? (
                <TrendingDown className="h-3.5 w-3.5 text-red-400" />
              ) : null}
              {avgSentimentScore > 0.05 ? 'Bullish Bias' : avgSentimentScore < -0.05 ? 'Bearish Bias' : 'Consolidating'}
            </span>
          </div>
          <span className="block text-[9px] text-slate-500 italic mt-2">Overall sentiment drift of current news feed</span>
        </div>

        {/* Metric 2: Bullish/Bearish Ratio */}
        <div className="glass p-5 rounded-2xl border border-[#1f2235] flex flex-col justify-between min-h-[120px]">
          <div className="flex items-center justify-between text-[10px] text-slate-500 uppercase font-semibold">
            <span>Bullish Ratio</span>
            <span className="text-slate-300 font-extrabold">{bullishRatio}%</span>
          </div>
          <div className="h-2 w-full bg-[#121420] rounded-full overflow-hidden flex mt-2">
            <div className="h-full bg-emerald-500" style={{ width: `${bullishRatio}%` }} />
            <div className="h-full bg-red-500" style={{ width: `${bearishRatio}%` }} />
          </div>
          <span className="block text-[9px] text-slate-500 italic mt-2">Percentage ratio of positive to negative news items</span>
        </div>

        {/* Metric 3: High-Impact News Ratio */}
        <div className="glass p-5 rounded-2xl border border-[#1f2235] flex flex-col justify-between min-h-[120px]">
          <div className="flex items-center justify-between text-[10px] text-slate-500 uppercase font-semibold">
            <span>High-Volatility News</span>
            <span className="text-slate-300 font-extrabold">{highImpactPercentage}%</span>
          </div>
          <div className="h-2 w-full bg-[#121420] rounded-full overflow-hidden mt-2">
            <div 
              className="h-full bg-violet-500 shadow-[0_0_8px_rgba(139,92,246,0.3)] transition-all duration-500" 
              style={{ width: `${highImpactPercentage}%` }} 
            />
          </div>
          <span className="block text-[9px] text-slate-500 italic mt-2">News triggering significant expected price impact</span>
        </div>

        {/* Metric 4: AI News Synthesizer Trigger */}
        <div className="glass p-5 rounded-2xl border border-[#1f2235] flex flex-col justify-between bg-gradient-to-br from-[#121420] to-[#161a35]/40 relative overflow-hidden min-h-[120px]">
          <div className="absolute right-3.5 top-3.5 text-blue-400">
            <Cpu className="h-4 w-4 animate-pulse" />
          </div>
          <span className="block text-[10px] text-slate-400 uppercase font-semibold tracking-wider">AI Copilot Analysis</span>
          <button
            onClick={synthesizeNewsWithAI}
            disabled={aiLoading || articles.length === 0}
            className="w-full mt-2.5 py-1.5 px-3 bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 disabled:from-slate-800 disabled:to-slate-800 text-slate-100 font-bold text-xs rounded-lg transition duration-300 flex items-center justify-center gap-1.5 cursor-pointer disabled:shadow-none"
          >
            {aiLoading ? (
              <>
                <div className="h-3 w-3 border-2 border-slate-300 border-t-transparent rounded-full animate-spin" />
                Analyzing...
              </>
            ) : (
              <>
                <Sparkles className="h-3.5 w-3.5 text-amber-300" />
                Synthesize Feed
              </>
            )}
          </button>
          <span className="block text-[8px] text-slate-500 italic mt-2">Summarize news with LLM sequential failover</span>
        </div>

      </div>

      {/* AI Synthesis Summary Card (Full Width) */}
      <AnimatePresence>
        {(aiSummary || aiError) && (
          <motion.div
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            className="glass p-6 rounded-2xl border border-[#1f2235] bg-gradient-to-r from-[#121420] to-[#1a1c36]/20 relative overflow-hidden"
          >
            <div className="absolute right-4 top-4 text-blue-400">
              <Sparkles className="h-4 w-4 animate-pulse" />
            </div>
            
            {aiSummary && (
              <div className="space-y-4">
                <span className="block text-[10px] uppercase tracking-wider text-blue-400 font-black">
                  AI Executive Summary Digest
                </span>
                <div className="text-xs text-slate-300 leading-relaxed whitespace-pre-line space-y-2">
                  {aiSummary}
                </div>
              </div>
            )}

            {aiError && (
              <div className="flex items-start gap-2 text-red-400 text-sm">
                <AlertCircle className="h-5 w-5 flex-shrink-0 mt-0.5" />
                <span>{aiError}</span>
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>

      {/* News Feed Grid (3 Column Square Boxes) */}
      <div className="space-y-6">
        <div className="flex items-center justify-between border-b border-[#1f2235]/40 pb-2">
          <span className="text-xs font-bold text-slate-400 uppercase tracking-wider">
            {searchSymbol ? `News results for "${searchSymbol.toUpperCase()}"` : 'Latest Stock Market Feed'}
          </span>
          <button 
            onClick={() => fetchNews(searchSymbol)}
            className="flex items-center gap-1.5 text-xs text-slate-400 hover:text-slate-200 transition"
          >
            <RefreshCw className="h-3 w-3" />
            Reload Feed
          </button>
        </div>

        {loading ? (
          <div className="flex flex-col items-center justify-center py-20 gap-4">
            <div className="h-10 w-10 border-4 border-blue-500 border-t-transparent rounded-full animate-spin" />
            <span className="text-slate-400 text-sm">Parsing news streams & extracting sentiments...</span>
          </div>
        ) : error ? (
          <div className="p-6 bg-red-500/10 border border-red-500/20 rounded-2xl flex items-center gap-3 text-red-400 text-sm">
            <AlertCircle className="h-5 w-5 flex-shrink-0" />
            <span>{error}</span>
          </div>
        ) : articles.length === 0 ? (
          <div className="p-12 text-center border border-dashed border-[#1f2235] rounded-3xl space-y-4">
            <Newspaper className="h-10 w-10 text-slate-600 mx-auto" />
            <div>
              <p className="text-slate-300 font-bold">No matching news found</p>
              <p className="text-slate-500 text-xs mt-1">Try searching for other major NSE symbols like RELIANCE, TCS, or HDFCBANK.</p>
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {articles.map((art, idx) => (
              <motion.div
                initial={{ opacity: 0, y: 15 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.3, delay: idx * 0.05 }}
                key={art.url + idx}
                className="glass aspect-square min-h-[300px] p-6 rounded-2xl border border-[#1f2235] hover:border-slate-700 transition-all duration-300 relative overflow-hidden group flex flex-col justify-between"
              >
                {/* Subtle sentiment-colored side border */}
                <div className={`absolute left-0 top-0 bottom-0 w-1.5 ${
                  art.sentiment === 'POSITIVE' ? 'bg-emerald-500' : art.sentiment === 'NEGATIVE' ? 'bg-red-500' : 'bg-slate-600'
                }`} />

                {/* Source & Date Info */}
                <div className="flex items-center justify-between text-[10px] font-bold text-slate-500 uppercase tracking-wider">
                  <span className="flex items-center gap-1">
                    <Globe className="h-3 w-3 text-slate-500" />
                    {art.source}
                  </span>
                  <span className="flex items-center gap-1">
                    <Calendar className="h-3 w-3 text-slate-500" />
                    {formatDate(art.published_at)}
                  </span>
                </div>

                {/* Title & Description section (Flex-1) */}
                <div className="flex-1 flex flex-col justify-center my-4 overflow-hidden">
                  {/* News Title */}
                  <a
                    href={art.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="text-sm font-extrabold text-slate-200 hover:text-blue-400 transition duration-300 flex items-start gap-1 mb-2"
                  >
                    <span className="line-clamp-2 leading-snug">{art.title}</span>
                    <ArrowUpRight className="h-3.5 w-3.5 flex-shrink-0 opacity-0 group-hover:opacity-100 transition duration-300" />
                  </a>

                  {/* Summary */}
                  <div className="text-slate-400 text-xs leading-relaxed overflow-y-auto max-h-[110px] pr-1.5 scrollbar-thin scrollbar-thumb-slate-800 scrollbar-track-transparent text-left my-2 flex-1">
                    {art.summary}
                  </div>
                </div>

                {/* Badges and Tags row */}
                <div className="pt-3 border-t border-[#1f2235]/40 flex flex-col gap-2">
                  <div className="flex items-center justify-between">
                    {/* Sentiment Badge */}
                    <span className={`inline-flex items-center px-2 py-0.5 rounded text-[9px] font-bold ${getSentimentColor(art.sentiment)}`}>
                      {art.sentiment}
                      {art.sentiment_score !== undefined && (
                        <span className="ml-1 opacity-80">
                          ({art.sentiment_score >= 0 ? '+' : ''}{art.sentiment_score.toFixed(2)})
                        </span>
                      )}
                    </span>

                    {/* Impact Badge */}
                    <span className={`inline-flex items-center px-2 py-0.5 rounded text-[9px] font-bold uppercase ${getImpactColor(art.impact)}`}>
                      {art.impact} IMPACT
                    </span>
                  </div>

                  {/* Entities Mentioned */}
                  {art.entities && art.entities.length > 0 && (
                    <div className="flex flex-wrap items-center gap-1 max-h-[36px] overflow-hidden">
                      {art.entities.slice(0, 2).map(ent => (
                        <span 
                          key={ent} 
                          className="px-1.5 py-0.5 bg-[#090a0f] border border-[#1f2235] text-slate-400 text-[8px] font-bold rounded"
                        >
                          {ent}
                        </span>
                      ))}
                      {art.entities.length > 2 && (
                        <span className="text-[8px] text-slate-500 font-bold">+{art.entities.length - 2} more</span>
                      )}
                    </div>
                  )}
                </div>
              </motion.div>
            ))}
          </div>
        )}
      </div>

    </div>
  );
}
