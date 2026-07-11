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
from app.models.models import InstrumentMaster
from app.core.database import get_db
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
def get_market_indices():
    """Retrieve top Indian market indices prices and percent changes from real market data."""
    indices_mapping = {
        "NIFTY 50": "^NSEI",
        "SENSEX": "^BSESN",
        "NIFTY BANK": "^NSEBANK",
        "NIFTY IT": "^CNXIT",
        "India VIX": "^INDIAVIX"
    }
    
    indices = {}
    for name, sym in indices_mapping.items():
        try:
            profile = MarketDataService.get_stock_profile(sym)
            indices[name] = {
                "price": profile["price"],
                "change": profile["change"],
                "pct": profile["pct"]
            }
        except Exception as e:
            logger.error(f"Error fetching index {name} ({sym}): {e}")
            # Real fallback if API error
            indices[name] = {"price": 0.0, "change": 0.0, "pct": 0.0}
            
    return indices

@router.get("/market/movers")
def get_market_movers():
    """Retrieve trending, gainers, losers, active, circuit hits, 52w highs/lows, breadth, and sectors dynamically."""
    tickers = list(INDIAN_STOCK_PROFILES.keys())
    prices = MarketDataService.get_live_prices(tickers)
    
    # Exclude zero/empty price results to keep movers dashboard valid
    valid_prices = [p for p in prices if p["price"] > 0]
    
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
    
    # Active based on real volume
    active = sorted(valid_prices, key=lambda x: x["volume"], reverse=True)[:3]
    
    # Trending (simply a subset of active/gainers/losers)
    trending = sorted_by_pct[len(sorted_by_pct)//3 : len(sorted_by_pct)//3 + 3]
    
    # Upper/Lower Circuits hits (approximation based on extreme movers)
    upper_circuits = [p for p in sorted_by_pct if p["pct"] >= 4.5][:2]
    lower_circuits = [p for p in sorted_by_pct if p["pct"] <= -4.5][:2]
    
    # 52w High / Low components
    highs_52w = [p for p in valid_prices if p["price"] >= p["high52"] * 0.98][:2]
    lows_52w = [p for p in valid_prices if p["price"] <= p["low52"] * 1.02][:2]

    # Market Breadth ratio (Advances vs Declines)
    advances = sum(1 for p in valid_prices if p["pct"] > 0)
    declines = sum(1 for p in valid_prices if p["pct"] < 0)
    market_breadth = {
        "advances": advances,
        "declines": declines,
        "ratio": round(advances / (declines + 1e-9), 2)
    }

    # Sector Performance index (dynamic average of real sectors)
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
    """Fetch all available Indian stocks with filtering, sorting and pagination."""
    query = db.query(InstrumentMaster).filter(InstrumentMaster.exchange.in_(["NSE", "BSE"]))
    
    # 1. Sector/Industry Filter Mapping (since InstrumentMaster has no sector/industry metadata)
    if sector or industry:
        matching_symbols = []
        for sym, prof in INDIAN_STOCK_PROFILES.items():
            if sector and prof.get("sector", "").lower() != sector.lower():
                continue
            if industry and prof.get("industry", "").lower() != industry.lower():
                continue
            matching_symbols.append(sym)
        query = query.filter(InstrumentMaster.tradingsymbol.in_(matching_symbols))
    elif not search:
        # Default to top/active stocks in our list if no search or sector filter is present
        # This keeps the page fast and prevents rate limiting on thousands of instruments
        query = query.filter(InstrumentMaster.tradingsymbol.in_(list(INDIAN_STOCK_PROFILES.keys())))

    # 2. Search Filter
    if search:
        search_clean = search.upper().strip()
        query = query.filter(
            (InstrumentMaster.tradingsymbol.like(f"%{search_clean}%")) | 
            (InstrumentMaster.name.like(f"%{search}%"))
        )

    # Fetch database matches
    db_items = query.all()
    if not db_items:
        return {"total": 0, "page": page, "limit": limit, "stocks": []}

    candidate_symbols = list(set([item.tradingsymbol for item in db_items]))
    
    # Fetch live prices (benefits from Redis/memory caching)
    live_data = MarketDataService.get_live_prices(candidate_symbols)
    live_map = {item["symbol"].upper(): item for item in live_data}

    combined_list = []
    for item in db_items:
        sym = item.tradingsymbol
        live = live_map.get(sym.upper(), {})
        price = live.get("price", 0.0)
        pct = live.get("pct", 0.0)
        change = live.get("change", 0.0)
        volume = live.get("volume", 0)
        
        profile = INDIAN_STOCK_PROFILES.get(sym.upper(), {
            "sector": "Other",
            "industry": "Miscellaneous",
            "mcap": 0
        })
        market_cap = live.get("market_cap", profile.get("mcap", 0))

        if price_min is not None and price < price_min:
            continue
        if price_max is not None and price > price_max:
            continue
        if market_cap_min is not None and market_cap < market_cap_min:
            continue
        if market_cap_max is not None and market_cap > market_cap_max:
            continue

        combined_list.append({
            "symbol": sym,
            "name": item.name or sym,
            "sector": profile["sector"],
            "industry": profile["industry"],
            "price": price,
            "pct": pct,
            "change": change,
            "volume": volume,
            "market_cap": market_cap
        })

    reverse_sort = (sort_order.lower() == "desc")
    
    def sort_key_fn(x):
        if sort_by == "symbol":
            return x["symbol"]
        elif sort_by == "price":
            return x["price"]
        elif sort_by == "pct":
            return x["pct"]
        elif sort_by == "volume":
            return x["volume"]
        elif sort_by == "market_cap":
            return x["market_cap"]
        else:
            return x["name"]

    combined_list = sorted(combined_list, key=sort_key_fn, reverse=reverse_sort)

    total = len(combined_list)
    start_idx = (page - 1) * limit
    end_idx = start_idx + limit
    paginated_list = combined_list[start_idx:end_idx]

    return {
        "total": total,
        "page": page,
        "limit": limit,
        "stocks": paginated_list
    }

@router.get("/{symbol}", response_model=StockDetails)
def get_stock_detail(symbol: str, current_user = Depends(get_current_active_user)):
    validate_symbol(symbol)
    
    profile = MarketDataService.get_stock_profile(symbol)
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
        })
        
    return {
        "symbol": symbol.upper().replace(".NS", "").replace(".BO", ""),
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

@router.get("/market/dashboard-live")
def get_dashboard_live():
    """Retrieve curated Indian market indices and top 20 stocks with live pricing and caching."""
    global DASHBOARD_CACHE, DASHBOARD_CACHE_TIME
    
    from app.api.websocket import polling_interval
    cache_ttl = polling_interval
    refresh_interval = int(polling_interval * 1000)
    now = time.time()
    
    with DASHBOARD_CACHE_LOCK:
        if DASHBOARD_CACHE and (now - DASHBOARD_CACHE_TIME < cache_ttl):
            cached_data = DASHBOARD_CACHE.copy()
            cached_data["refresh_interval"] = refresh_interval
            return cached_data
            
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
            logger.error(f"Error compiling index {name}: {e}")
            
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
            logger.error(f"Error compiling stock {sym}: {e}")
            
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
        
    return result
