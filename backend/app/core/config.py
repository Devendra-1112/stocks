import os
from typing import List, Optional
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

# Load .env file explicitly
load_dotenv()

class Settings(BaseSettings):
    # App Settings
    PROJECT_NAME: str = "AI Stock Intelligence Platform"
    API_V1_STR: str = "/api/v1"
    SECRET_KEY: str = os.getenv("SECRET_KEY", "super_secret_cryptographic_signing_key_32_chars")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    
    # DB Settings
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./stocks.db")
    
    # Cache / Redis Settings
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    
    # Active Stock Data Provider (yahoo, financialdatasets, upstox, angelone)
    MARKET_DATA_PROVIDER: str = os.getenv("MARKET_DATA_PROVIDER", "financialdatasets")
    
    # API Keys & Configuration
    OPENAI_API_KEY: Optional[str] = os.getenv("OPENAI_API_KEY")
    GEMINI_API_KEY: Optional[str] = os.getenv("GEMINI_API_KEY")
    GEMINI_API_KEYS_RAW: Optional[str] = os.getenv("GEMINI_API_KEYS")
    GROQ_API_KEY: Optional[str] = os.getenv("GROQ_API_KEY")
    MISTRAL_API_KEY: Optional[str] = os.getenv("MISTRAL_API_KEY")
    OPENROUTER_API_KEY: Optional[str] = os.getenv("OPENROUTER_API_KEY")
    DEEPSEEK_API_KEY: Optional[str] = os.getenv("DEEPSEEK_API_KEY")
    COHERE_API_KEY: Optional[str] = os.getenv("COHERE_API_KEY")

    @property
    def GEMINI_API_KEYS(self) -> List[str]:
        if self.GEMINI_API_KEYS_RAW:
            return [k.strip() for k in self.GEMINI_API_KEYS_RAW.split(",") if k.strip()]
        return [self.GEMINI_API_KEY] if self.GEMINI_API_KEY else []

    @property
    def MARKETAUX_API_TOKENS(self) -> List[str]:
        if self.MARKETAUX_API_TOKEN:
            return [t.strip() for t in self.MARKETAUX_API_TOKEN.split(",") if t.strip()]
        return []
    FINANCIAL_DATASETS_API_KEY: Optional[str] = os.getenv("FINANCIAL_DATASETS_API_KEY")
    MARKETAUX_API_TOKEN: Optional[str] = os.getenv("MARKETAUX_API_TOKEN")
    FINNHUB_API_KEY: Optional[str] = os.getenv("FINNHUB_API_KEY")
    ALPHA_VANTAGE_API_KEY: Optional[str] = os.getenv("ALPHA_VANTAGE_API_KEY")
    FMP_API_KEY: Optional[str] = os.getenv("FMP_API_KEY")
    NEWS_API_KEY: Optional[str] = os.getenv("NEWS_API_KEY")
    UPSTOX_API_KEY: Optional[str] = os.getenv("UPSTOX_API_KEY")
    ANGELONE_API_KEY: Optional[str] = os.getenv("ANGELONE_API_KEY")
    KITE_API_KEY: Optional[str] = os.getenv("KITE_API_KEY")
    KITE_API_SECRET: Optional[str] = os.getenv("KITE_API_SECRET")
    KITE_PUBLISHER_KEY: Optional[str] = os.getenv("KITE_PUBLISHER_KEY")

    
    # SMTP Notification Settings
    SMTP_HOST: str = os.getenv("SMTP_HOST", "smtp.gmail.com")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_EMAIL: str = os.getenv("SMTP_EMAIL", "")
    SMTP_APP_PASSWORD: str = os.getenv("SMTP_APP_PASSWORD", "")
    EMAILS_FROM_EMAIL: str = os.getenv("EMAILS_FROM_EMAIL", "alerts@stockintel.com")
    EMAILS_FROM_NAME: str = os.getenv("EMAILS_FROM_NAME", "AI Stock Intelligence")
    
    # Firebase Cloud Messaging
    FIREBASE_CREDENTIALS_JSON: Optional[str] = os.getenv("FIREBASE_CREDENTIALS_JSON")

    # Hardcoded to False to satisfy sandbox removal requirements
    SANDBOX_MODE: bool = False

    class Config:
        case_sensitive = True

settings = Settings()

# Validation and Logging of SMTP configuration (excluding sensitive password)
import logging
logger = logging.getLogger(__name__)
print("--- VERIFYING SMTP CONFIGURATION ---")
print(f"SMTP_HOST: {settings.SMTP_HOST}")
print(f"SMTP_PORT: {settings.SMTP_PORT}")
print(f"SMTP_EMAIL: {settings.SMTP_EMAIL}")
print(f"EMAILS_FROM_EMAIL: {settings.EMAILS_FROM_EMAIL}")
print(f"EMAILS_FROM_NAME: {settings.EMAILS_FROM_NAME}")
if settings.SMTP_APP_PASSWORD:
    print("SMTP_APP_PASSWORD: [LOADED] (Securely Hidden)")
else:
    print("SMTP_APP_PASSWORD: [MISSING] WARNING!")
print("------------------------------------")
logger.info("Verifying SMTP configuration loaded from .env...")
logger.info(f"SMTP_HOST: {settings.SMTP_HOST}")
logger.info(f"SMTP_PORT: {settings.SMTP_PORT}")
logger.info(f"SMTP_EMAIL: {settings.SMTP_EMAIL}")
logger.info(f"EMAILS_FROM_EMAIL: {settings.EMAILS_FROM_EMAIL}")
logger.info(f"EMAILS_FROM_NAME: {settings.EMAILS_FROM_NAME}")
if settings.SMTP_APP_PASSWORD:
    logger.info("SMTP_APP_PASSWORD: [LOADED] (Securely Hidden)")
else:
    logger.warning("SMTP_APP_PASSWORD: [MISSING]")
