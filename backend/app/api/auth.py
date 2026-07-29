import logging
import random
from datetime import datetime, timezone, timedelta
from fastapi import APIRouter, Depends, HTTPException, status, Request, BackgroundTasks
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.database import get_db
from app.core.security import get_password_hash, verify_password, create_access_token
from app.api.deps import get_current_active_user
from app.models.models import User, Watchlist
from app.schemas.schemas import (
    UserCreate, UserOut, Token, UserUpdate, UserPreferences,
    ForgotPasswordRequest, ResetPasswordRequest
)
from app.services.email_service import EmailService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["auth"])

# In-memory password reset store (email: (code, expiration_time))
reset_codes = {}

def parse_user_agent(ua_string: str):
    ua_string = ua_string or ""
    browser = "Unknown Browser"
    if "Chrome" in ua_string:
        browser = "Google Chrome"
    elif "Safari" in ua_string:
        browser = "Safari"
    elif "Firefox" in ua_string:
        browser = "Mozilla Firefox"
    elif "Edge" in ua_string:
        browser = "Microsoft Edge"
        
    os_name = "Unknown OS"
    if "Windows" in ua_string:
        os_name = "Windows"
    elif "Macintosh" in ua_string:
        os_name = "macOS"
    elif "Linux" in ua_string:
        os_name = "Linux"
    elif "Android" in ua_string:
        os_name = "Android"
    elif "iPhone" in ua_string:
        os_name = "iOS"
        
    device = "Desktop"
    if "Mobile" in ua_string or "Android" in ua_string or "iPhone" in ua_string:
        device = "Mobile"
        
    return browser, os_name, device

@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register_user(
    user_in: UserCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    # Check if user already exists
    user = db.query(User).filter(User.email == user_in.email).first()
    if user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A user with this email address already exists in the system.",
        )
        
    hashed_password = get_password_hash(user_in.password)
    new_user = User(
        email=user_in.email,
        hashed_password=hashed_password,
        full_name=user_in.full_name,
        role="admin" if db.query(User).count() == 0 else "user", # First user is Admin
        preferences={
            "theme": "dark",
            "preferred_currency": "USD",
            "preferred_market": "US",
            "timezone": "UTC",
            "notify_email": True,
            "notify_push": False
        }
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    
    # Auto-create a default watchlist for new users
    default_watchlist = Watchlist(
        name="My First Watchlist",
        symbols="RELIANCE,TCS,INFY,SBIN,ITC",
        user_id=new_user.id
    )
    db.add(default_watchlist)
    db.commit()
    
    # Send welcome email asynchronously via BackgroundTasks
    background_tasks.add_task(
        EmailService.send_registration_email,
        new_user.email,
        new_user.full_name or new_user.email
    )
    
    return new_user

@router.post("/login", response_model=Token)
def login_user(
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    form_data: OAuth2PasswordRequestForm = Depends()
):
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    elif not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Inactive user"
        )
        
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        user.email, expires_delta=access_token_expires
    )
    
    # Parse login agent details for security warning email
    ua = request.headers.get("user-agent", "")
    ip = request.client.host if request.client else "Unknown IP"
    browser, os_name, device = parse_user_agent(ua)
    
    # IST datetime formatting
    IST = timezone(timedelta(hours=5, minutes=30))
    now_ist = datetime.now(timezone.utc).astimezone(IST)
    date_str = now_ist.strftime("%d-%m-%Y")
    time_str = now_ist.strftime("%I:%M %p IST")
    
    # Send login warning asynchronously via BackgroundTasks
    background_tasks.add_task(
        EmailService.send_login_notification,
        user.email,
        user.full_name or user.email,
        browser,
        os_name,
        ip,
        device,
        date_str,
        time_str
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user
    }

@router.get("/me", response_model=UserOut)
def read_user_me(current_user: User = Depends(get_current_active_user)):
    return current_user

@router.put("/me", response_model=UserOut)
def update_user_me(
    user_in: UserUpdate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    if user_in.email is not None:
        existing_user = db.query(User).filter(User.email == user_in.email).first()
        if existing_user and existing_user.id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already in use"
            )
        current_user.email = user_in.email
        
    if user_in.full_name is not None:
        current_user.full_name = user_in.full_name
        
    password_changed = False
    if user_in.password is not None:
        current_user.hashed_password = get_password_hash(user_in.password)
        password_changed = True
        
    if user_in.preferences is not None:
        current_user.preferences = user_in.preferences.dict()
        
    db.add(current_user)
    db.commit()
    db.refresh(current_user)
    
    if password_changed:
        background_tasks.add_task(
            EmailService.send_password_changed_email,
            current_user.email,
            current_user.full_name or current_user.email
        )
        
    return current_user

@router.post("/password-reset/request", status_code=status.HTTP_200_OK)
def request_password_reset(
    req: ForgotPasswordRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    user = db.query(User).filter(User.email == req.email).first()
    if not user:
        return {"message": "If the account exists, a password reset code has been sent."}
        
    code = f"{random.randint(100000, 999999)}"
    expiration = datetime.now(timezone.utc) + timedelta(minutes=15)
    reset_codes[user.email] = (code, expiration)
    
    background_tasks.add_task(
        EmailService.send_password_reset_email,
        user.email,
        user.full_name or user.email,
        code
    )
    return {"message": "Verification code has been successfully dispatched."}

@router.post("/password-reset/confirm", status_code=status.HTTP_200_OK)
def confirm_password_reset(
    req: ResetPasswordRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db)
):
    if req.email not in reset_codes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No password reset request found for this email."
        )
        
    code, expiration = reset_codes[req.email]
    if datetime.now(timezone.utc) > expiration:
        del reset_codes[req.email]
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password reset code has expired."
        )
        
    if code != req.code.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid password reset code."
        )
        
    user = db.query(User).filter(User.email == req.email).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found."
        )
        
    user.hashed_password = get_password_hash(req.new_password)
    db.add(user)
    db.commit()
    
    del reset_codes[req.email]
    
    background_tasks.add_task(
        EmailService.send_password_changed_email,
        user.email,
        user.full_name or user.email
    )
    
    return {"message": "Password has been successfully reset."}
