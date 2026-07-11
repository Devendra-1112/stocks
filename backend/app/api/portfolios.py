import csv
import io
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session
from typing import List, Dict, Any
from datetime import datetime
from app.api.deps import get_current_active_user
from app.core.database import get_db
from app.models.models import PortfolioHolding, User, AuditLog
from app.schemas.schemas import HoldingCreate, HoldingOut, HoldingUpdate, PortfolioSummary, PortfolioSummaryOut
from app.services.market_data import MarketDataService
from app.services.ai_service import AIService

router = APIRouter(prefix="/portfolios", tags=["portfolio"])

@router.get("/holdings", response_model=List[HoldingOut])
def get_portfolio_holdings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    holdings = db.query(PortfolioHolding).filter(PortfolioHolding.user_id == current_user.id).all()
    
    holding_outs = []
    
    for holding in holdings:
        profile = MarketDataService.get_stock_profile(holding.symbol)
        curr_price = profile["price"]
        
        # Calculations
        cost_basis = holding.quantity * holding.buy_price
        current_value = holding.quantity * curr_price
        gain_loss = current_value - cost_basis
        gain_loss_percent = (gain_loss / cost_basis * 100) if cost_basis else 0.0
        
        # Map to holding output schema
        holding_outs.append(
            HoldingOut(
                id=holding.id,
                user_id=holding.user_id,
                symbol=holding.symbol,
                quantity=holding.quantity,
                buy_price=holding.buy_price,
                purchase_date=holding.purchase_date,
                current_price=curr_price,
                current_value=round(current_value, 2),
                cost_basis=round(cost_basis, 2),
                gain_loss=round(gain_loss, 2),
                gain_loss_percent=round(gain_loss_percent, 2)
            )
        )
        
    return holding_outs

@router.get("/summary", response_model=PortfolioSummaryOut)
def get_portfolio_summary_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    holdings = db.query(PortfolioHolding).filter(PortfolioHolding.user_id == current_user.id).all()
    
    total_investment = 0.0
    total_current_value = 0.0
    
    for holding in holdings:
        profile = MarketDataService.get_stock_profile(holding.symbol)
        curr_price = profile["price"]
        
        cost_basis = holding.quantity * holding.buy_price
        current_value = holding.quantity * curr_price
        
        total_investment += cost_basis
        total_current_value += current_value
        
    total_profit_loss = total_current_value - total_investment
    total_profit_loss_pct = (total_profit_loss / total_investment * 100) if total_investment else 0.0
    
    return {
        "total_investment": round(total_investment, 2),
        "current_value": round(total_current_value, 2),
        "total_gain_loss": round(total_profit_loss, 2),
        "total_gain_loss_percent": round(total_profit_loss_pct, 2)
    }

@router.post("/holdings", response_model=HoldingOut, status_code=status.HTTP_201_CREATED)
def add_portfolio_holding(
    holding_in: HoldingCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    symbol = holding_in.symbol.upper().strip()
    if not MarketDataService.is_indian_symbol(symbol):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This platform currently supports only NSE and BSE listed companies."
        )
    
    holding = PortfolioHolding(
        user_id=current_user.id,
        symbol=symbol,
        quantity=holding_in.quantity,
        buy_price=holding_in.buy_price,
        purchase_date=holding_in.purchase_date or datetime.utcnow()
    )
    db.add(holding)
    db.commit()
    db.refresh(holding)
    
    log = AuditLog(
        user_id=current_user.id,
        action="PORTFOLIO_ADD_HOLDING",
        details=f"Added holding of {holding.quantity} shares of {symbol} at {holding.buy_price}"
    )
    db.add(log)
    db.commit()
    
    return holding

@router.put("/holdings/{holding_id}", response_model=HoldingOut)
def edit_portfolio_holding(
    holding_id: int,
    holding_in: HoldingUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    holding = db.query(PortfolioHolding).filter(
        PortfolioHolding.id == holding_id, PortfolioHolding.user_id == current_user.id
    ).first()
    
    if not holding:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Holding position not found."
        )
        
    if holding_in.quantity is not None:
        holding.quantity = holding_in.quantity
    if holding_in.buy_price is not None:
        holding.buy_price = holding_in.buy_price
    if holding_in.purchase_date is not None:
        holding.purchase_date = holding_in.purchase_date
        
    db.add(holding)
    db.commit()
    db.refresh(holding)
    return holding

@router.delete("/holdings/{holding_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_portfolio_holding(
    holding_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    holding = db.query(PortfolioHolding).filter(
        PortfolioHolding.id == holding_id, PortfolioHolding.user_id == current_user.id
    ).first()
    
    if not holding:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Holding position not found."
        )
        
    db.delete(holding)
    db.commit()
    return None

@router.get("/analyze")
def get_portfolio_ai_analysis(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    holdings = db.query(PortfolioHolding).filter(PortfolioHolding.user_id == current_user.id).all()
    
    if not holdings:
        return {
            "diversification_score": 0,
            "risk_level": "Low",
            "sector_exposure_summary": "Your portfolio is empty.",
            "suggestions": ["Add assets to receive AI portfolio insights."],
            "rebalancing_tips": "Get started by adding initial stock transactions."
        }
        
    holdings_data = []
    for h in holdings:
        holdings_data.append({
            "symbol": h.symbol,
            "quantity": h.quantity,
            "buy_price": h.buy_price
        })
        
    # Analyze portfolio using AI Service
    return AIService.analyze_portfolio(holdings_data)

@router.post("/import")
def import_holdings_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    """Import stock transactions from CSV. Format: symbol,quantity,buy_price"""
    contents = file.file.read().decode("utf-8")
    io_string = io.StringIO(contents)
    reader = csv.reader(io_string)
    
    # Check headers
    headers = next(reader, None)
    # Basic validation
    if not headers or len(headers) < 3:
        raise HTTPException(status_code=400, detail="Invalid CSV format. Must contain columns: symbol, quantity, buy_price")
        
    holdings_added = 0
    for row in reader:
        if len(row) < 3:
            continue
        try:
            symbol = row[0].upper().strip()
            quantity = float(row[1])
            buy_price = float(row[2])
            
            holding = PortfolioHolding(
                user_id=current_user.id,
                symbol=symbol,
                quantity=quantity,
                buy_price=buy_price,
                purchase_date=datetime.utcnow()
            )
            db.add(holding)
            holdings_added += 1
        except Exception:
            continue
            
    db.commit()
    return {"message": f"Successfully imported {holdings_added} holdings."}

@router.get("/export")
def export_holdings_csv(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    holdings = db.query(PortfolioHolding).filter(PortfolioHolding.user_id == current_user.id).all()
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["symbol", "quantity", "buy_price", "purchase_date"])
    
    for holding in holdings:
        date_str = holding.purchase_date.strftime("%Y-%m-%d") if holding.purchase_date else ""
        writer.writerow([holding.symbol, holding.quantity, holding.buy_price, date_str])
        
    output.seek(0)
    response = StreamingResponse(io.BytesIO(output.getvalue().encode("utf-8")), media_type="text/csv")
    response.headers["Content-Disposition"] = "attachment; filename=portfolio_holdings.csv"
    return response
