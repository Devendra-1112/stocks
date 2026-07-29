import numpy as np
from typing import Dict, Any, List
from datetime import datetime
from app.services.market_data import MarketDataService

class BacktestService:
    @classmethod
    def run_backtest(
        cls,
        symbol: str,
        strategy: str,
        start_date: str,
        end_date: str,
        short_window: int = 12,
        long_window: int = 26,
        rsi_lower: int = 30,
        rsi_upper: int = 70
    ) -> Dict[str, Any]:
        # Fetch historical data (list of dicts)
        history_raw = MarketDataService.get_historical_data(symbol, period="max")
        
        # Filter by start & end date
        filtered_history = []
        for row in history_raw:
            row_date = row["Date"].split(" ")[0] # extract date YYYY-MM-DD
            if start_date <= row_date <= end_date:
                filtered_history.append(row)
                
        if len(filtered_history) < 5:
            filtered_history = history_raw[:]
            
        if len(filtered_history) < 5:
            return {
                "symbol": symbol,
                "strategy": strategy,
                "start_date": start_date,
                "end_date": end_date,
                "profit_loss_pct": 0.0,
                "win_rate": 0.0,
                "max_drawdown": 0.0,
                "sharpe_ratio": 0.0,
                "equity_curve": [],
                "trade_history": []
            }

        # Calculate indicators on the subset
        history = MarketDataService.calculate_technical_indicators(filtered_history)
        
        # Setup strategy simulation variables
        initial_cash = 100000.0
        cash = initial_cash
        position = 0.0 # shares held
        equity_curve = []
        trade_history = []
        
        # Active trade tracker
        current_trade = None
        
        # Generate Signals
        signals = [0] * len(history) # 1 = BUY, -1 = SELL, 0 = HOLD
        
        if strategy == "RSI":
            for i in range(1, len(history)):
                rsi_prev = history[i-1].get("RSI", 50.0)
                rsi_curr = history[i].get("RSI", 50.0)
                
                # Cross below lower boundary -> Buy trigger
                if rsi_prev >= rsi_lower and rsi_curr < rsi_lower:
                    signals[i] = 1
                # Cross above upper boundary -> Sell trigger
                elif rsi_prev <= rsi_upper and rsi_curr > rsi_upper:
                    signals[i] = -1
                    
        elif strategy == "Golden Cross":
            for i in range(1, len(history)):
                sma50_prev = history[i-1].get("SMA_20", 0.0) # short SMA
                sma200_prev = history[i-1].get("SMA_50", 0.0) # long SMA
                sma50_curr = history[i].get("SMA_20", 0.0)
                sma200_curr = history[i].get("SMA_50", 0.0)
                
                if sma50_prev <= sma200_prev and sma50_curr > sma200_curr:
                    signals[i] = 1
                elif sma50_prev >= sma200_prev and sma50_curr < sma200_curr:
                    signals[i] = -1
                    
        elif strategy == "EMA Crossover":
            # For simplicity, use calculated EMA_50 as long-window and EMA_200 as base indicator or compute custom EMAs
            closes = np.array([float(r["Close"]) for r in history])
            
            # Recalculate short/long EMAs
            ema_short = cls._ema_series(closes, short_window)
            ema_long = cls._ema_series(closes, long_window)
            
            for i in range(1, len(history)):
                if ema_short[i-1] <= ema_long[i-1] and ema_short[i] > ema_long[i]:
                    signals[i] = 1
                elif ema_short[i-1] >= ema_long[i-1] and ema_short[i] < ema_long[i]:
                    signals[i] = -1

        # Simulate Trading
        for idx in range(len(history)):
            row = history[idx]
            date_str = row["Date"].split(" ")[0]
            close_price = float(row["Close"])
            signal = signals[idx]
            
            # Action: BUY
            if signal == 1 and position == 0:
                position = cash / close_price
                cash = 0.0
                current_trade = {
                    "type": "BUY",
                    "buy_date": date_str,
                    "buy_price": close_price,
                    "shares": position
                }
                
            # Action: SELL
            elif signal == -1 and position > 0:
                cash = position * close_price
                gain_loss = cash - (position * current_trade["buy_price"])
                gain_loss_pct = (close_price - current_trade["buy_price"]) / current_trade["buy_price"] * 100
                
                trade_history.append({
                    "symbol": symbol,
                    "buy_date": current_trade["buy_date"],
                    "buy_price": current_trade["buy_price"],
                    "sell_date": date_str,
                    "sell_price": close_price,
                    "shares": current_trade["shares"],
                    "profit_loss": round(gain_loss, 2),
                    "profit_loss_pct": round(gain_loss_pct, 2)
                })
                
                position = 0.0
                current_trade = None
                
            # Track daily equity
            portfolio_val = cash + (position * close_price)
            equity_curve.append({
                "date": date_str,
                "value": round(portfolio_val, 2)
            })
            
        # Force close position at end
        if position > 0:
            final_idx = len(history) - 1
            row = history[final_idx]
            final_date_str = row["Date"].split(" ")[0]
            final_close = float(row["Close"])
            cash = position * final_close
            gain_loss = cash - (position * current_trade["buy_price"])
            gain_loss_pct = (final_close - current_trade["buy_price"]) / current_trade["buy_price"] * 100
            
            trade_history.append({
                "symbol": symbol,
                "buy_date": current_trade["buy_date"],
                "buy_price": current_trade["buy_price"],
                "sell_date": final_date_str,
                "sell_price": final_close,
                "shares": current_trade["shares"],
                "profit_loss": round(gain_loss, 2),
                "profit_loss_pct": round(gain_loss_pct, 2)
            })
            
        # Calculate statistics
        equity_vals = [e["value"] for e in equity_curve]
        final_equity = equity_vals[-1]
        profit_loss_pct = ((final_equity - initial_cash) / initial_cash) * 100
        
        wins = sum(1 for t in trade_history if t["profit_loss"] > 0)
        total_trades = len(trade_history)
        win_rate = (wins / total_trades * 100) if total_trades > 0 else 0.0
        
        # Max Drawdown
        peaks = []
        curr_max = 0.0
        for val in equity_vals:
            curr_max = max(curr_max, val)
            peaks.append(curr_max)
            
        drawdowns = []
        for i in range(len(equity_vals)):
            dd = (equity_vals[i] - peaks[i]) / peaks[i]
            drawdowns.append(dd)
            
        max_drawdown = min(drawdowns) * 100 if drawdowns else 0.0
        
        # Sharpe Ratio (daily returns, annualized)
        daily_returns = []
        for i in range(1, len(equity_vals)):
            ret = (equity_vals[i] - equity_vals[i-1]) / equity_vals[i-1]
            daily_returns.append(ret)
            
        if len(daily_returns) > 2 and np.std(daily_returns) > 0:
            sharpe_ratio = float((np.mean(daily_returns) / np.std(daily_returns)) * np.sqrt(252))
        else:
            sharpe_ratio = 0.0
            
        return {
            "symbol": symbol,
            "strategy": strategy,
            "start_date": start_date,
            "end_date": end_date,
            "profit_loss_pct": round(profit_loss_pct, 2),
            "win_rate": round(win_rate, 2),
            "max_drawdown": round(abs(max_drawdown), 2),
            "sharpe_ratio": round(sharpe_ratio, 2),
            "equity_curve": equity_curve,
            "trade_history": trade_history
        }

    @staticmethod
    def _ema_series(arr: np.ndarray, window: int) -> np.ndarray:
        res = np.zeros_like(arr)
        if len(arr) == 0:
            return res
        res[0] = arr[0]
        alpha = 2 / (window + 1)
        for i in range(1, len(arr)):
            res[i] = arr[i] * alpha + res[i-1] * (1 - alpha)
        return res
