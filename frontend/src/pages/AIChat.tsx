import React, { useState, useEffect, useRef } from 'react';
import api from '../services/api';
import { 
  Send, 
  Cpu, 
  User, 
  Sparkles, 
  RefreshCw,
  HelpCircle,
  TrendingUp,
  TrendingDown,
  MessageSquare,
  Plus,
  Trash2,
  Layers,
  Eye,
  Activity,
  Info,
  Globe,
  ArrowRight,
  Volume2,
  VolumeX,
  Paperclip,
  X
} from 'lucide-react';

interface ChatSession {
  id: number;
  title: string;
  stock_symbol: string | null;
  portfolio_id: number | null;
  watchlist_id: number | null;
  created_at: string;
  updated_at: string;
}

interface ChatMessage {
  id?: number;
  role: 'user' | 'model';
  content: string;
  sources?: {
    market_data?: string;
    news?: string;
    technical_indicators?: string;
    timestamp?: string;
  };
  market_snapshot?: {
    indices?: Record<string, { price: number; change: number; pct: number }>;
    market_status?: { status: string; time: string; msg: string };
    detected_intent?: string;
    stock?: { symbol: string; price: number; change: number; pct: number };
  };
  timestamp?: string;
}

const SUGGESTIONS = [
  "Analyze my portfolio",
  "Analyze my watchlist",
  "Compare TCS vs INFY",
  "Summarize today's market",
  "Top banking stocks",
  "Dividend stocks",
  "Explain today's NIFTY movement"
];

const LOADING_PHASES = [
  "Detecting user intent...",
  "Gathering market indices & indexes status...",
  "Scanning portfolio allocations & watchlist metrics...",
  "Analyzing technical moving averages & oscillators...",
  "Summarizing relevant company news & RSS feeds...",
  "Running prompt compilation & consulting Gemini AI..."
];

export default function AIChat() {
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [loadingPhase, setLoadingPhase] = useState(0);
  const [error, setError] = useState<string | null>(null);
  
  // Expand states for market snapshots in messages
  const [expandedSnapshots, setExpandedSnapshots] = useState<Record<number, boolean>>({});
  const [attachedFile, setAttachedFile] = useState<{ name: string; content: string } | null>(null);
  const [speakingMessageId, setSpeakingMessageId] = useState<number | null>(null);

  const bottomRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Cleanup speech on unmount
  useEffect(() => {
    return () => {
      window.speechSynthesis.cancel();
    };
  }, []);

  // Fetch all chat sessions on mount
  useEffect(() => {
    fetchSessions();
  }, []);

  // Fetch messages when active session changes
  useEffect(() => {
    if (activeSessionId) {
      loadSessionMessages(activeSessionId);
    } else {
      setMessages([]);
    }
  }, [activeSessionId]);

  // Scroll to bottom when messages update or loading status changes
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  // Loading phase animation timer
  useEffect(() => {
    let interval: any;
    if (loading) {
      interval = setInterval(() => {
        setLoadingPhase(prev => (prev < LOADING_PHASES.length - 1 ? prev + 1 : prev));
      }, 1300);
    } else {
      setLoadingPhase(0);
    }
    return () => clearInterval(interval);
  }, [loading]);

  const fetchSessions = async () => {
    try {
      const res = await api.get('/ai/chat/sessions');
      setSessions(res.data);
    } catch (err) {
      console.error("Error fetching sessions:", err);
    }
  };

  const loadSessionMessages = async (id: number) => {
    setError(null);
    try {
      const res = await api.get(`/ai/chat/sessions/${id}/messages`);
      setMessages(res.data);
    } catch (err) {
      console.error("Error loading session messages:", err);
      setError("Failed to load messages for this session.");
    }
  };

  const handleCreateSession = () => {
    setActiveSessionId(null);
    setMessages([]);
    setError(null);
  };

  const handleDeleteSession = async (e: React.MouseEvent, id: number) => {
    e.stopPropagation();
    try {
      await api.delete(`/ai/chat/sessions/${id}`);
      await fetchSessions();
      if (activeSessionId === id) {
        handleCreateSession();
      }
    } catch (err) {
      console.error("Error deleting session:", err);
    }
  };

  const handleSpeak = (text: string, msgIdx: number) => {
    if (speakingMessageId === msgIdx) {
      window.speechSynthesis.cancel();
      setSpeakingMessageId(null);
    } else {
      window.speechSynthesis.cancel();
      
      let cleanText = text;
      
      // Parse JSON strings to speech text if applicable
      if (cleanText.trim().startsWith('{') || cleanText.trim().startsWith('[')) {
        try {
          const parsed = JSON.parse(cleanText);
          if (parsed.summary) {
            cleanText = parsed.summary;
          } else if (parsed.content) {
            cleanText = parsed.content;
          } else if (typeof parsed === 'object') {
            cleanText = Object.values(parsed).filter(v => typeof v === 'string').join(". ");
          }
        } catch (e) {
          // ignore parsing error
        }
      }

      cleanText = cleanText
        // Replace markdown links [Label](URL) with just the Label
        .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1")
        // Remove system price card tags
        .replace(/\[PRICE_CARD:.*?\]/g, "")
        // Remove other brackets contents
        .replace(/\[.*?\]/g, "")
        // Remove remaining parenthetical details/URLs
        .replace(/\(.*?\)/g, "")
        // Strip HTML tags
        .replace(/<\/?[^>]+(>|$)/g, "")
        // Clean markdown indicators
        .replace(/[#*`\-_|~]/g, "")
        .trim();

      if (!cleanText) {
        cleanText = "No readable text content found.";
      }
      
      const utterance = new SpeechSynthesisUtterance(cleanText);
      
      // Select preferred English speaking voice
      const voices = window.speechSynthesis.getVoices();
      const preferredVoice = voices.find(v => v.lang.startsWith('en-IN') || v.lang.startsWith('en-US') || v.lang.startsWith('en-GB'));
      if (preferredVoice) {
        utterance.voice = preferredVoice;
      }
      
      utterance.rate = 0.95; // Slightly slower pace for financial report clarity
      utterance.onend = () => setSpeakingMessageId(null);
      utterance.onerror = () => setSpeakingMessageId(null);
      
      setSpeakingMessageId(msgIdx);
      window.speechSynthesis.speak(utterance);
    }
  };

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const reader = new FileReader();
    reader.onload = (event) => {
      const content = event.target?.result as string;
      setAttachedFile({
        name: file.name,
        content: content || ""
      });
    };
    reader.readAsText(file);
    if (fileInputRef.current) {
      fileInputRef.current.value = "";
    }
  };

  const handleSend = async (textToSend: string) => {
    if (!textToSend.trim() || loading) return;

    const displayContent = attachedFile 
      ? `${textToSend}\n\n📎 *Attached document: ${attachedFile.name}*`
      : textToSend;

    const userMsg: ChatMessage = { 
      role: 'user', 
      content: displayContent,
      timestamp: new Date().toISOString()
    };
    
    setMessages(prev => [...prev, userMsg]);
    setInput('');
    setLoading(true);
    setLoadingPhase(0);
    setError(null);

    const payloadFileContent = attachedFile?.content || null;
    const payloadFileName = attachedFile?.name || null;
    setAttachedFile(null);

    try {
      const res = await api.post('/ai/chat', {
        prompt: textToSend,
        session_id: activeSessionId,
        file_content: payloadFileContent,
        file_name: payloadFileName
      });

      // Update sessions list (dynamic title renaming might have happened)
      await fetchSessions();

      if (!activeSessionId) {
        setActiveSessionId(res.data.session_id);
      }

      const botMsg: ChatMessage = {
        role: 'model',
        content: res.data.response,
        sources: {
          market_data: "Yahoo Finance API",
          news: "Economic Times RSS",
          technical_indicators: "AI Technical Engine",
          timestamp: new Date().toLocaleTimeString()
        },
        market_snapshot: res.data.market_snapshot,
        timestamp: new Date().toISOString()
      };

      setMessages(prev => [...prev, botMsg]);
    } catch (err: any) {
      console.error(err);
      setError(err.response?.data?.detail || "AI response timed out or failed. Please check your internet connection.");
    } finally {
      setLoading(false);
    }
  };

  const toggleSnapshot = (idx: number) => {
    setExpandedSnapshots(prev => ({
      ...prev,
      [idx]: !prev[idx]
    }));
  };

  // Render bracketed visual badges in text
  const formatBadges = (text: string): React.ReactNode => {
    const badgeRegex = /\[(BULLISH|BEARISH|NEUTRAL|HIGH RISK|LOW RISK|STRONG BULLISH|STRONG BEARISH)\]/gi;
    
    const parts = [];
    let lastIndex = 0;
    let match;

    while ((match = badgeRegex.exec(text)) !== null) {
      // Add plain text before badge
      if (match.index > lastIndex) {
        parts.push(text.substring(lastIndex, match.index));
      }

      const badgeText = match[1].toUpperCase();
      let badgeStyle = "";
      if (badgeText.includes("BULLISH")) {
        badgeStyle = "bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 font-bold px-2 py-0.5 rounded text-[10px] inline-flex items-center gap-1";
      } else if (badgeText.includes("BEARISH")) {
        badgeStyle = "bg-red-500/10 border border-red-500/30 text-red-400 font-bold px-2 py-0.5 rounded text-[10px] inline-flex items-center gap-1";
      } else if (badgeText === "HIGH RISK") {
        badgeStyle = "bg-red-500/10 border border-red-500/30 text-red-400 font-bold px-2 py-0.5 rounded text-[10px]";
      } else if (badgeText === "LOW RISK") {
        badgeStyle = "bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 font-bold px-2 py-0.5 rounded text-[10px]";
      } else {
        badgeStyle = "bg-amber-500/10 border border-amber-500/30 text-amber-400 font-bold px-2 py-0.5 rounded text-[10px]";
      }

      parts.push(
        <span key={match.index} className={badgeStyle}>
          {badgeText.includes("BULLISH") && <TrendingUp className="h-3 w-3" />}
          {badgeText.includes("BEARISH") && <TrendingDown className="h-3 w-3" />}
          {badgeText}
        </span>
      );

      lastIndex = badgeRegex.lastIndex;
    }

    if (lastIndex < text.length) {
      parts.push(text.substring(lastIndex));
    }

    return parts.length > 0 ? <>{parts}</> : text;
  };

  // Main custom Markdown/Rich element formatter
  const renderMessageText = (content: string): React.ReactNode => {
    const lines = content.split('\n');
    const elements: React.ReactNode[] = [];
    let currentTableLines: string[] = [];
    let insideTable = false;

    const parseTable = (tableLines: string[], tableKey: number) => {
      // Split row values and filter out empty cells
      const parseRow = (rowText: string) => {
        return rowText.split('|')
          .slice(1, -1) // remove leading and trailing empty columns
          .map(cell => cell.trim());
      };

      const headers = parseRow(tableLines[0]);
      const bodyRows = tableLines.slice(2).map(line => parseRow(line));

      return (
        <div key={`table-${tableKey}`} className="overflow-x-auto my-4 border border-[#1f2235] rounded-xl glass">
          <table className="w-full text-left border-collapse text-[11px]">
            <thead>
              <tr className="bg-[#0c0d15]/80 border-b border-[#1f2235]">
                {headers.map((h, i) => (
                  <th key={i} className="p-3 font-semibold text-slate-300 uppercase tracking-wider">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1f2235]/40">
              {bodyRows.map((row, i) => (
                <tr key={i} className="hover:bg-[#121420]/30 transition-colors">
                  {row.map((cell, cellIdx) => (
                    <td key={cellIdx} className="p-3 text-slate-400 font-medium">
                      {formatBadges(cell)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
    };

    lines.forEach((line, idx) => {
      // 1. Detect Markdown Tables
      const isTableLine = line.trim().startsWith('|');
      
      if (isTableLine) {
        insideTable = true;
        currentTableLines.push(line);
        return;
      } else if (insideTable) {
        // Table block ended
        elements.push(parseTable(currentTableLines, idx));
        currentTableLines = [];
        insideTable = false;
      }

      const trimmedLine = line.trim();

      // 2. Detect Custom Price Cards
      // e.g. [PRICE_CARD: SYMBOL, Price, Change, ChangePercent]
      const priceCardRegex = /^\[PRICE_CARD:\s*([A-Za-z0-9\-\^]+),\s*([\d\.,]+),\s*([+\-\d\.,]+),\s*([+\-\d\.,%]+)\]/i;
      const pcMatch = priceCardRegex.exec(trimmedLine);
      if (pcMatch) {
        const symbol = pcMatch[1];
        const price = pcMatch[2];
        const change = pcMatch[3];
        const pct = pcMatch[4];
        const isUp = !change.startsWith('-');
        
        elements.push(
          <div key={`card-${idx}`} className="my-4 p-4 rounded-2xl border border-[#1f2235] bg-[#0c0d15]/50 backdrop-blur-sm flex items-center justify-between shadow-lg">
            <div className="flex items-center gap-3">
              <div className={`p-2.5 rounded-xl ${isUp ? 'bg-emerald-500/10 text-emerald-400' : 'bg-red-500/10 text-red-400'} border ${isUp ? 'border-emerald-500/20' : 'border-red-500/20'}`}>
                {isUp ? <TrendingUp className="h-5 w-5" /> : <TrendingDown className="h-5 w-5" />}
              </div>
              <div>
                <h4 className="font-bold text-slate-200 text-xs tracking-wider">{symbol}</h4>
                <p className="text-[10px] text-slate-500">Real-time Stock Pricing</p>
              </div>
            </div>
            <div className="text-right">
              <p className="font-extrabold text-slate-100 text-sm">INR {price}</p>
              <p className={`text-[10px] font-bold ${isUp ? 'text-emerald-400' : 'text-red-400'} flex items-center gap-1 justify-end`}>
                {change} ({pct})
              </p>
            </div>
          </div>
        );
        return;
      }

      // 3. Render Bullet Lists
      if (trimmedLine.startsWith('- ') || trimmedLine.startsWith('* ')) {
        const textContent = trimmedLine.substring(2);
        elements.push(
          <ul key={idx} className="list-disc pl-5 my-1.5 space-y-1 text-slate-300">
            <li className="text-[11px] leading-relaxed">
              {formatBadges(textContent)}
            </li>
          </ul>
        );
        return;
      }

      // 4. Render Headings
      if (trimmedLine.startsWith('### ')) {
        elements.push(<h5 key={idx} className="text-xs font-bold text-slate-200 mt-4 mb-2">{trimmedLine.replace('### ', '')}</h5>);
        return;
      }
      if (trimmedLine.startsWith('## ')) {
        elements.push(<h4 key={idx} className="text-sm font-extrabold text-slate-100 mt-5 mb-2 border-b border-[#1f2235] pb-1">{trimmedLine.replace('## ', '')}</h4>);
        return;
      }
      if (trimmedLine.startsWith('# ')) {
        elements.push(<h3 key={idx} className="text-base font-extrabold text-emerald-400 mt-6 mb-3">{trimmedLine.replace('# ', '')}</h3>);
        return;
      }

      // 5. Normal paragraphs / text blocks
      if (trimmedLine.length > 0) {
        const formattedLine = formatBadges(line);
        elements.push(
          <p key={idx} className="text-[11px] text-slate-300 leading-relaxed mb-2.5">
            {formattedLine}
          </p>
        );
      }
    });

    // Fallback if table was at the end of text
    if (insideTable) {
      elements.push(parseTable(currentTableLines, lines.length));
    }

    return <div className="space-y-1">{elements}</div>;
  };

  return (
    <div className="flex h-[calc(100vh-140px)] gap-6 font-sans">
      
      {/* LEFT SIDEBAR - CHAT HISTORY */}
      <div className="w-64 glass rounded-3xl border border-[#1f2235] flex flex-col justify-between overflow-hidden">
        <div className="flex flex-col h-full">
          {/* Header */}
          <div className="p-4 border-b border-[#1f2235] flex items-center justify-between">
            <h4 className="font-bold text-slate-300 text-xs">Chat History</h4>
            <button 
              onClick={handleCreateSession}
              className="p-1.5 rounded-lg bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 hover:bg-emerald-500 hover:text-slate-900 transition-all cursor-pointer"
              title="Start New Chat"
            >
              <Plus className="h-4 w-4" />
            </button>
          </div>

          {/* Session List */}
          <div className="flex-1 overflow-y-auto p-2.5 space-y-1.5 animate-fadeIn">
            {sessions.length === 0 ? (
              <div className="text-center py-8 text-slate-500 text-[10px]">
                No previous conversations.
              </div>
            ) : (
              sessions.map(s => {
                const isActive = activeSessionId === s.id;
                return (
                  <div
                    key={s.id}
                    onClick={() => loadSessionMessages(s.id)}
                    className={`group w-full flex items-center justify-between p-2.5 rounded-xl cursor-pointer transition-all border ${
                      isActive 
                        ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-400' 
                        : 'bg-[#0c0d15]/20 border-transparent text-slate-400 hover:bg-[#121420]/40 hover:text-slate-300'
                    }`}
                  >
                    <div className="flex items-center gap-2 overflow-hidden flex-1 mr-1">
                      <MessageSquare className="h-3.5 w-3.5 flex-shrink-0" />
                      <div className="text-left text-[11px] font-medium truncate w-full">
                        {s.title}
                      </div>
                    </div>
                    
                    <div className="flex items-center gap-1.5 flex-shrink-0">
                      {s.stock_symbol && (
                        <span className="text-[9px] px-1.5 py-0.5 rounded bg-[#1f2235] text-slate-300 font-bold group-hover:hidden">
                          {s.stock_symbol}
                        </span>
                      )}
                      <button
                        onClick={(e) => handleDeleteSession(e, s.id)}
                        className="opacity-0 group-hover:opacity-100 p-1 text-slate-500 hover:text-red-400 rounded transition-all cursor-pointer"
                        title="Delete Session"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>
      </div>

      {/* MAIN CHAT CONVERSATION LOG */}
      <div className="flex-1 flex flex-col justify-between glass rounded-3xl overflow-hidden relative border border-[#1f2235]">
        
        {/* Chat Header */}
        <div className="h-14 border-b border-[#1f2235] px-6 bg-[#0c0d15]/50 flex items-center justify-between z-10">
          <div className="flex items-center gap-2">
            <Cpu className="h-4.5 w-4.5 text-emerald-400 animate-pulse" />
            <div>
              <span className="font-extrabold text-slate-200 text-xs block">AI Stock Intelligence Assistant</span>
              <span className="text-[9px] text-slate-500 block -mt-0.5">Enterprise Indian Stock Copilot (NSE/BSE)</span>
            </div>
          </div>
          
          <div className="flex items-center gap-4">
            {activeSessionId && (
              <button 
                onClick={handleCreateSession}
                className="text-[10px] text-slate-500 hover:text-slate-300 font-bold flex items-center gap-1 transition-colors cursor-pointer"
              >
                <RefreshCw className="h-3 w-3" /> New Session
              </button>
            )}
          </div>
        </div>

        {/* Message Logs Pane */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {messages.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-center max-w-md mx-auto space-y-5 animate-fadeIn">
              <div className="p-4 bg-emerald-500/10 rounded-3xl border border-emerald-500/20 text-emerald-500 animate-pulse">
                <Sparkles className="h-8 w-8" />
              </div>
              <div className="space-y-2">
                <h3 className="font-bold text-slate-200 text-sm">Central Stock Intelligence</h3>
                <p className="text-slate-400 text-xs leading-relaxed">
                  Analyze Indian shares, portfolios, watchlists, technical charts, news summaries, and company metrics with a single request.
                </p>
              </div>
              
              {/* suggestions card */}
              <div className="w-full grid grid-cols-2 gap-2 mt-4 text-left">
                {SUGGESTIONS.slice(0, 4).map((s, idx) => (
                  <button
                    key={idx}
                    onClick={() => handleSend(s)}
                    className="p-3 bg-[#0c0d15]/40 hover:bg-[#0c0d15] border border-[#1f2235] hover:border-emerald-500/30 text-slate-300 hover:text-emerald-400 rounded-2xl text-[10px] font-semibold text-left transition-all leading-normal cursor-pointer"
                  >
                    {s} <ArrowRight className="h-3 w-3 inline ml-1 float-right mt-0.5 text-slate-600 group-hover:text-emerald-400" />
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((m, idx) => {
              const isUser = m.role === 'user';
              return (
                <div key={idx} className={`flex gap-4 ${isUser ? 'justify-end' : 'justify-start'} animate-fadeIn`}>
                  
                  {/* Bot Icon */}
                  {!isUser && (
                    <div className="h-8 w-8 rounded-xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-500 flex-shrink-0">
                      <Cpu className="h-4.5 w-4.5" />
                    </div>
                  )}

                  {/* Message Bubble Container */}
                  <div className="max-w-[85%] flex flex-col gap-1.5">
                    
                    {/* Main bubble */}
                    <div className={`p-4.5 rounded-2xl text-[11px] leading-relaxed shadow-md ${
                      isUser 
                        ? 'bg-emerald-500 text-slate-950 font-bold rounded-tr-none' 
                        : 'bg-[#121420] border border-[#1f2235] text-slate-300 rounded-tl-none glass'
                    }`}>
                      {isUser ? (
                        <div className="whitespace-pre-wrap">{m.content}</div>
                      ) : (
                        renderMessageText(m.content)
                      )}
                    </div>

                    {/* Sources and snapshot toggler for Bot responses */}
                    {!isUser && (
                      <div className="px-2 flex items-center justify-between text-[9px] text-slate-500 font-semibold gap-4">
                        <div className="flex items-center gap-3">
                          {m.sources && (
                            <div className="flex items-center gap-1.5">
                              <Globe className="h-3 w-3 text-slate-600" />
                              <span>Sources: {m.sources.market_data} | {m.sources.news}</span>
                            </div>
                          )}
                          <button
                            type="button"
                            onClick={() => handleSpeak(m.content, idx)}
                            className="text-slate-400 hover:text-emerald-400 flex items-center gap-1 cursor-pointer transition-colors"
                            title={speakingMessageId === idx ? "Stop speaking" : "Read message aloud"}
                          >
                            {speakingMessageId === idx ? (
                              <>
                                <VolumeX className="h-3.5 w-3.5 text-emerald-400 animate-pulse" />
                                <span className="text-emerald-400 font-bold">Mute</span>
                              </>
                            ) : (
                              <>
                                <Volume2 className="h-3.5 w-3.5" />
                                <span>Speak</span>
                              </>
                            )}
                          </button>
                        </div>
                        
                        {m.market_snapshot && (
                          <button
                            onClick={() => toggleSnapshot(idx)}
                             className="text-emerald-500 hover:text-emerald-400 flex items-center gap-0.5 transition-colors cursor-pointer"
                          >
                            <Activity className="h-3 w-3" /> 
                            {expandedSnapshots[idx] ? 'Hide Market Snapshot' : 'Show Market Snapshot'}
                          </button>
                        )}
                      </div>
                    )}

                    {/* Snapshot expansion panel */}
                    {!isUser && m.market_snapshot && expandedSnapshots[idx] && (
                      <div className="p-3 bg-[#0c0d15]/80 border border-[#1f2235] rounded-xl space-y-2 mt-1.5 animate-fadeIn">
                        <div className="flex items-center gap-1.5 text-slate-400 font-bold text-[9px] uppercase border-b border-[#1f2235] pb-1">
                          <Info className="h-3.5 w-3.5 text-slate-500" />
                          <span>Market state at time of response generation</span>
                        </div>
                        
                        <div className="grid grid-cols-3 gap-2">
                          {m.market_snapshot.indices && Object.entries(m.market_snapshot.indices).map(([name, detail]) => {
                            const up = detail.pct >= 0;
                            return (
                              <div key={name} className="p-2 bg-[#121420]/50 rounded-lg border border-[#1f2235]/40 text-center">
                                <span className="text-[8px] text-slate-500 block font-semibold">{name}</span>
                                <span className="text-[10px] text-slate-300 block font-extrabold mt-0.5">INR {detail.price}</span>
                                <span className={`text-[8px] font-bold block mt-0.5 ${up ? 'text-emerald-400' : 'text-red-400'}`}>
                                  {up ? '+' : ''}{detail.pct}%
                                </span>
                              </div>
                            );
                          })}
                        </div>
                        
                        {m.market_snapshot.stock && (
                          <div className="p-2 bg-emerald-500/5 rounded-lg border border-emerald-500/10 flex justify-between items-center text-[9px]">
                            <div className="flex items-center gap-1.5">
                              <span className="font-extrabold text-emerald-400">{m.market_snapshot.stock.symbol}</span>
                              <span className="text-slate-500 font-medium">Price snapshot:</span>
                            </div>
                            <span className="font-bold text-slate-300">
                              INR {m.market_snapshot.stock.price} 
                              <span className={`ml-1.5 ${m.market_snapshot.stock.pct >= 0 ? 'text-emerald-400' : 'text-red-400'}`}>
                                ({m.market_snapshot.stock.pct >= 0 ? '+' : ''}{m.market_snapshot.stock.pct}%)
                              </span>
                            </span>
                          </div>
                        )}
                      </div>
                    )}
                  </div>

                  {/* User Icon */}
                  {isUser && (
                    <div className="h-8 w-8 rounded-xl bg-blue-500/10 border border-blue-500/20 flex items-center justify-center text-blue-400 flex-shrink-0">
                      <User className="h-4.5 w-4.5" />
                    </div>
                  )}

                </div>
              );
            })
          )}
          
          {/* Dynamic Loading Pipeline */}
          {loading && (
            <div className="flex gap-4 justify-start">
              <div className="h-8 w-8 rounded-xl bg-emerald-500/10 flex items-center justify-center text-emerald-500 flex-shrink-0 animate-spin">
                <Cpu className="h-4.5 w-4.5" />
              </div>
              <div className="bg-[#121420]/50 border border-[#1f2235]/40 p-4 rounded-2xl text-[10px] text-slate-500 italic max-w-sm flex items-center gap-2">
                <div className="h-2 w-2 rounded-full bg-emerald-400 animate-ping"></div>
                <span>{LOADING_PHASES[loadingPhase]}</span>
              </div>
            </div>
          )}

          {error && (
            <div className="p-3.5 bg-red-500/10 border border-red-500/20 text-red-400 rounded-xl text-[10px] font-bold">
              {error}
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Form area at bottom */}
        <div className="p-6 border-t border-[#1f2235] bg-[#0c0d15]/30 flex flex-col">
          
          {/* Suggestions Tray */}
          {messages.length > 0 && (
            <div className="flex gap-1.5 overflow-x-auto pb-3 scrollbar-none">
              {SUGGESTIONS.map((s, idx) => (
                <button
                  key={idx}
                  onClick={() => handleSend(s)}
                  className="px-3 py-1.5 bg-[#0c0d15]/65 hover:bg-[#121420] border border-[#1f2235] hover:border-emerald-500/20 rounded-xl text-[9px] text-slate-400 hover:text-emerald-400 font-semibold transition-all whitespace-nowrap cursor-pointer"
                >
                  {s}
                </button>
              ))}
            </div>
          )}

          {/* Attachment Pill */}
          {attachedFile && (
            <div className="flex items-center gap-1.5 px-3 py-1.5 bg-emerald-500/10 border border-emerald-500/30 rounded-xl text-[10px] text-emerald-400 font-semibold mb-3 self-start animate-fadeIn w-max">
              <Paperclip className="h-3.5 w-3.5" />
              <span className="truncate max-w-[200px]">{attachedFile.name}</span>
              <button
                type="button"
                onClick={() => setAttachedFile(null)}
                className="p-0.5 rounded-full hover:bg-emerald-500/20 text-emerald-400 transition-colors cursor-pointer"
              >
                <X className="h-3 w-3" />
              </button>
            </div>
          )}

          <form 
            onSubmit={(e) => { e.preventDefault(); handleSend(input); }}
            className="flex gap-3 bg-[#0c0d15] border border-[#1f2235] focus-within:border-emerald-500 rounded-2xl p-2.5 transition-colors items-center"
          >
            {/* Hidden File Input */}
            <input 
              type="file" 
              ref={fileInputRef}
              onChange={handleFileUpload}
              accept=".txt,.csv,.json,.md,.html,.xml,.js,.ts,.py"
              className="hidden" 
            />
            
            {/* Paperclip Button */}
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              disabled={loading}
              className="p-2 rounded-xl text-slate-500 hover:text-emerald-400 hover:bg-[#121420] transition-colors cursor-pointer"
              title="Attach analysis or text document"
            >
              <Paperclip className="h-4.5 w-4.5" />
            </button>

            <input
              type="text"
              placeholder="Ask anything about stocks, watchlists, or portfolio (e.g. 'Compare TCS vs Infosys' or 'Analyze my portfolio')..."
              className="flex-1 bg-transparent px-3 text-xs text-slate-200 placeholder-slate-600 outline-none"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={loading}
            />
            <button
              type="submit"
              disabled={!input.trim() || loading}
              className="bg-emerald-500 hover:bg-emerald-400 text-slate-900 font-bold p-3 rounded-xl disabled:opacity-50 disabled:pointer-events-none transition-colors cursor-pointer"
            >
              <Send className="h-4 w-4" />
            </button>
          </form>
        </div>

      </div>

      {/* SUGGESTION TRAY - RIGHT SIDE BAR */}
      <div className="w-72 glass p-6 rounded-3xl flex flex-col justify-between hidden xl:flex border border-[#1f2235]">
        <div className="space-y-4">
          <div className="flex items-center gap-2 text-emerald-400 border-b border-[#1f2235] pb-3">
            <HelpCircle className="h-4.5 w-4.5" />
            <h4 className="font-bold text-xs text-slate-200">Recommended Enquiries</h4>
          </div>
          
          <div className="space-y-2">
            {SUGGESTIONS.map((s, idx) => (
              <button
                key={idx}
                onClick={() => handleSend(s)}
                className="w-full text-left bg-[#0c0d15]/40 hover:bg-[#0c0d15] border border-[#1f2235] hover:border-emerald-500/20 p-3 rounded-xl text-[10px] text-slate-400 hover:text-slate-200 font-semibold transition-all leading-normal cursor-pointer"
              >
                {s}
              </button>
            ))}
          </div>
        </div>

        <div className="p-4 bg-slate-950/40 rounded-2xl border border-[#1f2235]/40 text-[9px] text-slate-500 leading-normal italic">
          *Disclaimers: AI Stock Intelligence assistant operates exclusively on analytical algorithms for educational intelligence and does not guarantee returns or provide advisory recommendations.
        </div>
      </div>

    </div>
  );
}
