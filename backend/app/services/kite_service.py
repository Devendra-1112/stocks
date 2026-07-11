import sys
# Mock Twisted and Autobahn if not installed to prevent import crashes for KiteTicker
try:
    import twisted
    import autobahn
except ImportError:
    DummyClass1 = type('DummyClass1', (object,), {})
    DummyClass2 = type('DummyClass2', (object,), {})
    DummyClass3 = type('DummyClass3', (object,), {})
    sys.modules['twisted'] = type('Dummy', (object,), {'internet': type('Dummy', (object,), {'protocol': type('Dummy', (object,), {'ReconnectingClientFactory': DummyClass3})()})()})()
    sys.modules['twisted.internet'] = type('Dummy', (object,), {'reactor': DummyClass1, 'ssl': DummyClass1})()
    sys.modules['twisted.python'] = type('Dummy', (object,), {'log': DummyClass1})()
    sys.modules['twisted.internet.protocol'] = type('Dummy', (object,), {'ReconnectingClientFactory': DummyClass3})()
    sys.modules['autobahn'] = type('Dummy', (object,), {'twisted': type('Dummy', (object,), {'websocket': type('Dummy', (object,), {'WebSocketClientProtocol': DummyClass1, 'WebSocketClientFactory': DummyClass2, 'connectWS': DummyClass1})()})()})()
    sys.modules['autobahn.twisted'] = type('Dummy', (object,), {'websocket': type('Dummy', (object,), {'WebSocketClientProtocol': DummyClass1, 'WebSocketClientFactory': DummyClass2, 'connectWS': DummyClass1})()})()
    sys.modules['autobahn.twisted.websocket'] = type('Dummy', (object,), {'WebSocketClientProtocol': DummyClass1, 'WebSocketClientFactory': DummyClass2, 'connectWS': DummyClass1})()

from kiteconnect import KiteConnect

import logging
import csv
import requests
import io
import redis
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional
from sqlalchemy.orm import Session

from app.core.config import settings

from app.models.models import InstrumentMaster, KiteSession
from app.services.cache_service import RedisCacheService

logger = logging.getLogger(__name__)

class KiteNotAuthenticatedException(Exception):
    pass

class KiteConnectService:
    _kite_client: Optional[KiteConnect] = None
    _symbol_to_token_cache: Dict[str, int] = {}
    _token_to_symbol_cache: Dict[int, str] = {}

    # Standard fallback mappings for popular indices and NSE/BSE stock symbols
    # to guarantee basic functionality even before the instrument master is synced.
    FALLBACK_MAPPINGS = {
        "NIFTY 50": 256265,
        "NSEI": 256265,
        "SENSEX": 265,
        "BSESN": 265,
        "NIFTY BANK": 260105,
        "BANKNIFTY": 260105,
        "NSEBANK": 260105,
        "NIFTY IT": 262665,
        "CNXIT": 262665,

        "INDIA VIX": 264969,
        "INDIAVIX": 264969,
        "RELIANCE": 738561,
        "TCS": 2953217,
        "INFY": 408065,
        "SBIN": 779521,
        "ITC": 424961,
        "HDFCBANK": 341249,
        "ICICIBANK": 1080321,
        "BHARTIAIRTEL": 2714625,
        "LICI": 2985729,
        "TATAMOTORS": 884737,
        "WIPRO": 969473,
        "AXISBANK": 1510401,
        "HINDUNILVR": 341761,
        "LT": 2939649,
        "KOTAKBANK": 4920321,
        "M&M": 519937,
        "SUNPHARMA": 857857,
        "NTPC": 2977281,
        "ONGC": 633601,
        "MARUTI": 2815745,
        "POWERGRID": 3834113,
        "BAJFINANCE": 81153,
        "BAJAJFINSV": 4268545,
        "COALINDIA": 5215745,
        "BPCL": 134657,
        "IOC": 415745,
        "GAIL": 1207553,
        "TATAPOWER": 877569,
        "TATASTEEL": 895745,
        "JSWSTEEL": 3001857,
        "HINDALCO": 348929,
        "VEDL": 784129,
        "ULTRACEMCO": 2952193,
        "ASIANPAINT": 60033,
        "TITAN": 897537,
        "NESTLEIND": 4544513,
        "BRITANNIA": 140545,
        "TRENT": 5012481,
        "ZOMATO": 1292033,
        "PAYTM": 3317761
    }

    @classmethod
    def get_access_token(cls, db: Session) -> Optional[str]:
        """Retrieve active Kite access token from Redis or DB."""
        # 1. Try Redis Cache
        try:
            token = RedisCacheService.get("kite:access_token")
            if token:
                return token
        except Exception as e:
            logger.warning(f"Error reading access token from Redis: {e}")

        # 2. Try DB
        session_record = db.query(KiteSession).order_by(KiteSession.created_at.desc()).first()
        if session_record:
            # Check if token is older than 24 hours (approximate daily session expiry check)
            age = datetime.utcnow() - session_record.created_at.replace(tzinfo=None)
            if age.total_seconds() < 24 * 3600:
                # Save to Redis
                try:
                    RedisCacheService.set("kite:access_token", session_record.access_token, ttl=24 * 3600)
                except Exception as e:
                    logger.warning(f"Error caching access token in Redis: {e}")
                return session_record.access_token
            else:
                logger.warning("Stored Kite session has expired (older than 24h).")
        return None

    @classmethod
    def set_access_token(cls, db: Session, access_token: str) -> None:
        """Save a new Kite access token to Redis and DB."""
        # 1. Save to DB
        db.query(KiteSession).delete() # Keep only the active session
        new_session = KiteSession(
            access_token=access_token,
            created_at=datetime.utcnow()
        )
        db.add(new_session)
        db.commit()

        # 2. Save to Redis
        try:
            RedisCacheService.set("kite:access_token", access_token, ttl=24 * 3600)
        except Exception as e:
            logger.warning(f"Error caching access token in Redis: {e}")

        # Reset active client so it picks up the new token
        cls._kite_client = None

    @classmethod
    def get_client(cls, db: Session) -> KiteConnect:
        """Get or initialize the KiteConnect client."""
        if not settings.KITE_API_KEY:
            raise ValueError("KITE_API_KEY environment variable is not configured.")

        if cls._kite_client is None:
            client = KiteConnect(api_key=settings.KITE_API_KEY)
            access_token = cls.get_access_token(db)
            if not access_token:
                raise KiteNotAuthenticatedException("Zerodha account is not connected. Please log in.")
            client.set_access_token(access_token)
            cls._kite_client = client

        return cls._kite_client

    @classmethod
    def get_token_by_symbol(cls, db: Session, symbol: str) -> Optional[int]:
        """Resolve a trading symbol (e.g. RELIANCE, RELIANCE.NS) to its instrument token."""
        sym_clean = symbol.upper().strip().replace(".NS", "").replace(".BO", "").replace("^", "")
        
        # 1. Try memory cache
        if sym_clean in cls._symbol_to_token_cache:
            return cls._symbol_to_token_cache[sym_clean]

        # 2. Try DB lookup
        db_instrument = db.query(InstrumentMaster).filter(
            InstrumentMaster.tradingsymbol == sym_clean
        ).first()
        
        if db_instrument:
            cls._symbol_to_token_cache[sym_clean] = db_instrument.instrument_token
            cls._token_to_symbol_cache[db_instrument.instrument_token] = sym_clean
            return db_instrument.instrument_token

        # 3. Fallback to hardcoded mappings
        fallback = cls.FALLBACK_MAPPINGS.get(sym_clean)
        if fallback:
            cls._symbol_to_token_cache[sym_clean] = fallback
            cls._token_to_symbol_cache[fallback] = sym_clean
            return fallback

        return None

    @classmethod
    def get_symbol_by_token(cls, db: Session, token: int) -> Optional[str]:
        """Resolve an instrument token back to a trading symbol."""
        # 1. Try memory cache
        if token in cls._token_to_symbol_cache:
            return cls._token_to_symbol_cache[token]

        # 2. Try DB lookup
        db_instrument = db.query(InstrumentMaster).filter(
            InstrumentMaster.instrument_token == token
        ).first()
        
        if db_instrument:
            cls._token_to_symbol_cache[token] = db_instrument.tradingsymbol
            cls._symbol_to_token_cache[db_instrument.tradingsymbol] = token
            return db_instrument.tradingsymbol

        # 3. Try fallback lookup
        for sym, tok in cls.FALLBACK_MAPPINGS.items():
            if tok == token:
                cls._token_to_symbol_cache[token] = sym
                cls._symbol_to_token_cache[sym] = token
                return sym

        return None

    @classmethod
    def sync_instruments(cls, db: Session) -> int:
        """Download Zerodha instrument list, parse it, and populate the database."""
        url = "https://api.kite.trade/instruments"
        resp = requests.get(url, timeout=30)
        if resp.status_code != 200:
            raise Exception(f"Failed to download instruments from Zerodha: HTTP {resp.status_code}")

        # Clear existing mappings
        cls._symbol_to_token_cache.clear()
        cls._token_to_symbol_cache.clear()

        # Parse CSV
        csv_file = io.StringIO(resp.text)
        reader = csv.DictReader(csv_file)
        
        db.query(InstrumentMaster).delete()
        db.commit()

        batch = []
        count = 0
        
        for row in reader:
            exchange = row.get("exchange", "").upper()
            segment = row.get("segment", "").upper()
            inst_type = row.get("instrument_type", "").upper()
            
            # Filter: NSE/BSE Equities and Indices
            if exchange in ["NSE", "BSE"]:
                if inst_type == "EQ" or segment == "INDICES":
                    # Parse numerical fields
                    token = int(row["instrument_token"])
                    exch_token = int(row["exchange_token"]) if row.get("exchange_token") else None
                    strike = float(row["strike"]) if row.get("strike") else 0.0
                    tick_size = float(row["tick_size"]) if row.get("tick_size") else 0.05
                    lot_size = int(row["lot_size"]) if row.get("lot_size") else 1
                    
                    inst = {
                        "instrument_token": token,
                        "exchange_token": exch_token,
                        "tradingsymbol": row["tradingsymbol"],
                        "name": row.get("name") or row["tradingsymbol"],
                        "expiry": row.get("expiry") or None,
                        "strike": strike,
                        "tick_size": tick_size,
                        "lot_size": lot_size,
                        "instrument_type": inst_type,
                        "segment": segment,
                        "exchange": exchange
                    }
                    batch.append(inst)
                    count += 1
                    
                    # Batch inserts to reduce database round-trips
                    if len(batch) >= 1000:
                        db.bulk_insert_mappings(InstrumentMaster, batch)
                        db.commit()
                        batch = []

        if batch:
            db.bulk_insert_mappings(InstrumentMaster, batch)
            db.commit()

        logger.info(f"Synchronized {count} instruments from Zerodha.")
        return count
