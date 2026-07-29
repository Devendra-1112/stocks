import logging
import time
import requests
import threading
from datetime import datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from fastapi import APIRouter, Depends, Query, HTTPException, status
from typing import List, Dict, Any, Optional
from app.api.deps import get_current_active_user
from app.services.market_data import MarketDataService, get_active_provider
from app.services.market_data_providers import INDIAN_STOCK_PROFILES
from app.schemas.schemas import StockDetails
from app.models.models import InstrumentMaster, LiveQuote, Stock, HistoricalPrice, TechnicalIndicator, MarketIndex
from app.core.database import get_db, SessionLocal
from sqlalchemy.orm import Session


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/stocks", tags=["stocks"])

def validate_symbol(symbol: str):
    if not MarketDataService.is_indian_symbol(symbol):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This platform currently supports only NSE and BSE listed companies."
        )

@router.get("/market/indices")
def get_market_indices(db: Session = Depends(get_db)):
    """Retrieve top Indian market indices prices and percent changes from local database."""
    indices_mapping = {
        "NIFTY 50": "^NSEI",
        "SENSEX": "^BSESN",
        "NIFTY BANK": "^NSEBANK",
        "NIFTY IT": "^CNXIT",
        "India VIX": "^INDIAVIX"
    }
    
    indices = {}
    
    # Query DB MarketIndex table
    db_indices = db.query(MarketIndex).all()
    db_map = {idx.name: idx for idx in db_indices}
    
    for name, sym in indices_mapping.items():
        db_item = db_map.get(name)
        if db_item and db_item.price > 0:
            indices[name] = {
                "price": round(db_item.price, 2),
                "change": round(db_item.change, 2),
                "pct": round(db_item.change_percent, 2)
            }
        else:
            try:
                profile = MarketDataService.get_stock_profile(sym)
                indices[name] = {
                    "price": profile["price"],
                    "change": profile["change"],
                    "pct": profile["pct"]
                }
            except Exception:
                indices[name] = {"price": 0.0, "change": 0.0, "pct": 0.0}
            
    return indices

@router.get("/market/movers")
def get_market_movers(db: Session = Depends(get_db)):
    """Retrieve trending, gainers, losers, active, circuit hits, 52w highs/lows from local database."""
    # Query live quotes directly from local DB
    quotes = db.query(LiveQuote).filter(LiveQuote.ltp > 0).all()
    stocks = db.query(Stock).all()
    stock_map = {st.symbol: st for st in stocks}
    
    valid_prices = []
    for q in quotes:
        st = stock_map.get(q.symbol)
        prof_meta = INDIAN_STOCK_PROFILES.get(q.symbol, {})
        valid_prices.append({
            "symbol": q.symbol,
            "name": (st.company_name if st else None) or prof_meta.get("name") or q.symbol,
            "price": q.ltp,
            "change": q.change,
            "pct": q.change_percent,
            "volume": q.volume,
            "market_cap": (st.market_cap if st else None) or prof_meta.get("mcap") or 0.0,
            "pe": (st.pe_ratio if st else None) or prof_meta.get("pe") or 0.0,
            "high52": (st.high_52week if st else None) or prof_meta.get("high52") or q.ltp,
            "low52": (st.low_52week if st else None) or prof_meta.get("low52") or q.ltp,
            "sector": (st.sector if st else None) or prof_meta.get("sector") or "Diversified",
            "industry": (st.industry if st else None) or prof_meta.get("industry") or "Indian Equities"
        })
        
    if not valid_prices:
        # Fallback if DB quotes are not populated yet
        tickers = list(INDIAN_STOCK_PROFILES.keys())
        valid_prices = [p for p in MarketDataService.get_live_prices(tickers) if p["price"] > 0]
        
    if not valid_prices:
        return {
            "trending": [], "gainers": [], "losers": [], "active": [],
            "upper_circuits": [], "lower_circuits": [], "highs_52w": [], "lows_52w": [],
            "market_breadth": {"advances": 0, "declines": 0, "ratio": 0.0},
            "sector_performance": {}
        }

    sorted_by_pct = sorted(valid_prices, key=lambda x: x["pct"], reverse=True)
    
    gainers = sorted_by_pct[:3]
    losers = sorted_by_pct[-3:][::-1]
    active = sorted(valid_prices, key=lambda x: x["volume"], reverse=True)[:3]
    trending = sorted_by_pct[len(sorted_by_pct)//3 : len(sorted_by_pct)//3 + 3]
    
    upper_circuits = [p for p in sorted_by_pct if p["pct"] >= 4.5][:2]
    lower_circuits = [p for p in sorted_by_pct if p["pct"] <= -4.5][:2]
    highs_52w = [p for p in valid_prices if p["price"] >= p["high52"] * 0.98][:2]
    lows_52w = [p for p in valid_prices if p["price"] <= p["low52"] * 1.02][:2]

    advances = sum(1 for p in valid_prices if p["pct"] > 0)
    declines = sum(1 for p in valid_prices if p["pct"] < 0)
    market_breadth = {
        "advances": advances,
        "declines": declines,
        "ratio": round(advances / (declines + 1e-9), 2)
    }

    sector_pcts = {}
    for p in valid_prices:
        sec = p.get("sector")
        if sec:
            sector_pcts.setdefault(sec, []).append(p["pct"])
            
    sector_performance = {
        sec: round(float(np.mean(pcts)), 2) 
        for sec, pcts in sector_pcts.items() if pcts
    }
    
    return {
        "trending": trending,
        "gainers": gainers,
        "losers": losers,
        "active": active,
        "upper_circuits": upper_circuits,
        "lower_circuits": lower_circuits,
        "highs_52w": highs_52w,
        "lows_52w": lows_52w,
        "market_breadth": market_breadth,
        "sector_performance": sector_performance
    }

@router.get("")
def get_all_stocks(
    search: Optional[str] = Query(None),
    sector: Optional[str] = Query(None),
    industry: Optional[str] = Query(None),
    price_min: Optional[float] = Query(None),
    price_max: Optional[float] = Query(None),
    market_cap_min: Optional[float] = Query(None),
    market_cap_max: Optional[float] = Query(None),
    sort_by: Optional[str] = Query("name"), # name, symbol, price, pct, market_cap, volume
    sort_order: Optional[str] = Query("asc"), # asc, desc
    page: int = Query(1, ge=1),
    limit: int = Query(12, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """Fetch all available Indian stocks strictly from local database with offline support."""
    db_stocks = db.query(Stock).all()
    db_quotes = db.query(LiveQuote).all()
    quote_map = {q.symbol: q for q in db_quotes}
    
    combined_list = []
    
    if db_stocks:
        for st in db_stocks:
            sym = st.symbol
            q = quote_map.get(sym)
            
            # Search Filter
            if search:
                s_clean = search.upper().strip()
                if s_clean not in sym and s_clean not in (st.company_name or "").upper():
                    continue
                    
            # Sector / Industry Filter
            if sector and (st.sector or "").lower() != sector.lower():
                continue
            if industry and (st.industry or "").lower() != industry.lower():
                continue
                
            price = q.ltp if q else 0.0
            pct = q.change_percent if q else 0.0
            change = q.change if q else 0.0
            volume = q.volume if q else 0.0
            mcap = st.market_cap or 0.0
            
            if price_min is not None and price < price_min: continue
            if price_max is not None and price > price_max: continue
            if market_cap_min is not None and mcap < market_cap_min: continue
            if market_cap_max is not None and mcap > market_cap_max: continue
            
            combined_list.append({
                "symbol": sym,
                "name": st.company_name or sym,
                "sector": st.sector or "Diversified",
                "industry": st.industry or "Indian Equities",
                "price": round(price, 2),
                "pct": round(pct, 2),
                "change": round(change, 2),
                "volume": int(volume),
                "market_cap": mcap
            })
            
    # Fallback if DB not fully synced yet
    if not combined_list:
        tickers = list(INDIAN_STOCK_PROFILES.keys())
        prices = MarketDataService.get_live_prices(tickers)
        for p in prices:
            sym = p["symbol"]
            if search:
                s_clean = search.upper().strip()
                if s_clean not in sym and s_clean not in p.get("name", "").upper():
                    continue
            if sector and p.get("sector", "").lower() != sector.lower(): continue
            if industry and p.get("industry", "").lower() != industry.lower(): continue
            
            combined_list.append({
                "symbol": sym,
                "name": p.get("name") or sym,
                "sector": p.get("sector", "Diversified"),
                "industry": p.get("industry", "Indian Equities"),
                "price": p.get("price", 0.0),
                "pct": p.get("pct", 0.0),
                "change": p.get("change", 0.0),
                "volume": p.get("volume", 0),
                "market_cap": p.get("market_cap", 0)
            })

    reverse_sort = (sort_order.lower() == "desc")
    
    def sort_key_fn(x):
        if sort_by == "symbol": return x["symbol"]
        elif sort_by == "price": return x["price"]
        elif sort_by == "pct": return x["pct"]
        elif sort_by == "volume": return x["volume"]
        elif sort_by == "market_cap": return x["market_cap"]
        else: return x["name"]

    combined_list = sorted(combined_list, key=sort_key_fn, reverse=reverse_sort)

    total = len(combined_list)
    start_idx = (page - 1) * limit
    end_idx = start_idx + limit
    paginated_list = combined_list[start_idx:end_idx]

    return {
        "total": total,
        "page": page,
        "limit": limit,
        "stocks": paginated_list,
        "offline_supported": True
    }

@router.get("/{symbol}", response_model=StockDetails)
def get_stock_detail(
    symbol: str, 
    db: Session = Depends(get_db), 
    current_user = Depends(get_current_active_user)
):
    validate_symbol(symbol)
    sym_clean = symbol.upper().replace(".NS", "").replace(".BO", "")
    
    # 1. Fetch DB Stock & LiveQuote
    st_row = db.query(Stock).filter(Stock.symbol == sym_clean).first()
    q_row = db.query(LiveQuote).filter(LiveQuote.symbol == sym_clean).first()
    
    profile = MarketDataService.get_stock_profile(symbol)
    
    if q_row and q_row.ltp > 0:
        profile["price"] = q_row.ltp
        profile["change"] = q_row.change
        profile["pct"] = q_row.change_percent
        profile["vol"] = q_row.volume
    if st_row:
        if st_row.company_name: profile["name"] = st_row.company_name
        if st_row.sector: profile["sector"] = st_row.sector
        if st_row.industry: profile["industry"] = st_row.industry
        if st_row.market_cap: profile["mcap"] = st_row.market_cap
        if st_row.pe_ratio: profile["pe"] = st_row.pe_ratio
        if st_row.high_52week: profile["high52"] = st_row.high_52week
        if st_row.low_52week: profile["low52"] = st_row.low_52week
        
    df = MarketDataService.get_historical_data(symbol, period="1mo", interval="1d")
    df = MarketDataService.calculate_technical_indicators(df)
    
    chart_data = []
    for row in df:
        chart_data.append({
            "time": row["Date"],
            "open": float(row["Open"]),
            "high": float(row["High"]),
            "low": float(row["Low"]),
            "close": float(row["Close"]),
            "volume": float(row["Volume"]),
            "rsi": float(row.get("RSI", 50)),
            "macd": float(row.get("MACD", 0)),
            "ema50": float(row.get("EMA_50", row["Close"])),
            "ema200": float(row.get("EMA_200", row["Close"])),
            "bb_high": float(row.get("BB_High", row["Close"])),
            "bb_low": float(row.get("BB_Low", row["Close"])),
            "vwap": float(row.get("VWAP", row["Close"])),
            "supertrend": float(row.get("Supertrend", row["Close"]))
        })
        
    return {
        "symbol": sym_clean,
        "name": profile["name"],
        "price": profile["price"],
        "change": profile["change"],
        "change_percent": profile["pct"],
        "volume": profile["vol"],
        "market_cap": profile["mcap"],
        "pe_ratio": profile["pe"],
        "high_52week": profile["high52"],
        "low_52week": profile["low52"],
        "sector": profile["sector"],
        "industry": profile["industry"],
        "historical_chart": chart_data
    }

@router.get("/{symbol}/chart")
def get_stock_chart(
    symbol: str, 
    period: str = Query("1mo", description="1d, 5d, 1mo, 3mo, 1y, max"),
    interval: str = Query("1d", description="1m, 5m, 15m, 30m, 1h, 1d, 1wk"),
    current_user = Depends(get_current_active_user)
):
    validate_symbol(symbol)
    
    df = MarketDataService.get_historical_data(symbol, period=period, interval=interval)
    df = MarketDataService.calculate_technical_indicators(df)
    
    chart_data = []
    for row in df:
        chart_data.append({
            "time": row["Date"],
            "open": float(row["Open"]),
            "high": float(row["High"]),
            "low": float(row["Low"]),
            "close": float(row["Close"]),
            "volume": float(row["Volume"]),
            "rsi": float(row.get("RSI", 50)),
            "macd": float(row.get("MACD", 0)),
            "macd_signal": float(row.get("MACD_Signal", 0)),
            "ema50": float(row.get("EMA_50", row["Close"])),
            "ema200": float(row.get("EMA_200", row["Close"])),
            "bb_high": float(row.get("BB_High", row["Close"])),
            "bb_low": float(row.get("BB_Low", row["Close"])),
            "vwap": float(row.get("VWAP", row["Close"])),
            "supertrend": float(row.get("Supertrend", row["Close"]))
        })
        
    return chart_data


# --- LIVE INDIAN DASHBOARD PHASE 1 ---

DASHBOARD_CACHE = None
DASHBOARD_CACHE_TIME = 0.0
DASHBOARD_CACHE_LOCK = threading.Lock()

def get_indian_market_status() -> str:
    ist_tz = timezone(timedelta(hours=5, minutes=30))
    now_ist = datetime.now(ist_tz)
    # Mon (0) to Fri (4)
    if now_ist.weekday() >= 5:
        return "CLOSED"
    start_time = now_ist.replace(hour=9, minute=15, second=0, microsecond=0)
    end_time = now_ist.replace(hour=15, minute=30, second=0, microsecond=0)
    if start_time <= now_ist <= end_time:
        return "OPEN"
    return "CLOSED"

# Curated lists
INDICES_MAP = {
    "NIFTY 50": "^NSEI",
    "SENSEX": "^BSESN",
    "NIFTY BANK": "^NSEBANK",
    "NIFTY IT": "^CNXIT",
    "NIFTY MIDCAP": "NIFTY_MIDCAP_100.NS",
    "INDIA VIX": "^INDIAVIX"
}

STOCKS_MAP = {
    "RELIANCE": "Reliance Industries",
    "TCS": "TCS",
    "INFY": "Infosys",
    "HDFCBANK": "HDFC Bank",
    "ICICIBANK": "ICICI Bank",
    "SBIN": "State Bank of India",
    "ITC": "ITC",
    "LT": "Larsen & Toubro",
    "BHARTIARTL": "Bharti Airtel",
    "AXISBANK": "Axis Bank",
    "KOTAKBANK": "Kotak Mahindra Bank",
    "HINDUNILVR": "Hindustan Unilever",
    "SUNPHARMA": "Sun Pharma",
    "M&M": "Mahindra & Mahindra",
    "MARUTI": "Maruti Suzuki",
    "TMPV": "Tata Motors",
    "ADANIENT": "Adani Enterprises",
    "NTPC": "NTPC",
    "POWERGRID": "Power Grid",
    "WIPRO": "Wipro"
}

def fetch_detailed_quote(symbol: str, is_index: bool = False) -> Dict[str, Any]:
    query_sym = symbol if ("." in symbol or "^" in symbol) else f"{symbol}.NS"
    headers = {"User-Agent": "Mozilla/5.0"}
    provider = get_active_provider()
    
    try:
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{query_sym}?interval=1d&range=1d"
        resp = requests.get(url, headers=headers, timeout=6)
        if hasattr(provider, "last_response_code"):
            provider.last_response_code = resp.status_code
            
        if resp.status_code == 200:
            res_data = resp.json()["chart"]["result"][0]
            meta = res_data["meta"]
            indicators = res_data.get("indicators", {}).get("quote", [{}])[0]
            
            price = meta.get("regularMarketPrice") or meta.get("chartPreviousClose") or 0.0
            prev_close = meta.get("chartPreviousClose") or price
            change = price - prev_close
            pct = (change / prev_close) * 100 if prev_close else 0.0
            
            high = meta.get("regularMarketDayHigh")
            low = meta.get("regularMarketDayLow")
            volume = meta.get("regularMarketVolume") or 0
            
            if indicators:
                if not high and indicators.get("high") and indicators["high"][0] is not None:
                    high = indicators["high"][0]
                if not low and indicators.get("low") and indicators["low"][0] is not None:
                    low = indicators["low"][0]
                if not volume and indicators.get("volume") and indicators["volume"][0] is not None:
                    volume = indicators["volume"][0]
                open_val = indicators.get("open")[0] if indicators.get("open") else None
            else:
                open_val = None
                
            if open_val is None:
                open_val = prev_close
                
            if high is None: high = price
            if low is None: low = price
            
            raw_time = meta.get("regularMarketTime")
            if raw_time:
                dt = datetime.fromtimestamp(raw_time, timezone(timedelta(hours=5, minutes=30)))
                last_updated = dt.strftime("%Y-%m-%d %H:%M:%S")
            else:
                last_updated = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d %H:%M:%S")
                
            mcap = 0
            if not is_index:
                from app.services.market_data import yahoo_instance
                mcap, _ = yahoo_instance._get_fundamentals(query_sym)
                
            return {
                "symbol": symbol.upper().replace(".NS", "").replace(".BO", ""),
                "price": round(price, 2),
                "change": round(change, 2),
                "pct": round(pct, 2),
                "open": round(open_val, 2) if open_val else 0.0,
                "high": round(high, 2) if high else 0.0,
                "low": round(low, 2) if low else 0.0,
                "prev_close": round(prev_close, 2) if prev_close else 0.0,
                "volume": int(volume) if volume else 0,
                "mcap": mcap,
                "last_updated": last_updated
            }
    except Exception as e:
        logger.error(f"Error fetching detailed quote for {symbol}: {e}")
        
    now_ist = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d %H:%M:%S")
    return {
        "symbol": symbol.upper().replace(".NS", "").replace(".BO", ""),
        "price": 0.0,
        "change": 0.0,
        "pct": 0.0,
        "open": 0.0,
        "high": 0.0,
        "low": 0.0,
        "prev_close": 0.0,
        "volume": 0,
        "mcap": 0,
        "last_updated": now_ist
    }

# Thread control
updater_thread_started = False
updater_thread_lock = threading.Lock()

def update_dashboard_cache_loop():
    """Background task to fetch and cache dashboard data asynchronously every 60 seconds."""
    global DASHBOARD_CACHE, DASHBOARD_CACHE_TIME
    logger.info("Starting background dashboard cache updater loop...")
    while True:
        try:
            from app.api.websocket import polling_interval
            refresh_interval = int(polling_interval * 1000)
            indices_futures = {}
            stocks_futures = {}
            
            with ThreadPoolExecutor(max_workers=30) as executor:
                for name, sym in INDICES_MAP.items():
                    indices_futures[name] = executor.submit(fetch_detailed_quote, sym, is_index=True)
                    
                for sym, name in STOCKS_MAP.items():
                    stocks_futures[sym] = executor.submit(fetch_detailed_quote, sym, is_index=False)
                    
            indices_list = []
            market_status = get_indian_market_status()
            for name, future in indices_futures.items():
                try:
                    data = future.result()
                    indices_list.append({
                        "name": name,
                        "symbol": data["symbol"],
                        "price": data["price"],
                        "change": data["change"],
                        "pct": data["pct"],
                        "high": data["high"],
                        "low": data["low"],
                        "prev_close": data["prev_close"],
                        "market_status": market_status,
                        "last_updated": data["last_updated"]
                    })
                except Exception as e:
                    logger.error(f"Error compiling index {name} in background: {e}")
                    
            stocks_list = []
            for sym, future in stocks_futures.items():
                try:
                    data = future.result()
                    stocks_list.append({
                        "name": STOCKS_MAP[sym],
                        "symbol": data["symbol"],
                        "price": data["price"],
                        "change": data["change"],
                        "pct": data["pct"],
                        "open": data["open"],
                        "high": data["high"],
                        "low": data["low"],
                        "prev_close": data["prev_close"],
                        "volume": data["volume"],
                        "mcap": data["mcap"],
                        "last_updated": data["last_updated"]
                    })
                except Exception as e:
                    logger.error(f"Error compiling stock {sym} in background: {e}")
                    
            stocks_list = sorted(stocks_list, key=lambda x: x["name"])
            
            result = {
                "indices": indices_list,
                "stocks": stocks_list,
                "refresh_interval": refresh_interval,
                "market_status": market_status,
                "last_updated": datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d %H:%M:%S")
            }
            
            with DASHBOARD_CACHE_LOCK:
                DASHBOARD_CACHE = result
                DASHBOARD_CACHE_TIME = time.time()
                
            logger.info("Successfully refreshed dashboard live cache.")
        except Exception as err:
            logger.error(f"Error in background dashboard cache update: {err}")
            
        time.sleep(60.0)

@router.get("/market/dashboard-live")
def get_dashboard_live(db: Session = Depends(get_db)):
    """Retrieve curated Indian market indices and top stocks directly from local database."""
    ist_tz = timezone(timedelta(hours=5, minutes=30))
    now_ist = datetime.now(ist_tz).strftime("%Y-%m-%d %H:%M:%S")
    market_status = get_indian_market_status()
    
    # 1. Query Market Indices from DB
    indices_list = []
    db_indices = db.query(MarketIndex).all()
    for idx in db_indices:
        indices_list.append({
            "name": idx.name,
            "symbol": idx.symbol.replace(".NS", "").replace(".BO", ""),
            "price": round(idx.price, 2),
            "change": round(idx.change, 2),
            "pct": round(idx.change_percent, 2),
            "high": round(idx.high, 2),
            "low": round(idx.low, 2),
            "prev_close": round(idx.prev_close, 2),
            "market_status": idx.market_status or market_status,
            "last_updated": idx.updated_at.strftime("%Y-%m-%d %H:%M:%S") if idx.updated_at else now_ist
        })
        
    # 2. Query Top Stocks from DB
    stocks_list = []
    db_quotes = db.query(LiveQuote).filter(LiveQuote.ltp > 0).all()
    db_stocks = db.query(Stock).all()
    stock_map = {s.symbol: s for s in db_stocks}
    
    for q in db_quotes:
        s_item = stock_map.get(q.symbol)
        prof_meta = INDIAN_STOCK_PROFILES.get(q.symbol, {})
        stocks_list.append({
            "name": (s_item.company_name if s_item else None) or prof_meta.get("name") or q.symbol,
            "symbol": q.symbol,
            "price": round(q.ltp, 2),
            "change": round(q.change, 2),
            "pct": round(q.change_percent, 2),
            "open": round(q.open, 2),
            "high": round(q.high, 2),
            "low": round(q.low, 2),
            "prev_close": round(q.prev_close, 2),
            "volume": int(q.volume),
            "mcap": (s_item.market_cap if s_item else None) or prof_meta.get("mcap") or 0.0,
            "last_updated": q.timestamp.strftime("%Y-%m-%d %H:%M:%S") if q.timestamp else now_ist
        })
        
    # Fallback for indices if DB empty
    if not indices_list:
        for name, sym in INDICES_MAP.items():
            prof = MarketDataService.get_stock_profile(sym)
            indices_list.append({
                "name": name,
                "symbol": sym.replace(".NS", "").replace(".BO", ""),
                "price": round(prof.get("price", 0.0), 2),
                "change": round(prof.get("change", 0.0), 2),
                "pct": round(prof.get("pct", 0.0), 2),
                "high": round(prof.get("high52", 0.0), 2),
                "low": round(prof.get("low52", 0.0), 2),
                "prev_close": round(prof.get("price", 0.0) - prof.get("change", 0.0), 2),
                "market_status": market_status,
                "last_updated": now_ist
            })

    # Fallback for stocks if DB empty
    if not stocks_list:
        tickers = list(STOCKS_MAP.keys())
        live_prices = MarketDataService.get_live_prices(tickers)
        for p in live_prices:
            sym = p["symbol"]
            stocks_list.append({
                "name": STOCKS_MAP.get(sym, p.get("name", sym)),
                "symbol": sym,
                "price": round(p.get("price", 0.0), 2),
                "change": round(p.get("change", 0.0), 2),
                "pct": round(p.get("pct", 0.0), 2),
                "open": round(p.get("price", 0.0) - p.get("change", 0.0), 2),
                "high": round(p.get("high52", p.get("price", 0.0)), 2),
                "low": round(p.get("low52", p.get("price", 0.0)), 2),
                "prev_close": round(p.get("price", 0.0) - p.get("change", 0.0), 2),
                "volume": int(p.get("volume", 0)),
                "mcap": p.get("market_cap", 0),
                "last_updated": now_ist
            })
        stocks_list = sorted(stocks_list, key=lambda x: x["name"])
        
    return {
        "indices": indices_list,
        "stocks": stocks_list,
        "refresh_interval": 5000,
        "market_status": market_status,
        "last_updated": now_ist,
        "offline_mode": True
    }
