from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Optional
from app.api.deps import get_current_active_user
from app.core.database import get_db
from app.models.models import Alert, User, AuditLog
from app.schemas.schemas import AlertCreate, AlertOut
from app.services.alerts import AlertsEngine

router = APIRouter(prefix="/alerts", tags=["alerts"])

@router.get("", response_model=List[AlertOut])
def get_alerts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Retrieve all active/inactive stock alerts for the current user."""
    return db.query(Alert).filter(Alert.user_id == current_user.id).order_by(Alert.created_at.desc()).all()

@router.get("/history")
def get_alerts_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Retrieve historical alert trigger logs for the authenticated user."""
    logs = db.query(AuditLog).filter(
        AuditLog.user_id == current_user.id,
        AuditLog.action == "ALERT_TRIGGERED"
    ).order_by(AuditLog.timestamp.desc()).all()
    
    return [
        {
            "id": log.id,
            "timestamp": log.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            "details": log.details
        }
        for log in logs
    ]

@router.post("", response_model=AlertOut, status_code=status.HTTP_201_CREATED)
def create_alert(
    alert_in: AlertCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Create a new stock/technical indicator/portfolio alert monitor."""
    alert = Alert(
        user_id=current_user.id,
        stock_symbol=alert_in.stock_symbol.upper().strip(),
        alert_type=alert_in.alert_type,
        condition=alert_in.condition or "ABOVE",
        target_value=alert_in.target_value,
        is_active=True,
        is_triggered=False
    )
    db.add(alert)
    db.commit()
    db.refresh(alert)
    
    log = AuditLog(
        user_id=current_user.id,
        action="ALERT_CREATE",
        details=f"Created alert #{alert.id} for {alert.stock_symbol}: {alert.alert_type} {alert.condition} {alert.target_value}"
    )
    db.add(log)
    db.commit()
    
    return alert

@router.put("/{alert_id}", response_model=AlertOut)
def update_alert(
    alert_id: int,
    alert_in: AlertCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Update alert monitoring details by ID."""
    alert = db.query(Alert).filter(
        Alert.id == alert_id, Alert.user_id == current_user.id
    ).first()
    
    if not alert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert not found"
        )
        
    alert.stock_symbol = alert_in.stock_symbol.upper().strip()
    alert.alert_type = alert_in.alert_type
    alert.condition = alert_in.condition
    alert.target_value = alert_in.target_value
    alert.is_active = True # reactivate alert upon modification
    alert.is_triggered = False
    
    db.add(alert)
    db.commit()
    db.refresh(alert)
    
    log = AuditLog(
        user_id=current_user.id,
        action="ALERT_UPDATE",
        details=f"Updated alert #{alert.id} for {alert.stock_symbol}: {alert.alert_type} {alert.condition} {alert.target_value}"
    )
    db.add(log)
    db.commit()
    
    return alert

@router.post("/trigger-scan")
def trigger_alert_scan(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Manually invoke the alerts verification checker. Useful for Sandbox updates."""
    triggered_count = AlertsEngine.check_and_trigger_alerts(db)
    return {"message": f"Scan completed. {triggered_count} alerts triggered."}

@router.delete("/{alert_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_alert(
    alert_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Delete a stock alert monitor by ID."""
    alert = db.query(Alert).filter(
        Alert.id == alert_id, Alert.user_id == current_user.id
    ).first()
    
    if not alert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert not found"
        )
        
    db.delete(alert)
    db.commit()
    return None
