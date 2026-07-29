import logging
import requests
import re
import threading
import concurrent.futures
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional
from app.core.config import settings

logger = logging.getLogger(__name__)

# Cache for summarized articles to prevent redundant Gemini API calls
# Keys: URL or Title -> { "summary": str, "sentiment": str, "cached_at": float }
_news_cache = {}
_news_cache_lock = threading.Lock()

class NewsService:
    RSS_FEEDS = {
        "markets": "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
        "economy": "https://economictimes.indiatimes.com/news/economy/rssfeeds/1286551815.cms",
        "companies": "https://economictimes.indiatimes.com/news/company/rssfeeds/2143429022.cms",
        "ipos": "https://economictimes.indiatimes.com/markets/ipos/fpos/rssfeeds/14655708.cms",
        "corporate_actions": "https://economictimes.indiatimes.com/markets/stocks/news/corporate-announcements/rssfeeds/1381395982.cms"
    }

    @classmethod
    def _execute_gemini_summarization(cls, title: str, desc: str) -> Dict[str, str]:
        """Call AIService routed AI completion to summarize an article and output sentiment in JSON format."""
        from app.services.ai_service import AIService
        
        prompt = (
            "You are a professional financial news analyst. "
            "Analyze and summarize this Indian financial news article in exactly 1 or 2 concise, informative sentences. "
            "Also determine the sentiment as POSITIVE, NEGATIVE, or NEUTRAL.\n\n"
            f"Title: {title}\n"
            f"Content: {desc}\n\n"
            "Return output strictly in JSON format with keys 'summary' and 'sentiment' (caps)."
        )
        
        system_instruction = "You are a news summarization helper. Output strictly JSON."
        
        try:
            res_text = AIService.generate_chat_response(
                prompt=prompt,
                conversation_history=[],
                system_instruction=system_instruction,
                json_mode=True
            )
            
            cleaned_text = res_text.strip()
            if cleaned_text.startswith("```"):
                cleaned_text = re.sub(r"^```[a-zA-Z]*\n", "", cleaned_text)
                cleaned_text = re.sub(r"\n```$", "", cleaned_text)
                cleaned_text = cleaned_text.strip()
                
            import json
            parsed = json.loads(cleaned_text)
            return {
                "summary": parsed.get("summary", desc or title),
                "sentiment": parsed.get("sentiment", "NEUTRAL").upper()
            }
        except Exception as e:
            logger.warning(f"Failed to summarize news with routed AI: {e}")
            
        # Manual fallback sentiment analysis if AI fails
        sentiment = "NEUTRAL"
        text_lower = (title + " " + desc).lower()
        if any(w in text_lower for w in ["gain", "jump", "rise", "rally", "up", "bull", "profit", "record"]):
            sentiment = "POSITIVE"
        elif any(w in text_lower for w in ["fall", "drop", "loss", "slip", "down", "bear", "plunge", "decline"]):
            sentiment = "NEGATIVE"
            
        return {"summary": desc or title, "sentiment": sentiment}

    @classmethod
    def get_summarized_article(cls, title: str, link: str, desc: str, force_fast: bool = False) -> Dict[str, Any]:
        """Fetch summary and sentiment from Redis, memory cache, or call AI router to generate them."""
        from app.services.cache_service import RedisCacheService
        import time
        now = time.time()
        
        # 1. Check local memory cache
        with _news_cache_lock:
            if link in _news_cache:
                entry = _news_cache[link]
                if now - entry["cached_at"] < 21600: # 6 hours TTL
                    return {
                        "title": title,
                        "url": link,
                        "summary": entry["summary"],
                        "sentiment": entry["sentiment"]
                    }
 
        # 2. Check Redis Cache
        safe_key = f"news:summary:{hash(link)}"
        try:
            cached_entry = RedisCacheService.get(safe_key)
            if cached_entry:
                with _news_cache_lock:
                    _news_cache[link] = {
                        "summary": cached_entry["summary"],
                        "sentiment": cached_entry["sentiment"],
                        "cached_at": now
                    }
                return {
                    "title": title,
                    "url": link,
                    "summary": cached_entry["summary"],
                    "sentiment": cached_entry["sentiment"]
                }
        except Exception as e:
            logger.debug(f"Redis news summary check error: {e}")
 
        # If fast path is forced, use keyword analyzer and bypass AI call
        if force_fast:
            sentiment = "NEUTRAL"
            text_lower = (title + " " + desc).lower()
            if any(w in text_lower for w in ["gain", "jump", "rise", "rally", "up", "bull", "profit", "record", "growth", "surpasses"]):
                sentiment = "POSITIVE"
            elif any(w in text_lower for w in ["fall", "drop", "loss", "slip", "down", "bear", "plunge", "decline", "crash", "deficit"]):
                sentiment = "NEGATIVE"
            
            result = {"summary": desc or title, "sentiment": sentiment}
        else:
            # 3. Cache miss - call AI router
            clean_desc = re.sub('<[^<]+?>', '', desc) if desc else ""
            result = cls._execute_gemini_summarization(title, clean_desc)
        
        # Store in local memory and Redis
        with _news_cache_lock:
            _news_cache[link] = {
                "summary": result["summary"],
                "sentiment": result["sentiment"],
                "cached_at": now
            }
            
        try:
            RedisCacheService.set(safe_key, {
                "summary": result["summary"],
                "sentiment": result["sentiment"]
            }, ttl=21600) # 6 hours TTL
        except Exception as e:
            logger.warning(f"Error saving news summary to Redis: {e}")
            
        return {
            "title": title,
            "url": link,
            "summary": result["summary"],
            "sentiment": result["sentiment"]
        }

    @classmethod
    def fetch_feed_articles(cls, category: str) -> List[Dict[str, Any]]:
        """Fetch RSS feed items for a given category."""
        url = cls.RSS_FEEDS.get(category)
        if not url:
            return []

        articles = []
        try:
            resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=6)
            if resp.status_code == 200:
                root = ET.fromstring(resp.content)
                for item in root.findall(".//item")[:10]: # Limit to top 10 items
                    title_elem = item.find("title")
                    link_elem = item.find("link")
                    desc_elem = item.find("description")
                    pub_elem = item.find("pubDate")
                    
                    title = title_elem.text if title_elem is not None else ""
                    link = link_elem.text if link_elem is not None else "#"
                    desc = desc_elem.text if desc_elem is not None else ""
                    pub_date = pub_elem.text if pub_elem is not None else datetime.now(timezone.utc).isoformat()
                    
                    articles.append({
                        "title": title.strip(),
                        "url": link.strip(),
                        "description": desc.strip(),
                        "published_at": pub_date,
                        "category": category
                    })
        except Exception as e:
            logger.error(f"Error parsing news feed {category}: {e}")
        return articles

    @classmethod
    def get_marketaux_news(cls, symbol: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
        """Fetch news from MarketAux API."""
        tokens = settings.MARKETAUX_API_TOKENS
        if not tokens:
            return []
            
        url = "https://api.marketaux.com/v1/news/all"
        data = []
        success = False
        
        for token in tokens:
            params = {
                "api_token": token,
                "language": "en",
                "limit": limit
            }
            
            if symbol:
                symbol_upper = symbol.upper().strip()
                clean_sym = symbol_upper.replace(".NS", "").replace(".BO", "")
                params["symbols"] = f"{clean_sym},{clean_sym}.NS"
            else:
                params["countries"] = "in"
                
            try:
                resp = requests.get(url, params=params, timeout=8)
                if resp.status_code == 200:
                    data = resp.json().get("data", [])
                    success = True
                    break
                elif resp.status_code in [401, 403, 429]:
                    logger.warning(f"MarketAux API token {token[:6]}... failed with status {resp.status_code}. Trying next token...")
                    continue
                else:
                    logger.error(f"MarketAux API returned code {resp.status_code} with token {token[:6]}: {resp.text}")
                    continue
            except Exception as e:
                logger.error(f"Error querying MarketAux with token {token[:6]}: {e}")
                continue
                
        if not success:
            logger.error("All MarketAux API tokens failed.")
            return []
            
        articles = []
        for art in data:
            # Calculate sentiment and score
            sentiment = "NEUTRAL"
            sentiment_score = 0.0
            scores = []
            entities_list = []
            
            raw_entities = art.get("entities", [])
            for ent in raw_entities:
                ent_sym = ent.get("symbol", "").upper().strip()
                ent_name = ent.get("name", "")
                entities_list.append(f"{ent_name} ({ent_sym})")
                if "sentiment_score" in ent and ent.get("sentiment_score") is not None:
                    scores.append(ent["sentiment_score"])
                    
            if symbol:
                clean_sym = symbol.upper().strip().replace(".NS", "").replace(".BO", "")
                sym_scores = []
                for ent in raw_entities:
                    ent_sym = ent.get("symbol", "").upper().strip().replace(".NS", "").replace(".BO", "")
                    if clean_sym in ent_sym or ent_sym in clean_sym:
                        if "sentiment_score" in ent and ent.get("sentiment_score") is not None:
                            sym_scores.append(ent["sentiment_score"])
                if sym_scores:
                    sentiment_score = sum(sym_scores) / len(sym_scores)
                elif scores:
                    sentiment_score = sum(scores) / len(scores)
            else:
                if scores:
                    sentiment_score = sum(scores) / len(scores)
                    
            if sentiment_score > 0.1:
                sentiment = "POSITIVE"
            elif sentiment_score < -0.1:
                sentiment = "NEGATIVE"
                
            title = art.get("title", "")
            description = art.get("description", "") or art.get("snippet", "") or ""
            text_lower = (title + " " + description).lower()
            
            impact = "LOW"
            abs_score = abs(sentiment_score)
            if abs_score > 0.3:
                impact = "HIGH"
            elif abs_score > 0.1:
                impact = "MEDIUM"
                
            high_impact_keywords = [
                "earnings", "dividend", "merger", "acquisition", "lawsuit", 
                "sebi", "rbi", "regulation", "fraud", "investigation", "scam",
                "takeover", "deal", "collapse", "default", "bankruptcy"
            ]
            if any(kw in text_lower for kw in high_impact_keywords):
                impact = "HIGH"
                
            articles.append({
                "title": title,
                "url": art.get("url", "#"),
                "summary": description or title,
                "sentiment": sentiment,
                "sentiment_score": round(sentiment_score, 4),
                "impact": impact,
                "published_at": art.get("published_at"),
                "source": art.get("source", "MarketAux"),
                "entities": entities_list,
                "category": "markets"
            })
            
        return articles

    @classmethod
    def analyze_sentiment_and_impact(cls, title: str, summary: str) -> Dict[str, Any]:
        """Use sequential LLM router (Gemini/Groq/DeepSeek) to analyze sentiment and impact."""
        from app.services.ai_service import AIService
        
        prompt = (
            "You are a financial news analysis engine.\n"
            "Analyze the sentiment and market volatility impact of the following article headline and summary:\n\n"
            f"Title: {title}\n"
            f"Summary: {summary}\n\n"
            "Respond strictly in JSON format with exactly three keys:\n"
            "1. 'sentiment': either 'POSITIVE', 'NEGATIVE', or 'NEUTRAL'.\n"
            "2. 'sentiment_score': a float between -1.0 (very bearish) and +1.0 (very bullish).\n"
            "3. 'impact': either 'HIGH', 'MEDIUM', or 'LOW' depending on potential stock/market price impact.\n\n"
            "Output only the raw JSON, no markdown formatting."
        )
        
        try:
            res_text = AIService.generate_chat_response(
                prompt=prompt,
                conversation_history=[],
                system_instruction="You are a JSON analysis helper. Output strictly JSON.",
                json_mode=True
            )
            cleaned_text = res_text.strip()
            if cleaned_text.startswith("```"):
                cleaned_text = re.sub(r"^```[a-zA-Z]*\n", "", cleaned_text)
                cleaned_text = re.sub(r"\n```$", "", cleaned_text)
                cleaned_text = cleaned_text.strip()
                
            import json
            parsed = json.loads(cleaned_text)
            return {
                "sentiment": parsed.get("sentiment", "NEUTRAL").upper(),
                "sentiment_score": float(parsed.get("sentiment_score", 0.0)),
                "impact": parsed.get("impact", "LOW").upper()
            }
        except Exception as e:
            logger.warning(f"AI news sentiment/impact analysis failed: {e}. Using keywords fallback.")
            
        # Standard keyword fallback
        sentiment = "NEUTRAL"
        score = 0.0
        text_lower = (title + " " + summary).lower()
        if any(w in text_lower for w in ["gain", "jump", "rise", "rally", "up", "bull", "profit", "record", "growth", "surpasses"]):
            sentiment = "POSITIVE"
            score = 0.25
        elif any(w in text_lower for w in ["fall", "drop", "loss", "slip", "down", "bear", "plunge", "decline", "crash", "deficit"]):
            sentiment = "NEGATIVE"
            score = -0.25
            
        impact = "LOW"
        high_impact_keywords = [
            "earnings", "dividend", "merger", "acquisition", "lawsuit", "sebi", "rbi", 
            "regulation", "fraud", "investigation", "scam", "takeover", "deal", "collapse"
        ]
        if any(kw in text_lower for kw in high_impact_keywords):
            impact = "HIGH"
        elif abs(score) > 0.1:
            impact = "MEDIUM"
            
        return {
            "sentiment": sentiment,
            "sentiment_score": score,
            "impact": impact
        }

    @classmethod
    def get_newsapi_news(cls, symbol: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
        """Fetch news from NewsAPI.org when key is present."""
        if not settings.NEWS_API_KEY:
            return []
            
        url = "https://newsapi.org/v2/everything"
        
        if symbol:
            symbol_upper = symbol.upper().strip()
            clean_sym = symbol_upper.replace(".NS", "").replace(".BO", "")
            # Fetch company name if available
            from app.services.market_data_providers import INDIAN_STOCK_PROFILES
            profile = INDIAN_STOCK_PROFILES.get(clean_sym, {})
            co_name = profile.get("name", "")
            # Filter words for query
            clean_name = " ".join([w for w in co_name.split() if w.lower() not in ["ltd.", "ltd", "industries", "services", "bank", "corporation"]])
            if clean_name:
                q_str = f'"{clean_sym}" OR "{clean_name}"'
            else:
                q_str = f'"{clean_sym}"'
        else:
            q_str = '"Indian stock market" OR "Nifty 50" OR "Sensex" OR "NSE BSE"'
            
        params = {
            "q": q_str,
            "apiKey": settings.NEWS_API_KEY,
            "language": "en",
            "pageSize": limit,
            "sortBy": "publishedAt"
        }
        
        try:
            resp = requests.get(url, params=params, timeout=8)
            if resp.status_code != 200:
                logger.error(f"NewsAPI returned code {resp.status_code}: {resp.text}")
                return []
                
            raw_articles = resp.json().get("articles", [])
            articles_to_process = raw_articles[:limit]
            
            # Analyze sentiment and impact in parallel using ThreadPoolExecutor
            def process_one(art):
                title = art.get("title", "")
                summary = art.get("description") or art.get("content") or title
                analysis = cls.analyze_sentiment_and_impact(title, summary)
                return {
                    "title": title,
                    "url": art.get("url", "#"),
                    "summary": summary,
                    "sentiment": analysis["sentiment"],
                    "sentiment_score": round(analysis["sentiment_score"], 4),
                    "impact": analysis["impact"],
                    "published_at": art.get("publishedAt"),
                    "source": art.get("source", {}).get("name", "NewsAPI"),
                    "entities": [symbol] if symbol else [],
                    "category": "markets"
                }
                
            results = []
            with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(articles_to_process), 5)) as executor:
                futures = [executor.submit(process_one, art) for art in articles_to_process]
                for future in concurrent.futures.as_completed(futures):
                    try:
                        res = future.result()
                        if res:
                            results.append(res)
                    except Exception as err:
                        logger.error(f"Error processing NewsAPI article details: {err}")
                        
            # Sort chronologically by date
            return results
        except Exception as e:
            logger.error(f"Failed to fetch news from NewsAPI: {e}")
            return []

    @classmethod
    def get_news(cls, symbol: Optional[str] = None, ticker: Optional[str] = None, limit: int = 24) -> List[Dict[str, Any]]:
        """
        Retrieve news across all categories, filters for a symbol if specified,
        and returns Gemini-summarized news, MarketAux news, or NewsAPI news.
        """
        sym = ticker or symbol
        symbol = sym
        articles = []
        seen_titles = set()
        
        if settings.MARKETAUX_API_TOKEN:
            try:
                res = cls.get_marketaux_news(symbol, limit=limit)
                for art in res:
                    title_norm = art["title"].lower().strip()
                    if title_norm not in seen_titles:
                        seen_titles.add(title_norm)
                        articles.append(art)
            except Exception as e:
                logger.error(f"Error getting MarketAux news, falling back: {e}")
                
        if len(articles) < limit and settings.NEWS_API_KEY:
            try:
                res = cls.get_newsapi_news(symbol, limit=limit - len(articles))
                for art in res:
                    title_norm = art["title"].lower().strip()
                    if title_norm not in seen_titles:
                        seen_titles.add(title_norm)
                        articles.append(art)
            except Exception as e:
                logger.error(f"Error getting NewsAPI news, falling back: {e}")
 
        if len(articles) < limit:
            try:
                needed = limit - len(articles)
                all_categories = ["markets", "economy", "companies", "ipos", "corporate_actions"]
                raw_articles = []
                
                # Fetch articles from relevant feeds in parallel
                if symbol:
                    categories_to_fetch = ["companies", "corporate_actions", "markets"]
                else:
                    categories_to_fetch = all_categories
                    
                with concurrent.futures.ThreadPoolExecutor(max_workers=len(categories_to_fetch)) as executor:
                    futures = [executor.submit(cls.fetch_feed_articles, cat) for cat in categories_to_fetch]
                    for future in concurrent.futures.as_completed(futures):
                        try:
                            raw_articles.extend(future.result())
                        except Exception as err:
                            logger.error(f"Error fetching RSS category in parallel: {err}")
                    
                # Filter out articles already seen or duplicates
                unique_raw = []
                for art in raw_articles:
                    title_norm = art["title"].lower().strip()
                    if title_norm not in seen_titles:
                        # If symbol filter is applied, perform matching
                        if symbol:
                            symbol_upper = symbol.upper().strip()
                            from app.services.market_data_providers import INDIAN_STOCK_PROFILES
                            profile = INDIAN_STOCK_PROFILES.get(symbol_upper, {})
                            name_words = [w for w in profile.get("name", "").split(" ") if len(w) > 3 and w.lower() not in ["ltd.", "ltd", "industries", "services", "bank", "corporation"]]
                            
                            keywords = [symbol_upper, symbol_upper.replace(".NS", "").replace(".BO", "")]
                            keywords.extend(name_words)
                            
                            text_to_search = (art["title"] + " " + art["description"]).upper()
                            if any(kw.upper() in text_to_search for kw in keywords):
                                unique_raw.append(art)
                        else:
                            unique_raw.append(art)
                            
                # Summarize RSS articles in parallel to fill the remaining gaps
                if unique_raw:
                    rss_limit = min(needed, len(unique_raw))
                    articles_to_summarize = unique_raw[:rss_limit]
                    
                    with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(articles_to_summarize), 5)) as executor:
                        futures = {
                            executor.submit(cls.get_summarized_article, art["title"], art["url"], art["description"], force_fast=True): art
                            for art in articles_to_summarize
                        }
                        for future in concurrent.futures.as_completed(futures):
                            try:
                                summary_result = future.result()
                                raw_art = futures[future]
                                title_norm = summary_result["title"].lower().strip()
                                if title_norm not in seen_titles:
                                    seen_titles.add(title_norm)
                                    articles.append({
                                        "title": summary_result["title"],
                                        "url": summary_result["url"],
                                        "summary": summary_result["summary"],
                                        "sentiment": summary_result["sentiment"],
                                        "sentiment_score": 0.15 if summary_result["sentiment"] == "POSITIVE" else (-0.15 if summary_result["sentiment"] == "NEGATIVE" else 0.0),
                                        "impact": "MEDIUM" if summary_result["sentiment"] in ["POSITIVE", "NEGATIVE"] else "LOW",
                                        "published_at": raw_art["published_at"],
                                        "source": "Economic Times",
                                        "entities": [symbol] if symbol else [],
                                        "category": raw_art["category"]
                                    })
                            except Exception as err:
                                logger.error(f"Error compiling summarized RSS article: {err}")
            except Exception as e:
                logger.error(f"Error supplementing RSS news: {e}")
                
        return articles[:limit]
