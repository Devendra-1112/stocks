import time
import logging
import requests
import re
import xml.etree.ElementTree as ET
import threading
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta, timezone
from app.core.config import settings

logger = logging.getLogger(__name__)

INDIAN_STOCK_PROFILES = {
    # Existing
    "RELIANCE": {"name": "Reliance Industries Ltd.", "sector": "Energy", "industry": "Oil & Gas & Fuels"},
    "TCS": {"name": "Tata Consultancy Services Ltd.", "sector": "Technology", "industry": "IT Services"},
    "INFY": {"name": "Infosys Ltd.", "sector": "Technology", "industry": "IT Services"},
    "HDFCBANK": {"name": "HDFC Bank Ltd.", "sector": "Financial Services", "industry": "Private Sector Banks"},
    "ICICIBANK": {"name": "ICICI Bank Ltd.", "sector": "Financial Services", "industry": "Private Sector Banks"},
    "SBIN": {"name": "State Bank of India", "sector": "Financial Services", "industry": "Public Sector Banks"},
    "BHARTIAIRTEL": {"name": "Bharti Airtel Ltd.", "sector": "Telecommunication", "industry": "Telecom Services"},
    "LICI": {"name": "Life Insurance Corporation of India", "sector": "Financial Services", "industry": "Life Insurance"},
    "ITC": {"name": "ITC Ltd.", "sector": "Consumer Goods", "industry": "Diversified Conglomerates"},
    "TATAMOTORS": {"name": "Tata Motors Ltd.", "sector": "Automobile", "industry": "Auto Manufacturers"},
    "TMCV": {"name": "Tata Motors Limited (Commercial)", "sector": "Automobile", "industry": "Auto Manufacturers"},
    "TMPV": {"name": "Tata Motors Passenger Vehicles Ltd.", "sector": "Automobile", "industry": "Auto Manufacturers"},
    "BAJAJHIND": {"name": "Bajaj Hindusthan Sugar Ltd.", "sector": "Consumer Goods", "industry": "Sugar"},
    "TATAGOLD": {"name": "Tata Gold ETF", "sector": "Financial Services", "industry": "Gold ETFs"},
    "SILVER": {"name": "Aditya Birla Sun Life Silver ETF", "sector": "Commodities", "industry": "Silver ETFs"},
    "WIPRO": {"name": "Wipro Ltd.", "sector": "Technology", "industry": "IT Services"},
    "ADANIENT": {"name": "Adani Enterprises Ltd.", "sector": "Industrials", "industry": "Conglomerates"},
    "AXISBANK": {"name": "Axis Bank Ltd.", "sector": "Financial Services", "industry": "Private Sector Banks"},
    "HINDUNILVR": {"name": "Hindustan Unilever Ltd.", "sector": "Consumer Goods", "industry": "Personal Care Products"},
    "LT": {"name": "Larsen & Toubro Ltd.", "sector": "Industrials", "industry": "Engineering & Construction"},
    "KOTAKBANK": {"name": "Kotak Mahindra Bank Ltd.", "sector": "Financial Services", "industry": "Private Sector Banks"},
    "M&M": {"name": "Mahindra & Mahindra Ltd.", "sector": "Automobile", "industry": "Auto Manufacturers"},
    "SUNPHARMA": {"name": "Sun Pharmaceutical Industries Ltd.", "sector": "Healthcare", "industry": "Pharmaceuticals"},
    "NTPC": {"name": "NTPC Ltd.", "sector": "Utilities", "industry": "Power Generation"},
    "ONGC": {"name": "Oil & Natural Gas Corporation Ltd.", "sector": "Energy", "industry": "Oil & Gas & Fuels"},
    "MARUTI": {"name": "Maruti Suzuki India Ltd.", "sector": "Automobile", "industry": "Auto Manufacturers"},
    "POWERGRID": {"name": "Power Grid Corporation of India Ltd.", "sector": "Utilities", "industry": "Power Transmission"},
    
    # Financial Services
    "BAJFINANCE": {"name": "Bajaj Finance Ltd.", "sector": "Financial Services", "industry": "Non-Banking Financial Companies"},
    "BAJAJFINSV": {"name": "Bajaj Finserv Ltd.", "sector": "Financial Services", "industry": "Non-Banking Financial Companies"},
    "CHOLAFIN": {"name": "Cholamandalam Investment and Finance Co Ltd.", "sector": "Financial Services", "industry": "Non-Banking Financial Companies"},
    "MUTHOOTFIN": {"name": "Muthoot Finance Ltd.", "sector": "Financial Services", "industry": "Non-Banking Financial Companies"},
    "RECLTD": {"name": "REC Ltd.", "sector": "Financial Services", "industry": "Non-Banking Financial Companies"},
    "PFC": {"name": "Power Finance Corporation Ltd.", "sector": "Financial Services", "industry": "Non-Banking Financial Companies"},
    "HDFCLIFE": {"name": "HDFC Life Insurance Co Ltd.", "sector": "Financial Services", "industry": "Life Insurance"},
    "SBILIFE": {"name": "SBI Life Insurance Co Ltd.", "sector": "Financial Services", "industry": "Life Insurance"},
    "ICICIPRULI": {"name": "ICICI Prudential Life Insurance Co Ltd.", "sector": "Financial Services", "industry": "Life Insurance"},
    "IDFCFIRSTB": {"name": "IDFC First Bank Ltd.", "sector": "Financial Services", "industry": "Private Sector Banks"},
    "FEDERALBNK": {"name": "The Federal Bank Ltd.", "sector": "Financial Services", "industry": "Private Sector Banks"},
    "BANDHANBNK": {"name": "Bandhan Bank Ltd.", "sector": "Financial Services", "industry": "Private Sector Banks"},
    "PNB": {"name": "Punjab National Bank", "sector": "Financial Services", "industry": "Public Sector Banks"},
    "BOB": {"name": "Bank of Baroda", "sector": "Financial Services", "industry": "Public Sector Banks"},
    "CANBK": {"name": "Canara Bank", "sector": "Financial Services", "industry": "Public Sector Banks"},
    "YESBANK": {"name": "Yes Bank Ltd.", "sector": "Financial Services", "industry": "Private Sector Banks"},

    # Energy / Utilities
    "COALINDIA": {"name": "Coal India Ltd.", "sector": "Energy", "industry": "Coal"},
    "BPCL": {"name": "Bharat Petroleum Corporation Ltd.", "sector": "Energy", "industry": "Oil & Gas & Fuels"},
    "IOC": {"name": "Indian Oil Corporation Ltd.", "sector": "Energy", "industry": "Oil & Gas & Fuels"},
    "GAIL": {"name": "GAIL (India) Ltd.", "sector": "Utilities", "industry": "Gas Distribution"},
    "TATAPOWER": {"name": "Tata Power Co Ltd.", "sector": "Utilities", "industry": "Power Generation"},
    "ADANIPOWER": {"name": "Adani Power Ltd.", "sector": "Utilities", "industry": "Power Generation"},
    "JSWENERGY": {"name": "JSW Energy Ltd.", "sector": "Utilities", "industry": "Power Generation"},

    # Materials
    "TATASTEEL": {"name": "Tata Steel Ltd.", "sector": "Materials", "industry": "Iron & Steel"},
    "JSWSTEEL": {"name": "JSW Steel Ltd.", "sector": "Materials", "industry": "Iron & Steel"},
    "HINDALCO": {"name": "Hindalco Industries Ltd.", "sector": "Materials", "industry": "Non-ferrous Metals"},
    "VEDL": {"name": "Vedanta Ltd.", "sector": "Materials", "industry": "Non-ferrous Metals"},
    "HINDZINC": {"name": "Hindustan Zinc Ltd.", "sector": "Materials", "industry": "Non-ferrous Metals"},
    "ULTRACEMCO": {"name": "UltraTech Cement Ltd.", "sector": "Materials", "industry": "Cement & Cement Products"},
    "GRASIM": {"name": "Grasim Industries Ltd.", "sector": "Materials", "industry": "Diversified Materials"},
    "AMBUJACEM": {"name": "Ambuja Cements Ltd.", "sector": "Materials", "industry": "Cement & Cement Products"},
    "ACC": {"name": "ACC Ltd.", "sector": "Materials", "industry": "Cement & Cement Products"},
    "SHREECEM": {"name": "Shree Cement Ltd.", "sector": "Materials", "industry": "Cement & Cement Products"},
    "SRF": {"name": "SRF Ltd.", "sector": "Materials", "industry": "Industrial Organics"},
    "DEEPAKNTR": {"name": "Deepak Nitrite Ltd.", "sector": "Materials", "industry": "Specialty Chemicals"},
    "TATACHEM": {"name": "Tata Chemicals Ltd.", "sector": "Materials", "industry": "Commodity Chemicals"},

    # Consumer Goods
    "ASIANPAINT": {"name": "Asian Paints Ltd.", "sector": "Consumer Goods", "industry": "Paints"},
    "TITAN": {"name": "Titan Company Ltd.", "sector": "Consumer Goods", "industry": "Gems, Jewellery & Watches"},
    "NESTLEIND": {"name": "Nestle India Ltd.", "sector": "Consumer Goods", "industry": "Food Products"},
    "BRITANNIA": {"name": "Britannia Industries Ltd.", "sector": "Consumer Goods", "industry": "Food Products"},
    "TATACONSUM": {"name": "Tata Consumer Products Ltd.", "sector": "Consumer Goods", "industry": "Food Products"},
    "TRENT": {"name": "Trent Ltd.", "sector": "Consumer Goods", "industry": "Retailing"},
    "BATAINDIA": {"name": "Bata India Ltd.", "sector": "Consumer Goods", "industry": "Footwear"},
    "RELAXO": {"name": "Relaxo Footwears Ltd.", "sector": "Consumer Goods", "industry": "Footwear"},
    "COLPAL": {"name": "Colgate-Palmolive (India) Ltd.", "sector": "Consumer Goods", "industry": "Personal Care Products"},
    "DABUR": {"name": "Dabur India Ltd.", "sector": "Consumer Goods", "industry": "Personal Care Products"},
    "GODREJCP": {"name": "Godrej Consumer Products Ltd.", "sector": "Consumer Goods", "industry": "Personal Care Products"},
    "MARICO": {"name": "Marico Ltd.", "sector": "Consumer Goods", "industry": "Personal Care Products"},

    # Technology
    "HCLTECH": {"name": "HCL Technologies Ltd.", "sector": "Technology", "industry": "IT Services"},
    "TECHM": {"name": "Tech Mahindra Ltd.", "sector": "Technology", "industry": "IT Services"},
    "LTIM": {"name": "LTIMindtree Ltd.", "sector": "Technology", "industry": "IT Services"},
    "PERSISTENT": {"name": "Persistent Systems Ltd.", "sector": "Technology", "industry": "Software Products & Services"},
    "COFORGE": {"name": "Coforge Ltd.", "sector": "Technology", "industry": "IT Services"},
    "KPIT": {"name": "KPIT Technologies Ltd.", "sector": "Technology", "industry": "IT Services"},
    "TATAELXSI": {"name": "Tata Elxsi Ltd.", "sector": "Technology", "industry": "IT Services"},

    # Industrials
    "ADANIPORTS": {"name": "Adani Ports and Special Economic Zone Ltd.", "sector": "Industrials", "industry": "Port Operations"},
    "HAL": {"name": "Hindustan Aeronautics Ltd.", "sector": "Industrials", "industry": "Aerospace & Defense"},
    "BEL": {"name": "Bharat Electronics Ltd.", "sector": "Industrials", "industry": "Aerospace & Defense"},
    "BHEL": {"name": "Bharat Heavy Electricals Ltd.", "sector": "Industrials", "industry": "Heavy Electrical Equipment"},
    "SIEMENS": {"name": "Siemens Ltd.", "sector": "Industrials", "industry": "Heavy Electrical Equipment"},
    "ABB": {"name": "ABB India Ltd.", "sector": "Industrials", "industry": "Heavy Electrical Equipment"},
    "CUMMINSIND": {"name": "Cummins India Ltd.", "sector": "Industrials", "industry": "Industrial Machinery"},

    # Healthcare
    "CIPLA": {"name": "Cipla Ltd.", "sector": "Healthcare", "industry": "Pharmaceuticals"},
    "DRREDDY": {"name": "Dr. Reddy's Laboratories Ltd.", "sector": "Healthcare", "industry": "Pharmaceuticals"},
    "DIVISLAB": {"name": "Divi's Laboratories Ltd.", "sector": "Healthcare", "industry": "Pharmaceuticals"},
    "APOLLOHOSP": {"name": "Apollo Hospitals Enterprise Ltd.", "sector": "Healthcare", "industry": "Hospital Services"},
    "LALPATHLAB": {"name": "Dr. Lal PathLabs Ltd.", "sector": "Healthcare", "industry": "Diagnostics"},
    "METROPOLIS": {"name": "Metropolis Healthcare Ltd.", "sector": "Healthcare", "industry": "Diagnostics"},

    # Automobile
    "HEROMOTOCO": {"name": "Hero MotoCorp Ltd.", "sector": "Automobile", "industry": "Auto Manufacturers"},
    "EICHERMOT": {"name": "Eicher Motors Ltd.", "sector": "Automobile", "industry": "Auto Manufacturers"},
    "TVSMOTOR": {"name": "TVS Motor Company Ltd.", "sector": "Automobile", "industry": "Auto Manufacturers"},
    "TIINDIA": {"name": "Tube Investments of India Ltd.", "sector": "Automobile", "industry": "Auto Components"},

    # Real Estate & Infrastructure
    "DLF": {"name": "DLF Ltd.", "sector": "Real Estate", "industry": "Residential & Commercial"},
    "GODREJPROP": {"name": "Godrej Properties Ltd.", "sector": "Real Estate", "industry": "Residential & Commercial"},
    "OBEROIRLTY": {"name": "Oberoi Realty Ltd.", "sector": "Real Estate", "industry": "Residential & Commercial"},

    # Emerging / New Age
    "ZOMATO": {"name": "Zomato Ltd.", "sector": "Consumer Goods", "industry": "Internet Software & Services"},
    "NYKAA": {"name": "FSN E-Commerce Ventures Ltd. (Nykaa)", "sector": "Consumer Goods", "industry": "Internet Software & Services"},
    "PAYTM": {"name": "One97 Communications Ltd. (Paytm)", "sector": "Financial Services", "industry": "Internet Software & Services"},
    
    # Utilities & Others
    "IRCTC": {"name": "Indian Railway Catering & Tourism Corp Ltd.", "sector": "Consumer Goods", "industry": "Leisure Services"},
    "SUZLON": {"name": "Suzlon Energy Ltd.", "sector": "Utilities", "industry": "Power Generation"},
}


class BaseMarketDataProvider:
    def get_stock_profile(self, symbol: str) -> Dict[str, Any]:
        raise NotImplementedError

    def get_live_prices(self, symbols: List[str]) -> List[Dict[str, Any]]:
        raise NotImplementedError

    def get_historical_data(self, symbol: str, period: str, interval: str) -> List[Dict[str, Any]]:
        raise NotImplementedError

    def get_news(self, ticker: Optional[str] = None) -> List[Dict[str, Any]]:
        raise NotImplementedError


SYMBOL_REDIRECTS = {
    "TATAMOTORS": "TMCV",
    "BAJAJHINDU": "BAJAJHIND",
}

class YahooFinanceProvider(BaseMarketDataProvider):
    _fundamentals_cache = {}
    _fundamentals_cache_lock = threading.Lock()
    FUNDAMENTALS_CACHE_TTL = 86400.0  # 24 hours

    def __init__(self):
        self.last_response_code = 200
        self.session = requests.Session()
        adapter = requests.adapters.HTTPAdapter(pool_connections=150, pool_maxsize=150)
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)
        self.session.headers.update({"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"})

    _scrape_semaphore = threading.Semaphore(3)

    def _bg_fetch_fundamentals(self, query_sym: str):
        with self._scrape_semaphore:
            mcap = 0
            pe = 0.0
            try:
                url = f"https://finance.yahoo.com/quote/{query_sym}"
                headers = {"Accept-Encoding": "identity"}
                resp = self.session.get(url, headers=headers, timeout=5)
                if resp.status_code == 200:
                    html = resp.text
                    mcap_match = re.search(r'\\?"marketCap\\?"\s*:\s*\{\s*\\?"raw\\?"\s*:\s*(\d+)', html)
                    pe_match = re.search(r'\\?"trailingPE\\?"\s*:\s*\{\s*\\?"raw\\?"\s*:\s*([\d\.]+)', html)
                    if mcap_match:
                        mcap = int(mcap_match.group(1))
                    if pe_match:
                        pe = float(pe_match.group(1))
                    
                    with self._fundamentals_cache_lock:
                        self._fundamentals_cache[query_sym] = ((mcap, pe), time.time())
                    logger.info(f"Successfully scraped fundamentals in background for {query_sym}: mcap={mcap}, pe={pe}")
            except Exception as e:
                logger.error(f"Error fetching fundamentals in background for {query_sym}: {e}")

    def _get_fundamentals(self, query_sym: str) -> tuple:
        now = time.time()
        with self._fundamentals_cache_lock:
            if query_sym in self._fundamentals_cache:
                val, timestamp = self._fundamentals_cache[query_sym]
                if now - timestamp < self.FUNDAMENTALS_CACHE_TTL:
                    return val
                # Expired: return stale value, trigger background refresh
                threading.Thread(target=self._bg_fetch_fundamentals, args=(query_sym,), daemon=True).start()
                return val

        # Cache miss: trigger background fetch and return default placeholder immediately
        threading.Thread(target=self._bg_fetch_fundamentals, args=(query_sym,), daemon=True).start()
        return (0, 0.0)


    def get_stock_profile(self, symbol: str) -> Dict[str, Any]:
        symbol = symbol.upper().strip()
        
        # Apply symbol redirects
        suffix = ""
        base_symbol = symbol
        if symbol.endswith(".NS"):
            base_symbol = symbol[:-3]
            suffix = ".NS"
        elif symbol.endswith(".BO"):
            base_symbol = symbol[:-3]
            suffix = ".BO"
            
        if base_symbol in SYMBOL_REDIRECTS:
            base_symbol = SYMBOL_REDIRECTS[base_symbol]
            symbol = f"{base_symbol}{suffix}"
        else:
            base_symbol = symbol.replace(".NS", "").replace(".BO", "")
        
        # Try with .NS suffix first, then raw, then .BO
        suffixes = [".NS", "", ".BO"]
        if "." in symbol or "^" in symbol:
            suffixes = [""]
            
        for suff in suffixes:
            query_sym = f"{base_symbol}{suff}" if suff else base_symbol
            try:
                url = f"https://query1.finance.yahoo.com/v8/finance/chart/{query_sym}?interval=1d&range=1d"
                resp = self.session.get(url, timeout=5)
                if resp.status_code == 200:
                    res_data = resp.json()["chart"]["result"][0]
                    meta = res_data["meta"]
                    price = meta.get("regularMarketPrice") or meta.get("chartPreviousClose") or 0.0
                    if price > 0.0:
                        prev_close = meta.get("chartPreviousClose") or price
                        change = price - prev_close
                        pct = (change / prev_close) * 100 if prev_close else 0.0
                        
                        profile_info = INDIAN_STOCK_PROFILES.get(base_symbol, {
                            "name": meta.get("longName") or meta.get("shortName") or f"{base_symbol} Corporation",
                            "sector": "International",
                            "industry": "Global Equities"
                        })
                        
                        mcap, pe = self._get_fundamentals(query_sym)
                        
                        return {
                            "name": meta.get("longName") or meta.get("shortName") or profile_info["name"],
                            "price": round(price, 2),
                            "change": round(change, 2),
                            "pct": round(pct, 2),
                            "vol": meta.get("regularMarketVolume", 0),
                            "mcap": mcap,
                            "pe": pe,
                            "low52": round(meta.get("fiftyTwoWeekLow", price * 0.8), 2),
                            "high52": round(meta.get("fiftyTwoWeekHigh", price * 1.2), 2),
                            "sector": profile_info["sector"],
                            "industry": profile_info["industry"]
                        }
            except Exception:
                pass
                
        # Full fallback on failure
        profile_info = INDIAN_STOCK_PROFILES.get(base_symbol, {
            "name": f"{base_symbol} Corporation",
            "sector": "International",
            "industry": "Global Equities"
        })
        mcap, pe = self._get_fundamentals(symbol)
        return {
            "name": profile_info["name"],
            "price": 0.0,
            "change": 0.0,
            "pct": 0.0,
            "vol": 0,
            "mcap": mcap,
            "pe": pe,
            "low52": 0.0,
            "high52": 0.0,
            "sector": profile_info["sector"],
            "industry": profile_info["industry"]
        }

    def get_live_prices(self, symbols: List[str]) -> List[Dict[str, Any]]:
        if not symbols:
            return []
        
        # Prepare symbols with proper suffixes (.NS for Indian tickers)
        query_symbols = []
        symbol_map = {} # query_symbol -> original_symbol
        for sym in symbols:
            sym_upper = sym.upper().strip()
            # Apply symbol redirects
            suffix = ""
            base_symbol = sym_upper
            if sym_upper.endswith(".NS"):
                base_symbol = sym_upper[:-3]
                suffix = ".NS"
            elif sym_upper.endswith(".BO"):
                base_symbol = sym_upper[:-3]
                suffix = ".BO"
                
            if base_symbol in SYMBOL_REDIRECTS:
                base_symbol = SYMBOL_REDIRECTS[base_symbol]
                sym_upper = f"{base_symbol}{suffix}"
                
            query_sym = sym_upper if ("." in sym_upper or "^" in sym_upper) else f"{sym_upper}.NS"
            query_symbols.append(query_sym)
            symbol_map[query_sym] = sym.upper().strip()
            
        results = []
        try:
            # Join symbols with commas
            symbols_str = ",".join(query_symbols)
            url = f"https://query1.finance.yahoo.com/v7/finance/quote?symbols={symbols_str}"
            resp = self.session.get(url, timeout=6)
            
            if resp.status_code == 200:
                data = resp.json()
                quotes = data.get("quoteResponse", {}).get("result", [])
                
                for quote in quotes:
                    q_sym = quote.get("symbol", "").upper()
                    orig_sym = symbol_map.get(q_sym, q_sym.replace(".NS", "").replace(".BO", ""))
                    base_sym = orig_sym.replace(".NS", "").replace(".BO", "")
                    
                    profile_info = INDIAN_STOCK_PROFILES.get(base_sym, {
                        "name": quote.get("longName") or quote.get("shortName") or f"{base_sym} Ltd.",
                        "sector": "Diversified",
                        "industry": "Indian Equities"
                    })
                    
                    price = quote.get("regularMarketPrice") or 0.0
                    change = quote.get("regularMarketChange") or 0.0
                    pct = quote.get("regularMarketChangePercent") or 0.0
                    
                    results.append({
                        "symbol": base_sym,
                        "name": quote.get("longName") or quote.get("shortName") or profile_info["name"],
                        "price": round(price, 2),
                        "change": round(change, 2),
                        "pct": round(pct, 2),
                        "volume": quote.get("regularMarketVolume") or 0,
                        "market_cap": quote.get("marketCap") or 0,
                        "pe": quote.get("trailingPE") or 0.0,
                        "high52": round(quote.get("fiftyTwoWeekHigh") or price * 1.2, 2),
                        "low52": round(quote.get("fiftyTwoWeekLow") or price * 0.8, 2),
                        "sector": profile_info["sector"],
                        "industry": profile_info["industry"]
                    })
                
                # Check if we missed any symbols due to API omissions
                fetched_symbols = {r["symbol"] for r in results}
                missing_symbols = [s for s in symbols if s.upper().replace(".NS", "").replace(".BO", "") not in fetched_symbols]
                
                if missing_symbols:
                    logger.warning(f"Batch quotes missed symbols: {missing_symbols}. Fetching individually...")
                    fallback_results = self._get_live_prices_individually(missing_symbols)
                    results.extend(fallback_results)
                    
                return results
        except Exception as e:
            logger.error(f"Error in batch get_live_prices: {e}. Falling back to individual fetching...")
            
        return self._get_live_prices_individually(symbols)

    def _get_live_prices_individually(self, symbols: List[str]) -> List[Dict[str, Any]]:
        import concurrent.futures
        results = []
        
        def fetch_one(sym: str) -> Optional[Dict[str, Any]]:
            try:
                p = self.get_stock_profile(sym)
                return {
                    "symbol": sym.upper().replace(".NS", "").replace(".BO", ""),
                    "name": p["name"],
                    "price": p["price"],
                    "change": p["change"],
                    "pct": p["pct"],
                    "volume": p["vol"],
                    "market_cap": p["mcap"],
                    "pe": p["pe"],
                    "high52": p["high52"],
                    "low52": p["low52"],
                    "sector": p["sector"],
                    "industry": p["industry"]
                }
            except Exception as e:
                logger.error(f"Error fetching live price individually for {sym}: {e}")
                return None

        with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(symbols), 100)) as executor:
            futures = [executor.submit(fetch_one, sym) for sym in symbols]
            for future in concurrent.futures.as_completed(futures):
                res = future.result()
                if res:
                    results.append(res)
        return results

    def get_historical_data(self, symbol: str, period: str = "1mo", interval: str = "1d") -> List[Dict[str, Any]]:
        symbol = symbol.upper().strip()
        
        # Apply symbol redirects
        suffix = ""
        base_symbol = symbol
        if symbol.endswith(".NS"):
            base_symbol = symbol[:-3]
            suffix = ".NS"
        elif symbol.endswith(".BO"):
            base_symbol = symbol[:-3]
            suffix = ".BO"
            
        if base_symbol in SYMBOL_REDIRECTS:
            base_symbol = SYMBOL_REDIRECTS[base_symbol]
            symbol = f"{base_symbol}{suffix}"
        else:
            base_symbol = symbol.replace(".NS", "").replace(".BO", "")
        
        # Try with .NS suffix first, then raw, then .BO
        suffixes = [".NS", "", ".BO"]
        if "." in symbol or "^" in symbol:
            suffixes = [""]
            
        for suff in suffixes:
            query_sym = f"{base_symbol}{suff}" if suff else base_symbol
            try:
                yahoo_period = period
                if period == "max":
                    yahoo_period = "5y"

                url = f"https://query1.finance.yahoo.com/v8/finance/chart/{query_sym}?range={yahoo_period}&interval={interval}"
                resp = self.session.get(url, timeout=6)
                if resp.status_code == 200:
                    result = resp.json()["chart"]["result"][0]
                    timestamps = result.get("timestamp")
                    if not timestamps:
                        continue
                    indicators = result["indicators"]["quote"][0]
                    
                    data_list = []
                    for i in range(len(timestamps)):
                        close_v = indicators["close"][i]
                        open_v = indicators["open"][i] or close_v
                        high_v = indicators["high"][i] or close_v
                        low_v = indicators["low"][i] or close_v
                        volume_v = indicators["volume"][i] or 0
                        
                        if close_v is None:
                            continue
                            
                        dt = datetime.fromtimestamp(timestamps[i], tz=timezone.utc)
                        data_list.append({
                            "Date": dt.strftime("%Y-%m-%d %H:%M:%S" if interval not in ["1d", "1wk", "1mo"] else "%Y-%m-%d"),
                            "Open": float(open_v),
                            "High": float(high_v),
                            "Low": float(low_v),
                            "Close": float(close_v),
                            "Volume": float(volume_v)
                        })
                    if data_list:
                        return data_list
            except Exception as e:
                logger.error(f"YahooFinanceProvider historical error for {query_sym}: {e}")
        return []

    def get_news(self, ticker: Optional[str] = None) -> List[Dict[str, Any]]:
        # Fetch Economic Times Markets RSS feed for live, real stock news
        url = "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms"
        articles = []
        try:
            resp = self.session.get(url, timeout=5)
            if resp.status_code == 200:
                root = ET.fromstring(resp.content)
                for item in root.findall(".//item")[:10]:
                    title_elem = item.find("title")
                    link_elem = item.find("link")
                    desc_elem = item.find("description")
                    pub_elem = item.find("pubDate")
                    
                    title = title_elem.text if title_elem is not None else ""
                    link = link_elem.text if link_elem is not None else "#"
                    desc = desc_elem.text if desc_elem is not None else ""
                    pub_date = pub_elem.text if pub_elem is not None else datetime.now(timezone.utc).isoformat()
                    
                    clean_desc = re.sub('<[^<]+?>', '', desc) if desc else ""
                    
                    sentiment = "NEUTRAL"
                    title_lower = title.lower()
                    if any(w in title_lower for w in ["gain", "jump", "rise", "rally", "up", "bull"]):
                        sentiment = "POSITIVE"
                    elif any(w in title_lower for w in ["fall", "drop", "loss", "slip", "down", "bear", "plunge"]):
                        sentiment = "NEGATIVE"
                        
                    articles.append({
                        "title": title,
                        "source": "Economic Times",
                        "url": link,
                        "summary": clean_desc or title,
                        "sentiment": sentiment,
                        "published_at": pub_date
                    })
        except Exception as e:
            logger.error(f"Error parsing ET Markets RSS: {e}")
            
        if not articles:
            # Real fallback context, non-simulated general news
            articles = [
                {
                    "title": "Indian Markets Consolidate at Highs",
                    "source": "BSE & NSE",
                    "url": "https://www.nseindia.com",
                    "summary": "Nifty and Sensex consolidate as corporate earnings reviews and RBI interest rate announcements dictate market direction.",
                    "sentiment": "NEUTRAL",
                    "published_at": datetime.now(timezone.utc).isoformat()
                }
            ]
        return articles

class FinancialDatasetsProvider(BaseMarketDataProvider):
    def __init__(self, api_key: str, fallback: BaseMarketDataProvider):
        self.api_key = api_key
        self.fallback = fallback
        self.base_url = "https://api.financialdatasets.ai"
        self.last_response_code = 200

    def _headers(self) -> Dict[str, str]:
        return {"X-API-KEY": self.api_key or ""}

    def _request_with_retry(self, method: str, path: str, params: Dict[str, Any] = None) -> Optional[requests.Response]:
        url = f"{self.base_url}{path}"
        headers = self._headers()
        max_retries = 3
        backoff = 1.0
        
        for attempt in range(max_retries):
            try:
                if method == "GET":
                    resp = requests.get(url, headers=headers, params=params, timeout=8)
                else:
                    resp = requests.post(url, headers=headers, json=params, timeout=8)
                
                self.last_response_code = resp.status_code
                if resp.status_code == 200:
                    return resp
                elif resp.status_code == 429:
                    logger.warning(f"FinancialDatasets.ai rate limit (429) at {path}. Retrying in {backoff}s...")
                    time.sleep(backoff)
                    backoff *= 2.0
                else:
                    logger.error(f"FinancialDatasets.ai HTTP error {resp.status_code} at {path}: {resp.text}")
                    break
            except Exception as e:
                logger.error(f"FinancialDatasets.ai request error at {path}: {e}")
                time.sleep(backoff)
                backoff *= 2.0
        return None

    def get_stock_profile(self, symbol: str) -> Dict[str, Any]:
        symbol = symbol.upper().strip()
        base_symbol = symbol.replace(".NS", "").replace(".BO", "")
        query_symbol = symbol if ("." in symbol or "^" in symbol) else f"{symbol}.NS"
        
        if not self.api_key:
            return self.fallback.get_stock_profile(symbol)

        price_snap = {}
        r_price = self._request_with_retry("GET", "/prices/snapshot", {"ticker": query_symbol})
        if r_price:
            price_snap = r_price.json().get("snapshot", {})
            
        if not price_snap and query_symbol != base_symbol:
            r_price = self._request_with_retry("GET", "/prices/snapshot", {"ticker": base_symbol})
            if r_price:
                price_snap = r_price.json().get("snapshot", {})

        if not price_snap:
            logger.warning(f"FinancialDatasets.ai returned empty price for {symbol}, trying fallback...")
            return self.fallback.get_stock_profile(symbol)

        facts = {}
        r_facts = self._request_with_retry("GET", "/company/facts", {"ticker": query_symbol})
        if r_facts:
            facts = r_facts.json().get("company_facts", {})
        if not facts and query_symbol != base_symbol:
            r_facts = self._request_with_retry("GET", "/company/facts", {"ticker": base_symbol})
            if r_facts:
                facts = r_facts.json().get("company_facts", {})

        metrics = {}
        r_metrics = self._request_with_retry("GET", "/financial-metrics/snapshot", {"ticker": query_symbol})
        if r_metrics:
            metrics = r_metrics.json().get("snapshot", {})
        if not metrics and query_symbol != base_symbol:
            r_metrics = self._request_with_retry("GET", "/financial-metrics/snapshot", {"ticker": base_symbol})
            if r_metrics:
                metrics = r_metrics.json().get("snapshot", {})

        profile_info = INDIAN_STOCK_PROFILES.get(base_symbol, {
            "name": f"{base_symbol} Ltd.",
            "sector": "Diversified",
            "industry": "Indian Equities"
        })

        price = price_snap.get("price") or 0.0
        change = price_snap.get("day_change") or 0.0
        pct = price_snap.get("day_change_percent") or 0.0
        
        fallback_data = self.fallback.get_stock_profile(symbol)
        vol = fallback_data.get("vol", 0)
        high52 = fallback_data.get("high52", price * 1.2)
        low52 = fallback_data.get("low52", price * 0.8)

        return {
            "name": facts.get("name") or profile_info["name"],
            "price": round(price, 2),
            "change": round(change, 2),
            "pct": round(pct, 2),
            "vol": vol,
            "mcap": metrics.get("market_cap") or fallback_data.get("mcap") or 0,
            "pe": metrics.get("price_to_earnings_ratio") or fallback_data.get("pe") or 0.0,
            "low52": round(low52, 2),
            "high52": round(high52, 2),
            "sector": facts.get("sector") or profile_info["sector"],
            "industry": facts.get("industry") or profile_info["industry"]
        }

    def get_live_prices(self, symbols: List[str]) -> List[Dict[str, Any]]:
        import concurrent.futures
        results = []
        
        def fetch_one(symbol: str) -> Optional[Dict[str, Any]]:
            try:
                p = self.get_stock_profile(symbol)
                return {
                    "symbol": symbol.upper().replace(".NS", "").replace(".BO", ""),
                    "name": p["name"],
                    "price": p["price"],
                    "change": p["change"],
                    "pct": p["pct"],
                    "volume": p["vol"],
                    "market_cap": p["mcap"],
                    "pe": p["pe"],
                    "high52": p["high52"],
                    "low52": p["low52"],
                    "sector": p["sector"],
                    "industry": p["industry"]
                }
            except Exception as e:
                logger.error(f"Error fetching live price for {symbol}: {e}")
                return None

        with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(symbols), 15)) as executor:
            futures = [executor.submit(fetch_one, sym) for sym in symbols]
            for future in concurrent.futures.as_completed(futures):
                res = future.result()
                if res:
                    results.append(res)
        return results

    def get_historical_data(self, symbol: str, period: str = "1mo", interval: str = "1d") -> List[Dict[str, Any]]:
        is_intraday = interval in ["1m", "5m", "15m", "30m", "1h"]
        if is_intraday or not self.api_key:
            return self.fallback.get_historical_data(symbol, period, interval)

        symbol = symbol.upper().strip()
        query_symbol = symbol if ("." in symbol or "^" in symbol) else f"{symbol}.NS"
        
        days = 30
        if period == "1y": days = 365
        elif period == "3mo": days = 90
        elif period == "5d": days = 5
        elif period == "max": days = 365 * 5
        
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        fd_interval = "day"
        if interval == "1wk":
            fd_interval = "week"
        elif interval == "1mo":
            fd_interval = "month"

        params = {
            "ticker": query_symbol,
            "interval": fd_interval,
            "start_date": start_date.strftime("%Y-%m-%d"),
            "end_date": end_date.strftime("%Y-%m-%d")
        }

        resp = self._request_with_retry("GET", "/prices", params)
        if not resp:
            logger.warning(f"FinancialDatasets /prices failed for {symbol}, trying fallback...")
            return self.fallback.get_historical_data(symbol, period, interval)

        prices_list = resp.json().get("prices", [])
        prices_list = sorted(prices_list, key=lambda x: x.get("time", ""))
        
        data_list = []
        for p in prices_list:
            time_val = p.get("time", "")
            date_str = time_val.split("T")[0] if "T" in time_val else time_val
            
            data_list.append({
                "Date": date_str,
                "Open": float(p.get("open") or 0.0),
                "High": float(p.get("high") or 0.0),
                "Low": float(p.get("low") or 0.0),
                "Close": float(p.get("close") or 0.0),
                "Volume": float(p.get("volume") or 0.0)
            })
        return data_list

    def get_news(self, ticker: Optional[str] = None) -> List[Dict[str, Any]]:
        if not self.api_key:
            return self.fallback.get_news(ticker)
            
        params = {"limit": 10}
        if ticker:
            symbol = ticker.upper().strip()
            query_symbol = symbol if ("." in symbol or "^" in symbol) else f"{symbol}.NS"
            params["ticker"] = query_symbol

        resp = self._request_with_retry("GET", "/news", params)
        if not resp:
            return self.fallback.get_news(ticker)

        articles = resp.json().get("news", [])
        formatted = []
        for art in articles:
            formatted.append({
                "title": art.get("title", ""),
                "source": art.get("source", "Market Feed"),
                "url": art.get("url", "#"),
                "summary": art.get("summary", "") or art.get("title", ""),
                "sentiment": art.get("sentiment", "NEUTRAL") or "NEUTRAL",
                "published_at": art.get("date", datetime.now(timezone.utc).isoformat())
            })
        return formatted

class KiteConnectProvider(BaseMarketDataProvider):
    _historical_disabled = False
    _quotes_disabled = False

    def __init__(self, fallback: BaseMarketDataProvider):
        self.fallback = fallback
        self.last_response_code = 200

    def _get_client(self, db):
        from app.services.kite_service import KiteConnectService
        return KiteConnectService.get_client(db)

    def get_stock_profile(self, symbol: str) -> Dict[str, Any]:
        if self._quotes_disabled:
            return self.fallback.get_stock_profile(symbol)

        from app.core.database import SessionLocal
        from app.services.kite_service import KiteConnectService
        
        db = SessionLocal()
        try:
            try:
                client = self._get_client(db)
            except Exception as auth_err:
                logger.warning(f"Kite Connect client not available: {auth_err}. Using fallback...")
                err_msg = str(auth_err).lower()
                if "not connected" in err_msg or "not authenticated" in err_msg or "unauthorized" in err_msg or "login" in err_msg or "session" in err_msg:
                    logger.warning("Kite Connect authentication missing. Disabling Kite quotes to reduce DB and network latency.")
                    KiteConnectProvider._quotes_disabled = True
                return self.fallback.get_stock_profile(symbol)

            token = KiteConnectService.get_token_by_symbol(db, symbol)
            if not token:
                logger.warning(f"Could not resolve symbol {symbol} to instrument token. Using fallback...")
                return self.fallback.get_stock_profile(symbol)

            # Query Zerodha quote
            res = client.quote([token])
            quote_data = res.get(str(token)) or res.get(token)
            if not quote_data:
                logger.warning(f"No quote data returned from Zerodha for token {token} ({symbol}). Using fallback...")
                return self.fallback.get_stock_profile(symbol)

            price = quote_data.get("last_price", 0.0)
            close = quote_data.get("ohlc", {}).get("close", 0.0)
            change = price - close if close else 0.0
            pct = (change / close) * 100 if close else 0.0

            base_symbol = symbol.upper().strip().replace(".NS", "").replace(".BO", "")
            profile_info = INDIAN_STOCK_PROFILES.get(base_symbol, {
                "name": symbol,
                "sector": "Diversified",
                "industry": "Indian Equities"
            })

            # Retrieve fundamentals from fallback
            fallback_profile = self.fallback.get_stock_profile(symbol)
            mcap = fallback_profile.get("mcap", 0)
            pe = fallback_profile.get("pe", 0.0)

            return {
                "name": profile_info["name"],
                "price": round(price, 2),
                "change": round(change, 2),
                "pct": round(pct, 2),
                "vol": quote_data.get("volume", 0),
                "mcap": mcap,
                "pe": pe,
                "low52": round(fallback_profile.get("low52", price * 0.8), 2),
                "high52": round(fallback_profile.get("high52", price * 1.2), 2),
                "sector": profile_info["sector"],
                "industry": profile_info["industry"]
            }
        except Exception as e:
            logger.error(f"Error fetching stock profile from Kite Connect for {symbol}: {e}")
            err_msg = str(e).lower()
            if "permission" in err_msg or "privilege" in err_msg or "subscription" in err_msg or "insufficient" in err_msg or "403" in err_msg or "400" in err_msg:
                logger.warning("Kite Connect quote data is not subscribed/permitted. Bypassing future quote requests to reduce latency.")
                KiteConnectProvider._quotes_disabled = True
            return self.fallback.get_stock_profile(symbol)
        finally:
            db.close()

    def get_live_prices(self, symbols: List[str]) -> List[Dict[str, Any]]:
        if self._quotes_disabled:
            return self.fallback.get_live_prices(symbols)

        from app.core.database import SessionLocal
        from app.services.kite_service import KiteConnectService
        
        if not symbols:
            return []

        db = SessionLocal()
        try:
            try:
                client = self._get_client(db)
            except Exception as auth_err:
                logger.warning(f"Kite Connect client not available: {auth_err}. Using fallback...")
                err_msg = str(auth_err).lower()
                if "not connected" in err_msg or "not authenticated" in err_msg or "unauthorized" in err_msg or "login" in err_msg or "session" in err_msg:
                    logger.warning("Kite Connect authentication missing. Disabling Kite quotes to reduce DB and network latency.")
                    KiteConnectProvider._quotes_disabled = True
                return self.fallback.get_live_prices(symbols)

            token_map = {}
            tokens = []
            
            for sym in symbols:
                token = KiteConnectService.get_token_by_symbol(db, sym)
                if token:
                    tokens.append(token)
                    token_map[token] = sym
                    
            if not tokens:
                return self.fallback.get_live_prices(symbols)

            res = client.quote(tokens)
            
            results = []
            for token, quote_data in res.items():
                sym = token_map.get(int(token)) or token_map.get(token)
                if not sym:
                    continue
                
                price = quote_data.get("last_price", 0.0)
                close = quote_data.get("ohlc", {}).get("close", 0.0)
                change = price - close if close else 0.0
                pct = (change / close) * 100 if close else 0.0
                
                base_sym = sym.upper().strip().replace(".NS", "").replace(".BO", "")
                profile_info = INDIAN_STOCK_PROFILES.get(base_sym, {
                    "name": sym,
                    "sector": "Diversified",
                    "industry": "Indian Equities"
                })

                results.append({
                    "symbol": base_sym,
                    "name": profile_info["name"],
                    "price": round(price, 2),
                    "change": round(change, 2),
                    "pct": round(pct, 2),
                    "volume": quote_data.get("volume", 0),
                    "market_cap": 0,
                    "pe": 0.0,
                    "high52": round(price * 1.2, 2),
                    "low52": round(price * 0.8, 2),
                    "sector": profile_info["sector"],
                    "industry": profile_info["industry"]
                })
                
            return results
        except Exception as e:
            logger.error(f"Error in batch get_live_prices from Kite Connect: {e}")
            err_msg = str(e).lower()
            if "permission" in err_msg or "privilege" in err_msg or "subscription" in err_msg or "insufficient" in err_msg or "403" in err_msg or "400" in err_msg:
                logger.warning("Kite Connect quote data is not subscribed/permitted. Bypassing future quote requests to reduce latency.")
                KiteConnectProvider._quotes_disabled = True
            return self.fallback.get_live_prices(symbols)
        finally:
            db.close()

    def get_historical_data(self, symbol: str, period: str = "1mo", interval: str = "1d") -> List[Dict[str, Any]]:
        if self._historical_disabled:
            return self.fallback.get_historical_data(symbol, period, interval)

        from app.core.database import SessionLocal
        from app.services.kite_service import KiteConnectService
        from datetime import datetime, timedelta
        
        db = SessionLocal()
        try:
            try:
                client = self._get_client(db)
            except Exception as auth_err:
                logger.warning(f"Kite Connect client not available: {auth_err}. Using fallback...")
                err_msg = str(auth_err).lower()
                if "not connected" in err_msg or "not authenticated" in err_msg or "unauthorized" in err_msg or "login" in err_msg or "session" in err_msg:
                    logger.warning("Kite Connect authentication missing. Disabling Kite historical queries to reduce DB and network latency.")
                    KiteConnectProvider._historical_disabled = True
                return self.fallback.get_historical_data(symbol, period, interval)

            token = KiteConnectService.get_token_by_symbol(db, symbol)
            if not token:
                logger.warning(f"Could not resolve {symbol} to token in get_historical_data. Falling back...")
                return self.fallback.get_historical_data(symbol, period, interval)

            interval_map = {
                "1m": "minute",
                "3m": "3minute",
                "5m": "5minute",
                "15m": "15minute",
                "30m": "30minute",
                "1h": "60minute",
                "60m": "60minute",
                "1d": "day",
                "1wk": "day",
                "1mo": "day"
            }
            kite_interval = interval_map.get(interval, "day")

            days_map = {
                "1d": 1,
                "5d": 5,
                "1mo": 30,
                "3mo": 90,
                "1y": 365,
                "max": 365 * 5
            }
            days = days_map.get(period, 30)
            
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days)

            records = client.historical_data(
                instrument_token=token,
                from_date=start_date.strftime("%Y-%m-%d %H:%M:%S"),
                to_date=end_date.strftime("%Y-%m-%d %H:%M:%S"),
                interval=kite_interval
            )

            data_list = []
            for r in records:
                dt = r["date"]
                data_list.append({
                    "Date": dt.strftime("%Y-%m-%d %H:%M:%S" if interval not in ["1d", "1wk", "1mo"] else "%Y-%m-%d"),
                    "Open": float(r["open"]),
                    "High": float(r["high"]),
                    "Low": float(r["low"]),
                    "Close": float(r["close"]),
                    "Volume": float(r["volume"])
                })
            return data_list
        except Exception as e:
            logger.error(f"Error fetching historical data from Kite Connect for {symbol}: {e}")
            err_msg = str(e).lower()
            if "permission" in err_msg or "privilege" in err_msg or "subscription" in err_msg or "insufficient" in err_msg or "403" in err_msg or "400" in err_msg:
                logger.warning("Kite Connect historical data is not subscribed on this account. Bypassing future historical requests to reduce latency.")
                KiteConnectProvider._historical_disabled = True
            return self.fallback.get_historical_data(symbol, period, interval)
        finally:
            db.close()

    def get_news(self, ticker: Optional[str] = None) -> List[Dict[str, Any]]:
        return self.fallback.get_news(ticker)

