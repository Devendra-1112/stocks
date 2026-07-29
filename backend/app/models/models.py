from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text, JSON, Index
from sqlalchemy.orm import relationship
from datetime import datetime, timezone
from app.core.database import Base

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    full_name = Column(String, nullable=True)
    avatar_url = Column(String, nullable=True)
    role = Column(String, default="user") # user, admin
    is_active = Column(Boolean, default=True)
    
    # User Profile Preferences (stored as JSON for flexible preferences config)
    preferences = Column(JSON, default=lambda: {
        "theme": "dark",
        "preferred_currency": "INR",
        "preferred_market": "IN",
        "timezone": "IST",
        "notify_email": True,
        "notify_push": False
    })
    
    watchlists = relationship("Watchlist", back_populates="owner", cascade="all, delete-orphan")
    holdings = relationship("PortfolioHolding", back_populates="owner", cascade="all, delete-orphan")
    alerts = relationship("Alert", back_populates="owner", cascade="all, delete-orphan")
    news_bookmarks = relationship("NewsBookmark", back_populates="owner", cascade="all, delete-orphan")
    backtests = relationship("BacktestReport", back_populates="owner", cascade="all, delete-orphan")
    chat_sessions = relationship("ChatSession", back_populates="owner", cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="owner", cascade="all, delete-orphan")

class Watchlist(Base):
    __tablename__ = "watchlists"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    symbols = Column(Text, default="") # Comma-separated symbols (e.g. "AAPL,MSFT,GOOGL")
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    
    owner = relationship("User", back_populates="watchlists")

class PortfolioHolding(Base):
    __tablename__ = "portfolio_holdings"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    symbol = Column(String, index=True, nullable=False)
    quantity = Column(Float, nullable=False)
    buy_price = Column(Float, nullable=False)
    purchase_date = Column(DateTime, default=datetime.utcnow)
    current_price = Column(Float, nullable=True)
    
    owner = relationship("User", back_populates="holdings")

class Alert(Base):
    __tablename__ = "alerts"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    stock_symbol = Column(String, index=True, nullable=False)
    alert_type = Column(String, nullable=False)
    condition = Column(String, nullable=True) # e.g. "ABOVE", "BELOW", "CROSSOVER"
    target_value = Column(Float, nullable=True)
    is_active = Column(Boolean, default=True)
    is_triggered = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    triggered_at = Column(DateTime, nullable=True)
    
    owner = relationship("User", back_populates="alerts")

class Notification(Base):
    __tablename__ = "notifications"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    title = Column(String, nullable=False)
    message = Column(Text, nullable=False)
    type = Column(String, nullable=False) # e.g. SECURITY, STOCK_ALERT, PORTFOLIO, MARKET, AI
    priority = Column(String, default="medium") # low, medium, high
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    
    owner = relationship("User", back_populates="notifications")

class NewsBookmark(Base):
    __tablename__ = "news_bookmarks"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    title = Column(String, nullable=False)
    url = Column(String, nullable=False)
    source = Column(String, nullable=True)
    published_at = Column(DateTime, nullable=True)
    summary = Column(Text, nullable=True)
    sentiment = Column(String, nullable=True) # POSITIVE, NEUTRAL, NEGATIVE
    
    owner = relationship("User", back_populates="news_bookmarks")

class BacktestReport(Base):
    __tablename__ = "backtest_reports"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    symbol = Column(String, nullable=False)
    strategy = Column(String, nullable=False) # e.g. "RSI", "Golden Cross", "EMA Crossover"
    start_date = Column(String, nullable=False)
    end_date = Column(String, nullable=False)
    profit_loss_pct = Column(Float, nullable=False)
    win_rate = Column(Float, nullable=False)
    max_drawdown = Column(Float, nullable=False)
    sharpe_ratio = Column(Float, nullable=False)
    equity_curve = Column(JSON, nullable=False) # list of coordinates for plotting
    trade_history = Column(JSON, nullable=False) # list of trade dictionaries
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    
    owner = relationship("User", back_populates="backtests")

class AuditLog(Base):
    __tablename__ = "audit_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=True)
    action = Column(String, nullable=False)
    ip_address = Column(String, nullable=True)
    details = Column(Text, nullable=True)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc))

class ChatSession(Base):
    __tablename__ = "chat_sessions"
    
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    portfolio_id = Column(Integer, nullable=True)
    watchlist_id = Column(Integer, nullable=True)
    stock_symbol = Column(String, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    owner = relationship("User", back_populates="chat_sessions")
    messages = relationship("ChatMessage", back_populates="session", cascade="all, delete-orphan")

class ChatMessage(Base):
    __tablename__ = "chat_messages"
    
    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("chat_sessions.id", ondelete="CASCADE"), nullable=False)
    role = Column(String, nullable=False) # user, model
    content = Column(Text, nullable=False)
    sources = Column(JSON, nullable=True)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    market_snapshot = Column(JSON, nullable=True)
    
    session = relationship("ChatSession", back_populates="messages")

class InstrumentMaster(Base):
    __tablename__ = "instrument_master"
    
    id = Column(Integer, primary_key=True, index=True)
    instrument_token = Column(Integer, unique=True, index=True, nullable=False)
    exchange_token = Column(Integer, nullable=True)
    tradingsymbol = Column(String, index=True, nullable=False)
    name = Column(String, index=True, nullable=True)
    expiry = Column(String, nullable=True)
    strike = Column(Float, nullable=True)
    tick_size = Column(Float, nullable=True)
    lot_size = Column(Integer, nullable=True)
    instrument_type = Column(String, nullable=True)
    segment = Column(String, index=True, nullable=True)
    exchange = Column(String, index=True, nullable=False)

class KiteSession(Base):
    __tablename__ = "kite_sessions"
    
    id = Column(Integer, primary_key=True, index=True)
    access_token = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

class Stock(Base):
    __tablename__ = "stocks"
    
    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String, unique=True, index=True, nullable=False)
    company_name = Column(String, index=True, nullable=True)
    sector = Column(String, index=True, nullable=True)
    industry = Column(String, index=True, nullable=True)
    exchange = Column(String, default="NSE", index=True)
    isin = Column(String, nullable=True)
    market_cap = Column(Float, default=0.0)
    pe_ratio = Column(Float, default=0.0)
    high_52week = Column(Float, default=0.0)
    low_52week = Column(Float, default=0.0)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

class LiveQuote(Base):
    __tablename__ = "live_quotes"
    
    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String, unique=True, index=True, nullable=False)
    ltp = Column(Float, default=0.0)
    open = Column(Float, default=0.0)
    high = Column(Float, default=0.0)
    low = Column(Float, default=0.0)
    close = Column(Float, default=0.0)
    prev_close = Column(Float, default=0.0)
    volume = Column(Float, default=0.0)
    change = Column(Float, default=0.0)
    change_percent = Column(Float, default=0.0)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

class HistoricalPrice(Base):
    __tablename__ = "historical_prices"
    
    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String, index=True, nullable=False)
    date = Column(String, index=True, nullable=False)
    period = Column(String, default="1mo", index=True)
    interval = Column(String, default="1d", index=True)
    open = Column(Float, nullable=False)
    high = Column(Float, nullable=False)
    low = Column(Float, nullable=False)
    close = Column(Float, nullable=False)
    volume = Column(Float, default=0.0)
    
    __table_args__ = (
        Index("idx_hist_sym_period_int_date", "symbol", "period", "interval", "date"),
    )

class TechnicalIndicator(Base):
    __tablename__ = "technical_indicators"
    
    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String, unique=True, index=True, nullable=False)
    EMA20 = Column(Float, default=0.0)
    EMA50 = Column(Float, default=0.0)
    EMA200 = Column(Float, default=0.0)
    SMA20 = Column(Float, default=0.0)
    SMA50 = Column(Float, default=0.0)
    RSI = Column(Float, default=50.0)
    MACD = Column(Float, default=0.0)
    Signal = Column(Float, default=0.0)
    ATR = Column(Float, default=0.0)
    VWAP = Column(Float, default=0.0)
    Bollinger_Upper = Column(Float, default=0.0)
    Bollinger_Lower = Column(Float, default=0.0)
    Supertrend = Column(Float, default=0.0)
    Trend_Score = Column(Float, default=50.0)
    support = Column(Float, default=0.0)
    resistance = Column(Float, default=0.0)
    trend_strength = Column(String, default="NEUTRAL")
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

class MarketIndex(Base):
    __tablename__ = "market_indices"
    
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, unique=True, index=True, nullable=False)
    symbol = Column(String, index=True, nullable=False)
    price = Column(Float, default=0.0)
    change = Column(Float, default=0.0)
    change_percent = Column(Float, default=0.0)
    open = Column(Float, default=0.0)
    high = Column(Float, default=0.0)
    low = Column(Float, default=0.0)
    prev_close = Column(Float, default=0.0)
    market_status = Column(String, default="OPEN")
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

class NewsArticle(Base):
    __tablename__ = "news_articles"
    
    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String, index=True, nullable=True)
    headline = Column(String, nullable=False)
    summary = Column(Text, nullable=True)
    source = Column(String, nullable=True)
    url = Column(String, unique=True, index=True, nullable=False)
    sentiment = Column(String, default="NEUTRAL")
    sentiment_score = Column(Float, default=0.0)
    impact = Column(String, default="LOW")
    category = Column(String, default="markets", index=True)
    published_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

class EconomicCalendar(Base):
    __tablename__ = "economic_calendar"
    
    id = Column(Integer, primary_key=True, index=True)
    event = Column(String, nullable=False)
    country = Column(String, default="IN", index=True)
    impact = Column(String, default="MEDIUM")
    date = Column(DateTime, index=True, nullable=False)
    previous = Column(String, nullable=True)
    estimate = Column(String, nullable=True)
    actual = Column(String, nullable=True)

class UserChartDrawing(Base):
    __tablename__ = "user_chart_drawings"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    symbol = Column(String, index=True, nullable=False)
    layout_name = Column(String, default="default", index=True)
    drawings_json = Column(Text, default="[]")
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

class UserChartPreference(Base):
    __tablename__ = "user_chart_preferences"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, index=True, nullable=False)
    theme = Column(String, default="dark")
    grid_enabled = Column(Boolean, default=True)
    crosshair_mode = Column(String, default="normal")
    scale_type = Column(String, default="regular") # regular, log, percentage
    layout_grid = Column(String, default="1x1") # 1x1, 1x2, 2x2, 4x2
    active_chart_type = Column(String, default="candlestick") # candlestick, line, area, baseline, heikin_ashi, hollow, bars
    active_interval = Column(String, default="1d") # 1m, 3m, 5m, 15m, 30m, 1h, 4h, 1d, 1wk, 1mo
    indicators_config = Column(Text, default="{}") # JSON parameters & colors
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

class CorporateAction(Base):
    __tablename__ = "corporate_actions"
    
    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String, index=True, nullable=False)
    action_type = Column(String, index=True, nullable=False) # DIVIDEND, SPLIT, BONUS, RIGHTS, BOARD_MEETING, EARNINGS
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    amount_or_ratio = Column(String, nullable=True)
    ex_date = Column(String, index=True, nullable=True)
    record_date = Column(String, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

class MarketDepth(Base):
    __tablename__ = "market_depth"
    
    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String, unique=True, index=True, nullable=False)
    bids_json = Column(Text, default="[]") # Top 5 Buyers [{price, qty, orders}]
    asks_json = Column(Text, default="[]") # Top 5 Sellers [{price, qty, orders}]
    total_buy_qty = Column(Float, default=0.0)
    total_sell_qty = Column(Float, default=0.0)
    upper_circuit = Column(Float, default=0.0)
    lower_circuit = Column(Float, default=0.0)
    delivery_pct = Column(Float, default=0.0)
    turnover_cr = Column(Float, default=0.0)
    avg_price = Column(Float, default=0.0)
    trades_count = Column(Integer, default=0)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))



