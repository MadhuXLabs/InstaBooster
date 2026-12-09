
import os

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()

ADMIN_ID = int(os.getenv("ADMIN_ID", "588893056"))

DB_PATH = os.getenv(
    "DB_PATH",
    "data/insta_boost_hub.sqlite3"
)

TELEGRAM_SUPPORT = "https://t.me/madhuxcode"

INSTAGRAM_SUPPORT = "https://instagram.com/____madhu_patel____"

UPI_ID = os.getenv(
    "UPI_ID",
    "varshithapatel7@axl"
).strip()

REEL_PRICE = 5
PROFILE_PRICE = 49

MAX_REELS = 10
MAX_PROFILES = 5

MAX_URL_LENGTH = 500
MAX_TRANSACTION_ID_LENGTH = 150
MAX_SUPPORT_MESSAGE_LENGTH = 3000
