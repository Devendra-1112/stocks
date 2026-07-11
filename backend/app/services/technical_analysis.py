import logging
import numpy as np
from typing import Dict, List, Any

logger = logging.getLogger(__name__)

class TechnicalAnalysisService:
    @staticmethod
    def calculate_pivot_points(latest_candle: Dict[str, Any]) -> Dict[str, float]:
        """Calculate Standard Pivot Points (Support/Resistance) based on the latest candle."""
        try:
            high = float(latest_candle.get("High", 0))
            low = float(latest_candle.get("Low", 0))
            close = float(latest_candle.get("Close", 0))
            
            if high == 0 or low == 0 or close == 0:
                return {
                    "pivot": close,
                    "r1": close, "s1": close,
                    "r2": close, "s2": close,
                    "r3": close, "s3": close
                }
            
            p = (high + low + close) / 3
            r1 = (2 * p) - low
            s1 = (2 * p) - high
            r2 = p + (high - low)
            s2 = p - (high - low)
            r3 = high + 2 * (p - low)
            s3 = low - 2 * (high - p)
            
            return {
                "pivot": round(p, 2),
                "r1": round(r1, 2),
                "s1": round(s1, 2),
                "r2": round(r2, 2),
                "s2": round(s2, 2),
                "r3": round(r3, 2),
                "s3": round(s3, 2)
            }
        except Exception as e:
            logger.error(f"Error calculating pivot points: {e}")
            return {}

    @classmethod
    def calculate_indicators(cls, history: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Calculate indicators (EMA, SMA, MACD, RSI, ATR, VWAP, Bollinger Bands, Supertrend)
        and determine Support, Resistance, and Trend Strength.
        """
        if not history or len(history) < 20:
            latest = history[-1] if history else {}
            close = latest.get("Close", 0.0)
            return {
                "EMA_50": close, "EMA_200": close,
                "SMA_20": close, "SMA_50": close,
                "RSI": 50.0, "MACD": 0.0, "MACD_Signal": 0.0,
                "VWAP": close, "ATR": 0.0, "BB_High": close,
                "BB_Low": close, "BB_Mid": close,
                "Supertrend": close,
                "support": close, "resistance": close,
                "trend_strength": "Neutral",
                "trend_score": 50.0,
                "support_levels": {"s1": close, "s2": close, "s3": close},
                "resistance_levels": {"r1": close, "r2": close, "r3": close}
            }

        closes = np.array([float(r["Close"]) for r in history])
        highs = np.array([float(r["High"]) for r in history])
        lows = np.array([float(r["Low"]) for r in history])
        volumes = np.array([float(r["Volume"]) for r in history])

        # Standard technical indicators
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

        latest_idx = -1
        latest_close = float(closes[latest_idx])
        
        # Calculate Pivot Levels
        latest_candle = history[latest_idx]
        pivots = cls.calculate_pivot_points(latest_candle)

        # Trend Strength Calculation
        trend_score = 50.0 # scale of 0 (Extremely Bearish) to 100 (Extremely Bullish)
        
        # 1. EMAs trend
        if latest_close > ema_50[latest_idx]:
            trend_score += 15
        else:
            trend_score -= 15
            
        if ema_50[latest_idx] > ema_200[latest_idx]:
            trend_score += 10
        else:
            trend_score -= 10
            
        # 2. RSI trend
        latest_rsi = rsi[latest_idx]
        if latest_rsi > 60:
            trend_score += 10
            if latest_rsi > 75: # Overbought territory, minor penalty/caution
                trend_score -= 5
        elif latest_rsi < 40:
            trend_score -= 10
            if latest_rsi < 25: # Oversold territory
                trend_score += 5

        # 3. MACD trend
        if macd[latest_idx] > macd_sig[latest_idx]:
            trend_score += 10
        else:
            trend_score -= 10

        # 4. Supertrend
        latest_st = supertrend[latest_idx]
        if latest_close > latest_st:
            trend_score += 10
        else:
            trend_score -= 10

        # Clamp trend score between 0 and 100
        trend_score = max(0.0, min(100.0, trend_score))
        
        # Trend rating string
        if trend_score >= 80:
            trend_strength = "Strong Bullish"
        elif trend_score >= 60:
            trend_strength = "Moderate Bullish"
        elif trend_score >= 40:
            trend_strength = "Neutral"
        elif trend_score >= 20:
            trend_strength = "Moderate Bearish"
        else:
            trend_strength = "Strong Bearish"

        return {
            "EMA_50": round(float(ema_50[latest_idx]), 2),
            "EMA_200": round(float(ema_200[latest_idx]), 2),
            "SMA_20": round(float(sma_20[latest_idx]), 2),
            "SMA_50": round(float(sma_50[latest_idx]), 2),
            "RSI": round(float(latest_rsi), 2),
            "MACD": round(float(macd[latest_idx]), 2),
            "MACD_Signal": round(float(macd_sig[latest_idx]), 2),
            "VWAP": round(float(vwap[latest_idx]), 2),
            "ATR": round(float(atr[latest_idx]), 2),
            "BB_High": round(float(bb_high[latest_idx]), 2),
            "BB_Mid": round(float(bb_mid[latest_idx]), 2),
            "BB_Low": round(float(bb_low[latest_idx]), 2),
            "Supertrend": round(float(latest_st), 2),
            "support": pivots.get("s1", latest_close),
            "resistance": pivots.get("r1", latest_close),
            "trend_strength": trend_strength,
            "trend_score": round(trend_score, 1),
            "support_levels": pivots,
            "resistance_levels": pivots
        }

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

    @staticmethod
    def _rsi(arr: np.ndarray, window: int) -> np.ndarray:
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
