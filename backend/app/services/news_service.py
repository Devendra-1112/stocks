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
    def get_summarized_article(cls, title: str, link: str, desc: str) -> Dict[str, Any]:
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
        # Clean URL/link to be a safe key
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
    def get_news(cls, symbol: Optional[str] = None, limit: int = 5) -> List[Dict[str, Any]]:
        """
        Retrieve news across all categories, filters for a symbol if specified,
        and returns Gemini-summarized news.
        """
        all_categories = ["markets", "economy", "companies", "ipos", "corporate_actions"]
        raw_articles = []
        
        # Fetch articles from relevant feeds
        if symbol:
            # For a stock symbol, company and corporate actions are most relevant
            categories_to_fetch = ["companies", "corporate_actions", "markets"]
        else:
            categories_to_fetch = all_categories
            
        for cat in categories_to_fetch:
            raw_articles.extend(cls.fetch_feed_articles(cat))
            
        # Filter for symbol if requested
        filtered_articles = []
        if symbol:
            symbol_upper = symbol.upper().strip()
            # Standard Indian stock profiles keywords
            from app.services.market_data_providers import INDIAN_STOCK_PROFILES
            profile = INDIAN_STOCK_PROFILES.get(symbol_upper, {})
            name_words = [w for w in profile.get("name", "").split(" ") if len(w) > 3 and w.lower() not in ["ltd.", "ltd", "industries", "services", "bank", "corporation"]]
            
            keywords = [symbol_upper, symbol_upper.replace(".NS", "").replace(".BO", "")]
            keywords.extend(name_words)
            
            for art in raw_articles:
                text_to_search = (art["title"] + " " + art["description"]).upper()
                if any(kw.upper() in text_to_search for kw in keywords):
                    filtered_articles.append(art)
                    
            # Fallback: if no specific article matches the filter, take general market news
            if not filtered_articles:
                filtered_articles = raw_articles[:limit]
        else:
            filtered_articles = raw_articles

        # Limit count before summarizing to reduce Gemini overhead
        articles_to_summarize = filtered_articles[:limit]

        # Summarize in parallel threads
        summarized_results = []
        with concurrent.futures.ThreadPoolExecutor(max_workers=min(len(articles_to_summarize), 5)) as executor:
            futures = {
                executor.submit(cls.get_summarized_article, art["title"], art["url"], art["description"]): art
                for art in articles_to_summarize
            }
            for future in concurrent.futures.as_completed(futures):
                try:
                    summary_result = future.result()
                    raw_art = futures[future]
                    summarized_results.append({
                        "title": summary_result["title"],
                        "url": summary_result["url"],
                        "summary": summary_result["summary"],
                        "sentiment": summary_result["sentiment"],
                        "published_at": raw_art["published_at"],
                        "category": raw_art["category"]
                    })
                except Exception as e:
                    logger.error(f"Error compiling summarized article: {e}")

        # Sort back chronologically or return
        return summarized_results
