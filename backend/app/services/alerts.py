import logging
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from app.models.models import Alert, AuditLog
from app.services.market_data import MarketDataService
from app.core.config import settings

logger = logging.getLogger(__name__)

class AlertsEngine:
    @classmethod
    def check_and_trigger_alerts(cls, db: Session) -> int:
        """Scan all active alerts and evaluate conditions. Returns count of triggered alerts."""
        active_alerts = db.query(Alert).filter(Alert.is_active == True).all()
        if not active_alerts:
            return 0
            
        triggered_count = 0
        
        # Group alerts by symbol to reduce API calls
        symbol_alerts = {}
        for alert in active_alerts:
            symbol_alerts.setdefault(alert.symbol, []).append(alert)
            
        for symbol, alerts in symbol_alerts.items():
            try:
                # Get current profile (latest price, daily change, etc.)
                profile = MarketDataService.get_stock_profile(symbol)
                current_price = profile["price"]
                pct_change = profile["pct"]
                
                # Fetch history for technical indicator indicators (needed for RSI, MACD, SMA, etc.)
                history_df = None
                
                for alert in alerts:
                    triggered = False
                    reason = ""
                    
                    if alert.alert_type == "PRICE":
                        if alert.condition_direction == "ABOVE" and current_price >= alert.condition_value:
                            triggered = True
                            reason = f"Price {current_price} crossed above target {alert.condition_value}"
                        elif alert.condition_direction == "BELOW" and current_price <= alert.condition_value:
                            triggered = True
                            reason = f"Price {current_price} fell below target {alert.condition_value}"
                            
                    elif alert.alert_type == "STOP_LOSS":
                        target_val = alert.condition_value or 0.0
                        if current_price <= target_val:
                            triggered = True
                            reason = f"Stop Loss: Price {current_price} fell below target {target_val}"

                    elif alert.alert_type == "PERCENTAGE_CHANGE":
                        direction = alert.condition_direction or "ABOVE"
                        target_pct = alert.condition_value or 0.0
                        if direction == "ABOVE" and pct_change >= target_pct:
                            triggered = True
                            reason = f"Daily change {pct_change}% crossed above target {target_pct}%"
                        elif direction == "BELOW" and pct_change <= target_pct:
                            triggered = True
                            reason = f"Daily change {pct_change}% fell below target {target_pct}%"
                            
                    else:
                        # Technical indicators require computing technical series
                        if history_df is None:
                            df_raw = MarketDataService.get_historical_data(symbol, period="1mo")
                            history_df = MarketDataService.calculate_technical_indicators(df_raw)
                            
                        if history_df and len(history_df) >= 2:
                            last_row = history_df[-1]
                            prev_row = history_df[-2]
                            
                            if alert.alert_type == "RSI":
                                rsi_val = float(last_row.get("RSI", 50))
                                target_rsi = alert.condition_value or 50.0
                                if alert.condition_direction == "ABOVE" and rsi_val >= target_rsi:
                                    triggered = True
                                    reason = f"RSI {rsi_val:.2f} crossed above threshold {target_rsi}"
                                elif alert.condition_direction == "BELOW" and rsi_val <= target_rsi:
                                    triggered = True
                                    reason = f"RSI {rsi_val:.2f} fell below threshold {target_rsi}"
                                    
                            elif alert.alert_type == "MACD":
                                macd_curr = float(last_row.get("MACD", 0))
                                signal_curr = float(last_row.get("MACD_Signal", 0))
                                macd_prev = float(prev_row.get("MACD", 0))
                                signal_prev = float(prev_row.get("MACD_Signal", 0))
                                
                                if alert.condition_direction == "BULLISH_CROSS" and macd_prev <= signal_prev and macd_curr > signal_curr:
                                    triggered = True
                                    reason = "MACD crossed above Signal line (Bullish)"
                                elif alert.condition_direction == "BEARISH_CROSS" and macd_prev >= signal_prev and macd_curr < signal_curr:
                                    triggered = True
                                    reason = "MACD crossed below Signal line (Bearish)"
                                    
                            elif alert.alert_type in ["GOLDEN_CROSS", "DEATH_CROSS"]:
                                sma50_curr = float(last_row.get("SMA_50", 0))
                                sma200_curr = float(last_row.get("EMA_200", 0))
                                sma50_prev = float(prev_row.get("SMA_50", 0))
                                sma200_prev = float(prev_row.get("EMA_200", 0))
                                
                                if alert.alert_type == "GOLDEN_CROSS" and sma50_prev <= sma200_prev and sma50_curr > sma200_curr:
                                    triggered = True
                                    reason = "Golden Cross occurred (50 SMA crossed above 200 SMA)"
                                elif alert.alert_type == "DEATH_CROSS" and sma50_prev >= sma200_prev and sma50_curr < sma200_curr:
                                    triggered = True
                                    reason = "Death Cross occurred (50 SMA crossed below 200 SMA)"
                                    
                            elif alert.alert_type == "EMA_CROSS":
                                ema50_curr = float(last_row.get("EMA_50", 0))
                                ema50_prev = float(prev_row.get("EMA_50", 0))
                                prev_close = float(prev_row.get("Close", 0))
                                if alert.condition_direction == "ABOVE" and prev_close <= ema50_prev and current_price > ema50_curr:
                                    triggered = True
                                    reason = f"EMA Cross: Price crossed above EMA 50 ({ema50_curr:.2f})"
                                elif alert.condition_direction == "BELOW" and prev_close >= ema50_prev and current_price < ema50_curr:
                                    triggered = True
                                    reason = f"EMA Cross: Price crossed below EMA 50 ({ema50_curr:.2f})"
                                    
                            elif alert.alert_type == "VOLUME_SPIKE":
                                volumes = [float(r.get("Volume", 0)) for r in history_df[:-1]]
                                avg_vol = sum(volumes) / len(volumes) if volumes else 1.0
                                curr_vol = float(last_row.get("Volume", 0))
                                multiplier = alert.condition_value or 2.0
                                if curr_vol >= avg_vol * multiplier:
                                    triggered = True
                                    reason = f"Volume Spike: Volume {curr_vol:.0f} exceeded {multiplier}x average ({avg_vol:.0f})"
                                    
                            elif alert.alert_type == "BREAKOUT":
                                res_curr = float(last_row.get("BB_High", 0))
                                res_prev = float(prev_row.get("BB_High", 0))
                                prev_close = float(prev_row.get("Close", 0))
                                sup_curr = float(last_row.get("BB_Low", 0))
                                sup_prev = float(prev_row.get("BB_Low", 0))
                                if alert.condition_direction == "ABOVE" and prev_close <= res_prev and current_price > res_curr:
                                    triggered = True
                                    reason = f"Bullish Breakout: Price crossed above Bollinger Band High ({res_curr:.2f})"
                                elif alert.condition_direction == "BELOW" and prev_close >= sup_prev and current_price < sup_curr:
                                    triggered = True
                                    reason = f"Bearish Breakdown: Price dropped below Bollinger Band Low ({sup_curr:.2f})"
                                    
                            elif alert.alert_type == "SUPPORT":
                                support_val = float(last_row.get("support", alert.condition_value or 0))
                                if support_val > 0 and abs(current_price - support_val) / support_val <= 0.015:
                                    triggered = True
                                    reason = f"Support Reach: Price is within 1.5% of support level ({support_val:.2f})"
                                    
                            elif alert.alert_type == "RESISTANCE":
                                resist_val = float(last_row.get("resistance", alert.condition_value or 0))
                                if resist_val > 0 and abs(current_price - resist_val) / resist_val <= 0.015:
                                    triggered = True
                                    reason = f"Resistance Reach: Price is within 1.5% of resistance level ({resist_val:.2f})"
                     
                    if triggered:
                        alert.is_active = False
                        alert.triggered_at = datetime.now(timezone.utc)
                        alert.last_checked_value = current_price
                        db.add(alert)
                        
                        # Add audit log / notification log
                        log_entry = AuditLog(
                            user_id=alert.user_id,
                            action="ALERT_TRIGGERED",
                            details=f"Alert #{alert.id} triggered on {symbol}: {reason}"
                        )
                        db.add(log_entry)
                        triggered_count += 1
                        
                        # In production: Trigger mail via SMTP/SendGrid or push notification
                        cls._send_notification(alert.user_id, symbol, reason)
                        
                db.commit()
            except Exception as e:
                logger.error(f"Error checking alerts for symbol {symbol}: {e}")
                db.rollback()
                
        return triggered_count

    @staticmethod
    def _send_notification(user_id: int, symbol: str, message: str):
        logger.info(f"Alert triggered for User {user_id} on {symbol}: {message}")
        
        # 1. Send Email via SMTP if configured
        if settings.SMTP_USER and settings.SMTP_PASSWORD:
            import smtplib
            from email.mime.text import MIMEText
            try:
                from app.core.database import SessionLocal
                from app.models.models import User
                db = SessionLocal()
                user = db.query(User).filter(User.id == user_id).first()
                db.close()
                
                if user and user.email:
                    msg = MIMEText(f"Hello,\n\nYour stock alert for {symbol} has been triggered:\n{message}\n\nDisclaimer: This is for educational and analytical purposes only.")
                    msg["Subject"] = f"Stock Alert Triggered: {symbol}"
                    msg["From"] = settings.EMAILS_FROM_EMAIL
                    msg["To"] = user.email
                    
                    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
                        server.starttls()
                        server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                        server.send_message(msg)
                        logger.info(f"Alert email successfully sent to {user.email}")
            except Exception as email_err:
                logger.error(f"Failed to send email alert: {email_err}")
                
        # 2. Redis Pub/Sub Broadcast for real-time WebSocket delivery
        try:
            import redis
            import json
            r = redis.from_url(settings.REDIS_URL)
            alert_payload = {
                "type": "alert",
                "user_id": user_id,
                "symbol": symbol,
                "message": message,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            r.publish("alerts:triggered", json.dumps(alert_payload))
        except Exception as redis_err:
            logger.debug(f"Could not publish alert to Redis: {redis_err}")
