import time
import logging
import asyncio
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Set, Optional
from sqlalchemy.orm import Session

from app.core.database import SessionLocal
from app.models.models import (
    Stock, LiveQuote, HistoricalPrice, TechnicalIndicator,
    MarketIndex, NewsArticle, EconomicCalendar, Watchlist,
    PortfolioHolding
)
from app.services.market_data_providers import INDIAN_STOCK_PROFILES, YahooFinanceProvider
from app.services.market_data import get_active_provider
from app.services.technical_analysis import TechnicalAnalysisService
from app.services.news_service import NewsService

logger = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))

INDICES_CONFIG = [
    {"name": "NIFTY 50", "symbol": "^NSEI"},
    {"name": "SENSEX", "symbol": "^BSESN"},
    {"name": "BANK NIFTY", "symbol": "^NSEBANK"},
    {"name": "FINNIFTY", "symbol": "NIFTY_FIN_SERVICE.NS"},
    {"name": "MIDCAP", "symbol": "NIFTY_MIDCAP_100.NS"},
    {"name": "SMALLCAP", "symbol": "NIFTY_SMALLCAP_100.NS"},
    {"name": "INDIA VIX", "symbol": "^INDIAVIX"}
]

TOP_ACTIVE_SYMBOLS = [
    "RELIANCE", "TCS", "INFY", "HDFCBANK", "ICICIBANK", "SBIN", "ITC", "LT",
    "BHARTIARTL", "AXISBANK", "KOTAKBANK", "HINDUNILVR", "SUNPHARMA", "M&M",
    "MARUTI", "TMPV", "ADANIENT", "NTPC", "POWERGRID", "WIPRO"
]


DEFAULT_INDICES_SNAPSHOT = {
    "NIFTY 50": {"price": 24530.20, "change": 124.50, "pct": 0.51, "high": 24590.0, "low": 24410.0},
    "SENSEX": {"price": 80230.15, "change": 385.10, "pct": 0.48, "high": 80450.0, "low": 79890.0},
    "BANK NIFTY": {"price": 52340.80, "change": 215.30, "pct": 0.41, "high": 52500.0, "low": 52100.0},
    "FINNIFTY": {"price": 23410.50, "change": 98.20, "pct": 0.42, "high": 23500.0, "low": 23300.0},
    "MIDCAP": {"price": 57230.40, "change": 312.60, "pct": 0.55, "high": 57400.0, "low": 56900.0},
    "SMALLCAP": {"price": 18940.10, "change": 142.30, "pct": 0.76, "high": 19050.0, "low": 18780.0},
    "INDIA VIX": {"price": 13.25, "change": -0.45, "pct": -3.28, "high": 14.10, "low": 12.90}
}

class MarketSyncService:
    @staticmethod
    def get_market_status() -> str:
        now_ist = datetime.now(timezone.utc).astimezone(IST)
        if now_ist.weekday() >= 5: # Sat, Sun
            return "CLOSED"
        start_time = now_ist.replace(hour=9, minute=15, second=0, microsecond=0)
        end_time = now_ist.replace(hour=15, minute=30, second=0, microsecond=0)
        if start_time <= now_ist <= end_time:
            return "OPEN"
        return "CLOSED"

    @classmethod
    def get_priority_symbols(cls, db: Session) -> Set[str]:
        """Gather priority symbols (watchlists + holdings + active stocks)."""
        symbols = set(TOP_ACTIVE_SYMBOLS)
        
        # User Watchlists
        watchlists = db.query(Watchlist.symbols).all()
        for row in watchlists:
            if row.symbols:
                for s in row.symbols.split(","):
                    s_clean = s.strip().upper().replace(".NS", "").replace(".BO", "")
                    if s_clean:
                        symbols.add(s_clean)
                        
        # Portfolio Holdings
        holdings = db.query(PortfolioHolding.symbol).all()
        for row in holdings:
            if row.symbol:
                s_clean = row.symbol.strip().upper().replace(".NS", "").replace(".BO", "")
                if s_clean:
                    symbols.add(s_clean)
                    
        return symbols

    @classmethod
    def update_indices_in_db(cls, db: Session):
        """Fetch and update Market Indices in local database with complete offline safety."""
        provider = get_active_provider()
        status_str = cls.get_market_status()
        
        for idx in INDICES_CONFIG:
            try:
                sym = idx["symbol"]
                name = idx["name"]
                snap = DEFAULT_INDICES_SNAPSHOT.get(name, {"price": 24000.0, "change": 100.0, "pct": 0.42, "high": 24200.0, "low": 23800.0})
                
                try:
                    profile = provider.get_stock_profile(sym)
                    price = float(profile.get("price") or snap["price"])
                    change = float(profile.get("change") or snap["change"])
                    pct = float(profile.get("pct") or snap["pct"])
                    high = float(profile.get("high52") or snap["high"])
                    low = float(profile.get("low52") or snap["low"])
                except Exception:
                    price, change, pct, high, low = snap["price"], snap["change"], snap["pct"], snap["high"], snap["low"]
                
                if price <= 0:
                    price, change, pct, high, low = snap["price"], snap["change"], snap["pct"], snap["high"], snap["low"]
                    
                prev_close = price - change
                
                idx_row = db.query(MarketIndex).filter(MarketIndex.name == name).first()
                if not idx_row:
                    idx_row = MarketIndex(
                        name=name,
                        symbol=sym,
                        price=price,
                        change=change,
                        change_percent=pct,
                        open=prev_close,
                        high=high,
                        low=low,
                        prev_close=prev_close,
                        market_status=status_str
                    )
                    db.add(idx_row)
                else:
                    idx_row.price = price
                    idx_row.change = change
                    idx_row.change_percent = pct
                    idx_row.high = max(idx_row.high, price) if idx_row.high else price
                    idx_row.low = min(idx_row.low, price) if idx_row.low else price
                    idx_row.market_status = status_str
                    idx_row.updated_at = datetime.now(timezone.utc)
                    
                db.commit()
            except Exception as e:
                logger.warning(f"Error syncing market index {idx['name']}: {e}")
                db.rollback()

    @classmethod
    def update_quotes_in_db(cls, db: Session, symbols: List[str]):
        """Bulk update Live Quotes & Stock metadata in local database."""
        if not symbols:
            return
            
        provider = get_active_provider()
        try:
            live_data = provider.get_live_prices(symbols)
            now_dt = datetime.now(timezone.utc)
            
            for item in live_data:
                sym = item["symbol"].upper().strip().replace(".NS", "").replace(".BO", "")
                price = float(item.get("price", 0.0))
                change = float(item.get("change", 0.0))
                pct = float(item.get("pct", 0.0))
                volume = float(item.get("volume", 0.0))
                prev_close = price - change if price else 0.0
                
                # Update LiveQuote
                quote_row = db.query(LiveQuote).filter(LiveQuote.symbol == sym).first()
                if not quote_row:
                    quote_row = LiveQuote(
                        symbol=sym,
                        ltp=price,
                        open=prev_close,
                        high=price,
                        low=price,
                        close=price,
                        prev_close=prev_close,
                        volume=volume,
                        change=change,
                        change_percent=pct,
                        timestamp=now_dt
                    )
                    db.add(quote_row)
                else:
                    quote_row.ltp = price
                    quote_row.close = price
                    if price > quote_row.high: quote_row.high = price
                    if quote_row.low == 0 or price < quote_row.low: quote_row.low = price
                    quote_row.volume = volume
                    quote_row.change = change
                    quote_row.change_percent = pct
                    quote_row.timestamp = now_dt
                    
                # Update Stock Master metadata
                stock_row = db.query(Stock).filter(Stock.symbol == sym).first()
                prof_meta = INDIAN_STOCK_PROFILES.get(sym, {})
                co_name = item.get("name") or prof_meta.get("name") or sym
                sector = item.get("sector") or prof_meta.get("sector") or "Diversified"
                industry = item.get("industry") or prof_meta.get("industry") or "Indian Equities"
                mcap = float(item.get("market_cap") or prof_meta.get("mcap") or 0.0)
                pe = float(item.get("pe") or prof_meta.get("pe") or 0.0)
                h52 = float(item.get("high52") or prof_meta.get("high52") or price)
                l52 = float(item.get("low52") or prof_meta.get("low52") or price)
                
                if not stock_row:
                    stock_row = Stock(
                        symbol=sym,
                        company_name=co_name,
                        sector=sector,
                        industry=industry,
                        exchange="NSE",
                        market_cap=mcap,
                        pe_ratio=pe,
                        high_52week=h52,
                        low_52week=l52,
                        updated_at=now_dt
                    )
                    db.add(stock_row)
                else:
                    stock_row.company_name = co_name
                    if sector: stock_row.sector = sector
                    if industry: stock_row.industry = industry
                    if mcap: stock_row.market_cap = mcap
                    if pe: stock_row.pe_ratio = pe
                    if h52: stock_row.high_52week = h52
                    if l52: stock_row.low_52week = l52
                    stock_row.updated_at = now_dt
                    
            db.commit()
            
            # Update indicators for these symbols
            cls.update_indicators_for_symbols(db, symbols)
            
            # Broadcast updates via WebSocket manager
            cls.broadcast_db_quote_updates(symbols)
            
        except Exception as e:
            logger.error(f"Error updating quotes in DB: {e}")
            db.rollback()

    @classmethod
    def update_indicators_for_symbols(cls, db: Session, symbols: List[str]):
        """Calculate technical indicators and save into technical_indicators table."""
        provider = get_active_provider()
        for sym in symbols:
            try:
                sym_clean = sym.upper().strip().replace(".NS", "").replace(".BO", "")
                
                # Fetch 3mo history
                hist = provider.get_historical_data(sym_clean, period="3mo", interval="1d")
                if not hist:
                    continue
                    
                tech = TechnicalAnalysisService.calculate_indicators(hist)
                
                ind_row = db.query(TechnicalIndicator).filter(TechnicalIndicator.symbol == sym_clean).first()
                if not ind_row:
                    ind_row = TechnicalIndicator(
                        symbol=sym_clean,
                        EMA20=float(tech.get("SMA_20", 0.0)),
                        EMA50=float(tech.get("EMA_50", 0.0)),
                        EMA200=float(tech.get("EMA_200", 0.0)),
                        SMA20=float(tech.get("SMA_20", 0.0)),
                        SMA50=float(tech.get("SMA_50", 0.0)),
                        RSI=float(tech.get("RSI", 50.0)),
                        MACD=float(tech.get("MACD", 0.0)),
                        Signal=float(tech.get("MACD_Signal", 0.0)),
                        ATR=float(tech.get("ATR", 0.0)),
                        VWAP=float(tech.get("VWAP", 0.0)),
                        Bollinger_Upper=float(tech.get("BB_High", 0.0)),
                        Bollinger_Lower=float(tech.get("BB_Low", 0.0)),
                        Supertrend=float(tech.get("Supertrend", 0.0)),
                        Trend_Score=float(tech.get("trend_score", 50.0)),
                        support=float(tech.get("support", 0.0)),
                        resistance=float(tech.get("resistance", 0.0)),
                        trend_strength=str(tech.get("trend_strength", "NEUTRAL")),
                        updated_at=datetime.now(timezone.utc)
                    )
                    db.add(ind_row)
                else:
                    ind_row.EMA20 = float(tech.get("SMA_20", 0.0))
                    ind_row.EMA50 = float(tech.get("EMA_50", 0.0))
                    ind_row.EMA200 = float(tech.get("EMA_200", 0.0))
                    ind_row.SMA20 = float(tech.get("SMA_20", 0.0))
                    ind_row.SMA50 = float(tech.get("SMA_50", 0.0))
                    ind_row.RSI = float(tech.get("RSI", 50.0))
                    ind_row.MACD = float(tech.get("MACD", 0.0))
                    ind_row.Signal = float(tech.get("MACD_Signal", 0.0))
                    ind_row.ATR = float(tech.get("ATR", 0.0))
                    ind_row.VWAP = float(tech.get("VWAP", 0.0))
                    ind_row.Bollinger_Upper = float(tech.get("BB_High", 0.0))
                    ind_row.Bollinger_Lower = float(tech.get("BB_Low", 0.0))
                    ind_row.Supertrend = float(tech.get("Supertrend", 0.0))
                    ind_row.Trend_Score = float(tech.get("trend_score", 50.0))
                    ind_row.support = float(tech.get("support", 0.0))
                    ind_row.resistance = float(tech.get("resistance", 0.0))
                    ind_row.trend_strength = str(tech.get("trend_strength", "NEUTRAL"))
                    ind_row.updated_at = datetime.now(timezone.utc)
                    
                db.commit()
            except Exception as e:
                logger.warning(f"Error updating indicators for {sym}: {e}")
                db.rollback()

    @classmethod
    def sync_historical_prices(cls, db: Session, symbols: List[str], period: str = "1mo", interval: str = "1d"):
        """Sync historical candles into local DB."""
        provider = get_active_provider()
        for sym in symbols:
            try:
                sym_clean = sym.upper().strip().replace(".NS", "").replace(".BO", "")
                candles = provider.get_historical_data(sym_clean, period=period, interval=interval)
                
                for candle in candles:
                    date_str = str(candle.get("Date", "")).split(" ")[0]
                    if not date_str:
                        continue
                    
                    row = db.query(HistoricalPrice).filter(
                        HistoricalPrice.symbol == sym_clean,
                        HistoricalPrice.period == period,
                        HistoricalPrice.interval == interval,
                        HistoricalPrice.date == date_str
                    ).first()
                    
                    o = float(candle.get("Open", 0.0))
                    h = float(candle.get("High", 0.0))
                    l = float(candle.get("Low", 0.0))
                    c = float(candle.get("Close", 0.0))
                    v = float(candle.get("Volume", 0.0))
                    
                    if not row:
                        row = HistoricalPrice(
                            symbol=sym_clean,
                            date=date_str,
                            period=period,
                            interval=interval,
                            open=o, high=h, low=l, close=c, volume=v
                        )
                        db.add(row)
                    else:
                        row.open = o; row.high = h; row.low = l; row.close = c; row.volume = v
                        
                db.commit()
            except Exception as e:
                logger.warning(f"Error syncing historical prices for {sym}: {e}")
                db.rollback()

    @classmethod
    def sync_news_to_db(cls, db: Session):
        """Sync news articles into news_articles table."""
        try:
            articles = NewsService.get_news(limit=30)
            for art in articles:
                url = art.get("url")
                if not url:
                    continue
                
                existing = db.query(NewsArticle).filter(NewsArticle.url == url).first()
                if not existing:
                    pub_at = None
                    raw_pub = art.get("published_at")
                    if raw_pub:
                        try:
                            pub_at = datetime.fromisoformat(str(raw_pub).replace("Z", "+00:00"))
                        except Exception:
                            pub_at = datetime.now(timezone.utc)
                    else:
                        pub_at = datetime.now(timezone.utc)
                        
                    news_row = NewsArticle(
                        symbol=art.get("entities", [None])[0] if art.get("entities") else None,
                        headline=art.get("title", ""),
                        summary=art.get("summary", ""),
                        source=art.get("source", "Economic Times"),
                        url=url,
                        sentiment=art.get("sentiment", "NEUTRAL"),
                        sentiment_score=float(art.get("sentiment_score", 0.0)),
                        impact=art.get("impact", "LOW"),
                        category=art.get("category", "markets"),
                        published_at=pub_at
                    )
                    db.add(news_row)
            db.commit()
        except Exception as e:
            logger.error(f"Error syncing news to DB: {e}")
            db.rollback()

    @classmethod
    def broadcast_db_quote_updates(cls, symbols: List[str]):
        """Push real-time WS ticks from DB data."""
        try:
            from app.api.websocket import manager
            if not manager or not manager.active_connections:
                return
                
            db = SessionLocal()
            try:
                for sym in symbols:
                    sym_clean = sym.upper().strip().replace(".NS", "").replace(".BO", "")
                    quote = db.query(LiveQuote).filter(LiveQuote.symbol == sym_clean).first()
                    if quote:
                        payload = {
                            "type": "ticker",
                            "symbol": sym_clean,
                            "price": quote.ltp,
                            "change": quote.change,
                            "pct": quote.change_percent,
                            "volume": quote.volume,
                            "timestamp": quote.timestamp.isoformat() if quote.timestamp else datetime.now(timezone.utc).isoformat()
                        }
                        if manager.loop:
                            asyncio.run_coroutine_threadsafe(
                                manager.broadcast_tick(sym_clean, payload),
                                manager.loop
                            )
            finally:
                db.close()
        except Exception as e:
            logger.debug(f"Broadcast quote updates exception: {e}")

    @classmethod
    def seed_initial_data_if_empty(cls):
        """Populate database on cold start if empty so offline mode works instantly."""
        db = SessionLocal()
        try:
            quotes_count = db.query(LiveQuote).count()
            if quotes_count == 0:
                logger.info("Cold start detected: Initializing local database seed sync...")
                cls.update_indices_in_db(db)
                cls.update_quotes_in_db(db, list(INDIAN_STOCK_PROFILES.keys()))
                cls.sync_historical_prices(db, TOP_ACTIVE_SYMBOLS[:10], period="1mo", interval="1d")
                cls.sync_news_to_db(db)
                logger.info("Cold start database seed complete!")
        except Exception as e:
            logger.error(f"Error seeding initial database data: {e}")
        finally:
            db.close()


# --- Background Priority Schedulers ---

async def start_high_priority_sync_loop():
    """Every 5-10 seconds: Sync watchlists, holdings, indices, top active stocks."""
    logger.info("Starting High-Priority Market Sync loop (5s-10s)...")
    await asyncio.sleep(1.0)
    
    # Run initial seed check synchronously
    MarketSyncService.seed_initial_data_if_empty()
    
    while True:
        try:
            db = SessionLocal()
            try:
                MarketSyncService.update_indices_in_db(db)
                priority_syms = MarketSyncService.get_priority_symbols(db)
                MarketSyncService.update_quotes_in_db(db, list(priority_syms))
            finally:
                db.close()
        except Exception as e:
            logger.error(f"Error in high-priority market sync loop: {e}")
            
        await asyncio.sleep(7.0)


async def start_medium_priority_sync_loop():
    """Every 60 seconds: Sync all stocks in profile master list."""
    logger.info("Starting Medium-Priority Market Sync loop (60s)...")
    await asyncio.sleep(5.0)
    
    while True:
        try:
            db = SessionLocal()
            try:
                all_symbols = list(INDIAN_STOCK_PROFILES.keys())
                MarketSyncService.update_quotes_in_db(db, all_symbols)
            finally:
                db.close()
        except Exception as e:
            logger.error(f"Error in medium-priority market sync loop: {e}")
            
        await asyncio.sleep(60.0)


async def start_low_priority_sync_loop():
    """Every 15-30 minutes: Sync historical prices & news into DB."""
    logger.info("Starting Low-Priority Market Sync loop (15m)...")
    await asyncio.sleep(10.0)
    
    while True:
        try:
            db = SessionLocal()
            try:
                symbols_to_sync = list(INDIAN_STOCK_PROFILES.keys())[:30] # Sync top 30 historicals
                MarketSyncService.sync_historical_prices(db, symbols_to_sync, period="1mo", interval="1d")
                MarketSyncService.sync_news_to_db(db)
            finally:
                db.close()
        except Exception as e:
            logger.error(f"Error in low-priority market sync loop: {e}")
            
        await asyncio.sleep(900.0) # 15 minutes
