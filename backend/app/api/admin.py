from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Dict, Any
from app.api.deps import get_current_admin_user
from app.core.database import get_db
from app.models.models import User, Watchlist, Alert, PortfolioHolding, AuditLog

router = APIRouter(prefix="/admin", tags=["admin"])

@router.get("/stats")
def get_system_stats(
    db: Session = Depends(get_db),
    admin_user: User = Depends(get_current_admin_user)
):
    """Retrieve high-level system indicators and dynamic logs (Admin only)."""
    user_count = db.query(User).count()
    watchlist_count = db.query(Watchlist).count()
    alert_count = db.query(Alert).count()
    active_alerts = db.query(Alert).filter(Alert.is_active == True).count()
    holdings_count = db.query(PortfolioHolding).count()
    
    # Audit log statistics
    recent_logs = db.query(AuditLog).order_by(AuditLog.timestamp.desc()).limit(10).all()
    
    # Count real events from audit table
    portfolio_events = db.query(AuditLog).filter(AuditLog.action.like("PORTFOLIO_%")).count()
    alert_created_events = db.query(AuditLog).filter(AuditLog.action == "ALERT_CREATE").count()
    alert_triggered_events = db.query(AuditLog).filter(AuditLog.action == "ALERT_TRIGGERED").count()
    
    return {
        "users": user_count,
        "watchlists": watchlist_count,
        "total_alerts": alert_count,
        "active_alerts": active_alerts,
        "holdings": holdings_count,
        "system_health": "Healthy",
        "api_usage": {
            "portfolio_actions": portfolio_events,
            "alerts_created": alert_created_events,
            "alerts_triggered": alert_triggered_events
        },
        "logs": [
            {
                "id": log.id,
                "user_id": log.user_id,
                "action": log.action,
                "timestamp": log.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                "details": log.details
            } for log in recent_logs
        ]
    }
