import os
from dotenv import load_dotenv

load_dotenv()

API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH", "")
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
OWNER_ID = int(os.getenv("OWNER_ID", "0"))
DB_PATH = os.getenv("DB_PATH", "tagall.db")

# Legacy defaults retained for compatibility with older deployments.
# /setp values saved in SQLite take priority at runtime.
ADMIN_GROUP_ID = int(os.getenv("ADMIN_GROUP_ID", "0"))
TOPIC_ID = int(os.getenv("TOPIC_ID", "0"))
