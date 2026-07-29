import logging
import json
import asyncio
from datetime import datetime, timezone, timedelta
import numpy as np
from sqlalchemy.orm import Session
from app.models.models import Alert, AuditLog, Notification, User, PortfolioHolding
from app.services.market_data import MarketDataService
from app.services.technical_analysis import TechnicalAnalysisService
from app.services.portfolio_context import PortfolioContextService
from app.services.email_service import EmailService
from app.core.config import settings

logger = logging.getLogger(__name__)

# Map friendly user terms to technical indexes
INDEX_MAPPINGS = {
    "NIFTY": "^NSEI",
    "SENSEX": "^BSESN",
    "BANK_NIFTY": "^NSEBANK",
    "BANK NIFTY": "^NSEBANK",
    "INDIA_VIX": "^INDIAVIX",
    "INDIA VIX": "^INDIAVIX",
    "VIX": "^INDIAVIX"
}

class AlertsEngine:
    @classmethod
    def check_and_trigger_alerts(cls, db: Session, symbols: list = None) -> int:
        """Scan all active alerts and evaluate conditions. Returns count of triggered alerts."""
        query = db.query(Alert).filter(Alert.is_active == True, Alert.is_triggered == False)
        if symbols:
            # Map any mapped symbol back to check
            search_symbols = []
            for s in symbols:
                search_symbols.append(s)
                # If s is a mapped index, include its friendly name
                for k, v in INDEX_MAPPINGS.items():
                    if v == s:
                        search_symbols.append(k)
            query = query.filter(Alert.stock_symbol.in_(search_symbols))
            
        active_alerts = query.all()
        if not active_alerts:
            return 0
            
        triggered_count = 0
        
        for alert in active_alerts:
            try:
                triggered = False
                current_value = 0.0
                reason = ""
                symbol = alert.stock_symbol.upper().strip()
                
                # --- PORTFOLIO ALERTS ---
                if alert.alert_type.startswith("PORTFOLIO_") or symbol == "PORTFOLIO":
                    user_holdings = db.query(PortfolioHolding).filter(PortfolioHolding.user_id == alert.user_id).all()
                    p_ctx = PortfolioContextService.calculate_portfolio_context(user_holdings)
                    
                    if alert.alert_type == "PORTFOLIO_TARGET":
                        current_value = p_ctx["current_value"]
                        target = alert.target_value or 0.0
                        if current_value >= target:
                            triggered = True
                            reason = f"Portfolio target reached: value {current_value:.2f} is above target {target:.2f}"
                            
                    elif alert.alert_type == "PORTFOLIO_GAIN":
                        current_value = p_ctx["overall_profit_pct"]
                        target = alert.target_value or 0.0
                        if current_value >= target:
                            triggered = True
                            reason = f"Portfolio overall gain threshold reached: profit is {current_value:.2f}% (target {target:.2f}%)"
                            
                    elif alert.alert_type == "PORTFOLIO_LOSS":
                        current_value = p_ctx["overall_profit_pct"]
                        target = alert.target_value or 0.0
                        # Loss targets are usually positive representing drop percentage, e.g. 5% loss
                        # check if gain/loss percentage is less than negative target
                        limit = -abs(target) if target > 0 else target
                        if current_value <= limit:
                            triggered = True
                            reason = f"Portfolio loss limit reached: profit/loss is {current_value:.2f}% (limit {limit:.2f}%)"
                            
                    elif alert.alert_type == "PORTFOLIO_MOVEMENT":
                        current_value = p_ctx["todays_profit_pct"]
                        target = alert.target_value or 0.0
                        if abs(current_value) >= target:
                            triggered = True
                            reason = f"Large portfolio daily movement detected: {current_value:.2f}% change (limit {target:.2f}%)"
                            
                    elif alert.alert_type == "PORTFOLIO_ALLOCATION":
                        # Check if any single holding allocation percentage exceeds target
                        target = alert.target_value or 100.0
                        allocations = p_ctx.get("sector_allocation", {}) # check sector or asset allocations
                        for name, alloc in allocations.items():
                            if alloc >= target:
                                triggered = True
                                current_value = alloc
                                reason = f"Portfolio allocation warning: {name} allocation {alloc:.2f}% exceeds limit {target:.2f}%"
                                break
                                
                # --- STOCK & MARKET ALERTS ---
                else:
                    # Resolve symbol
                    market_symbol = INDEX_MAPPINGS.get(symbol, symbol)
                    profile = MarketDataService.get_stock_profile(market_symbol)
                    current_price = profile.get("price", 0.0)
                    pct_change = profile.get("pct", 0.0)
                    
                    if current_price == 0.0:
                        continue
                        
                    # Standard indicators historical calculations if needed
                    history_df = None
                    
                    # 1. Price Alerts
                    if alert.alert_type in ["TARGET_PRICE_ABOVE", "PRICE"] and (alert.condition == "ABOVE" or alert.alert_type == "TARGET_PRICE_ABOVE"):
                        current_value = current_price
                        target = alert.target_value or 0.0
                        if current_price >= target:
                            triggered = True
                            reason = f"Stock price {current_price:.2f} crossed above target price {target:.2f}"
                            
                    elif alert.alert_type in ["TARGET_PRICE_BELOW", "PRICE"] and (alert.condition == "BELOW" or alert.alert_type == "TARGET_PRICE_BELOW"):
                        current_value = current_price
                        target = alert.target_value or 0.0
                        if current_price <= target:
                            triggered = True
                            reason = f"Stock price {current_price:.2f} dropped below target price {target:.2f}"
                            
                    # 2. Percentage Change Alerts
                    elif alert.alert_type in ["PERCENTAGE_GAIN", "PERCENTAGE_CHANGE"] and (alert.condition == "ABOVE" or alert.alert_type == "PERCENTAGE_GAIN"):
                        current_value = pct_change
                        target = alert.target_value or 0.0
                        if pct_change >= target:
                            triggered = True
                            reason = f"Stock daily change {pct_change:.2f}% exceeded gain target {target:.2f}%"
                            
                    elif alert.alert_type in ["PERCENTAGE_LOSS", "PERCENTAGE_CHANGE"] and (alert.condition == "BELOW" or alert.alert_type == "PERCENTAGE_LOSS"):
                        current_value = pct_change
                        target = alert.target_value or 0.0
                        limit = -abs(target) if target > 0 else target
                        if pct_change <= limit:
                            triggered = True
                            reason = f"Stock daily change {pct_change:.2f}% fell below loss limit {limit:.2f}%"
                            
                    # 3. 52 Week High/Low
                    elif alert.alert_type == "52W_HIGH":
                        high_52 = profile.get("high52", current_price)
                        current_value = current_price
                        if current_price >= high_52 or (high_52 > 0 and abs(current_price - high_52) / high_52 <= 0.005):
                            triggered = True
                            reason = f"Stock reached new 52-week high of {high_52:.2f} (current price {current_price:.2f})"
                            
                    elif alert.alert_type == "52W_LOW":
                        low_52 = profile.get("low52", current_price)
                        current_value = current_price
                        if current_price <= low_52 or (low_52 > 0 and abs(current_price - low_52) / low_52 <= 0.005):
                            triggered = True
                            reason = f"Stock dropped to new 52-week low of {low_52:.2f} (current price {current_price:.2f})"
                            
                    # 4. Technical Indicators
                    else:
                        # Pull history for calculations
                        df_raw = MarketDataService.get_historical_data(market_symbol, period="3mo")
                        tech = TechnicalAnalysisService.calculate_indicators(df_raw)
                        
                        if alert.alert_type == "RSI_ABOVE":
                            rsi_val = tech.get("RSI", 50.0)
                            current_value = rsi_val
                            target = alert.target_value or 70.0
                            if rsi_val >= target:
                                triggered = True
                                reason = f"Technical: RSI indicator {rsi_val:.2f} crossed above threshold {target:.2f}"
                                
                        elif alert.alert_type == "RSI_BELOW":
                            rsi_val = tech.get("RSI", 50.0)
                            current_value = rsi_val
                            target = alert.target_value or 30.0
                            if rsi_val <= target:
                                triggered = True
                                reason = f"Technical: RSI indicator {rsi_val:.2f} fell below threshold {target:.2f}"
                                
                        elif alert.alert_type == "MACD_CROSSOVER":
                            # Check crossovers
                            macd = tech.get("MACD", 0.0)
                            signal = tech.get("MACD_Signal", 0.0)
                            current_value = macd
                            # Check crossover direction using historical candles
                            if len(df_raw) >= 3:
                                closes = np.array([float(r["Close"]) for r in df_raw])
                                macd_line, sig_line = TechnicalAnalysisService._macd(closes)
                                if len(macd_line) >= 2:
                                    prev_macd = macd_line[-2]
                                    prev_sig = sig_line[-2]
                                    curr_macd = macd_line[-1]
                                    curr_sig = sig_line[-1]
                                    
                                    # Bullish crossover
                                    if prev_macd <= prev_sig and curr_macd > curr_sig:
                                        triggered = True
                                        reason = f"Technical: MACD line crossed above Signal line (Bullish crossover)"
                                    # Bearish crossover
                                    elif prev_macd >= prev_sig and curr_macd < curr_sig:
                                        triggered = True
                                        reason = f"Technical: MACD line crossed below Signal line (Bearish crossover)"
                                        
                        elif alert.alert_type == "EMA_CROSSOVER":
                            ema_50 = tech.get("EMA_50", current_price)
                            current_value = current_price
                            target = ema_50
                            # Check price crosses EMA 50
                            if len(df_raw) >= 2:
                                prev_close = float(df_raw[-2].get("Close", current_price))
                                if prev_close <= ema_50 and current_price > ema_50:
                                    triggered = True
                                    reason = f"Technical: Price crossed above EMA 50 ({ema_50:.2f})"
                                elif prev_close >= ema_50 and current_price < ema_50:
                                    triggered = True
                                    reason = f"Technical: Price crossed below EMA 50 ({ema_50:.2f})"
                                    
                        elif alert.alert_type == "SMA_CROSSOVER":
                            sma_50 = tech.get("SMA_50", current_price)
                            current_value = current_price
                            target = sma_50
                            if len(df_raw) >= 2:
                                prev_close = float(df_raw[-2].get("Close", current_price))
                                if prev_close <= sma_50 and current_price > sma_50:
                                    triggered = True
                                    reason = f"Technical: Price crossed above SMA 50 ({sma_50:.2f})"
                                elif prev_close >= sma_50 and current_price < sma_50:
                                    triggered = True
                                    reason = f"Technical: Price crossed below SMA 50 ({sma_50:.2f})"
                                    
                        elif alert.alert_type == "SUPERTREND":
                            st = tech.get("Supertrend", current_price)
                            current_value = current_price
                            target = st
                            if len(df_raw) >= 2:
                                prev_close = float(df_raw[-2].get("Close", current_price))
                                if prev_close <= st and current_price > st:
                                    triggered = True
                                    reason = f"Technical: Price crossed above Supertrend boundary ({st:.2f})"
                                elif prev_close >= st and current_price < st:
                                    triggered = True
                                    reason = f"Technical: Price crossed below Supertrend boundary ({st:.2f})"
                                    
                        elif alert.alert_type == "VOLUME_SPIKE":
                            vol = profile.get("vol", 0.0)
                            current_value = vol
                            target = alert.target_value or 2.0
                            if len(df_raw) >= 5:
                                prev_vols = [float(r.get("Volume", 0)) for r in df_raw[-10:-1]]
                                avg_vol = sum(prev_vols) / len(prev_vols) if prev_vols else 1.0
                                if vol >= avg_vol * target:
                                    triggered = True
                                    reason = f"Technical: Volume spike! Current volume {vol:.0f} exceeded {target}x average ({avg_vol:.0f})"
                                    
                        elif alert.alert_type == "SUPPORT_BREAK":
                            support = tech.get("support", 0.0)
                            current_value = current_price
                            target = support
                            if support > 0 and current_price <= support:
                                triggered = True
                                reason = f"Technical: Price broke below support level of {support:.2f} (current price {current_price:.2f})"
                                
                        elif alert.alert_type == "RESISTANCE_BREAK":
                            resistance = tech.get("resistance", 0.0)
                            current_value = current_price
                            target = resistance
                            if resistance > 0 and current_price >= resistance:
                                triggered = True
                                reason = f"Technical: Price broke above resistance level of {resistance:.2f} (current price {current_price:.2f})"

                if triggered:
                    alert.is_triggered = True
                    alert.is_active = False # Deactivate on trigger
                    alert.triggered_at = datetime.now(timezone.utc)
                    db.add(alert)
                    
                    # Store Alert History (AuditLog)
                    log_entry = AuditLog(
                        user_id=alert.user_id,
                        action="ALERT_TRIGGERED",
                        details=f"Alert #{alert.id} triggered on {symbol}: {reason}"
                    )
                    db.add(log_entry)
                    
                    # Create In-App Notification
                    notif_type = "STOCK_ALERT"
                    if alert.alert_type.startswith("PORTFOLIO_") or symbol == "PORTFOLIO":
                        notif_type = "PORTFOLIO"
                    elif symbol in INDEX_MAPPINGS:
                        notif_type = "MARKET"
                        
                    notif = Notification(
                        user_id=alert.user_id,
                        title=f"Alert Triggered: {symbol}",
                        message=reason,
                        type=notif_type,
                        priority="high",
                        is_read=False
                    )
                    db.add(notif)
                    
                    db.commit()
                    db.refresh(notif)
                    
                    triggered_count += 1
                    
                    # Send Asynchronous Email via SMTP
                    user = db.query(User).filter(User.id == alert.user_id).first()
                    if user and user.email:
                        # Format triggered time
                        IST = timezone(timedelta(hours=5, minutes=30))
                        triggered_time_str = datetime.now(timezone.utc).astimezone(IST).strftime("%d-%m-%Y %I:%M %p IST")
                        
                        import threading
                        threading.Thread(
                            target=EmailService.send_stock_alert_email,
                            args=(
                                user.email,
                                user.full_name or user.email,
                                symbol,
                                current_value,
                                alert.target_value or 0.0,
                                alert.alert_type.replace("_", " "),
                                triggered_time_str
                            ),
                            daemon=True
                        ).start()
                        
                    # Broadcast to active WebSocket connections
                    cls._broadcast_realtime_notification(alert.user_id, symbol, reason, notif)
                    
            except Exception as e:
                logger.error(f"Error checking alert #{alert.id} for {alert.stock_symbol}: {e}")
                db.rollback()
                
        return triggered_count

    @classmethod
    def _broadcast_realtime_notification(cls, user_id: int, symbol: str, message: str, notification: Notification):
        """Send notification directly through WebSocket if active."""
        try:
            from app.api.websocket import manager
            if manager and manager.loop:
                payload = {
                    "type": "notification",
                    "id": notification.id,
                    "user_id": user_id,
                    "title": notification.title,
                    "message": message,
                    "notification_type": notification.type,
                    "priority": notification.priority,
                    "is_read": False,
                    "timestamp": datetime.now(timezone.utc).isoformat()
                }
                asyncio.run_coroutine_threadsafe(
                    manager.broadcast_tick(symbol, payload),
                    manager.loop
                )
        except Exception as e:
            logger.debug(f"Could not broadcast realtime notification: {e}")
