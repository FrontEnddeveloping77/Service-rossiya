import os
from dataclasses import dataclass

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    token: str
    admin_ids: frozenset[int]


def load_config() -> Config:
    load_dotenv()

    token = os.getenv("BOT_TOKEN", "").strip()
    if not token or "PUT_YOUR_TOKEN_HERE" in token:
        raise SystemExit("XATO: BOT_TOKEN environment variable (yoki .env fayl) ko'rsatilmagan.")

    raw_ids = os.getenv("ADMIN_IDS", "")
    try:
        admin_ids = frozenset(int(value) for value in raw_ids.replace(" ", "").split(",") if value)
    except ValueError:
        raise SystemExit("XATO: ADMIN_IDS faqat raqamlardan iborat bo'lishi kerak (vergul bilan).")
    if not admin_ids:
        raise SystemExit("XATO: kamida bitta ADMIN_IDS environment variable (yoki .env fayl) kerak.")

    return Config(token=token, admin_ids=admin_ids)
