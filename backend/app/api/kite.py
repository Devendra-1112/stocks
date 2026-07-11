import logging
from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.config import settings
from app.services.kite_service import KiteConnectService, KiteNotAuthenticatedException
from app.api.deps import get_current_active_user
from app.services.cache_service import RedisCacheService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/kite", tags=["kite"])

@router.get("/login")
def kite_login(redirect_uri: str = Query(None)):
    """Initiate Zerodha Kite Connect OAuth flow."""
    if not settings.KITE_API_KEY:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Kite Connect API key is not configured on the server."
        )

    # Save target redirect URI (e.g., frontend admin dashboard) in Redis to redirect back later
    if redirect_uri:
        try:
            RedisCacheService.set("kite:redirect_target", redirect_uri, ttl=300) # 5 minutes expiry
        except Exception as e:
            logger.warning(f"Failed to cache kite redirect target in Redis: {e}")

    kite_auth_url = f"https://kite.zerodha.com/connect/login?api_key={settings.KITE_API_KEY}&v=3"
    return {"login_url": kite_auth_url}

@router.get("/callback")
def kite_callback(request_token: str = Query(None), db: Session = Depends(get_db)):
    """Callback endpoint for Zerodha redirect authentication."""
    if not request_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing request_token query parameter."
        )

    try:
        from kiteconnect import KiteConnect
        kite = KiteConnect(api_key=settings.KITE_API_KEY)
        session = kite.generate_session(request_token, api_secret=settings.KITE_API_SECRET)
        access_token = session["access_token"]
        
        KiteConnectService.set_access_token(db, access_token)
        logger.info("Successfully authenticated Kite Connect session.")
        
        # Load the frontend redirect target cached earlier
        target_url = None
        try:
            target_url = RedisCacheService.get("kite:redirect_target")
            if target_url:
                RedisCacheService.delete("kite:redirect_target")
        except Exception as e:
            logger.warning(f"Error fetching redirect target from Redis: {e}")

        # Fallback to local admin dashboard if no redirect target was saved
        if not target_url:
            target_url = "http://localhost:5173/admin?kite_auth=success"
        else:
            # Ensure it has success flag
            connector = "&" if "?" in target_url else "?"
            target_url = f"{target_url}{connector}kite_auth=success"

        return RedirectResponse(url=target_url)
    except Exception as e:
        logger.error(f"Error in Kite Connect callback: {e}")
        # Redirect back to admin page with error info
        target_url = "http://localhost:5173/admin?kite_auth=failed"
        return RedirectResponse(url=target_url)

@router.get("/status")
def kite_status(db: Session = Depends(get_db), current_user = Depends(get_current_active_user)):
    """Check whether the Kite session is authenticated and ready."""
    try:
        token = KiteConnectService.get_access_token(db)
        if not token:
            return {"authenticated": False, "msg": "No active access token found."}
        
        # Validate client connection
        client = KiteConnectService.get_client(db)
        # Fast profile test query
        client.profile()
        return {"authenticated": True, "msg": "Zerodha Kite Connect is active."}
    except KiteNotAuthenticatedException:
        return {"authenticated": False, "msg": "Kite session is not authenticated."}
    except Exception as e:
        return {"authenticated": False, "msg": f"Kite session validation failed: {str(e)}"}

@router.post("/sync-instruments")
def sync_instruments(db: Session = Depends(get_db), current_user = Depends(get_current_active_user)):
    """Trigger instrument master list download and synchronization."""
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin accounts can synchronize instruments."
        )

    try:
        count = KiteConnectService.sync_instruments(db)
        return {
            "status": "success",
            "message": f"Successfully synchronized {count} instruments from Zerodha Master list.",
            "count": count
        }
    except Exception as e:
        logger.error(f"Error synchronizing instruments: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to synchronize instruments: {str(e)}"
        )
