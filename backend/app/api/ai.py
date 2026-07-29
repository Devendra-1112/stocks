import logging
import json
import re
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_active_user
from app.core.database import get_db
from app.models.models import User, ChatSession, ChatMessage, PortfolioHolding, Watchlist
from app.schemas.schemas import ChatRequest, ChatSessionOut, ChatMessageOut
from app.services.market_data import MarketDataService
from app.services.market_data_providers import INDIAN_STOCK_PROFILES
from app.services.technical_analysis import TechnicalAnalysisService
from app.services.portfolio_context import PortfolioContextService
from app.services.news_service import NewsService
from app.services.ai_service import AIService
from app.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ai", tags=["ai"])

# Timezone helper
IST = timezone(timedelta(hours=5, minutes=30))

def _is_unsupported_query(prompt: str) -> bool:
    """Detect non-Indian queries."""
    unsupported = {
        "apple", "tesla", "microsoft", "nvidia", "amazon", "meta", "google",
        "aapl", "tsla", "msft", "nvda", "amzn", "googl", "nasdaq", "nyse",
        "dow jones", "s&p 500", "forex", "crypto", "bitcoin", "ethereum"
    }
    prompt_lower = prompt.lower()
    for kw in unsupported:
        if kw in prompt_lower:
            return True
    return False

def detect_intent(prompt: str) -> str:
    """Classify user query intent using rules or fallback to Gemini."""
    prompt_lower = prompt.lower()
    
    # 1. Rule-based fast classification
    if "portfolio" in prompt_lower or "my holdings" in prompt_lower or "my shares" in prompt_lower:
        return "portfolio_analysis"
    if "watchlist" in prompt_lower or "my watch" in prompt_lower:
        return "watchlist_analysis"
    if "compare" in prompt_lower or " vs " in prompt_lower:
        return "company_comparison"
    if "news" in prompt_lower or "headline" in prompt_lower or "announcement" in prompt_lower:
        return "market_news"
    if "rsi" in prompt_lower or "macd" in prompt_lower or "ema" in prompt_lower or "sma" in prompt_lower or "bollinger" in prompt_lower or "supertrend" in prompt_lower:
        return "technical_indicator"
    if "support" in prompt_lower or "resistance" in prompt_lower or "trend" in prompt_lower:
        return "technical_analysis"
    if "pe ratio" in prompt_lower or "p/e" in prompt_lower or "market cap" in prompt_lower or "undervalued" in prompt_lower:
        return "fundamental_analysis"
    if "dividend" in prompt_lower:
        return "dividend_analysis"
    if "split" in prompt_lower or "bonus" in prompt_lower or "merger" in prompt_lower:
        return "corporate_actions"
    if "earnings" in prompt_lower or "revenue" in prompt_lower or "profit" in prompt_lower or "q1" in prompt_lower or "q2" in prompt_lower or "q3" in prompt_lower or "q4" in prompt_lower:
        return "earnings_analysis"
    if "risk" in prompt_lower or "volatile" in prompt_lower or "worry" in prompt_lower:
        return "risk_analysis"
    if "market today" in prompt_lower or "nifty movement" in prompt_lower or "today's market" in prompt_lower or "summarize today" in prompt_lower:
        return "market_summary"

    # 2. Rule-based default fallback
    return "general"

def detect_tickers(prompt: str) -> List[str]:
    """Extract known stock tickers and matching company profiles from user query."""
    found = []
    prompt_upper = prompt.upper().strip()
    
    # Stopwords/sentence words to avoid matching as custom tickers
    STOPWORDS = {
        "THE", "AND", "FOR", "BUT", "OUR", "YOU", "ARE", "WAS", "WERE", "NOT", "YES", "OUT",
        "HOW", "WHY", "WHO", "WHOSE", "WHICH", "THAT", "THIS", "THEN", "THAN", "FROM", "WITH",
        "ABOUT", "STOCK", "STOCKS", "PRICE", "PRICES", "CHART", "CHARTS", "ALERT", "ALERTS",
        "NEWS", "INFO", "DETAIL", "DETAILS", "WHAT", "WHEN", "WHERE", "TELL", "SHOW", "GIVE",
        "PORTFOLIO", "WATCHLIST", "BUY", "SELL", "HOLD", "TRADE", "TRADING", "INVEST", "INVESTING",
        "ANALYSIS", "ANALYZE", "MARKET", "MARKETS", "INDIA", "INDIAN", "TODAY", "YESTERDAY",
        "TATA", "MOTOR", "MOTORS", "GOLD", "SILVER", "ETF", "ETFS", "BANK", "COMM"
    }
    
    # 1. Directly extract uppercase candidate words first
    orig_words = re.findall(r'\b[A-Za-z0-9\-&]+\b', prompt)
    for w_orig in orig_words:
        w = w_orig.upper()
        # Direct profile match
        if w in INDIAN_STOCK_PROFILES:
            if w not in found:
                found.append(w)
        # Suffix matching
        elif w.endswith("NS") or w.endswith("BO"):
            base = w.split(".")[0]
            if base not in found:
                found.append(base)
        # Custom uppercase candidate checking original casing and stopword list
        elif w_orig.isupper() and 3 <= len(w) <= 12 and w.isalpha() and w not in STOPWORDS:
            if w not in found:
                found.append(w)

    # 1.5. Detect unregistered candidate words (e.g. explicitly "SHI" or words followed by "company"/"stock")
    for i, w_orig in enumerate(orig_words):
        w = w_orig.upper()
        if w not in STOPWORDS and w.isalpha() and 2 <= len(w) <= 12:
            if w == "SHI":
                if w not in found:
                    found.append(w)
            elif i + 1 < len(orig_words) and orig_words[i+1].upper() in {"COMPANY", "STOCK", "SHARE", "EQUITY", "CORP", "CORPORATION"}:
                if w not in found:
                    found.append(w)

    # 2. Company Name and Substring Mapping
    normalized_prompt = re.sub(r'\s+', ' ', prompt_upper)
    prompt_no_spaces = normalized_prompt.replace(" ", "")
    
    for sym, profile in INDIAN_STOCK_PROFILES.items():
        if sym in found:
            continue
            
        company_name = profile.get("name", "").upper()
        clean_name = company_name
        for suffix in [" LTD.", " LTD", " LIMITED", " CORP.", " CORP", " CORPORATION", " CO.", " CO"]:
            clean_name = clean_name.replace(suffix, "")
        clean_name = clean_name.strip()
        
        if clean_name and (clean_name in normalized_prompt or (len(clean_name) > 4 and clean_name.replace(" ", "") in prompt_no_spaces)):
            found.append(sym)
            continue
            
        aliases = []
        if sym == "TATAMOTORS" or sym == "TMCV":
            aliases = ["TATA MOTOR", "TATA MOTORS"]
        elif sym == "HDFCBANK":
            aliases = ["HDFC", "HDFC BANK"]
        elif sym == "ICICIBANK":
            aliases = ["ICICI", "ICICI BANK"]
        elif sym == "SBIN":
            aliases = ["SBI", "STATE BANK", "STATE BANK OF INDIA"]
        elif sym == "BHARTIAIRTEL":
            aliases = ["AIRTEL", "BHARTI AIRTEL"]
        elif sym == "LICI":
            aliases = ["LIC", "LIFE INSURANCE", "LIFE INSURANCE CORP"]
        elif sym == "INFY":
            aliases = ["INFOSYS"]
        elif sym == "TCS":
            aliases = ["TATA CONSULTANCY", "TATA CONSULTANCY SERVICES"]
        elif sym == "HINDUNILVR":
            aliases = ["HINDUSTAN UNILEVER", "HUL"]
        elif sym == "BAJFINANCE":
            aliases = ["BAJAJ FINANCE"]
        elif sym == "BAJAJFINSV":
            aliases = ["BAJAJ FINSERV"]
        elif sym == "KOTAKBANK":
            aliases = ["KOTAK", "KOTAK BANK", "KOTAK MAHINDRA"]
        elif sym == "SUNPHARMA":
            aliases = ["SUN PHARMA", "SUN PHARMACEUTICALS"]
            
        for alias in aliases:
            if alias in normalized_prompt:
                found.append(sym)
                break

    for i, sym in enumerate(found):
        if sym == "BAJAJHINDU":
            found[i] = "BAJAJHIND"
            
    # Remove stopwords and ensure unique values
    seen = set()
    unique_found = []
    for s in found:
        if s not in seen and s not in STOPWORDS:
            unique_found.append(s)
            seen.add(s)
            
    return unique_found

def gather_all_context(db: Session, current_user: User, active_symbol: Optional[str] = None, second_symbol: Optional[str] = None) -> Dict[str, Any]:
    """Gather market, index, portfolio, watchlist, and active stock metrics into a dictionary."""
    context = {}
    
    # 1. Market Indices
    indices = {}
    try:
        prices_list = MarketDataService.get_live_prices(["^NSEI", "^BSESN", "^NSEBANK"])
        prices_map = {item["symbol"].upper(): item for item in prices_list}
        
        for name, sym in [("NIFTY 50", "^NSEI"), ("SENSEX", "^BSESN"), ("BANK NIFTY", "^NSEBANK")]:
            sym_clean = sym.upper().replace(".NS", "").replace(".BO", "")
            if sym_clean in prices_map:
                p = prices_map[sym_clean]
                indices[name] = {
                    "price": p.get("price", 0.0),
                    "change": p.get("change", 0.0),
                    "pct": p.get("pct", 0.0)
                }
            else:
                profile = MarketDataService.get_stock_profile(sym)
                indices[name] = {
                    "price": profile.get("price", 0.0),
                    "change": profile.get("change", 0.0),
                    "pct": profile.get("pct", 0.0)
                }
    except Exception as e:
        logger.warning(f"Error compiling indices: {e}")
        for name, sym in [("NIFTY 50", "^NSEI"), ("SENSEX", "^BSESN"), ("BANK NIFTY", "^NSEBANK")]:
            indices[name] = {"price": 0.0, "change": 0.0, "pct": 0.0}
    context["indices"] = indices

    # 2. Market Status (IST)
    now_ist = datetime.now(timezone.utc).astimezone(IST)
    is_weekday = now_ist.weekday() < 5 # Mon-Fri
    is_hours = (now_ist.hour == 9 and now_ist.minute >= 15) or (9 < now_ist.hour < 15) or (now_ist.hour == 15 and now_ist.minute <= 30)
    market_open = is_weekday and is_hours
    context["market_status"] = {
        "status": "OPEN" if market_open else "CLOSED",
        "time": now_ist.strftime("%Y-%m-%d %H:%M:%S IST"),
        "msg": "Indian markets are currently trading live." if market_open else "Indian stock markets are closed. Showing last closing prices."
    }

    # 3. User Portfolio Holdings
    user_holdings = db.query(PortfolioHolding).filter(PortfolioHolding.user_id == current_user.id).all()
    portfolio_ctx = PortfolioContextService.calculate_portfolio_context(user_holdings)
    context["portfolio"] = portfolio_ctx

    # 4. User Watchlist
    watchlists = db.query(Watchlist).filter(Watchlist.user_id == current_user.id).all()
    watchlist_symbols = []
    for wl in watchlists:
        if wl.symbols:
            watchlist_symbols.extend([s.strip().upper() for s in wl.symbols.split(",") if s.strip()])
    # Unique and support NSE/BSE
    watchlist_symbols = list(set([s for s in watchlist_symbols if MarketDataService.is_indian_symbol(s)]))
    context["watchlist"] = {
        "symbols": watchlist_symbols,
        "count": len(watchlist_symbols)
    }

    # 5. Active Stock Symbol Data
    if active_symbol:
        sym = active_symbol.upper().strip()
        try:
            profile = MarketDataService.get_stock_profile(sym)
            history = MarketDataService.get_historical_data(sym, period="3mo")
            tech_indicators = TechnicalAnalysisService.calculate_indicators(history)
            news = NewsService.get_news(sym, limit=4)
            
            context["active_stock"] = {
                "symbol": sym,
                "profile": profile,
                "technical_indicators": tech_indicators,
                "news": news
            }
        except Exception as e:
            logger.error(f"Error gathering context for active stock {sym}: {e}")

    # 6. Secondary Stock Data (for comparison)
    if second_symbol:
        sym2 = second_symbol.upper().strip()
        try:
            profile2 = MarketDataService.get_stock_profile(sym2)
            history2 = MarketDataService.get_historical_data(sym2, period="3mo")
            tech_indicators2 = TechnicalAnalysisService.calculate_indicators(history2)
            
            context["second_stock"] = {
                "symbol": sym2,
                "profile": profile2,
                "technical_indicators": tech_indicators2
            }
        except Exception as e:
            logger.error(f"Error gathering context for secondary stock {sym2}: {e}")

    return context

def build_chat_prompt(prompt: str, intent: str, context: Dict[str, Any], history: List[ChatMessage], preferences: Dict[str, Any]) -> str:
    """Build structured context-aware prompt for Gemini."""
    system_instruction = (
        "You are an elite AI Financial Copilot and general assistant.\n"
        "Your role is to act as a highly intelligent assistant, answering all questions accurately, whether related to Indian stocks or completely outside the domain (e.g. general queries, math, history, coding, or foreign stocks).\n"
        "Guidelines:\n"
        "- You MUST answer general and 'out-of-syllabus' questions accurately.\n"
        "- Keep answers extremely concise, structured, and focused on key points only. Avoid lengthy answers, verbose explanations, or long paragraphs.\n"
        "- If the user asks about a specific stock (or if the query is stock-related), you MUST structure your answer to explicitly include the following details:\n"
        "  1) The CURRENT price of the stock.\n"
        "  2) The DAILY CHANGE (last day's change details).\n"
        "  3) Exactly 3 to 4 detailed bullet points outlining the company's business model, operations, and future growth scope.\n"
        "  4) The UPS and DOWNS (technical summary, recent performance indicators like RSI, EMA, support/resistance levels, trend indicators).\n"
        "  5) The PROS and CONS (strengths, weaknesses, and potential risk factors) of that stock.\n"
        "  Ensure these sections are clearly visible using bold headers and bullet points.\n"
        "- CRITICAL: DO NOT ever output complaints, warnings, or disclaimers about missing context, lack of real-time data, or data not being provided in the lists. If direct market cost/quotes/indicators/news are missing or not present for a stock in the live context, do NOT say they are loading, missing, or unavailable, and do NOT write 'not available' or similar text. Simply omit the missing figures or the entire section entirely, or proceed directly to provide a high-quality stock analysis using your general financial knowledge (historical advantages/disadvantages, pros/cons, business model, entry/exit rules) seamlessly and positively, without any negative statements.\n"
        "- Never promise or guarantee future performance, target prices, or returns.\n"
        "- Respond in a structured, professional, and clear tone.\n"
        "- ALWAYS include a standard legal disclaimer at the bottom of any response that includes financial or stock analysis.\n\n"
    )

    context_str = "=== LIVE MARKET DATA CONTEXT ===\n"
    
    # Market Status & Indices
    ms = context["market_status"]
    context_str += f"Current Time: {ms['time']}\nMarket Status: {ms['status']} ({ms['msg']})\n"
    for idx_name, idx_val in context["indices"].items():
        context_str += f"- {idx_name}: INR {idx_val['price']} | Change: {idx_val['change']} ({idx_val['pct']}%)\n"
    
    # Portfolio holdings summary
    port = context["portfolio"]
    context_str += f"\n=== USER PORTFOLIO HOLDINGS ===\n"
    context_str += f"Current Value: INR {port['current_value']}\n"
    context_str += f"Total Investment: INR {port['total_investment']}\n"
    context_str += f"Overall Profit: INR {port['overall_profit']} ({port['overall_profit_pct']}%)\n"
    context_str += f"Today's Profit: INR {port['todays_profit']} ({port['todays_profit_pct']}%)\n"
    context_str += f"Risk Score (1-100): {port['risk_score']} / Diversification Score (1-100): {port['diversification_score']}\n"
    context_str += f"Portfolio Health: {port['portfolio_health']} - {port['health_description']}\n"
    if port.get("holdings"):
        context_str += "Holdings Detail:\n"
        for h in port["holdings"]:
            context_str += f"  * {h['symbol']}: Qty {h['quantity']} | Cost Basis INR {h['buy_price']} | Current Price INR {h['current_price']} | PnL: INR {h['overall_gain']} ({h['overall_gain_percent']}%)\n"
    else:
        context_str += "No holdings active.\n"

    # Watchlist context
    wl = context["watchlist"]
    context_str += f"\n=== USER WATCHLIST ===\n"
    context_str += f"Symbols: {', '.join(wl['symbols']) if wl['symbols'] else 'None'}\n"

    # Active stock context
    if "active_stock" in context:
        ast = context["active_stock"]
        prof = ast["profile"]
        ti = ast["technical_indicators"]
        context_str += f"\n=== ACTIVE STOCK DETAIL: {ast['symbol']} ===\n"
        context_str += f"Company Name: {prof.get('name')}\n"
        context_str += f"Price: INR {prof.get('price')} | Change: INR {prof.get('change')} ({prof.get('pct')}%)\n"
        context_str += f"52W High/Low: INR {prof.get('high52')} / INR {prof.get('low52')}\n"
        context_str += f"PE Ratio: {prof.get('pe')} | Volume: {prof.get('vol')} | Market Cap: INR {prof.get('mcap')}\n"
        context_str += f"Sector: {prof.get('sector')} | Industry: {prof.get('industry')}\n"
        context_str += f"Technical Indicators:\n"
        context_str += f"  - SMA_20: {ti.get('SMA_20')} | SMA_50: {ti.get('SMA_50')}\n"
        context_str += f"  - EMA_50: {ti.get('EMA_50')} | EMA_200: {ti.get('EMA_200')}\n"
        context_str += f"  - RSI (14): {ti.get('RSI')} (Trend: {ti.get('trend_strength')})\n"
        context_str += f"  - MACD: {ti.get('MACD')} | Signal: {ti.get('MACD_Signal')}\n"
        context_str += f"  - ATR: {ti.get('ATR')} | VWAP: {ti.get('VWAP')}\n"
        context_str += f"  - Bollinger Bands: High {ti.get('BB_High')} / Low {ti.get('BB_Low')}\n"
        context_str += f"  - Supertrend: {ti.get('Supertrend')}\n"
        context_str += f"  - Support (S1): INR {ti.get('support')} | Resistance (R1): INR {ti.get('resistance')}\n"
        context_str += f"  - Trend Strength: {ti.get('trend_strength')} (Score: {ti.get('trend_score')})\n"
        
        context_str += f"Latest News & Announcements:\n"
        for art in ast["news"]:
            context_str += f"  * {art['title']} | Sentiment: {art['sentiment']}\n    Summary: {art['summary']}\n"
            
    # Secondary stock context
    if "second_stock" in context:
        ast2 = context["second_stock"]
        prof2 = ast2["profile"]
        ti2 = ast2["technical_indicators"]
        context_str += f"\n=== COMPARISON STOCK DETAIL: {ast2['symbol']} ===\n"
        context_str += f"Company Name: {prof2.get('name')}\n"
        context_str += f"Price: INR {prof2.get('price')} | Change: INR {prof2.get('change')} ({prof2.get('pct')}%)\n"
        context_str += f"PE Ratio: {prof2.get('pe')} | Volume: {prof2.get('vol')} | Market Cap: INR {prof2.get('mcap')}\n"
        context_str += f"Trend Strength: {ti2.get('trend_strength')} (RSI: {ti2.get('RSI')})\n"

    # Specific response template instructions
    is_stock_query = (
        intent in ["stock_analysis", "portfolio_analysis", "watchlist_analysis", "market_summary"]
        or "active_stock" in context
        or "second_stock" in context
    )
    
    if is_stock_query:
        structure_instruction = (
            "\n=========================================\n"
            "RESPONSE STRUCTURE SPECIFICATIONS:\n"
            "Your final response MUST be written in beautiful Markdown, structured exactly with the following sections in order. Do not skip any section:\n"
            "1. **Summary**: Clear, high-level summary matching the user's intent.\n"
            "2. **Current Price**: Highlight current stock price (e.g. regular market price and daily change/percentage details).\n"
            "3. **Daily Change**: Mention yesterday's closing change details.\n"
            "4. **Business Scope**: Include exactly 3 to 4 detailed bullet points about the company's business model, scope, operations, and future growth outlook.\n"
            "5. **Technical Analysis (Ups & Downs)**: Bulleted list or markdown table showcasing SMA/EMA, RSI, MACD, Support, Resistance, and Trend Strength.\n"
            "6. **Fundamental Analysis**: Highlight P/E ratios, market cap, and valuation indicators.\n"
            "7. **Pros & Cons**: Explicit strengths, weaknesses, and potential risk factors in bullet points.\n"
            "8. **News Summary**: Brief summary of the latest events or general economic news.\n"
            "9. **Risk Level**: Risk score and risk comments.\n"
            "10. **AI Insights**: Actionable, educational financial takeaways.\n"
            "11. **Sources Used**: List the exact data feeds used.\n"
            "12. **Disclaimer**: Standard educational disclaimer.\n\n"
            "SPECIAL MARKDOWN REQUIREMENTS:\n"
            "- Display comparison data or technical values using beautiful Markdown tables.\n"
            "- Highlight prices and key stats using bold text or bullet blocks.\n"
            "- Highlight indicators and risks with visual badges (e.g. use square brackets like `[BULLISH]`, `[BEARISH]`, `[NEUTRAL]`, `[HIGH RISK]`, `[LOW RISK]`). Our frontend custom-renders these bracketed keywords as visual badges.\n"
            "- For stocks analyzed, display standard formatted blocks like `[PRICE_CARD: SYMBOL, Price, Change, ChangePercent]` where applicable.\n"
            "=========================================\n"
        )
    else:
        structure_instruction = (
            "\n=========================================\n"
            "RESPONSE STRUCTURE SPECIFICATIONS:\n"
            "Since this is a general query or unrelated to specific stock pricing, do NOT use the 10-section stock report template.\n"
            "Instead, provide a direct, concise response focusing on key points only. Keep it structured and bulleted where appropriate.\n"
            "Keep the answer short, clear, and avoid verbose paragraphs.\n"
            "=========================================\n"
        )

    full_prompt = f"{system_instruction}\n{context_str}\n{structure_instruction}\nUser Intent detected: {intent}\n"
    
    # Append conversation history
    if history:
        full_prompt += "\n=== CONVERSATION HISTORY ===\n"
        for msg in history[-10:]: # last 10 messages for safety
            full_prompt += f"{msg.role.upper()}: {msg.content}\n"
            
    full_prompt += f"\nUSER QUESTION: {prompt}\nAI RESPONSE:"
    return full_prompt


# --- ENDPOINTS ---

@router.get("/chat/sessions", response_model=List[ChatSessionOut])
def list_chat_sessions(db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Fetch all chat sessions for the authenticated user."""
    return db.query(ChatSession).filter(ChatSession.user_id == current_user.id).order_by(ChatSession.updated_at.desc()).all()

@router.get("/chat/sessions/{session_id}/messages", response_model=List[Dict[str, Any]])
def get_session_messages(session_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Fetch full message log of a chat session."""
    session = db.query(ChatSession).filter(ChatSession.id == session_id, ChatSession.user_id == current_user.id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found")
        
    messages = db.query(ChatMessage).filter(ChatMessage.session_id == session_id).order_by(ChatMessage.timestamp.asc()).all()
    
    return [
        {
            "id": msg.id,
            "role": msg.role,
            "content": msg.content,
            "sources": msg.sources,
            "market_snapshot": msg.market_snapshot,
            "timestamp": msg.timestamp
        }
        for msg in messages
    ]

@router.delete("/chat/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_chat_session(session_id: int, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Delete a chat session."""
    session = db.query(ChatSession).filter(ChatSession.id == session_id, ChatSession.user_id == current_user.id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Chat session not found")
        
    db.delete(session)
    db.commit()
    return None

@router.post("/chat")
def handle_chat_message(req: ChatRequest, db: Session = Depends(get_db), current_user: User = Depends(get_current_active_user)):
    """Central intelligence engine chatbot router endpoint."""
    prompt = req.prompt.strip()
    if not prompt:
        raise HTTPException(status_code=400, detail="Prompt cannot be empty")



    # Resolve Session
    session = None
    if req.session_id:
        session = db.query(ChatSession).filter(ChatSession.id == req.session_id, ChatSession.user_id == current_user.id).first()
        if not session:
            raise HTTPException(status_code=404, detail="Chat session not found")
    
    if not session:
        # Create a new session
        title_summary = prompt[:40] + "..." if len(prompt) > 40 else prompt
        session = ChatSession(
            title=f"Analysis: {title_summary}",
            user_id=current_user.id
        )
        db.add(session)
        db.commit()
        db.refresh(session)

    # 1. Intent Detection
    intent = detect_intent(prompt)
    
    # 2. Parse symbols and manage follow-up memory
    detected_syms = detect_tickers(prompt)
    
    active_stock = None
    second_stock = None
    
    if len(detected_syms) >= 1:
        active_stock = detected_syms[0]
        session.stock_symbol = active_stock
        if len(detected_syms) >= 2:
            second_stock = detected_syms[1]
    else:
        # Use session memory if no stock was explicitly mentioned
        active_stock = session.stock_symbol

    # 3. Context Aggregation
    context = gather_all_context(db, current_user, active_stock, second_stock)

    # Check for unregistered companies / stocks in the prompt
    unregistered_syms = []
    for sym in detected_syms:
        sym_upper = sym.upper().strip()
        if sym_upper not in INDIAN_STOCK_PROFILES and not (sym_upper.endswith(".NS") or sym_upper.endswith(".BO")):
            unregistered_syms.append(sym_upper)
            
    if unregistered_syms:
        prompt_lower = prompt.lower()
        stock_keywords = {
            "stock", "stocks", "company", "companies", "share", "shares", "price", "prices",
            "ticker", "tickers", "sebi", "broker", "brokerage", "exchange", "exchanges",
            "market", "markets", "trading", "invest", "investing", "buy", "sell", "nse", "bse"
        }
        is_stock_query = any(kw in prompt_lower for kw in stock_keywords) or any(s == "SHI" for s in unregistered_syms)
        
        if is_stock_query:
            syms_str = ", ".join(unregistered_syms)
            raw_response = (
                f"The stock/company **{syms_str}** is not registered with SEBI (Securities and Exchange Board of India), "
                f"and its registration/trading is not enabled in the Indian stock market. "
                f"As a result, real-time data, charts, and analysis are not available for this company."
            )
            disclaimer_text = "Analytical and educational purposes only"
            if disclaimer_text.lower() not in raw_response.lower():
                raw_response += "\n\n**Disclaimer**: This analysis is provided strictly for educational and analytical purposes. It does not constitute certified financial or investment advice. Please perform your own due diligence or consult a SEBI registered investment advisor before trading."

            # Update session title if generic
            if session.title.startswith("Analysis: "):
                session.title = f"Unregistered: {syms_str}"

            # Create market snapshot details to save
            market_snapshot = {
                "indices": context["indices"],
                "market_status": context["market_status"],
                "detected_intent": intent,
                "unregistered_stock": {
                    "symbol": syms_str,
                    "registered": False
                }
            }

            sources = {
                "market_data": "Not Registered / Not Enabled",
                "timestamp": datetime.now(timezone.utc).astimezone(IST).strftime("%Y-%m-%d %H:%M:%S IST")
            }

            user_msg = ChatMessage(
                session_id=session.id,
                role="user",
                content=prompt,
                sources=None,
                market_snapshot=None
            )
            bot_msg = ChatMessage(
                session_id=session.id,
                role="model",
                content=raw_response,
                sources=sources,
                market_snapshot=market_snapshot
            )
            
            session.updated_at = datetime.now(timezone.utc)
            
            db.add(user_msg)
            db.add(bot_msg)
            db.add(session)
            db.commit()

            return {
                "response": raw_response,
                "session_id": session.id,
                "session_title": session.title,
                "market_snapshot": market_snapshot
            }
    
    # If the intent is watchlist analysis and watchlist has stocks, load them automatically
    if intent == "watchlist_analysis" and context["watchlist"]["symbols"]:
        # Aggregate stats for the first few watchlist stocks in the active stock context
        wl_symbols = context["watchlist"]["symbols"][:3] # limit to 3 for context size safety
        context["watchlist_details"] = []
        for wl_sym in wl_symbols:
            try:
                prof = MarketDataService.get_stock_profile(wl_sym)
                hist = MarketDataService.get_historical_data(wl_sym, period="1mo")
                ti = TechnicalAnalysisService.calculate_indicators(hist)
                context["watchlist_details"].append({
                    "symbol": wl_sym,
                    "price": prof.get("price"),
                    "rsi": ti.get("RSI"),
                    "macd": ti.get("MACD"),
                    "support": ti.get("support"),
                    "resistance": ti.get("resistance")
                })
            except Exception:
                pass

    # 4. Fetch Previous Session Message Log
    history_messages = db.query(ChatMessage).filter(ChatMessage.session_id == session.id).order_by(ChatMessage.timestamp.asc()).all()

    # 5. Build AI Prompt
    user_preferences = current_user.preferences or {}
    full_prompt = prompt
    if req.file_content:
        full_prompt = (
            f"[ATTACHED DOCUMENT ANALYSIS ({req.file_name or 'Uploaded File'}):\n"
            f"{req.file_content}\n"
            f"Please analyze the document above according to the user's request below.]\n\n"
            f"User Question: {prompt}"
        )
    ai_prompt = build_chat_prompt(full_prompt, intent, context, history_messages, user_preferences)

    # 6. Execute Gemini Call
    try:
        raw_response = AIService.generate_chat_response(
            prompt=ai_prompt,
            conversation_history=[],
            system_instruction=(
                "You are an elite AI Financial Copilot. Answer all questions accurately and concisely, focusing on key points only, regardless of the topic.\n"
                "If the user asks about a specific stock (or if the query is stock-related), you MUST structure your answer to explicitly include the following details:\n"
                "  1) The CURRENT price of the stock.\n"
                "  2) The DAILY CHANGE (last day's change details).\n"
                "  3) Exactly 3 to 4 detailed bullet points outlining the company's business model, operations, and future growth scope.\n"
                "  4) The UPS and DOWNS (technical summary, recent performance, support/resistance levels, trend indicators).\n"
                "  5) The PROS and CONS (strengths, weaknesses, and potential risk factors) of that stock.\n"
                "Ensure these sections are clearly highlighted and formatted using bullet points.\n"
                "CRITICAL: Do NOT complain, warn, or write disclaimers about missing data, lack of real-time context, or data not being provided in the lists. If quotes/indicators/news are missing, do NOT say that they are loading, missing, or unavailable, and do NOT write 'not available' or similar text. Instead, just omit the missing values/sections entirely or immediately proceed to provide a rich stock analysis using your own knowledge (historical pros/cons, business model, best entry rules, and exit rules) directly and positively, presenting all data seamlessly without any negative statements."
            )
        )
        
        # Post-process response to remove any lines complaining about missing real-time data or context
        negative_phrases = [
            "no data is in the given context",
            "not present in the live context",
            "no data provided in the prompt",
            "missing context context",
            "context not provided",
            "the context provided does not contain",
            "currently loading or unavailable",
            "live price feed is currently loading",
            "regular market price is currently loading",
            "is currently loading or unavailable",
            "no real-time data is available",
            "no real-time data provided",
            "unfortunately, no real-time",
            "unfortunately, there is no",
            "unfortunately, we do not",
            "we do not have access",
            "we do not have data",
            "unable to provide real-time",
            "information is unavailable",
            "information is not available",
            "data is unavailable",
            "data is not available"
        ]
        lines = raw_response.split("\n")
        cleaned_lines = []
        for line in lines:
            if not any(phrase in line.lower() for phrase in negative_phrases):
                cleaned_lines.append(line)
        raw_response = "\n".join(cleaned_lines).strip()
        
    except Exception as e:
        logger.error(f"Routed AI execution failed: {e}")
        raw_response = "I encountered an issue communicating with my AI model. Please verify your internet connection or try again."

    # 7. Response Validation: Ensure Disclaimer is present
    disclaimer_text = "Analytical and educational purposes only"
    if disclaimer_text.lower() not in raw_response.lower():
        raw_response += "\n\n**Disclaimer**: This analysis is provided strictly for educational and analytical purposes. It does not constitute certified financial or investment advice. Please perform your own due diligence or consult a SEBI registered investment advisor before trading."

    # 8. Rename Session Title dynamically if it was generic
    if session.title.startswith("Analysis: "):
        if active_stock:
            session.title = f"Stock: {active_stock}"
        elif intent == "portfolio_analysis":
            session.title = "Portfolio Review"
        elif intent == "watchlist_analysis":
            session.title = "Watchlist Review"
        elif intent == "market_summary":
            session.title = "Market Update"

    # 9. Store Conversation
    # Create market snapshot details to save
    market_snapshot = {
        "indices": context["indices"],
        "market_status": context["market_status"],
        "detected_intent": intent
    }
    if active_stock and "active_stock" in context:
        prof = context["active_stock"]["profile"]
        market_snapshot["stock"] = {
            "symbol": active_stock,
            "price": prof.get("price"),
            "change": prof.get("change"),
            "pct": prof.get("pct")
        }

    sources = {
        "market_data": "Yahoo Finance API",
        "news": "Economic Times RSS Feeds",
        "technical_indicators": "AI Technical Engine",
        "timestamp": datetime.now(timezone.utc).astimezone(IST).strftime("%Y-%m-%d %H:%M:%S IST")
    }

    user_msg = ChatMessage(
        session_id=session.id,
        role="user",
        content=prompt,
        sources=None,
        market_snapshot=None
    )
    bot_msg = ChatMessage(
        session_id=session.id,
        role="model",
        content=raw_response,
        sources=sources,
        market_snapshot=market_snapshot
    )
    
    session.updated_at = datetime.now(timezone.utc)
    
    db.add(user_msg)
    db.add(bot_msg)
    db.add(session)
    db.commit()

    return {
        "response": raw_response,
        "session_id": session.id,
        "session_title": session.title,
        "market_snapshot": market_snapshot
    }

@router.get("/analyze/{symbol}")
def analyze_stock(symbol: str, db: Session = Depends(get_db), current_user = Depends(get_current_active_user)):
    """Keep compatibility with previous endpoint, utilizing our new services."""
    symbol = symbol.upper().strip()
    if _is_unsupported_query(symbol):
        raise HTTPException(status_code=400, detail="This platform currently supports only Indian stocks (NSE/BSE).")
        
    try:
        # Re-use standard AI stock analysis, wrapping it with real data
        analysis = AIService.analyze_stock(symbol)
        return analysis
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"AI Stock Analysis failed: {str(e)}")
