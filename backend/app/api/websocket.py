import json
import asyncio
import logging
from datetime import datetime, timezone
from typing import Dict, Set, List, Any
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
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
        
        # Try to connect to Redis
        try:
            import redis
            # Parse settings.REDIS_URL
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
        # Send only to clients who are subscribed to this symbol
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

# Background generator task
async def generate_market_ticks():
    global polling_interval, consecutive_successes
    logger.info("Starting WebSocket background market data ticker...")
    while True:
        try:
            # 1. Gather all unique subscribed symbols
            all_subscribed = set()
            for subs in manager.subscriptions.values():
                all_subscribed.update(subs)
                
            if all_subscribed:
                symbols_list = list(all_subscribed)
                # Fetch latest real price ticks
                prices = MarketDataService.get_live_prices(symbols_list)
                
                # Check status code of the active provider to handle rate limits adaptively
                provider = get_active_provider()
                status_code = getattr(provider, "last_response_code", 200)
                
                if status_code == 429:
                    consecutive_successes = 0
                    if polling_interval == 5.0:
                        polling_interval = 10.0
                        logger.warning("Rate limit hit. Downgrading WebSocket background polling to 10s.")
                    elif polling_interval == 10.0:
                        polling_interval = 60.0
                        logger.warning("Persistent rate limit hit. Downgrading WebSocket background polling to 60s.")
                else:
                    consecutive_successes += 1
                    # Recover speed after 10 consecutive successful poll iterations
                    if consecutive_successes >= 10:
                        consecutive_successes = 0
                        if polling_interval == 60.0:
                            polling_interval = 10.0
                            logger.info("Market data connection stabilized. Upgrading polling rate to 10s.")
                        elif polling_interval == 10.0:
                            polling_interval = 5.0
                            logger.info("Market data connection stabilized. Upgrading polling rate to 5s.")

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
                    
                    # Direct local broadcast
                    await manager.broadcast_tick(sym, tick)
                    
            await asyncio.sleep(polling_interval)
        except Exception as e:
            logger.error(f"Error in generate_market_ticks: {e}")
            await asyncio.sleep(2.0)

# Redis listener task (only active if Redis is connected)
async def redis_pubsub_listener():
    if not manager.use_redis:
        return
        
    logger.info("Starting Redis Pub/Sub WebSocket listener loop...")
    pubsub = manager.redis_client.pubsub()
    pubsub.psubscribe("market:ticks:*")
    pubsub.subscribe("alerts:triggered")
    
    while True:
        try:
            # Check for Redis messages non-blocking
            message = pubsub.get_message(ignore_subscribe_messages=True, timeout=0.1)
            if message:
                channel = message["channel"]
                data = json.loads(message["data"])
                
                if channel == "alerts:triggered":
                    # Broadcast triggered alert to all active connections
                    msg_text = json.dumps(data)
                    for ws in manager.active_connections:
                        try:
                            await ws.send_text(msg_text)
                        except Exception:
                            pass
                else:
                    # Extract symbol from channel name 'market:ticks:RELIANCE'
                    symbol = channel.split(":")[-1]
                    # Broadcast the message to all local websocket clients subscribed to this symbol
                    await manager.broadcast_tick(symbol, data)
            await asyncio.sleep(0.05)
        except Exception as e:
            logger.error(f"Error in Redis pubsub listener: {e}")
            await asyncio.sleep(1.0)

@router.websocket("/stocks")
async def websocket_stocks_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        while True:
            # Expecting messages: {"action": "subscribe", "symbols": ["RELIANCE", "TCS"]}
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
                action = msg.get("action")
                symbols = msg.get("symbols", [])
                
                if action == "subscribe":
                    await manager.subscribe(websocket, symbols)
                    # Respond with confirmation and immediate quotes if available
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
