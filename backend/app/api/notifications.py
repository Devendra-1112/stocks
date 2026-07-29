from fastapi import APIRouter, Depends, HTTPException, status, Body
from sqlalchemy.orm import Session
from typing import List, Optional
from app.api.deps import get_current_active_user
from app.core.database import get_db
from app.models.models import Notification, User
from app.schemas.schemas import NotificationOut

router = APIRouter(prefix="/notifications", tags=["notifications"])

@router.get("", response_model=List[NotificationOut])
def get_notifications(
    type: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Retrieve notifications list for current authenticated user. Filter optionally by category type."""
    query = db.query(Notification).filter(Notification.user_id == current_user.id)
    if type:
        query = query.filter(Notification.type == type.upper().strip())
    return query.order_by(Notification.created_at.desc()).all()

@router.put("/read")
def mark_notifications_read(
    notification_ids: Optional[List[int]] = Body(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Mark specific notification IDs as read, or all if none provided."""
    query = db.query(Notification).filter(Notification.user_id == current_user.id)
    if notification_ids:
        query = query.filter(Notification.id.in_(notification_ids))
    
    notifications = query.all()
    for n in notifications:
        n.is_read = True
        db.add(n)
    db.commit()
    return {"message": f"Successfully marked {len(notifications)} notifications as read."}

@router.delete("")
def delete_notifications(
    notification_ids: List[int] = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Delete a list of notifications by ID."""
    notifications = db.query(Notification).filter(
        Notification.user_id == current_user.id,
        Notification.id.in_(notification_ids)
    ).all()
    
    count = len(notifications)
    for n in notifications:
        db.delete(n)
    db.commit()
    return {"message": f"Successfully deleted {count} notifications."}
