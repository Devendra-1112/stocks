import json
import time
import threading
import logging
import requests
from typing import Dict, Any, List, Optional
from fastapi import HTTPException, status
from app.core.config import settings
from app.services.market_data import MarketDataService
from app.services.market_data_providers import INDIAN_STOCK_PROFILES

logger = logging.getLogger(__name__)

PROVIDER_COOLDOWNS = {}
PROVIDER_COOLDOWNS_LOCK = threading.Lock()

class AIService:
    @staticmethod
    def get_provider() -> str:
        if settings.GEMINI_API_KEY or settings.GEMINI_API_KEYS:
            return "gemini"
        elif settings.OPENAI_API_KEY:
            return "openai"
        return "unconfigured"

    @classmethod
    def _is_unsupported_international_query(cls, prompt: str) -> bool:
        """Allow all queries as requested by the user, returning False to disable blocking."""
        return False

    @classmethod
    def _inject_real_market_context(cls, prompt: str) -> str:
        """Scan user prompt for potential stock tickers (NSE/BSE/US) and append real-time quote context."""
        import re
        found_symbols = []
        prompt_upper = prompt.upper()
        
        # Match words of length 2 to 10 characters consisting of letters, periods, or hyphens (standard ticker formats)
        candidates = re.findall(r'\b[A-Z\.\-]{2,10}\b', prompt_upper)
        for w in candidates:
            # Clean symbol
            sym = w.strip().strip('.').strip('-')
            if not sym:
                continue
            # Check if it's in static Indian stock profiles, ends with standard suffixes, or is a common global ticker
            base_symbol = sym.replace(".NS", "").replace(".BO", "")
            is_valid = (
                base_symbol in INDIAN_STOCK_PROFILES or
                sym.endswith(".NS") or
                sym.endswith(".BO") or
                sym in {"AAPL", "MSFT", "TSLA", "GOOGL", "NVDA", "AMZN", "NFLX", "AMD", "META", "JPM", "V"}
            )
            if is_valid and sym not in found_symbols:
                found_symbols.append(sym)
                
        if not found_symbols:
            return prompt

        context_blocks = []
        for sym in found_symbols[:2]: # limit to 2 symbols for prompt length sanity
            try:
                profile = MarketDataService.get_stock_profile(sym)
                
                # Fetch history and news
                history = MarketDataService.get_historical_data(sym, period="1mo")
                indicators = MarketDataService.calculate_technical_indicators(history)
                news = MarketDataService.get_news(sym)[:3]
                
                latest_ind = indicators[-1] if indicators else {}
                
                stock_context = (
                    f"Real-time Data for {sym}:\n"
                    f"- Company Name: {profile['name']}\n"
                    f"- Price: {profile['price']}\n"
                    f"- Change: {profile['change']} ({profile['pct']}%)\n"
                    f"- 52W High/Low: {profile['high52']} / {profile['low52']}\n"
                    f"- Volume: {profile['vol']}\n"
                    f"- Market Cap: {profile['mcap']}\n"
                    f"- P/E Ratio: {profile['pe']}\n"
                    f"- Sector: {profile['sector']} / Industry: {profile['industry']}\n"
                    f"- Technical Indicators: RSI={latest_ind.get('RSI', 50):.2f}, "
                    f"EMA_50={latest_ind.get('EMA_50', 0.0):.2f}, EMA_200={latest_ind.get('EMA_200', 0.0):.2f}, "
                    f"MACD={latest_ind.get('MACD', 0.0):.2f}, Signal={latest_ind.get('MACD_Signal', 0.0):.2f}, "
                    f"Supertrend={latest_ind.get('Supertrend', 0.0):.2f}\n"
                    f"- Recent News Headlines:\n"
                )
                for item in news:
                    stock_context += f"  * {item['title']} (Source: {item['source']})\n"
                
                context_blocks.append(stock_context)
            except Exception as e:
                logger.error(f"Error fetching prompt context for {sym}: {e}")

        if context_blocks:
            context_str = "\n=========================================\n".join(context_blocks)
            prompt = (
                f"[REAL-TIME MARKET DATA CONTEXT]\n"
                f"Use this official market data to answer the user query. Do not invent any prices.\n"
                f"{context_str}\n"
                f"=========================================\n"
                f"User Question: {prompt}"
            )
        return prompt

    @classmethod
    def _execute_gemini_request(cls, payload: Dict[str, Any], timeout: int = 25) -> Dict[str, Any]:
        """Tries to make a generateContent request to Gemini, rotating through keys if errors occur."""
        keys = settings.GEMINI_API_KEYS
        if not keys and settings.GEMINI_API_KEY:
            keys = [settings.GEMINI_API_KEY]
            
        if not keys:
            raise ValueError("No Gemini API keys configured.")
        
        last_error = None
        valid_key_tried = False
        for key in keys:
            if not key or len(key.strip()) < 5:
                continue
            valid_key_tried = True
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={key}"
                headers = {"Content-Type": "application/json"}
                resp = requests.post(url, json=payload, headers=headers, timeout=timeout)
                if resp.status_code == 200:
                    return resp.json()
                else:
                    last_error = f"Status {resp.status_code}: {resp.text}"
                    logger.warning(f"Gemini API key failed (prefix: {key[:8]}): {last_error}. Trying next key...")
            except Exception as e:
                last_error = str(e)
                logger.warning(f"Gemini request exception for key (prefix: {key[:8]}): {e}. Trying next key...")
                
        if not valid_key_tried:
            raise RuntimeError("No valid Gemini API keys found in configuration.")
        raise RuntimeError(f"All configured Gemini API keys failed. Last error: {last_error}")

    @staticmethod
    def _split_keys(key_string: Optional[str]) -> List[str]:
        if not key_string:
            return []
        return [k.strip() for k in key_string.split(",") if k.strip()]

    @classmethod
    def _execute_llm_request(cls, system_instruction: str, user_prompt: str, conversation_history: List[Dict[str, str]] = None, json_mode: bool = False) -> str:
        """Route request through Gemini -> Groq -> OpenRouter -> Mistral -> DeepSeek -> Cohere with retry/failover and key rotation."""
        now = time.time()
        
        # 1. Gemini
        has_gemini = settings.GEMINI_API_KEYS or settings.GEMINI_API_KEY
        is_gemini_cooldown = False
        with PROVIDER_COOLDOWNS_LOCK:
            if PROVIDER_COOLDOWNS.get("gemini", 0) > now:
                is_gemini_cooldown = True
                
        if has_gemini and not is_gemini_cooldown:
            try:
                contents = []
                if conversation_history:
                    for msg in conversation_history:
                        role = "user" if msg["role"] == "user" else "model"
                        contents.append({"role": role, "parts": [{"text": msg["content"]}]})
                
                contents.append({"role": "user", "parts": [{"text": f"{system_instruction}\n\nUser request: {user_prompt}"}]})
                payload = {"contents": contents}
                if json_mode:
                    payload["generationConfig"] = {"responseMimeType": "application/json"}
                
                response_json = cls._execute_gemini_request(payload, timeout=15)
                res_text = response_json["candidates"][0]["content"]["parts"][0]["text"]
                if json_mode:
                    json.loads(res_text)
                return res_text
            except Exception as e:
                logger.warning(f"Gemini routing failed: {e}. Putting Gemini on 5-minute cooldown. Trying Groq...")
                with PROVIDER_COOLDOWNS_LOCK:
                    PROVIDER_COOLDOWNS["gemini"] = time.time() + 300

        # 2. Groq
        is_groq_cooldown = False
        with PROVIDER_COOLDOWNS_LOCK:
            if PROVIDER_COOLDOWNS.get("groq", 0) > now:
                is_groq_cooldown = True
                
        groq_keys = cls._split_keys(settings.GROQ_API_KEY)
        if groq_keys and not is_groq_cooldown:
            for key in groq_keys:
                try:
                    headers = {
                        "Authorization": f"Bearer {key}",
                        "Content-Type": "application/json"
                    }
                    messages = [{"role": "system", "content": system_instruction}]
                    if conversation_history:
                        for msg in conversation_history:
                            messages.append({"role": msg["role"], "content": msg["content"]})
                    messages.append({"role": "user", "content": user_prompt})
                    
                    payload = {
                        "model": "llama-3.3-70b-versatile",
                        "messages": messages,
                        "temperature": 0.7
                    }
                    if json_mode:
                        payload["response_format"] = {"type": "json_object"}
                        
                    resp = requests.post("https://api.groq.com/openai/v1/chat/completions", json=payload, headers=headers, timeout=15)
                    if resp.status_code == 200:
                        res_text = resp.json()["choices"][0]["message"]["content"]
                        if json_mode:
                            json.loads(res_text)
                        return res_text
                    else:
                        logger.warning(f"Groq key failed with HTTP {resp.status_code}: {resp.text}")
                except Exception as e:
                    logger.warning(f"Groq routing failed with key (prefix: {key[:8] if key else ''}): {e}")
            
            logger.warning("Putting Groq on 5-minute cooldown. Trying OpenRouter...")
            with PROVIDER_COOLDOWNS_LOCK:
                PROVIDER_COOLDOWNS["groq"] = time.time() + 300

        # 3. OpenRouter
        is_or_cooldown = False
        with PROVIDER_COOLDOWNS_LOCK:
            if PROVIDER_COOLDOWNS.get("openrouter", 0) > now:
                is_or_cooldown = True
                
        or_keys = cls._split_keys(settings.OPENROUTER_API_KEY)
        if or_keys and not is_or_cooldown:
            for key in or_keys:
                try:
                    headers = {
                        "Authorization": f"Bearer {key}",
                        "Content-Type": "application/json"
                    }
                    messages = [{"role": "system", "content": system_instruction}]
                    if conversation_history:
                        for msg in conversation_history:
                            messages.append({"role": msg["role"], "content": msg["content"]})
                    messages.append({"role": "user", "content": user_prompt})
                    
                    payload = {
                        "model": "google/gemini-2.5-flash",
                        "messages": messages,
                        "temperature": 0.7
                    }
                    if json_mode:
                        payload["response_format"] = {"type": "json_object"}
                        
                    resp = requests.post("https://openrouter.ai/api/v1/chat/completions", json=payload, headers=headers, timeout=15)
                    if resp.status_code == 200:
                        res_text = resp.json()["choices"][0]["message"]["content"]
                        if json_mode:
                            json.loads(res_text)
                        return res_text
                    else:
                        logger.warning(f"OpenRouter key failed with HTTP {resp.status_code}: {resp.text}")
                except Exception as e:
                    logger.warning(f"OpenRouter routing failed: {e}")
            
            logger.warning("Putting OpenRouter on 5-minute cooldown. Trying other fallbacks...")
            with PROVIDER_COOLDOWNS_LOCK:
                PROVIDER_COOLDOWNS["openrouter"] = time.time() + 300

        # 4. Mistral
        mistral_keys = cls._split_keys(settings.MISTRAL_API_KEY)
        for key in mistral_keys:
            try:
                headers = {
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json"
                }
                messages = [{"role": "system", "content": system_instruction}]
                if conversation_history:
                    for msg in conversation_history:
                        messages.append({"role": msg["role"], "content": msg["content"]})
                messages.append({"role": "user", "content": user_prompt})
                
                payload = {
                    "model": "mistral-large-latest",
                    "messages": messages,
                    "temperature": 0.7
                }
                if json_mode:
                    payload["response_format"] = {"type": "json_object"}
                    
                resp = requests.post("https://api.mistral.ai/v1/chat/completions", json=payload, headers=headers, timeout=15)
                if resp.status_code == 200:
                    res_text = resp.json()["choices"][0]["message"]["content"]
                    if json_mode:
                        json.loads(res_text)
                    return res_text
                else:
                    logger.warning(f"Mistral key failed with HTTP {resp.status_code}: {resp.text}")
            except Exception as e:
                logger.warning(f"Mistral routing failed with key (prefix: {key[:8] if key else ''}): {e}")

        # 5. DeepSeek
        ds_keys = cls._split_keys(settings.DEEPSEEK_API_KEY)
        for key in ds_keys:
            try:
                headers = {
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json"
                }
                messages = [{"role": "system", "content": system_instruction}]
                if conversation_history:
                    for msg in conversation_history:
                        messages.append({"role": msg["role"], "content": msg["content"]})
                messages.append({"role": "user", "content": user_prompt})
                
                payload = {
                    "model": "deepseek-chat",
                    "messages": messages,
                    "temperature": 0.7
                }
                if json_mode:
                    payload["response_format"] = {"type": "json_object"}
                    
                resp = requests.post("https://api.deepseek.com/chat/completions", json=payload, headers=headers, timeout=15)
                if resp.status_code == 200:
                    res_text = resp.json()["choices"][0]["message"]["content"]
                    if json_mode:
                        json.loads(res_text)
                    return res_text
                else:
                    logger.warning(f"DeepSeek key failed with HTTP {resp.status_code}: {resp.text}")
            except Exception as e:
                logger.warning(f"DeepSeek routing failed with key (prefix: {key[:8] if key else ''}): {e}")

        # 6. Cohere
        cohere_keys = cls._split_keys(settings.COHERE_API_KEY)
        for key in cohere_keys:
            try:
                headers = {
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json"
                }
                chat_history = []
                if conversation_history:
                    for msg in conversation_history:
                        role = "USER" if msg["role"] == "user" else "CHATBOT"
                        chat_history.append({"role": role, "message": msg["content"]})
                        
                payload = {
                    "message": user_prompt,
                    "model": "command-r-plus",
                    "preamble": system_instruction,
                    "chat_history": chat_history,
                    "temperature": 0.7
                }
                resp = requests.post("https://api.cohere.ai/v1/chat", json=payload, headers=headers, timeout=15)
                if resp.status_code == 200:
                    res_text = resp.json()["text"]
                    if json_mode:
                        json.loads(res_text)
                    return res_text
                else:
                    logger.warning(f"Cohere key failed with HTTP {resp.status_code}: {resp.text}")
            except Exception as e:
                logger.warning(f"Cohere routing failed with key (prefix: {key[:8] if key else ''}): {e}")

        # Final Fallback to OpenAI if configured
        if settings.OPENAI_API_KEY:
            try:
                headers = {
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {settings.OPENAI_API_KEY}"
                }
                messages = [{"role": "system", "content": system_instruction}]
                if conversation_history:
                    for msg in conversation_history:
                        messages.append({"role": msg["role"], "content": msg["content"]})
                messages.append({"role": "user", "content": user_prompt})

                payload = {
                    "model": "gpt-4o-mini",
                    "messages": messages,
                    "temperature": 0.7
                }
                if json_mode:
                    payload["response_format"] = {"type": "json_object"}
                resp = requests.post("https://api.openai.com/v1/chat/completions", json=payload, headers=headers, timeout=15)
                if resp.status_code == 200:
                    return resp.json()["choices"][0]["message"]["content"]
            except Exception as e:
                logger.warning(f"Fallback OpenAI failed: {e}")

        raise RuntimeError("All configured AI providers failed to return a response.")

    @classmethod
    def generate_chat_response(cls, prompt: str, conversation_history: List[Dict[str, str]] = None, system_instruction: str = None, json_mode: bool = False) -> str:
        if cls._is_unsupported_international_query(prompt):
            return "This platform currently supports only Indian stock markets (NSE and BSE listed companies). I cannot assist with international markets, foreign equities, cryptocurrency, or forex questions."

        # Inject real market context
        prompt = cls._inject_real_market_context(prompt)

        if not system_instruction:
            system_instruction = (
                "You are a professional Financial Analyst and AI Assistant for an educational Indian stock platform. "
                "Exclusively focus on NSE (National Stock Exchange of India) and BSE (Bombay Stock Exchange) listed companies. "
                "Explain financial metrics and concepts (Sensex, Nifty, RBI repo rates, SEBI compliance, Union Budget impacts) clearly. "
                "Exclusively analyze the real market data provided. Do not simulate, generate, or guess stock prices. "
                "Never promise or guarantee future performance, returns, or target prices. "
                "Always include a disclaimer indicating this is for analytical and educational purposes only and not certified financial advice."
            )

        return cls._execute_llm_request(
            system_instruction=system_instruction,
            user_prompt=prompt,
            conversation_history=conversation_history,
            json_mode=json_mode
        )

    @classmethod
    def analyze_stock(cls, symbol: str) -> Dict[str, Any]:
        symbol = symbol.upper().strip()
        if cls._is_unsupported_international_query(symbol):
            raise ValueError("This platform currently supports only Indian stock markets (NSE and BSE listed companies).")

        # Retrieve real data
        profile = MarketDataService.get_stock_profile(symbol)
        history = MarketDataService.get_historical_data(symbol, period="3mo")
        indicators = MarketDataService.calculate_technical_indicators(history)
        news = MarketDataService.get_news(symbol)[:5]
        
        latest_ind = indicators[-1] if indicators else {}

        real_data_context = {
            "symbol": symbol,
            "name": profile["name"],
            "price": profile["price"],
            "change": profile["change"],
            "pct": profile["pct"],
            "volume": profile["vol"],
            "market_cap": profile["mcap"],
            "pe": profile["pe"],
            "high52": profile["high52"],
            "low52": profile["low52"],
            "sector": profile["sector"],
            "industry": profile["industry"],
            "technical_indicators": {
                "RSI": latest_ind.get("RSI"),
                "MACD": latest_ind.get("MACD"),
                "MACD_Signal": latest_ind.get("MACD_Signal"),
                "EMA_50": latest_ind.get("EMA_50"),
                "EMA_200": latest_ind.get("EMA_200"),
                "BB_High": latest_ind.get("BB_High"),
                "BB_Low": latest_ind.get("BB_Low"),
                "Supertrend": latest_ind.get("Supertrend")
            },
            "news_headlines": [art["title"] for art in news]
        }

        prompt = (
            f"Generate a detailed technical, fundamental, and risk analysis for Indian stock using this EXACT data: {json.dumps(real_data_context)}. "
            "Do not invent any details. Analyze the metrics strictly. "
            "Provide output strictly as JSON with fields: 'summary', 'business_model', 'strengths', "
            "'weaknesses', 'technical_trend', 'support_levels', 'resistance_levels', 'news_summary', "
            "'risk_analysis', 'industry_comparison', 'bullish_factors', 'bearish_factors', 'confidence_score' (1-100), "
            "'educational_concept' (explain one indicator used in this analysis), "
            "'best_entry_time' (detailed advice on the best time, price levels, or signals to buy/enter), "
            "'avoid_entry_conditions' (detailed warning signals, indicators, or price levels when to AVOID buying/entering)."
        )

        system_instruction = "You are a professional Indian stock analyst. Output strictly valid JSON and nothing else."
        
        res_text = cls._execute_llm_request(
            system_instruction=system_instruction,
            user_prompt=prompt,
            conversation_history=[],
            json_mode=True
        )
        
        cleaned_text = res_text.strip()
        if cleaned_text.startswith("```"):
            cleaned_text = re.sub(r"^```[a-zA-Z]*\n", "", cleaned_text)
            cleaned_text = re.sub(r"\n```$", "", cleaned_text)
            cleaned_text = cleaned_text.strip()
            
        return json.loads(cleaned_text)

    @classmethod
    def analyze_portfolio(cls, holdings: List[Dict[str, Any]]) -> Dict[str, Any]:
        for h in holdings:
            if cls._is_unsupported_international_query(h["symbol"]):
                return {
                    "diversification_score": 0,
                    "risk_level": "High",
                    "sector_exposure_summary": "Warning: Portfolio contains unsupported foreign assets. Retain only Indian stock configurations.",
                    "strengths": [],
                    "weaknesses": ["Foreign assets present"],
                    "suggestions": ["Sell US stocks to comply with Indian market limitations."],
                    "rebalancing_tips": "Trim non-Indian assets."
                }

        # Retrieve real-time metrics for holdings to enrich prompt context
        holdings_enriched = []
        if holdings:
            symbols = list(set(h["symbol"] for h in holdings))
            prices_list = MarketDataService.get_live_prices(symbols)
            prices_map = {item["symbol"].upper(): item for item in prices_list}
            
            for h in holdings:
                try:
                    sym_upper = h["symbol"].upper()
                    if sym_upper in prices_map:
                        profile = prices_map[sym_upper]
                        curr_price = profile["price"]
                        name = profile.get("name", h["symbol"])
                        sector = profile.get("sector", "Diversified")
                        industry = profile.get("industry", "Indian Equities")
                    else:
                        profile = MarketDataService.get_stock_profile(h["symbol"])
                        curr_price = profile["price"]
                        name = profile["name"]
                        sector = profile["sector"]
                        industry = profile["industry"]
                        
                    cost_basis = h["quantity"] * h["buy_price"]
                    current_value = h["quantity"] * curr_price
                    gain_loss = current_value - cost_basis
                    
                    holdings_enriched.append({
                        "symbol": h["symbol"],
                        "name": name,
                        "quantity": h["quantity"],
                        "buy_price": h["buy_price"],
                        "current_price": curr_price,
                        "cost_basis": round(cost_basis, 2),
                        "current_value": round(current_value, 2),
                        "gain_loss": round(gain_loss, 2),
                        "gain_loss_percent": round((gain_loss / cost_basis * 100) if cost_basis else 0.0, 2),
                        "sector": sector,
                        "industry": industry
                    })
                except Exception as e:
                    logger.error(f"Error enriching portfolio analysis holding {h['symbol']}: {e}")
                    holdings_enriched.append(h)

        prompt = (
            f"Analyze this Indian equity portfolio with real-time stats: {json.dumps(holdings_enriched)}. "
            "Do not invent any holdings or prices. "
            "Provide output strictly as JSON with fields: "
            "'diversification_score' (1-100), 'risk_level' (Low/Medium/High), 'sector_exposure_summary', "
            "'strengths', 'weaknesses', 'suggestions' (list of recommendations), 'rebalancing_tips'."
        )

        system_instruction = "You are a professional Indian portfolio manager. Output strictly valid JSON."
        
        res_text = cls._execute_llm_request(
            system_instruction=system_instruction,
            user_prompt=prompt,
            conversation_history=[],
            json_mode=True
        )
        
        cleaned_text = res_text.strip()
        if cleaned_text.startswith("```"):
            cleaned_text = re.sub(r"^```[a-zA-Z]*\n", "", cleaned_text)
            cleaned_text = re.sub(r"\n```$", "", cleaned_text)
            cleaned_text = cleaned_text.strip()
            
        try:
            return json.loads(cleaned_text)
        except Exception as e:
            logger.error(f"Error decoding AI portfolio analysis JSON: {e}. Raw: {res_text}")
            total_value = sum(h.get("current_value", 0.0) for h in holdings_enriched if isinstance(h, dict))
            unique_sectors = set(h.get("sector", "Diversified") for h in holdings_enriched if isinstance(h, dict))
            hhi = sum((h.get("current_value", 0.0) / total_value)**2 for h in holdings_enriched if isinstance(h, dict)) if total_value else 1.0
            div_score = round(100.0 * (1.0 - hhi), 0) if holdings_enriched else 0
            return {
                "diversification_score": int(div_score),
                "risk_level": "Medium" if div_score >= 50 else "High",
                "sector_exposure_summary": f"Your portfolio is concentrated across {len(unique_sectors)} sector(s).",
                "strengths": [
                    "Individual equity selections represent established Indian enterprises."
                ],
                "weaknesses": [
                    "Automatic AI JSON parsing encountered an issue. Falling back to rule-based summary."
                ],
                "suggestions": [
                    "Check target allocations using the Interactive Rebalancing Calculator.",
                    "Ensure your portfolio is spread across 4 or more distinct sectors to mitigate industry-specific risks."
                ],
                "rebalancing_tips": "Review your holdings to align with your personal risk tolerance."
            }
