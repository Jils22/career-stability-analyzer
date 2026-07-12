import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    IMMEDIATE_SWITCHER_MAX_AVG_TENURE = 1.0
    MODERATE_SWITCHER_MAX_AVG_TENURE = 2.0
    DEFAULT_BATCH_SIZE = int(os.getenv("BATCH_SIZE", "5"))
    MAX_ALLOWED_BATCH_SIZE = int(os.getenv("MAX_ALLOWED_BATCH_SIZE", "5"))
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./career_stability.db")
    APIFY_API_TOKEN = os.getenv("APIFY_API_TOKEN", "")
    APIFY_ACTOR_ID = os.getenv("APIFY_ACTOR_ID", "")
    GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
    GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")


CONFIG = Config()
