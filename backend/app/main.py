import logging
import asyncio
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from app.api.deps import get_current_active_user
from app.models.models import User
from app.services.email_service import EmailService

from app.core.config import settings
from app.core.database import engine, Base, SessionLocal
from app.api import (
    auth, stocks, watchlists, portfolios, alerts, ai,
    backtest, news, admin, websocket, kite, notifications, terminal
)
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
app.include_router(notifications.router, prefix=settings.API_V1_STR)
app.include_router(ai.router, prefix=settings.API_V1_STR)
app.include_router(backtest.router, prefix=settings.API_V1_STR)
app.include_router(news.router, prefix=settings.API_V1_STR)
app.include_router(admin.router, prefix=settings.API_V1_STR)
app.include_router(terminal.router, prefix=settings.API_V1_STR)
app.include_router(websocket.router)

# --- Background Task Scheduler for Local Dev ---
alerts_check_interval = 10.0

async def start_alerts_scheduler():
    global alerts_check_interval
    from app.services.market_data import get_active_provider
    logger.info("Starting alerts engine background task...")
    while True:
        try:
            db = SessionLocal()
            try:
                triggered = AlertsEngine.check_and_trigger_alerts(db)
                if triggered > 0:
                    logger.info(f"Background check triggered {triggered} alerts.")
            except Exception as check_err:
                logger.error(f"Error in alerts check: {check_err}")
            finally:
                db.close()
            
            # Check for API limitations (e.g. rate limits 429)
            provider = get_active_provider()
            status_code = getattr(provider, "last_response_code", 200)
            
            if status_code == 429:
                if alerts_check_interval == 10.0:
                    alerts_check_interval = 30.0
                    logger.warning("Alerts check rate limited (429). Downgrading to 30s.")
                elif alerts_check_interval == 30.0:
                    alerts_check_interval = 60.0
                    logger.warning("Persistent alerts check rate limited (429). Downgrading to 60s.")
            else:
                # Slowly recover if successful
                if alerts_check_interval == 60.0:
                    alerts_check_interval = 30.0
                    logger.info("Rate limits subsided. Upgraded alerts check to 30s.")
                elif alerts_check_interval == 30.0:
                    alerts_check_interval = 10.0
                    logger.info("Rate limits subsided. Upgraded alerts check to 10s.")
                    
        except Exception as e:
            logger.error(f"Alerts scheduler loop exception: {e}")
        await asyncio.sleep(alerts_check_interval)

@app.on_event("startup")
def startup_event():
    logger.info("Scheduling Background Market Sync & WebSocket data streams...")
    from app.services.market_sync import (
        start_high_priority_sync_loop,
        start_medium_priority_sync_loop,
        start_low_priority_sync_loop
    )
    asyncio.create_task(start_high_priority_sync_loop())
    asyncio.create_task(start_medium_priority_sync_loop())
    asyncio.create_task(start_low_priority_sync_loop())
    asyncio.create_task(websocket.generate_market_ticks())
    asyncio.create_task(websocket.redis_pubsub_listener())
    asyncio.create_task(websocket.sync_kite_ticker_subscriptions())
    asyncio.create_task(start_alerts_scheduler())

@app.on_event("shutdown")
def shutdown_event():
    logger.info("Shutting down development servers...")

@app.get("/")
def read_root():
    return {
        "status": "online",
        "name": settings.PROJECT_NAME,
        "version": "1.0.0",
        "sandbox_mode": settings.SANDBOX_MODE
    }

@app.post("/api/email/test")
@app.post("/api/v1/email/test")
def send_test_email_endpoint(
    current_user: User = Depends(get_current_active_user)
):
    try:
        # Run synchronously to give client real-time connection diagnostic report
        EmailService.send_registration_email(
            to_email=current_user.email,
            username=current_user.full_name or current_user.email
        )
        return {"status": "Success", "message": f"Test welcome email sent successfully to {current_user.email}."}
    except Exception as e:
        import traceback
        error_msg = str(e)
        logger.error(f"Test email failed: {error_msg}\\n{traceback.format_exc()}")
        return {"status": "Failure", "message": f"Failed to send email: {error_msg}"}
