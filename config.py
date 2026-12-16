import os
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    token: str
    admin_ids: frozenset
    tz: ZoneInfo
    db_path: str
    debug: bool


def load_config() -> Config:
    load_dotenv()

    token = os.getenv("BOT_TOKEN", "").strip()
    if not token or "PUT_YOUR_TOKEN_HERE" in token:
        raise SystemExit("XATO: BOT_TOKEN environment variable (yoki .env fayl) ko'rsatilmagan.")

    raw_ids = os.getenv("ADMIN_IDS", "")
    try:
        admin_ids = frozenset(int(x) for x in raw_ids.replace(" ", "").split(",") if x)
    except ValueError:
        raise SystemExit("XATO: ADMIN_IDS faqat raqamlardan iborat bo'lishi kerak (vergul bilan).")
    if not admin_ids:
        raise SystemExit("XATO: kamida bitta ADMIN_IDS environment variable (yoki .env fayl) kerak.")

    tz_name = os.getenv("TIMEZONE", "Asia/Tashkent").strip()
    try:
        tz = ZoneInfo(tz_name)
    except Exception:
        raise SystemExit(f"XATO: noto'g'ri TIMEZONE: {tz_name}")

    return Config(
        token=token,
        admin_ids=admin_ids,
        tz=tz,
        db_path=os.getenv("DB_PATH", "bot.db").strip() or "bot.db",
        debug=os.getenv("DEBUG", "0").strip() == "1",
    )
