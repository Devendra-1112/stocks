from pydantic import BaseModel, EmailStr, Field
from typing import List, Optional, Dict, Any
from datetime import datetime

# --- Preferences ---
class UserPreferences(BaseModel):
    theme: str = "dark"
    preferred_currency: str = "INR"
    preferred_market: str = "IN"
    timezone: str = "IST"
    notify_email: bool = True
    notify_push: bool = False

# --- User Schemas ---
class UserBase(BaseModel):
    email: EmailStr
    full_name: Optional[str] = None
    avatar_url: Optional[str] = None

class UserCreate(UserBase):
    password: str

class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    full_name: Optional[str] = None
    password: Optional[str] = None
    preferences: Optional[UserPreferences] = None

class UserOut(UserBase):
    id: int
    role: str
    is_active: bool
    preferences: UserPreferences

    class Config:
        from_attributes = True

# --- Token Schemas ---
class Token(BaseModel):
    access_token: str
    token_type: str
    user: UserOut

class TokenData(BaseModel):
    email: Optional[str] = None

# --- Watchlist Schemas ---
class WatchlistBase(BaseModel):
    name: str
    symbols: Optional[str] = ""

class WatchlistCreate(WatchlistBase):
    pass

class WatchlistUpdate(BaseModel):
    name: Optional[str] = None
    symbols: Optional[str] = None

class WatchlistOut(WatchlistBase):
    id: int
    user_id: int

    class Config:
        from_attributes = True

# --- Portfolio Schemas ---
class HoldingBase(BaseModel):
    symbol: str
    quantity: float
    buy_price: float
    purchase_date: Optional[datetime] = None

class HoldingCreate(HoldingBase):
    pass

class HoldingUpdate(BaseModel):
    quantity: Optional[float] = None
    buy_price: Optional[float] = None
    purchase_date: Optional[datetime] = None

class HoldingOut(HoldingBase):
    id: int
    user_id: int
    current_price: Optional[float] = None
    current_value: Optional[float] = None
    cost_basis: Optional[float] = None
    gain_loss: Optional[float] = None
    gain_loss_percent: Optional[float] = None
    sector: Optional[str] = None
    industry: Optional[str] = None

    class Config:
        from_attributes = True

class PortfolioSummaryOut(BaseModel):
    total_investment: float
    current_value: float
    total_gain_loss: float
    total_gain_loss_percent: float

class PortfolioSummary(BaseModel):
    holdings: List[HoldingOut]
    total_investment: float
    total_current_value: float
    total_profit_loss: float
    total_profit_loss_pct: float
    today_profit_loss: float
    today_profit_loss_pct: float
    sector_allocation: Dict[str, float]
    asset_allocation: Dict[str, float]

# --- Alert Schemas ---
class AlertBase(BaseModel):
    stock_symbol: str
    alert_type: str
    condition: Optional[str] = None
    target_value: Optional[float] = None

class AlertCreate(AlertBase):
    pass

class AlertOut(AlertBase):
    id: int
    user_id: int
    is_active: bool
    is_triggered: bool
    created_at: datetime
    triggered_at: Optional[datetime] = None

    class Config:
        from_attributes = True

# --- Notification Schemas ---
class NotificationOut(BaseModel):
    id: int
    user_id: int
    title: str
    message: str
    type: str # SECURITY, STOCK_ALERT, PORTFOLIO, MARKET, AI
    priority: str
    is_read: bool
    created_at: datetime

    class Config:
        from_attributes = True

class NotificationUpdate(BaseModel):
    is_read: Optional[bool] = None

# --- Password Reset Schemas ---
class ForgotPasswordRequest(BaseModel):
    email: EmailStr

class ResetPasswordRequest(BaseModel):
    email: EmailStr
    code: str
    new_password: str

# --- News Bookmarks ---
class NewsBookmarkBase(BaseModel):
    title: str
    url: str
    source: Optional[str] = None
    published_at: Optional[datetime] = None
    summary: Optional[str] = None
    sentiment: Optional[str] = None

class NewsBookmarkCreate(NewsBookmarkBase):
    pass

class NewsBookmarkOut(NewsBookmarkBase):
    id: int
    user_id: int

    class Config:
        from_attributes = True

# --- Backtest Schemas ---
class BacktestRequest(BaseModel):
    symbol: str
    strategy: str # RSI, Golden Cross, EMA Crossover
    start_date: str # YYYY-MM-DD
    end_date: str # YYYY-MM-DD
    short_window: Optional[int] = 12
    long_window: Optional[int] = 26
    rsi_lower: Optional[int] = 30
    rsi_upper: Optional[int] = 70

class BacktestReportOut(BaseModel):
    id: Optional[int] = None
    symbol: str
    strategy: str
    start_date: str
    end_date: str
    profit_loss_pct: float
    win_rate: float
    max_drawdown: float
    sharpe_ratio: float
    equity_curve: List[Dict[str, Any]]
    trade_history: List[Dict[str, Any]]
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True

# --- Audit Logs ---
class AuditLogOut(BaseModel):
    id: int
    user_id: Optional[int] = None
    action: str
    details: Optional[str] = None
    timestamp: datetime

    class Config:
        from_attributes = True

# --- Stock Details ---
class StockDetails(BaseModel):
    symbol: str
    name: str
    price: float
    change: float
    change_percent: float
    volume: float
    market_cap: float
    pe_ratio: Optional[float] = None
    high_52week: Optional[float] = None
    low_52week: Optional[float] = None
    sector: Optional[str] = None
    industry: Optional[str] = None
    historical_chart: Optional[List[Dict[str, Any]]] = None

# --- Chat Schemas ---
class ChatMessageBase(BaseModel):
    role: str
    content: str
    sources: Optional[Dict[str, Any]] = None
    market_snapshot: Optional[Dict[str, Any]] = None

class ChatMessageCreate(ChatMessageBase):
    pass

class ChatMessageOut(ChatMessageBase):
    id: int
    session_id: int
    timestamp: datetime

    class Config:
        from_attributes = True

class ChatSessionBase(BaseModel):
    title: str
    portfolio_id: Optional[int] = None
    watchlist_id: Optional[int] = None
    stock_symbol: Optional[str] = None

class ChatSessionCreate(ChatSessionBase):
    pass

class ChatSessionUpdate(BaseModel):
    title: Optional[str] = None
    portfolio_id: Optional[int] = None
    watchlist_id: Optional[int] = None
    stock_symbol: Optional[str] = None

class ChatSessionOut(ChatSessionBase):
    id: int
    user_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class ChatRequest(BaseModel):
    prompt: str
    session_id: Optional[int] = None
    file_content: Optional[str] = None
    file_name: Optional[str] = None
