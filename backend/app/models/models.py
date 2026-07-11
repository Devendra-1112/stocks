from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text, JSON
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
    symbol = Column(String, index=True, nullable=False)
    alert_type = Column(String, nullable=False) # PRICE, PERCENTAGE_CHANGE, RSI, MACD, GOLDEN_CROSS, DEATH_CROSS
    condition_value = Column(Float, nullable=True) # e.g. target price, RSI threshold
    condition_direction = Column(String, nullable=True) # ABOVE, BELOW, CROSSES
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    triggered_at = Column(DateTime, nullable=True)
    last_checked_value = Column(Float, nullable=True)
    
    owner = relationship("User", back_populates="alerts")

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

