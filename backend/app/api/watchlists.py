from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.api.deps import get_current_active_user
from app.core.database import get_db
from app.models.models import Watchlist, User
from app.schemas.schemas import WatchlistCreate, WatchlistOut, WatchlistUpdate
from app.services.market_data import MarketDataService

router = APIRouter(prefix="/watchlists", tags=["watchlists"])

def validate_watchlist_symbols(symbols_str: str):
    if not symbols_str:
        return
    symbols = [s.strip().upper() for s in symbols_str.split(",") if s.strip()]
    for symbol in symbols:
        if not MarketDataService.is_indian_symbol(symbol):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"This platform currently supports only NSE and BSE listed companies. Symbol '{symbol}' is unsupported."
            )

@router.get("", response_model=List[WatchlistOut])
def get_watchlists(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    return db.query(Watchlist).filter(Watchlist.user_id == current_user.id).all()

@router.post("", response_model=WatchlistOut, status_code=status.HTTP_201_CREATED)
def create_watchlist(
    watchlist_in: WatchlistCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    validate_watchlist_symbols(watchlist_in.symbols)
    
    watchlist = Watchlist(
        name=watchlist_in.name,
        symbols=watchlist_in.symbols,
        user_id=current_user.id
    )
    db.add(watchlist)
    db.commit()
    db.refresh(watchlist)
    return watchlist

@router.get("/{watchlist_id}")
def get_watchlist_details(
    watchlist_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    watchlist = db.query(Watchlist).filter(
        Watchlist.id == watchlist_id, Watchlist.user_id == current_user.id
    ).first()
    
    if not watchlist:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Watchlist not found"
        )
        
    symbols = [s.strip().upper() for s in watchlist.symbols.split(",") if s.strip()]
    
    prices = []
    if symbols:
        prices = MarketDataService.get_live_prices(symbols)
        
    return {
        "id": watchlist.id,
        "name": watchlist.name,
        "symbols": watchlist.symbols,
        "prices": prices
    }

@router.put("/{watchlist_id}", response_model=WatchlistOut)
def update_watchlist(
    watchlist_id: int,
    watchlist_in: WatchlistUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    watchlist = db.query(Watchlist).filter(
        Watchlist.id == watchlist_id, Watchlist.user_id == current_user.id
    ).first()
    
    if not watchlist:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Watchlist not found"
        )
        
    if watchlist_in.name is not None:
        watchlist.name = watchlist_in.name
    if watchlist_in.symbols is not None:
        validate_watchlist_symbols(watchlist_in.symbols)
        cleaned_symbols = ",".join([s.strip().upper() for s in watchlist_in.symbols.split(",") if s.strip()])
        watchlist.symbols = cleaned_symbols
        
    db.add(watchlist)
    db.commit()
    db.refresh(watchlist)
    return watchlist

@router.delete("/{watchlist_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_watchlist(
    watchlist_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    watchlist = db.query(Watchlist).filter(
        Watchlist.id == watchlist_id, Watchlist.user_id == current_user.id
    ).first()
    
    if not watchlist:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Watchlist not found"
        )
        
    db.delete(watchlist)
    db.commit()
    return None
