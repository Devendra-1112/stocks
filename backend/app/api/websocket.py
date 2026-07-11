import json
import asyncio
import logging
from datetime import datetime, timezone
from typing import Dict, Set, List, Any
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session
from app.services.market_data import MarketDataService, get_active_provider
from app.core.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/ws", tags=["websocket"])

# Adaptive polling state
polling_interval = 5.0
consecutive_successes = 0

class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
        self.subscriptions: Dict[WebSocket, Set[str]] = {}
        self.redis_client = None
        self.use_redis = False
        self.loop = None
        
        try:
            import redis
            self.redis_client = redis.from_url(settings.REDIS_URL, decode_responses=True)
            self.redis_client.ping()
            self.use_redis = True
            logger.info("Successfully connected to Redis for WebSocket Pub/Sub.")
        except Exception as e:
            logger.warning(f"Could not connect to Redis: {e}. Falling back to in-memory pub/sub.")

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        self.subscriptions[websocket] = set()
        logger.info(f"WebSocket client connected. Total connections: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        if websocket in self.subscriptions:
            del self.subscriptions[websocket]
        logger.info(f"WebSocket client disconnected. Total connections: {len(self.active_connections)}")

    async def subscribe(self, websocket: WebSocket, symbols: List[str]):
        if websocket in self.subscriptions:
            for symbol in symbols:
                self.subscriptions[websocket].add(symbol.upper().strip())
            logger.info(f"Subscriptions updated: {self.subscriptions[websocket]}")

    async def unsubscribe(self, websocket: WebSocket, symbols: List[str]):
        if websocket in self.subscriptions:
            for symbol in symbols:
                clean_sym = symbol.upper().strip()
                if clean_sym in self.subscriptions[websocket]:
                    self.subscriptions[websocket].remove(clean_sym)
            logger.info(f"Subscriptions updated: {self.subscriptions[websocket]}")

    async def broadcast_tick(self, symbol: str, tick_data: Dict[str, Any]):
        message = json.dumps(tick_data)
        disconnected_sockets = []
        
        for ws in self.active_connections:
            subs = self.subscriptions.get(ws, set())
            base_symbol = symbol.upper().replace(".NS", "").replace(".BO", "")
            if symbol in subs or base_symbol in subs:
                try:
                    await ws.send_text(message)
                except Exception:
                    disconnected_sockets.append(ws)
                    
        for ws in disconnected_sockets:
            self.disconnect(ws)

manager = ConnectionManager()

# --- KiteTicker WebSocket Stream Manager ---
import threading

class KiteTickerManager:
    _kws = None
    _subscribed_tokens: Set[int] = set()
    _lock = threading.Lock()

    @classmethod
    def get_ticker(cls, db: Session):
        with cls._lock:
            if cls._kws is not None:
                return cls._kws
            
            try:
                token = KiteConnectService.get_access_token(db)
                if not token:
                    return None
                
                from kiteconnect import KiteTicker
                cls._kws = KiteTicker(
                    api_key=settings.KITE_API_KEY,
                    access_token=token
                )
                
                cls._kws.on_ticks = cls._on_ticks
                cls._kws.on_connect = cls._on_connect
                cls._kws.on_close = cls._on_close
                cls._kws.on_error = cls._on_error
                cls._kws.on_reconnect = cls._on_reconnect
                
                cls._kws.connect(threaded=True)
                logger.info("KiteTicker background thread started.")
                return cls._kws
            except Exception as e:
                logger.error(f"Error starting KiteTicker: {e}")
                cls._kws = None
                return None

    @classmethod
    def is_active(cls) -> bool:
        return cls._kws is not None and cls._kws.is_connected()

    @classmethod
    def _on_ticks(cls, ws, ticks):
        from app.core.database import SessionLocal
        from app.services.kite_service import KiteConnectService
        db = SessionLocal()
        try:
            for tick in ticks:
                token = tick.get("instrument_token")
                if not token:
                    continue
                
                sym = KiteConnectService.get_symbol_by_token(db, token)
                if not sym:
                    continue
                
                price = tick.get("last_price", 0.0)
                change = tick.get("change", 0.0)
                
                tick_payload = {
                    "type": "ticker",
                    "symbol": sym,
                    "price": price,
                    "change": change,
                    "pct": tick.get("change_percent") or 0.0,
                    "volume": tick.get("volume_traded") or tick.get("volume") or 0,
                    "timestamp": datetime.now(timezone.utc).isoformat()
                }
                
                # Publish to Redis
                if manager.use_redis:
                    try:
                        manager.redis_client.publish(f"market:ticks:{sym}", json.dumps(tick_payload))
                    except Exception as re:
                        logger.warning(f"Redis publish error: {re}")
                
                # Direct broadcast
                if manager.loop:
                    asyncio.run_coroutine_threadsafe(
                        manager.broadcast_tick(sym, tick_payload),
                        manager.loop
                    )
        except Exception as e:
            logger.error(f"Error in on_ticks callback: {e}")
        finally:
            db.close()

    @classmethod
    def _on_connect(cls, ws, response):
        logger.info("KiteTicker websocket connected. Subscribing to tokens...")
        if cls._subscribed_tokens:
            ws.subscribe(list(cls._subscribed_tokens))
            ws.set_mode(ws.MODE_FULL, list(cls._subscribed_tokens))

    @classmethod
    def _on_close(cls, ws, code, reason):
        logger.warning(f"KiteTicker connection closed: {code} - {reason}")

    @classmethod
    def _on_error(cls, ws, code, reason):
        logger.error(f"KiteTicker error: {code} - {reason}")

    @classmethod
    def _on_reconnect(cls, ws, attempts_count):
        logger.info(f"KiteTicker reconnecting, attempt {attempts_count}...")

    @classmethod
    def update_subscriptions(cls, db: Session, target_tokens: Set[int]):
        with cls._lock:
            # Try to initialize ticker if not done yet
            if cls._kws is None:
                cls.get_ticker(db)
            
            if cls._kws is None or not cls._kws.is_connected():
                return
            
            to_subscribe = target_tokens - cls._subscribed_tokens
            to_unsubscribe = cls._subscribed_tokens - target_tokens
            
            if to_subscribe:
                try:
                    cls._kws.subscribe(list(to_subscribe))
                    cls._kws.set_mode(cls._kws.MODE_FULL, list(to_subscribe))
                    cls._subscribed_tokens.update(to_subscribe)
                    logger.info(f"KiteTicker subscribed to tokens: {list(to_subscribe)}")
                except Exception as e:
                    logger.error(f"KiteTicker subscription error: {e}")
                
            if to_unsubscribe:
                try:
                    cls._kws.unsubscribe(list(to_unsubscribe))
                    cls._subscribed_tokens.difference_update(to_unsubscribe)
                    logger.info(f"KiteTicker unsubscribed from tokens: {list(to_unsubscribe)}")
                except Exception as e:
                    logger.error(f"KiteTicker unsubscription error: {e}")


# --- Background Subscriptions Synchronizer ---
async def sync_kite_ticker_subscriptions():
    """Sync websocket subscriptions dynamically with the background KiteTicker client."""
    from app.core.database import SessionLocal
    from app.services.kite_service import KiteConnectService
    
    logger.info("Starting KiteTicker subscriptions sync loop...")
    while True:
        try:
            all_subscribed_symbols = set()
            for subs in manager.subscriptions.values():
                all_subscribed_symbols.update(subs)
                
            if all_subscribed_symbols:
                db = SessionLocal()
                try:
                    target_tokens = set()
                    for sym in all_subscribed_symbols:
                        token = KiteConnectService.get_token_by_symbol(db, sym)
                        if token:
                            target_tokens.add(token)
                            
                    if target_tokens:
                        KiteTickerManager.update_subscriptions(db, target_tokens)
                except Exception as db_err:
                    logger.error(f"Error in dynamic subscription sync DB lookup: {db_err}")
                finally:
                    db.close()
            await asyncio.sleep(3.0)
        except Exception as e:
            logger.error(f"Error in sync_kite_ticker_subscriptions: {e}")
            await asyncio.sleep(5.0)


# --- Polling Fallback Generator Task ---
async def generate_market_ticks():
    global polling_interval, consecutive_successes
    logger.info("Starting WebSocket background market data polling fallback...")
    while True:
        try:
            # If KiteTicker is active, pause polling to save API calls
            if KiteTickerManager.is_active():
                await asyncio.sleep(5.0)
                continue
                
            all_subscribed = set()
            for subs in manager.subscriptions.values():
                all_subscribed.update(subs)
                
            if all_subscribed:
                symbols_list = list(all_subscribed)
                prices = MarketDataService.get_live_prices(symbols_list)
                
                provider = get_active_provider()
                status_code = getattr(provider, "last_response_code", 200)
                
                if status_code == 429:
                    consecutive_successes = 0
                    if polling_interval == 5.0:
                        polling_interval = 10.0
                        logger.warning("Rate limit hit. Polling downgraded to 10s.")
                    elif polling_interval == 10.0:
                        polling_interval = 60.0
                        logger.warning("Persistent rate limit hit. Polling downgraded to 60s.")
                else:
                    consecutive_successes += 1
                    if consecutive_successes >= 10:
                        consecutive_successes = 0
                        if polling_interval == 60.0:
                            polling_interval = 10.0
                        elif polling_interval == 10.0:
                            polling_interval = 5.0

                for price_data in prices:
                    sym = price_data["symbol"]
                    tick = {
                        "type": "ticker",
                        "symbol": sym,
                        "price": price_data["price"],
                        "change": price_data["change"],
                        "pct": price_data["pct"],
                        "volume": price_data["volume"],
                        "timestamp": datetime.now(timezone.utc).isoformat()
                    }
                    
                    if manager.use_redis:
                        manager.redis_client.publish(f"market:ticks:{sym}", json.dumps(tick))
                    
                    await manager.broadcast_tick(sym, tick)
                    
            await asyncio.sleep(polling_interval)
        except Exception as e:
            logger.error(f"Error in generate_market_ticks polling loop: {e}")
            await asyncio.sleep(2.0)


# --- Redis Message Listener Task ---
async def redis_pubsub_listener():
    if not manager.use_redis:
        return
        
    logger.info("Starting Redis Pub/Sub WebSocket listener loop...")
    pubsub = manager.redis_client.pubsub()
    pubsub.psubscribe("market:ticks:*")
    pubsub.subscribe("alerts:triggered")
    
    while True:
        try:
            message = pubsub.get_message(ignore_subscribe_messages=True, timeout=0.1)
            if message:
                channel = message["channel"]
                data = json.loads(message["data"])
                
                if channel == "alerts:triggered":
                    msg_text = json.dumps(data)
                    for ws in manager.active_connections:
                        try:
                            await ws.send_text(msg_text)
                        except Exception:
                            pass
                else:
                    symbol = channel.split(":")[-1]
                    await manager.broadcast_tick(symbol, data)
            await asyncio.sleep(0.05)
        except Exception as e:
            logger.error(f"Error in Redis pubsub listener: {e}")
            await asyncio.sleep(1.0)


@router.websocket("/stocks")
async def websocket_stocks_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    # Save the running event loop to ConnectionManager
    manager.loop = asyncio.get_running_loop()
    try:
        while True:
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
                action = msg.get("action")
                symbols = msg.get("symbols", [])
                
                if action == "subscribe":
                    await manager.subscribe(websocket, symbols)
                    current_prices = MarketDataService.get_live_prices(symbols)
                    for p in current_prices:
                        await websocket.send_json({
                            "type": "ticker",
                            "symbol": p["symbol"],
                            "price": p["price"],
                            "change": p["change"],
                            "pct": p["pct"],
                            "volume": p["volume"],
                            "timestamp": datetime.now(timezone.utc).isoformat()
                        })
                elif action == "unsubscribe":
                    await manager.unsubscribe(websocket, symbols)
            except Exception as parse_err:
                logger.error(f"WebSocket parse error: {parse_err}")
                await websocket.send_json({"type": "error", "message": "Invalid message format"})
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket unexpected error: {e}")
        manager.disconnect(websocket)

