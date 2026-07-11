from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List
from app.api.deps import get_current_active_user
from app.core.database import get_db
from app.models.models import BacktestReport, User, AuditLog
from app.schemas.schemas import BacktestRequest, BacktestReportOut
from app.services.backtest import BacktestService

router = APIRouter(prefix="/backtest", tags=["backtest"])

@router.post("/run", response_model=BacktestReportOut)
def run_strategy_backtest(
    req: BacktestRequest,
    current_user: User = Depends(get_current_active_user)
):
    try:
        report = BacktestService.run_backtest(
            symbol=req.symbol.upper().strip(),
            strategy=req.strategy,
            start_date=req.start_date,
            end_date=req.end_date,
            short_window=req.short_window,
            long_window=req.long_window,
            rsi_lower=req.rsi_lower,
            rsi_upper=req.rsi_upper
        )
        return report
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Backtesting engine error: {str(e)}"
        )

@router.get("/reports", response_model=List[BacktestReportOut])
def get_saved_reports(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    return db.query(BacktestReport).filter(BacktestReport.user_id == current_user.id).order_by(BacktestReport.created_at.desc()).all()

@router.post("/reports", response_model=BacktestReportOut, status_code=status.HTTP_201_CREATED)
def save_backtest_report(
    report_in: BacktestReportOut,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    report = BacktestReport(
        user_id=current_user.id,
        symbol=report_in.symbol,
        strategy=report_in.strategy,
        start_date=report_in.start_date,
        end_date=report_in.end_date,
        profit_loss_pct=report_in.profit_loss_pct,
        win_rate=report_in.win_rate,
        max_drawdown=report_in.max_drawdown,
        sharpe_ratio=report_in.sharpe_ratio,
        equity_curve=report_in.equity_curve,
        trade_history=report_in.trade_history
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    
    log = AuditLog(
        user_id=current_user.id,
        action="BACKTEST_REPORT_SAVE",
        details=f"Saved backtest run for {report.symbol} using {report.strategy} strategy."
    )
    db.add(log)
    db.commit()
    
    return report
