import logging
from typing import Dict, List, Any
from app.services.market_data import MarketDataService

logger = logging.getLogger(__name__)

class PortfolioContextService:
    @classmethod
    def calculate_portfolio_context(cls, holdings: List[Any]) -> Dict[str, Any]:
        """
        Calculate mathematical portfolio metrics for prompt context and AI insights.
        """
        if not holdings:
            return {
                "total_investment": 0.0,
                "current_value": 0.0,
                "overall_profit": 0.0,
                "overall_profit_pct": 0.0,
                "todays_profit": 0.0,
                "todays_profit_pct": 0.0,
                "sector_allocation": {},
                "risk_score": 0.0,
                "diversification_score": 0.0,
                "top_gainers": [],
                "top_losers": [],
                "portfolio_health": "Empty",
                "health_description": "No holdings found. Please add stocks to your portfolio."
            }

        total_investment = 0.0
        current_value = 0.0
        todays_profit = 0.0
        
        enriched_holdings = []
        sectors = {}
        
        symbols = list(set(h.symbol.upper().strip() for h in holdings))
        prices_list = MarketDataService.get_live_prices(symbols)
        prices_map = {item["symbol"].upper(): item for item in prices_list}

        for h in holdings:
            try:
                symbol = h.symbol.upper().strip()
                if symbol in prices_map:
                    profile = prices_map[symbol]
                    curr_price = profile.get("price", 0.0)
                    daily_change = profile.get("change", 0.0)
                    daily_pct = profile.get("pct", 0.0)
                    name = profile.get("name", symbol)
                    sector = profile.get("sector", "Diversified")
                    industry = profile.get("industry", "Indian Equities")
                else:
                    profile = MarketDataService.get_stock_profile(symbol)
                    curr_price = profile.get("price", 0.0)
                    daily_change = profile.get("change", 0.0)
                    daily_pct = profile.get("pct", 0.0)
                    name = profile.get("name", symbol)
                    sector = profile.get("sector", "Diversified")
                    industry = profile.get("industry", "Indian Equities")
                
                qty = float(h.quantity)
                buy_price = float(h.buy_price)
                
                cost_basis = qty * buy_price
                curr_val = qty * curr_price
                overall_pnl = curr_val - cost_basis
                overall_pnl_pct = (overall_pnl / cost_basis * 100) if cost_basis else 0.0
                
                today_pnl = qty * daily_change

                total_investment += cost_basis
                current_value += curr_val
                todays_profit += today_pnl

                enriched_holding = {
                    "symbol": symbol,
                    "name": name,
                    "quantity": qty,
                    "buy_price": buy_price,
                    "current_price": curr_price,
                    "cost_basis": round(cost_basis, 2),
                    "current_value": round(curr_val, 2),
                    "overall_gain": round(overall_pnl, 2),
                    "overall_gain_percent": round(overall_pnl_pct, 2),
                    "today_gain": round(today_pnl, 2),
                    "today_gain_percent": round(daily_pct, 2),
                    "sector": sector,
                    "industry": industry
                }
                enriched_holdings.append(enriched_holding)
                
                sectors[sector] = sectors.get(sector, 0.0) + curr_val

            except Exception as e:
                logger.error(f"Error enriching portfolio holding {h.symbol if hasattr(h, 'symbol') else h}: {e}")

        if current_value == 0:
            return {
                "total_investment": round(total_investment, 2),
                "current_value": 0.0,
                "overall_profit": 0.0,
                "overall_profit_pct": 0.0,
                "todays_profit": 0.0,
                "todays_profit_pct": 0.0,
                "sector_allocation": {},
                "risk_score": 0.0,
                "diversification_score": 0.0,
                "top_gainers": [],
                "top_losers": [],
                "portfolio_health": "Empty",
                "health_description": "Portfolio value is zero."
            }

        overall_profit = current_value - total_investment
        overall_profit_pct = (overall_profit / total_investment * 100) if total_investment else 0.0
        
        todays_profit_pct = (todays_profit / total_investment * 100) if total_investment else 0.0

        # Calculate Sector Allocation
        sector_allocation = {}
        for sec, val in sectors.items():
            sector_allocation[sec] = {
                "value": round(val, 2),
                "percentage": round((val / current_value * 100), 2)
            }

        # Calculate HHI for Diversification Score
        hhi = 0.0
        for eh in enriched_holdings:
            weight = eh["current_value"] / current_value
            hhi += weight ** 2

        diversification_score = round(100.0 * (1.0 - hhi), 2)

        # Risk Score Heuristics
        risk_score = 50.0
        # Concentration penalty
        max_sector_pct = max([sec_info["percentage"] for sec_info in sector_allocation.values()]) if sector_allocation else 100.0
        if max_sector_pct > 40.0:
            risk_score += 15
        # Stock count penalty
        stock_count = len(enriched_holdings)
        if stock_count < 3:
            risk_score += 20
        elif stock_count < 5:
            risk_score += 10
        elif stock_count > 10:
            risk_score -= 10 # Good diversification credits

        risk_score = max(10.0, min(99.0, risk_score))

        # Sort for Gainers / Losers
        sorted_by_overall = sorted(enriched_holdings, key=lambda x: x["overall_gain_percent"], reverse=True)
        top_gainers = sorted_by_overall[:3]
        top_losers = sorted_by_overall[-3:][::-1]

        # Determine Portfolio Health
        if diversification_score > 70 and overall_profit_pct > 12.0:
            portfolio_health = "Excellent"
            health_description = "Highly diversified and generating strong double-digit growth. Well positioned for long term gains."
        elif diversification_score > 50 and overall_profit_pct >= 0.0:
            portfolio_health = "Good"
            health_description = "Balanced allocation with positive returns. Consider minor rebalancing to optimize performance."
        elif overall_profit_pct < -8.0:
            portfolio_health = "Underperforming"
            health_description = "Portfolio is experiencing losses. High exposure to falling sectors. Rebalancing highly recommended."
        else:
            portfolio_health = "Fair"
            health_description = "Returns are flat or volatile. Review sector exposure and consider trimming poorly performing equities."

        return {
            "total_investment": round(total_investment, 2),
            "current_value": round(current_value, 2),
            "overall_profit": round(overall_profit, 2),
            "overall_profit_pct": round(overall_profit_pct, 2),
            "todays_profit": round(todays_profit, 2),
            "todays_profit_pct": round(todays_profit_pct, 2),
            "sector_allocation": sector_allocation,
            "risk_score": round(risk_score, 1),
            "diversification_score": diversification_score,
            "top_gainers": [{"symbol": x["symbol"], "gain": x["overall_gain_percent"]} for x in top_gainers if x["overall_gain_percent"] > 0],
            "top_losers": [{"symbol": x["symbol"], "loss": x["overall_gain_percent"]} for x in top_losers if x["overall_gain_percent"] < 0],
            "portfolio_health": portfolio_health,
            "health_description": health_description,
            "holdings": enriched_holdings
        }
