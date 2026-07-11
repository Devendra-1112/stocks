import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from apscheduler.schedulers.background import BackgroundScheduler

import asyncio
from app.core.config import settings
from app.core.database import engine, Base, SessionLocal
from app.api import auth, stocks, watchlists, portfolios, alerts, ai, backtest, news, admin, websocket, kite
from app.services.alerts import AlertsEngine

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Create database tables (automatic SQLite schema creation)
try:
    Base.metadata.create_all(bind=engine)
    logger.info("Successfully created database tables.")
except Exception as e:
    logger.error(f"Error initializing database tables: {e}")

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json"
)

# CORS configuration to allow local React app
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For dev, allow all. In prod, lock to client domain
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount APIRouter routes
app.include_router(auth.router, prefix=settings.API_V1_STR)
app.include_router(kite.router, prefix=settings.API_V1_STR)
app.include_router(stocks.router, prefix=settings.API_V1_STR)
app.include_router(watchlists.router, prefix=settings.API_V1_STR)
app.include_router(portfolios.router, prefix=settings.API_V1_STR)
app.include_router(alerts.router, prefix=settings.API_V1_STR)
app.include_router(ai.router, prefix=settings.API_V1_STR)
app.include_router(backtest.router, prefix=settings.API_V1_STR)
app.include_router(news.router, prefix=settings.API_V1_STR)
app.include_router(admin.router, prefix=settings.API_V1_STR)
app.include_router(websocket.router)

# --- Background Task Scheduler for Local Dev ---
def run_alerts_check():
    db = SessionLocal()
    try:
        triggered = AlertsEngine.check_and_trigger_alerts(db)
        if triggered > 0:
            logger.info(f"Background check triggered {triggered} alerts.")
    except Exception as e:
        logger.error(f"Error in background alerts task: {e}")
    finally:
        db.close()

scheduler = BackgroundScheduler()
scheduler.add_job(run_alerts_check, "interval", seconds=15)

@app.on_event("startup")
def startup_event():
    logger.info("Starting background scheduler...")
    scheduler.start()
    logger.info("Scheduling WebSocket market data streams...")
    asyncio.create_task(websocket.generate_market_ticks())
    asyncio.create_task(websocket.redis_pubsub_listener())
    asyncio.create_task(websocket.sync_kite_ticker_subscriptions())


@app.on_event("shutdown")
def shutdown_event():
    logger.info("Shutting down background scheduler...")
    scheduler.shutdown()

@app.get("/")
def read_root():
    return {
        "status": "online",
        "name": settings.PROJECT_NAME,
        "version": "1.0.0",
        "sandbox_mode": settings.SANDBOX_MODE
    }
