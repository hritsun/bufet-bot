import os
from dotenv import load_dotenv

load_dotenv()

TG_BOT_TOKEN = os.environ["TG_BOT_TOKEN"]
BUFET_BASE_URL = os.getenv("BUFET_BASE_URL", "https://bufet-stage.ffsua.com")
DB_PATH = os.getenv("DB_PATH", "bufet_bot.db")
POLL_INTERVAL_ACTIVE = int(os.getenv("POLL_INTERVAL_ACTIVE", "30"))
POLL_INTERVAL_IDLE = int(os.getenv("POLL_INTERVAL_IDLE", "180"))
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
