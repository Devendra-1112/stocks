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

    # 2. Gemini classification fallback
    try:
        classification_prompt = (
            "Classify this Indian stock market user query into exactly one of these intents:\n"
            "[stock_analysis, portfolio_analysis, watchlist_analysis, technical_analysis, fundamental_analysis, "
            "market_news, market_summary, company_comparison, technical_indicator, risk_analysis, earnings_analysis, "
            "dividend_analysis, corporate_actions, general].\n\n"
            f"Query: \"{prompt}\"\n\n"
            "Return strictly JSON format: {\"intent\": \"one_of_the_intents\"}"
        )
        text = AIService.generate_chat_response(
            prompt=classification_prompt,
            conversation_history=[],
            system_instruction="You are a query classifier helper. Output strictly JSON.",
            json_mode=True
        )
        intent = json.loads(text.strip()).get("intent", "general")
        return intent
    except Exception as e:
        logger.error(f"Error in Gemini intent detection: {e}")
        return "general"

def detect_tickers(prompt: str) -> List[str]:
    """Extract known stock tickers from user query."""
    found = []
    # Match words against INDIAN_STOCK_PROFILES keys
    words = re.findall(r'\b[A-Za-z\-&]+\b', prompt.upper())
    for w in words:
        if w in INDIAN_STOCK_PROFILES:
            if w not in found:
                found.append(w)
        elif w.endswith("NS") or w.endswith("BO"):
            base = w.split(".")[0]
            if base not in found:
                found.append(base)
    return found

def gather_all_context(db: Session, current_user: User, active_symbol: Optional[str] = None, second_symbol: Optional[str] = None) -> Dict[str, Any]:
    """Gather market, index, portfolio, watchlist, and active stock metrics into a dictionary."""
    context = {}
    
    # 1. Market Indices
    indices = {}
    for name, sym in [("NIFTY 50", "^NSEI"), ("SENSEX", "^BSESN"), ("BANK NIFTY", "^NSEBANK")]:
        try:
            profile = MarketDataService.get_stock_profile(sym)
            indices[name] = {
                "price": profile.get("price", 0.0),
                "change": profile.get("change", 0.0),
                "pct": profile.get("pct", 0.0)
            }
        except Exception:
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
        "You are an elite, enterprise-grade AI Financial Copilot and Stock Analyst for the Indian Stock Market (NSE & BSE).\n"
        "Your role is to act as a highly intelligent assistant, parsing live market data, indicators, news, and portfolio contexts to deliver premium, actionable insights.\n"
        "Guidelines:\n"
        "- Your primary focus is on Indian equities listed on NSE and BSE. However, if the user asks general financial, educational, or 'out-of-syllabus' questions (including international stocks, cryptocurrencies, or general knowledge), answer them accurately and comprehensively, while politely noting that the platform's live data integration is dedicated to Indian markets.\n"
        "- Do not guess or simulate stock prices. Base your analysis strictly on the real-time context provided below.\n"
        "- Never promise or guarantee future performance, target prices, or returns. Act as an educator, not a advisor.\n"
        "- Respond in a structured, professional, and clear tone.\n"
        "- ALWAYS include a standard legal disclaimer at the bottom of the response.\n\n"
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
    structure_instruction = (
        "\n=========================================\n"
        "RESPONSE STRUCTURE SPECIFICATIONS:\n"
        "Your final response MUST be written in beautiful Markdown, structured exactly with the following sections in order. Do not skip any section:\n"
        "1. **Summary**: Clear, high-level summary matching the user's intent.\n"
        "2. **Current Price**: Highlight prices using a formatted text block or a bullet points.\n"
        "3. **Today's Change**: Mention the daily change details.\n"
        "4. **Technical Analysis**: Bulleted list or markdown table showcasing SMA/EMA, RSI, MACD, Support, Resistance, and Trend Strength.\n"
        "5. **Fundamental Analysis**: Highlight P/E ratios, market cap, and valuation indicators.\n"
        "6. **News Summary**: Brief summary of the latest events or general economic news.\n"
        "7. **Risk Level**: Risk score and risk comments.\n"
        "8. **AI Insights**: Actionable, educational financial takeaways.\n"
        "9. **Sources Used**: List the exact data feeds used (Yahoo Finance, Economic Times, technical analysis algorithms).\n"
        "10. **Disclaimer**: Standard educational disclaimer.\n\n"
        "SPECIAL MARKDOWN REQUIREMENTS:\n"
        "- Display comparison data or technical values using beautiful Markdown tables.\n"
        "- Highlight prices and key stats using bold text or bullet blocks.\n"
        "- Highlight indicators and risks with visual badges (e.g. use square brackets like `[BULLISH]`, `[BEARISH]`, `[NEUTRAL]`, `[HIGH RISK]`, `[LOW RISK]`). Our frontend custom-renders these bracketed keywords as visual badges.\n"
        "- For stocks analyzed, display standard formatted blocks like `[PRICE_CARD: SYMBOL, Price, Change, ChangePercent]` where applicable.\n"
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
    ai_prompt = build_chat_prompt(prompt, intent, context, history_messages, user_preferences)

    # 6. Execute Gemini Call
    try:
        raw_response = AIService.generate_chat_response(
            prompt=ai_prompt,
            conversation_history=[],
            system_instruction="You are an elite AI Financial Copilot for Indian stocks."
        )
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
        "technical_indicators": "Antigravity Technical Engine",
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
