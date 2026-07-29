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
        Calculate indicators (EMA, SMA, MACD, RSI, ATR, VWAP, Bollinger Bands, Supertrend, Ichimoku, ADX, CCI, PSAR, OBV, Keltner, Stoch RSI)
        and determine Support, Resistance, and Trend Strength.
        """
        if not history or len(history) < 5:
            latest = history[-1] if history else {}
            close = latest.get("Close", 0.0)
            return {
                "EMA_20": close, "EMA_50": close, "EMA_200": close,
                "SMA_20": close, "SMA_50": close, "SMA_200": close,
                "RSI": 50.0, "Stoch_K": 50.0, "Stoch_D": 50.0,
                "MACD": 0.0, "MACD_Signal": 0.0, "MACD_Hist": 0.0,
                "VWAP": close, "ATR": 0.0, "ADX": 25.0, "CCI": 0.0,
                "ROC": 0.0, "Momentum": 0.0, "OBV": 0.0, "PSAR": close,
                "BB_High": close, "BB_Low": close, "BB_Mid": close,
                "Keltner_High": close, "Keltner_Low": close, "Keltner_Mid": close,
                "Supertrend": close,
                "Tenkan_Sen": close, "Kijun_Sen": close, "Senkou_A": close, "Senkou_B": close,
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

        # Moving Averages
        sma_20 = cls._sma(closes, 20)
        sma_50 = cls._sma(closes, 50)
        sma_200 = cls._sma(closes, 200)
        ema_20 = cls._ema(closes, 20)
        ema_50 = cls._ema(closes, 50)
        ema_200 = cls._ema(closes, 200)

        # Oscillators & Trend Indicators
        rsi = cls._rsi(closes, 14)
        stoch_k, stoch_d = cls._stoch_rsi(closes)
        macd, macd_sig = cls._macd(closes)
        macd_hist = macd - macd_sig
        bb_high, bb_mid, bb_low = cls._bollinger_bands(closes, 20)
        keltner_h, keltner_m, keltner_l = cls._keltner_channels(highs, lows, closes)
        vwap = cls._vwap(closes, volumes)
        atr = cls._atr(highs, lows, closes, 14)
        adx = cls._adx(highs, lows, closes, 14)
        cci = cls._cci(highs, lows, closes, 20)
        obv = cls._obv(closes, volumes)
        psar = cls._parabolic_sar(highs, lows, closes)
        supertrend = cls._supertrend(highs, lows, closes, atr, 7, 3)
        tenkan, kijun, senkou_a, senkou_b = cls._ichimoku(highs, lows)

        latest_idx = -1
        latest_close = float(closes[latest_idx])
        latest_candle = history[latest_idx]
        pivots = cls.calculate_pivot_points(latest_candle)

        # Trend Score (0 to 100)
        trend_score = 50.0
        if latest_close > ema_50[latest_idx]: trend_score += 12
        else: trend_score -= 12
        if latest_close > ema_200[latest_idx]: trend_score += 15
        else: trend_score -= 15
        if rsi[latest_idx] > 60: trend_score += 10
        elif rsi[latest_idx] < 40: trend_score -= 10
        if macd[latest_idx] > macd_sig[latest_idx]: trend_score += 13
        else: trend_score -= 13

        trend_score = max(0.0, min(100.0, trend_score))
        trend_str = "Strong Bullish" if trend_score >= 70 else "Bullish" if trend_score >= 55 else "Strong Bearish" if trend_score <= 30 else "Bearish" if trend_score <= 45 else "Neutral"

        return {
            "EMA_20": float(ema_20[latest_idx]),
            "EMA_50": float(ema_50[latest_idx]),
            "EMA_200": float(ema_200[latest_idx]),
            "SMA_20": float(sma_20[latest_idx]),
            "SMA_50": float(sma_50[latest_idx]),
            "SMA_200": float(sma_200[latest_idx]),
            "RSI": float(rsi[latest_idx]),
            "Stoch_K": float(stoch_k[latest_idx]),
            "Stoch_D": float(stoch_d[latest_idx]),
            "MACD": float(macd[latest_idx]),
            "MACD_Signal": float(macd_sig[latest_idx]),
            "MACD_Hist": float(macd_hist[latest_idx]),
            "VWAP": float(vwap[latest_idx]),
            "ATR": float(atr[latest_idx]),
            "ADX": float(adx[latest_idx]),
            "CCI": float(cci[latest_idx]),
            "OBV": float(obv[latest_idx]),
            "PSAR": float(psar[latest_idx]),
            "BB_High": float(bb_high[latest_idx]),
            "BB_Mid": float(bb_mid[latest_idx]),
            "BB_Low": float(bb_low[latest_idx]),
            "Keltner_High": float(keltner_h[latest_idx]),
            "Keltner_Mid": float(keltner_m[latest_idx]),
            "Keltner_Low": float(keltner_l[latest_idx]),
            "Supertrend": float(supertrend[latest_idx]),
            "Tenkan_Sen": float(tenkan[latest_idx]),
            "Kijun_Sen": float(kijun[latest_idx]),
            "Senkou_A": float(senkou_a[latest_idx]),
            "Senkou_B": float(senkou_b[latest_idx]),
            "support": pivots.get("s1", latest_close),
            "resistance": pivots.get("r1", latest_close),
            "trend_strength": trend_str,
            "trend_score": trend_score,
            "support_levels": {"s1": pivots.get("s1", latest_close), "s2": pivots.get("s2", latest_close), "s3": pivots.get("s3", latest_close)},
            "resistance_levels": {"r1": pivots.get("r1", latest_close), "r2": pivots.get("r2", latest_close), "r3": pivots.get("r3", latest_close)}
        }

    # Internal Indicator Generators
    @staticmethod
    def _sma(arr: np.ndarray, window: int) -> np.ndarray:
        res = np.copy(arr)
        for i in range(len(arr)):
            if i >= window - 1:
                res[i] = np.mean(arr[i - window + 1: i + 1])
        return res

    @staticmethod
    def _ema(arr: np.ndarray, window: int) -> np.ndarray:
        res = np.copy(arr)
        if len(arr) < window: return res
        multiplier = 2 / (window + 1)
        res[window - 1] = np.mean(arr[:window])
        for i in range(window, len(arr)):
            res[i] = (arr[i] - res[i - 1]) * multiplier + res[i - 1]
        return res

    @classmethod
    def _rsi(cls, arr: np.ndarray, window: int = 14) -> np.ndarray:
        res = np.full_like(arr, 50.0)
        if len(arr) <= window: return res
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
            rs = avg_gain[i] / (avg_loss[i] + 1e-9)
            res[i] = 100 - (100 / (1 + rs))
        return res

    @classmethod
    def _stoch_rsi(cls, arr: np.ndarray, period: int = 14) -> tuple:
        rsi = cls._rsi(arr, period)
        k = np.full_like(arr, 50.0)
        for i in range(period, len(arr)):
            rsi_window = rsi[i - period + 1: i + 1]
            min_rsi = np.min(rsi_window)
            max_rsi = np.max(rsi_window)
            if max_rsi != min_rsi:
                k[i] = ((rsi[i] - min_rsi) / (max_rsi - min_rsi)) * 100.0
        d = cls._sma(k, 3)
        return k, d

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

    @classmethod
    def _keltner_channels(cls, highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, period: int = 20, mult: float = 2.0) -> tuple:
        mid = cls._ema(closes, period)
        atr = cls._atr(highs, lows, closes, period)
        high = mid + mult * atr
        low = mid - mult * atr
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
    def _atr(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, window: int = 14) -> np.ndarray:
        res = np.zeros_like(closes)
        if len(closes) < 2: return res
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

    @classmethod
    def _adx(cls, highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, period: int = 14) -> np.ndarray:
        atr = cls._atr(highs, lows, closes, period)
        adx = np.full_like(closes, 25.0)
        if len(closes) <= period: return adx
        up_move = np.zeros_like(closes)
        down_move = np.zeros_like(closes)
        for i in range(1, len(closes)):
            up = highs[i] - highs[i-1]
            down = lows[i-1] - lows[i]
            up_move[i] = up if (up > down and up > 0) else 0.0
            down_move[i] = down if (down > up and down > 0) else 0.0
        plus_di = 100 * cls._ema(up_move, period) / (atr + 1e-9)
        minus_di = 100 * cls._ema(down_move, period) / (atr + 1e-9)
        dx = 100 * np.abs(plus_di - minus_di) / (plus_di + minus_di + 1e-9)
        return cls._ema(dx, period)

    @staticmethod
    def _cci(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, period: int = 20) -> np.ndarray:
        tp = (highs + lows + closes) / 3.0
        cci = np.zeros_like(closes)
        for i in range(period - 1, len(closes)):
            chunk = tp[i - period + 1: i + 1]
            sma_tp = np.mean(chunk)
            mad = np.mean(np.abs(chunk - sma_tp))
            cci[i] = (tp[i] - sma_tp) / (0.015 * mad + 1e-9)
        return cci

    @staticmethod
    def _obv(closes: np.ndarray, volumes: np.ndarray) -> np.ndarray:
        obv = np.zeros_like(closes)
        if len(closes) == 0: return obv
        obv[0] = volumes[0]
        for i in range(1, len(closes)):
            if closes[i] > closes[i-1]: obv[i] = obv[i-1] + volumes[i]
            elif closes[i] < closes[i-1]: obv[i] = obv[i-1] - volumes[i]
            else: obv[i] = obv[i-1]
        return obv

    @staticmethod
    def _parabolic_sar(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, af_step: float = 0.02, af_max: float = 0.2) -> np.ndarray:
        psar = np.copy(closes)
        if len(closes) < 2: return psar
        uptrend = closes[1] > closes[0]
        af = af_step
        ep = highs[0] if uptrend else lows[0]
        psar[0] = lows[0] if uptrend else highs[0]
        for i in range(1, len(closes)):
            psar[i] = psar[i-1] + af * (ep - psar[i-1])
            if uptrend:
                if lows[i] < psar[i]:
                    uptrend = False
                    psar[i] = ep
                    ep = lows[i]
                    af = af_step
                else:
                    if highs[i] > ep:
                        ep = highs[i]
                        af = min(af_max, af + af_step)
            else:
                if highs[i] > psar[i]:
                    uptrend = True
                    psar[i] = ep
                    ep = highs[i]
                    af = af_step
                else:
                    if lows[i] < ep:
                        ep = lows[i]
                        af = min(af_max, af + af_step)
        return psar

    @staticmethod
    def _supertrend(highs: np.ndarray, lows: np.ndarray, closes: np.ndarray, atr: np.ndarray, period: int, multiplier: int) -> np.ndarray:
        supertrend = np.copy(closes)
        if len(closes) < period: return supertrend
        hl2 = (highs + lows) / 2
        upperband = hl2 + multiplier * atr
        lowerband = hl2 - multiplier * atr
        in_uptrend = True
        for i in range(1, len(closes)):
            if closes[i] > upperband[i-1]: in_uptrend = True
            elif closes[i] < lowerband[i-1]: in_uptrend = False
            if in_uptrend: supertrend[i] = lowerband[i]
            else: supertrend[i] = upperband[i]
        return supertrend

    @staticmethod
    def _ichimoku(highs: np.ndarray, lows: np.ndarray) -> tuple:
        def _hl_avg(h_sub, l_sub):
            return (np.max(h_sub) + np.min(l_sub)) / 2.0
        n = len(highs)
        tenkan = np.copy(highs)
        kijun = np.copy(highs)
        senkou_a = np.copy(highs)
        senkou_b = np.copy(highs)
        for i in range(n):
            if i >= 8: tenkan[i] = _hl_avg(highs[i-8:i+1], lows[i-8:i+1])
            if i >= 25: kijun[i] = _hl_avg(highs[i-25:i+1], lows[i-25:i+1])
            senkou_a[i] = (tenkan[i] + kijun[i]) / 2.0
            if i >= 51: senkou_b[i] = _hl_avg(highs[i-51:i+1], lows[i-51:i+1])
        return tenkan, kijun, senkou_a, senkou_b
