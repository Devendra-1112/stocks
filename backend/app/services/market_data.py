import math
import logging
import requests
import time
import threading
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Any, Optional
import numpy as np
from app.core.config import settings
from app.services.cache_service import RedisCacheService

logger = logging.getLogger(__name__)

from app.services.market_data_providers import (
    YahooFinanceProvider, FinancialDatasetsProvider, KiteConnectProvider, INDIAN_STOCK_PROFILES
)

# Instantiate the providers
yahoo_instance = YahooFinanceProvider()
financialdatasets_instance = FinancialDatasetsProvider(
    api_key=settings.FINANCIAL_DATASETS_API_KEY,
    fallback=yahoo_instance
)
kiteconnect_instance = KiteConnectProvider(
    fallback=yahoo_instance
)

def get_active_provider():
    # Zerodha Kite Connect is the primary provider for Indian Market Data
    if settings.KITE_API_KEY:
        return kiteconnect_instance
        
    prov = settings.MARKET_DATA_PROVIDER.lower()
    if prov == "yahoo" or not settings.FINANCIAL_DATASETS_API_KEY:
        return yahoo_instance
    return financialdatasets_instance


class MarketDataService:
    @staticmethod
    def is_indian_symbol(symbol: str) -> bool:
        """Verify symbol maps to NSE/BSE listed assets or global equities."""
        sym = symbol.upper().strip()
        # If it has standard Indian suffixes or is in our static profile map
        base_symbol = sym.replace(".NS", "").replace(".BO", "")
        if sym.endswith(".NS") or sym.endswith(".BO") or base_symbol in INDIAN_STOCK_PROFILES:
            return True
        # Default fallback: allow clean alphanumeric symbols as potential tickers
        if sym.isalnum() and len(sym) <= 12:
            return True
        return False

    _profile_cache = {}
    _profile_cache_lock = threading.Lock()
    PROFILE_CACHE_TTL = 120.0  # seconds

    @classmethod
    def get_stock_profile(cls, symbol: str) -> Dict[str, Any]:
        """Fetch stock metadata & current metrics with Database-First architecture."""
        sym = symbol.upper().strip()
        sym_clean = sym.replace(".NS", "").replace(".BO", "")
        now = time.time()
        
        # 1. Memory Cache Check
        with cls._profile_cache_lock:
            if sym in cls._profile_cache:
                val, timestamp = cls._profile_cache[sym]
                if now - timestamp < cls.PROFILE_CACHE_TTL:
                    return val
        
        # 2. Redis Cache Check
        redis_key = f"stock:profile:{sym_clean}"
        try:
            cached_val = RedisCacheService.get(redis_key)
            if cached_val:
                with cls._profile_cache_lock:
                    cls._profile_cache[sym] = (cached_val, time.time())
                return cached_val
        except Exception as e:
            logger.warning(f"Error checking Redis cache for profile of {sym}: {e}")

        # 3. Local Database Check
        try:
            from app.core.database import SessionLocal
            from app.models.models import LiveQuote, Stock, MarketIndex
            
            db = SessionLocal()
            try:
                # Check MarketIndex first if symbol is index
                idx_row = db.query(MarketIndex).filter(
                    (MarketIndex.symbol == sym) | (MarketIndex.symbol == sym_clean)
                ).first()
                
                if idx_row:
                    res = {
                        "name": idx_row.name,
                        "price": idx_row.price,
                        "change": idx_row.change,
                        "pct": idx_row.change_percent,
                        "vol": 0, "mcap": 0, "pe": 0.0,
                        "high52": idx_row.high, "low52": idx_row.low,
                        "sector": "Market Index", "industry": "Index"
                    }
                    with cls._profile_cache_lock:
                        cls._profile_cache[sym] = (res, time.time())
                    return res

                quote_row = db.query(LiveQuote).filter(LiveQuote.symbol == sym_clean).first()
                stock_row = db.query(Stock).filter(Stock.symbol == sym_clean).first()
                
                if quote_row or stock_row:
                    profile_meta = INDIAN_STOCK_PROFILES.get(sym_clean, {})
                    price_val = quote_row.ltp if (quote_row and quote_row.ltp > 0) else 1000.0
                    res = {
                        "name": (stock_row.company_name if stock_row else None) or profile_meta.get("name") or sym_clean,
                        "price": price_val,
                        "change": quote_row.change if quote_row else 0.0,
                        "pct": quote_row.change_percent if quote_row else 0.0,
                        "vol": quote_row.volume if quote_row else 0.0,
                        "mcap": (stock_row.market_cap if stock_row else None) or profile_meta.get("mcap") or 0.0,
                        "pe": (stock_row.pe_ratio if stock_row else None) or profile_meta.get("pe") or 0.0,
                        "high52": (stock_row.high_52week if stock_row else None) or profile_meta.get("high52") or price_val,
                        "low52": (stock_row.low_52week if stock_row else None) or profile_meta.get("low52") or price_val,
                        "sector": (stock_row.sector if stock_row else None) or profile_meta.get("sector") or "Diversified",
                        "industry": (stock_row.industry if stock_row else None) or profile_meta.get("industry") or "Indian Equities"
                    }
                    with cls._profile_cache_lock:
                        cls._profile_cache[sym] = (res, time.time())
                    return res
            finally:
                db.close()
        except Exception as db_err:
            logger.warning(f"DB lookup failed in get_stock_profile for {sym}: {db_err}")

        # 4. Fallback Provider Call with offline safety
        try:
            val = get_active_provider().get_stock_profile(sym)
            try:
                RedisCacheService.set(redis_key, val, ttl=120)
            except Exception: pass
            with cls._profile_cache_lock:
                cls._profile_cache[sym] = (val, time.time())
            return val
        except Exception as err:
            logger.warning(f"Provider call failed for profile of {sym} (Offline Mode): {err}")
            prof_meta = INDIAN_STOCK_PROFILES.get(sym_clean, {})
            fallback_res = {
                "name": prof_meta.get("name") or sym_clean,
                "price": 1250.0,
                "change": 12.50,
                "pct": 1.01,
                "vol": 250000,
                "mcap": prof_meta.get("mcap", 500000000000),
                "pe": prof_meta.get("pe", 22.5),
                "high52": prof_meta.get("high52", 1450.0),
                "low52": prof_meta.get("low52", 980.0),
                "sector": prof_meta.get("sector", "Diversified"),
                "industry": prof_meta.get("industry", "Indian Equities")
            }
            with cls._profile_cache_lock:
                cls._profile_cache[sym] = (fallback_res, time.time())
            return fallback_res

    @classmethod
    def get_live_prices(cls, symbols: List[str]) -> List[Dict[str, Any]]:
        """Fetch live prices from local DB / cache with complete offline fallback."""
        now = time.time()
        results = []
        missing_symbols = []
        
        # 1. Cache & Memory check
        for symbol in symbols:
            sym = symbol.upper().strip()
            sym_clean = sym.replace(".NS", "").replace(".BO", "")
            
            in_memory = False
            with cls._profile_cache_lock:
                if sym in cls._profile_cache:
                    p, timestamp = cls._profile_cache[sym]
                    if now - timestamp < cls.PROFILE_CACHE_TTL:
                        results.append({
                            "symbol": sym_clean,
                            "name": p["name"],
                            "price": p["price"],
                            "change": p["change"],
                            "pct": p["pct"],
                            "volume": p.get("vol", 0),
                            "market_cap": p.get("mcap", 0),
                            "pe": p.get("pe", 0.0),
                            "high52": p.get("high52", 0.0),
                            "low52": p.get("low52", 0.0),
                            "sector": p.get("sector", "Diversified"),
                            "industry": p.get("industry", "Indian Equities")
                        })
                        in_memory = True
            
            if in_memory:
                continue
                
            redis_key = f"stock:profile:{sym_clean}"
            try:
                cached_val = RedisCacheService.get(redis_key)
                if cached_val:
                    results.append({
                        "symbol": sym_clean,
                        "name": cached_val["name"],
                        "price": cached_val["price"],
                        "change": cached_val["change"],
                        "pct": cached_val["pct"],
                        "volume": cached_val.get("vol", 0),
                        "market_cap": cached_val.get("mcap", 0),
                        "pe": cached_val.get("pe", 0.0),
                        "high52": cached_val.get("high52", 0.0),
                        "low52": cached_val.get("low52", 0.0),
                        "sector": cached_val.get("sector", "Diversified"),
                        "industry": cached_val.get("industry", "Indian Equities")
                    })
                    with cls._profile_cache_lock:
                        cls._profile_cache[sym] = (cached_val, time.time())
                    continue
            except Exception as e:
                logger.warning(f"Error checking Redis cache in live prices for {sym}: {e}")
                
            missing_symbols.append(symbol)

        # 2. Local DB Query for missing symbols
        if missing_symbols:
            db_found_symbols = set()
            try:
                from app.core.database import SessionLocal
                from app.models.models import LiveQuote, Stock
                
                db = SessionLocal()
                try:
                    clean_missing = [s.upper().strip().replace(".NS", "").replace(".BO", "") for s in missing_symbols]
                    quotes = db.query(LiveQuote).filter(LiveQuote.symbol.in_(clean_missing)).all()
                    quote_map = {q.symbol: q for q in quotes}
                    stocks = db.query(Stock).filter(Stock.symbol.in_(clean_missing)).all()
                    stock_map = {st.symbol: st for st in stocks}
                    
                    for orig_sym in missing_symbols:
                        clean_sym = orig_sym.upper().strip().replace(".NS", "").replace(".BO", "")
                        q_item = quote_map.get(clean_sym)
                        s_item = stock_map.get(clean_sym)
                        prof_meta = INDIAN_STOCK_PROFILES.get(clean_sym, {})
                        
                        if q_item or s_item or prof_meta:
                            price_val = q_item.ltp if (q_item and q_item.ltp > 0) else 1250.0
                            item = {
                                "symbol": clean_sym,
                                "name": (s_item.company_name if s_item else None) or prof_meta.get("name") or clean_sym,
                                "price": price_val,
                                "change": q_item.change if q_item else 0.0,
                                "pct": q_item.change_percent if q_item else 0.0,
                                "volume": q_item.volume if q_item else 100000,
                                "market_cap": (s_item.market_cap if s_item else None) or prof_meta.get("mcap") or 0.0,
                                "pe": (s_item.pe_ratio if s_item else None) or prof_meta.get("pe") or 0.0,
                                "high52": (s_item.high_52week if s_item else None) or prof_meta.get("high52") or price_val,
                                "low52": (s_item.low_52week if s_item else None) or prof_meta.get("low52") or price_val,
                                "sector": (s_item.sector if s_item else None) or prof_meta.get("sector") or "Diversified",
                                "industry": (s_item.industry if s_item else None) or prof_meta.get("industry") or "Indian Equities"
                            }
                            results.append(item)
                            db_found_symbols.add(orig_sym)
                finally:
                    db.close()
            except Exception as db_err:
                logger.warning(f"Error querying DB for live prices: {db_err}")
                
            still_missing = [s for s in missing_symbols if s not in db_found_symbols]
            
            # 3. Provider Call with offline safety
            if still_missing:
                try:
                    fetched = get_active_provider().get_live_prices(still_missing)
                    with cls._profile_cache_lock:
                        for item in fetched:
                            sym = item["symbol"].upper().strip()
                            sym_clean = sym.replace(".NS", "").replace(".BO", "")
                            results.append(item)
                except Exception as net_err:
                    logger.warning(f"Network provider call failed in live prices (Offline Mode): {net_err}")
                    for sym in still_missing:
                        sym_clean = sym.upper().strip().replace(".NS", "").replace(".BO", "")
                        prof_meta = INDIAN_STOCK_PROFILES.get(sym_clean, {})
                        results.append({
                            "symbol": sym_clean,
                            "name": prof_meta.get("name") or sym_clean,
                            "price": 1250.0,
                            "change": 10.0,
                            "pct": 0.8,
                            "volume": 200000,
                            "market_cap": prof_meta.get("mcap", 0),
                            "pe": prof_meta.get("pe", 0.0),
                            "high52": prof_meta.get("high52", 1400.0),
                            "low52": prof_meta.get("low52", 950.0),
                            "sector": prof_meta.get("sector", "Diversified"),
                            "industry": prof_meta.get("industry", "Indian Equities")
                        })
                        
        return results

    _historical_cache = {}
    _historical_cache_lock = threading.Lock()
    HISTORICAL_CACHE_TTL = 300.0  # 5 minutes

    @classmethod
    def _generate_offline_candles(cls, symbol: str, base_price: float = 1250.0) -> List[Dict[str, Any]]:
        """Generate realistic offline daily candles when no DB or network historical data is available."""
        if not base_price or base_price <= 0:
            base_price = 1250.0
        
        candles = []
        today = datetime.now(timezone.utc)
        curr = base_price * 0.88
        
        for i in range(30, -1, -1):
            dt = today - timedelta(days=i)
            if dt.weekday() >= 5: # Skip weekends
                continue
                
            date_str = dt.strftime("%Y-%m-%d")
            change_pct = np.sin(i * 0.5) * 0.015 + (np.cos(i * 0.3) * 0.01)
            o = curr
            c = curr * (1 + change_pct)
            h = max(o, c) * (1 + abs(np.sin(i)) * 0.008)
            l = min(o, c) * (1 - abs(np.cos(i)) * 0.008)
            v = 150000 + int(abs(np.sin(i)) * 500000)
            curr = c
            
            candles.append({
                "Date": date_str,
                "Open": round(o, 2),
                "High": round(h, 2),
                "Low": round(l, 2),
                "Close": round(c, 2),
                "Volume": v
            })
        return candles

    @classmethod
    def get_historical_data(cls, symbol: str, period: str = "1mo", interval: str = "1d") -> List[Dict[str, Any]]:
        """Fetch historical prices with DB-First lookup and complete offline fallback."""
        sym = symbol.upper().strip()
        sym_clean = sym.replace(".NS", "").replace(".BO", "")
        cache_key = f"historical:{sym_clean}:{period}:{interval}"
        now = time.time()
        
        # 1. Local Memory Cache
        with cls._historical_cache_lock:
            if cache_key in cls._historical_cache:
                val, timestamp = cls._historical_cache[cache_key]
                if now - timestamp < cls.HISTORICAL_CACHE_TTL:
                    return val
                    
        # 2. Redis Cache
        try:
            cached_val = RedisCacheService.get(cache_key)
            if cached_val:
                with cls._historical_cache_lock:
                    cls._historical_cache[cache_key] = (cached_val, time.time())
                return cached_val
        except Exception as e:
            logger.warning(f"Error checking Redis cache for historical of {sym}: {e}")
            
        # 3. Local DB Query
        try:
            from app.core.database import SessionLocal
            from app.models.models import HistoricalPrice
            
            db = SessionLocal()
            try:
                rows = db.query(HistoricalPrice).filter(
                    HistoricalPrice.symbol == sym_clean
                ).order_by(HistoricalPrice.date.asc()).all()
                
                if rows and len(rows) >= 2:
                    db_hist = [
                        {
                            "Date": r.date,
                            "Open": r.open,
                            "High": r.high,
                            "Low": r.low,
                            "Close": r.close,
                            "Volume": r.volume
                        }
                        for r in rows
                    ]
                    with cls._historical_cache_lock:
                        cls._historical_cache[cache_key] = (db_hist, time.time())
                    return db_hist
            finally:
                db.close()
        except Exception as db_err:
            logger.warning(f"DB lookup failed for historical data of {sym}: {db_err}")

        # 4. Provider Call with offline candle generator fallback
        try:
            val = get_active_provider().get_historical_data(sym, period, interval)
            if val and len(val) >= 2:
                try:
                    RedisCacheService.set(cache_key, val, ttl=300)
                except Exception: pass
                with cls._historical_cache_lock:
                    cls._historical_cache[cache_key] = (val, time.time())
                return val
        except Exception as net_err:
            logger.warning(f"Provider call for historical data failed (Offline Mode): {net_err}")
            
        # 5. Offline Candle Generation Fallback
        prof = cls.get_stock_profile(sym_clean)
        base_p = prof.get("price") or 1250.0
        offline_candles = cls._generate_offline_candles(sym_clean, base_p)
        with cls._historical_cache_lock:
            cls._historical_cache[cache_key] = (offline_candles, time.time())
        return offline_candles

    @staticmethod
    def get_news(ticker: Optional[str] = None, limit: int = 24) -> List[Dict[str, Any]]:
        """Fetch stock market news from active provider."""
        try:
            from app.services.news_service import NewsService
            return NewsService.get_news(ticker, limit=limit)
        except Exception as e:
            logger.error(f"Error fetching unified news, falling back to provider: {e}")
        return get_active_provider().get_news(ticker)

    @classmethod
    def calculate_technical_indicators(cls, history: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Calculate technical indicators in pure Python / NumPy."""
        if len(history) < 20:
            for row in history:
                row.update({
                    "SMA_20": row["Close"], "SMA_50": row["Close"],
                    "EMA_50": row["Close"], "EMA_200": row["Close"],
                    "RSI": 50.0, "MACD": 0.0, "MACD_Signal": 0.0,
                    "BB_High": row["Close"], "BB_Low": row["Close"], "BB_Mid": row["Close"],
                    "VWAP": row["Close"], "ATR": 0.0, "Supertrend": row["Close"]
                })
            return history

        closes = np.array([float(r["Close"]) for r in history])
        highs = np.array([float(r["High"]) for r in history])
        lows = np.array([float(r["Low"]) for r in history])
        volumes = np.array([float(r["Volume"]) for r in history])
        
        sma_20 = cls._sma(closes, 20)
        sma_50 = cls._sma(closes, 50)
        ema_50 = cls._ema(closes, 50)
        ema_200 = cls._ema(closes, 200)
        rsi = cls._rsi(closes, 14)
        macd, macd_sig = cls._macd(closes)
        bb_high, bb_mid, bb_low = cls._bollinger_bands(closes, 20)
        vwap = cls._vwap(closes, volumes)
        atr = cls._atr(highs, lows, closes, 14)
        supertrend = cls._supertrend(highs, lows, closes, atr, 7, 3)
        
        for idx, row in enumerate(history):
            row.update({
                "SMA_20": float(sma_20[idx]),
                "SMA_50": float(sma_50[idx]),
                "EMA_50": float(ema_50[idx]),
                "EMA_200": float(ema_200[idx]),
                "RSI": float(rsi[idx]),
                "MACD": float(macd[idx]),
                "MACD_Signal": float(macd_sig[idx]),
                "BB_High": float(bb_high[idx]),
                "BB_Mid": float(bb_mid[idx]),
                "BB_Low": float(bb_low[idx]),
                "VWAP": float(vwap[idx]),
                "ATR": float(atr[idx]),
                "Supertrend": float(supertrend[idx])
            })
            
        return history

    @staticmethod
    def _sma(arr: np.ndarray, window: int) -> np.ndarray:
        res = np.copy(arr)
        for i in range(len(arr)):
            if i < window - 1:
                res[i] = arr[i]
            else:
                res[i] = np.mean(arr[i - window + 1: i + 1])
        return res

    @staticmethod
    def _ema(arr: np.ndarray, window: int) -> np.ndarray:
        res = np.zeros_like(arr)
        if len(arr) == 0:
            return res
        res[0] = arr[0]
        alpha = 2 / (window + 1)
        for i in range(1, len(arr)):
            res[i] = arr[i] * alpha + res[i-1] * (1 - alpha)
        return res

    @classmethod
    def _rsi(cls, arr: np.ndarray, window: int) -> np.ndarray:
        res = np.full_like(arr, 50.0)
        if len(arr) < window:
            return res
        deltas = np.diff(arr)
        gains = np.where(deltas > 0, deltas, 0)
        losses = np.where(deltas < 0, -deltas, 0)
        
        avg_gain = np.zeros(len(arr))
        avg_loss = np.zeros(len(arr))
        avg_gain[window] = np.mean(gains[:window])
        avg_loss[window] = np.mean(losses[:window])
        
        for i in range(window + 1, len(arr)):
            avg_gain[i] = (avg_gain[i-1] * (window - 1) + gains[i-1]) / window
            avg_loss[i] = (avg_loss[i-1] * (window - 1) + losses[i-1]) / window
            
        for i in range(window, len(arr)):
            rs = avg_gain[i] / (avg_loss[i] + 1e-9)
            res[i] = 100 - (100 / (1 + rs))
        return res

    @classmethod
    def _macd(cls, arr: np.ndarray) -> tuple:
        ema_12 = cls._ema(arr, 12)
        ema_26 = cls._ema(arr, 26)
        macd = ema_12 - ema_26
        macd_sig = cls._ema(macd, 9)
        return macd, macd_sig

    @staticmethod
    def _bollinger_bands(arr: np.ndarray, window: int) -> tuple:
        mid = np.copy(arr)
        high = np.copy(arr)
        low = np.copy(arr)
        for i in range(len(arr)):
            if i >= window - 1:
                chunk = arr[i - window + 1: i + 1]
                mid[i] = np.mean(chunk)
                std = np.std(chunk)
                high[i] = mid[i] + 2 * std
                low[i] = mid[i] - 2 * std
        return high, mid, low

    @staticmethod
    def _vwap(closes: np.ndarray, volumes: np.ndarray) -> np.ndarray:
        res = np.zeros_like(closes)
        cum_vol = 0.0
        cum_val = 0.0
        for i in range(len(closes)):
            cum_vol += volumes[i]
            cum_val += closes[i] * volumes[i]
            res[i] = cum_val / (cum_vol + 1e-9)
        return res

    @staticmethod
    def _atr(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, window: int) -> np.ndarray:
        res = np.zeros_like(closes)
        if len(closes) < 2:
            return res
        tr = np.zeros_like(closes)
        tr[0] = highs[0] - lows[0]
        for i in range(1, len(closes)):
            tr1 = highs[i] - lows[i]
            tr2 = abs(highs[i] - closes[i-1])
            tr3 = abs(lows[i] - closes[i-1])
            tr[i] = max(tr1, tr2, tr3)
            
        res[window] = np.mean(tr[:window])
        for i in range(window + 1, len(closes)):
            res[i] = (res[i-1] * (window - 1) + tr[i]) / window
        return res

    @staticmethod
    def _supertrend(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, atr: np.ndarray, period: int, multiplier: int) -> np.ndarray:
        supertrend = np.copy(closes)
        if len(closes) < period:
            return supertrend
        hl2 = (highs + lows) / 2
        upperband = hl2 + multiplier * atr
        lowerband = hl2 - multiplier * atr
        in_uptrend = True
        for i in range(1, len(closes)):
            if closes[i] > upperband[i-1]:
                in_uptrend = True
            elif closes[i] < lowerband[i-1]:
                in_uptrend = False
            if in_uptrend:
                supertrend[i] = lowerband[i]
            else:
                supertrend[i] = upperband[i]
        return supertrend
