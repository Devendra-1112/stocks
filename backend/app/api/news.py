from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from datetime import datetime, timedelta, timezone
from typing import List, Optional
from app.api.deps import get_current_active_user
from app.core.database import get_db
from app.models.models import NewsBookmark, User
from app.schemas.schemas import NewsBookmarkCreate, NewsBookmarkOut
from app.services.market_data import MarketDataService
import random

router = APIRouter(prefix="/news", tags=["news"])

MOCK_NEWS_ARTICLES = [
    {
        "title": "RBI Repo Rate Holds Steady at 6.5% Following Inflation Committee Meeting",
        "source": "Moneycontrol Markets",
        "url": "https://example.com/rbi-repo-rate",
        "summary": "The Reserve Bank of India decided to keep the benchmark repo rate unchanged at 6.5% for the sixth consecutive meeting as domestic CPI levels remain near targets.",
        "sentiment": "POSITIVE",
        "published_at": "2026-07-06T14:30:00Z"
    },
    {
        "title": "SEBI Clarifies Short-Selling Guidelines for Institutional Mutual Funds",
        "source": "Economic Times Markets",
        "url": "https://example.com/sebi-short-selling",
        "summary": "The Securities and Exchange Board of India released fresh operational guidelines regarding FII short positions, clarifying margin requirements.",
        "sentiment": "NEUTRAL",
        "published_at": "2026-07-06T10:15:00Z"
    },
    {
        "title": "Indian IT Services Gain as Q1 Deal Pipeline Reaches Record Highs",
        "source": "CNBC-TV18 News",
        "url": "https://example.com/it-pipeline",
        "summary": "Top Indian IT exporters like TCS, Wipro, and Infosys reported strong additions to their multi-year digital transformation deal pipelines, lifting market sentiments.",
        "sentiment": "POSITIVE",
        "published_at": "2026-07-05T18:00:00Z"
    },
    {
        "title": "Union Budget Direct CapEx Allocation Set to Boost Road & Railway Stocks",
        "source": "Business Standard Markets",
        "url": "https://example.com/union-budget-capex",
        "summary": "Analysts anticipate high double-digit allocations for railways and capital infrastructure projects in the upcoming Union Budget, benefiting engineering majors.",
        "sentiment": "POSITIVE",
        "published_at": "2026-07-05T08:45:00Z"
    },
    {
        "title": "Promoter Share Pledging Rises in SME Component Manufacturers",
        "source": "LiveMint Markets",
        "url": "https://example.com/promoter-pledge-sme",
        "summary": "SEBI filings reveal a marginal increase in share pledging by mid-size manufacturing promoters, leading to minor volatility in associated smallcap symbols.",
        "sentiment": "NEGATIVE",
        "published_at": "2026-07-04T12:00:00Z"
    }
]

from app.models.models import NewsBookmark, NewsArticle, User

@router.get("")
def get_latest_news(
    symbol: Optional[str] = Query(None),
    limit: int = Query(24, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user = Depends(get_current_active_user)
):
    """Retrieve Indian market news from local database."""
    query = db.query(NewsArticle)
    
    if symbol:
        symbol = symbol.upper().strip()
        if not MarketDataService.is_indian_symbol(symbol):
            raise HTTPException(status_code=400, detail="This platform currently supports only Indian stocks (NSE/BSE).")
        query = query.filter((NewsArticle.symbol == symbol) | (NewsArticle.headline.like(f"%{symbol}%")))
        
    db_articles = query.order_by(NewsArticle.published_at.desc()).limit(limit).all()
    if db_articles:
        return [
            {
                "title": a.headline,
                "url": a.url,
                "summary": a.summary,
                "sentiment": a.sentiment,
                "sentiment_score": a.sentiment_score,
                "impact": a.impact,
                "published_at": a.published_at.isoformat() if a.published_at else "",
                "source": a.source or "Economic Times",
                "category": a.category or "markets"
            }
            for a in db_articles
        ]
        
    return MarketDataService.get_news(symbol, limit=limit)

@router.get("/bookmarks", response_model=List[NewsBookmarkOut])
def get_bookmarks(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    return db.query(NewsBookmark).filter(NewsBookmark.user_id == current_user.id).all()

@router.post("/bookmarks", response_model=NewsBookmarkOut, status_code=status.HTTP_201_CREATED)
def add_bookmark(
    bookmark_in: NewsBookmarkCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    bookmark = NewsBookmark(
        user_id=current_user.id,
        title=bookmark_in.title,
        url=bookmark_in.url,
        source=bookmark_in.source,
        published_at=bookmark_in.published_at,
        summary=bookmark_in.summary,
        sentiment=bookmark_in.sentiment
    )
    db.add(bookmark)
    db.commit()
    db.refresh(bookmark)
    return bookmark

@router.delete("/bookmarks/{bookmark_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_bookmark(
    bookmark_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user)
):
    bookmark = db.query(NewsBookmark).filter(
        NewsBookmark.id == bookmark_id, NewsBookmark.user_id == current_user.id
    ).first()
    if not bookmark:
        raise HTTPException(status_code=404, detail="Bookmark not found")
    db.delete(bookmark)
    db.commit()
    return None

@router.get("/calendar/earnings")
def get_earnings_calendar(current_user = Depends(get_current_active_user)):
    """Retrieve Indian corporate earnings results calendar."""
    today = datetime.now()
    return [
        {"symbol": "RELIANCE", "company": "Reliance Industries Ltd.", "date": (today + timedelta(days=2)).strftime("%Y-%m-%d"), "eps_estimate": 28.50, "eps_actual": None, "revenue_estimate": "2.1L Cr", "revenue_actual": None},
        {"symbol": "TCS", "company": "Tata Consultancy Services Ltd.", "date": (today + timedelta(days=4)).strftime("%Y-%m-%d"), "eps_estimate": 32.20, "eps_actual": None, "revenue_estimate": "61.5K Cr", "revenue_actual": None},
        {"symbol": "INFY", "company": "Infosys Ltd.", "date": (today + timedelta(days=6)).strftime("%Y-%m-%d"), "eps_estimate": 16.40, "eps_actual": None, "revenue_estimate": "38.2K Cr", "revenue_actual": None},
        {"symbol": "SBIN", "company": "State Bank of India", "date": (today - timedelta(days=5)).strftime("%Y-%m-%d"), "eps_estimate": 15.60, "eps_actual": 17.82, "revenue_estimate": "98.4K Cr", "revenue_actual": "1.02L Cr", "surprise": "+14.2%"}
    ]

@router.get("/calendar/economic")
def get_economic_calendar(current_user = Depends(get_current_active_user)):
    """Retrieve economic data releases calendar strictly for India."""
    today = datetime.now()
    return [
        {"event": "RBI Repo Rate Decision", "country": "IN", "date": (today + timedelta(days=1)).strftime("%Y-%m-%d %H:%M"), "previous": "6.50%", "forecast": "6.50%"},
        {"event": "CPI Inflation (YoY)", "country": "IN", "date": (today + timedelta(days=3)).strftime("%Y-%m-%d %H:%M"), "previous": "4.85%", "forecast": "4.70%"},
        {"event": "WPI Inflation (YoY)", "country": "IN", "date": (today + timedelta(days=4)).strftime("%Y-%m-%d %H:%M"), "previous": "0.26%", "forecast": "0.32%"},
        {"event": "GDP Growth Rate (QoQ)", "country": "IN", "date": (today - timedelta(days=5)).strftime("%Y-%m-%d %H:%M"), "previous": "8.4%", "actual": "8.1%", "forecast": "8.2%"},
        {"event": "Fiscal Deficit (Target)", "country": "IN", "date": (today + timedelta(days=10)).strftime("%Y-%m-%d %H:%M"), "previous": "5.1%", "forecast": "4.9%"}
    ]
