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
    PROFILE_CACHE_TTL = 3.0  # seconds

    @classmethod
    def get_stock_profile(cls, symbol: str) -> Dict[str, Any]:
        """Fetch stock metadata & current metrics from active provider, with caching."""
        sym = symbol.upper().strip()
        sym_clean = sym.replace(".NS", "").replace(".BO", "")
        now = time.time()
        
        # 1. Local Memory Cache
        with cls._profile_cache_lock:
            if sym in cls._profile_cache:
                val, timestamp = cls._profile_cache[sym]
                if now - timestamp < cls.PROFILE_CACHE_TTL:
                    return val
        
        # 2. Redis Cache
        redis_key = f"stock:profile:{sym_clean}"
        try:
            cached_val = RedisCacheService.get(redis_key)
            if cached_val:
                with cls._profile_cache_lock:
                    cls._profile_cache[sym] = (cached_val, time.time())
                return cached_val
        except Exception as e:
            logger.warning(f"Error checking Redis cache for profile of {sym}: {e}")

        # 3. Provider Call
        val = get_active_provider().get_stock_profile(sym)
        
        # Store in Redis (TTL = 5 seconds)
        try:
            RedisCacheService.set(redis_key, val, ttl=5)
        except Exception as e:
            logger.warning(f"Error saving Redis cache for profile of {sym}: {e}")

        with cls._profile_cache_lock:
            cls._profile_cache[sym] = (val, time.time())
        return val

    @classmethod
    def get_live_prices(cls, symbols: List[str]) -> List[Dict[str, Any]]:
        """Fetch live prices for multiple symbols from active provider, with caching."""
        now = time.time()
        results = []
        missing_symbols = []
        
        # Check caches first
        for symbol in symbols:
            sym = symbol.upper().strip()
            sym_clean = sym.replace(".NS", "").replace(".BO", "")
            
            # Local cache check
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
                
            # Redis cache check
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
                
        if missing_symbols:
            fetched = get_active_provider().get_live_prices(missing_symbols)
            
            with cls._profile_cache_lock:
                for item in fetched:
                    sym = item["symbol"].upper().strip()
                    sym_clean = sym.replace(".NS", "").replace(".BO", "")
                    sym_ns = f"{sym}.NS"
                    
                    profile_format = {
                        "name": item["name"],
                        "price": item["price"],
                        "change": item["change"],
                        "pct": item["pct"],
                        "vol": item.get("volume", 0),
                        "mcap": item.get("market_cap", 0),
                        "pe": item.get("pe", 0.0),
                        "high52": item.get("high52", 0.0),
                        "low52": item.get("low52", 0.0),
                        "sector": item.get("sector", "Diversified"),
                        "industry": item.get("industry", "Indian Equities")
                    }
                    
                    try:
                        redis_key = f"stock:profile:{sym_clean}"
                        RedisCacheService.set(redis_key, profile_format, ttl=5)
                    except Exception as e:
                        logger.warning(f"Error writing to Redis in live prices: {e}")
                        
                    cls._profile_cache[sym] = (profile_format, time.time())
                    cls._profile_cache[sym_ns] = (profile_format, time.time())
                    
                    results.append(item)
                    
        return results

    @staticmethod
    def get_historical_data(symbol: str, period: str = "1mo", interval: str = "1d") -> List[Dict[str, Any]]:
        """Fetch historical prices from active provider."""
        return get_active_provider().get_historical_data(symbol, period, interval)

    @staticmethod
    def get_news(ticker: Optional[str] = None) -> List[Dict[str, Any]]:
        """Fetch stock market news from active provider."""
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
