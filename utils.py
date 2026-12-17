import html
import re

from texts import CUR_NAME, t


def esc(value) -> str:
    """Foydalanuvchi kiritgan matnni HTML uchun xavfsiz qiladi."""
    return html.escape(str(value), quote=False)


def clean_digits(raw: str) -> str:
    return re.sub(r"\D", "", raw or "")


def normalize_phone(raw: str):
    """
    Telefon raqamini yagona ko'rinishga keltiradi (faqat raqamlar, '+' siz).
    O'zbekiston (998XXXXXXXXX) va Rossiya/Qozog'iston (7XXXXXXXXXX) raqamlari qabul qilinadi.
    Noto'g'ri bo'lsa None qaytaradi.
    """
    d = clean_digits(raw)
    if len(d) == 9:                          # 901234567 -> O'zbekiston
        d = "998" + d
    elif len(d) == 10:                       # 9991234567 -> Rossiya
        d = "7" + d
    elif len(d) == 11 and d.startswith("8"):  # 89991234567 -> 79991234567
        d = "7" + d[1:]
    if (len(d) == 12 and d.startswith("998")) or (len(d) == 11 and d.startswith("7")):
        return d
    return None


def parse_price(raw: str):
    """'500', '150 000' -> int. Noto'g'ri bo'lsa None."""
    s = re.sub(r"[\s_]", "", raw or "")
    if not re.fullmatch(r"\d+", s, re.ASCII):
        return None
    value = int(s)
    return value if 0 < value <= 1_000_000_000 else None


def fmt_amount(n: int) -> str:
    return f"{n:,}".replace(",", "\u00a0")


async def format_draft_services(lang: str, db, selected_ids: list, custom_services: list) -> list:
    """Tanlangan tayyor va qo'lda yozilgan xizmatlarni chiroyli qatorlarga formatlaydi."""
    lines = []
    for service_id in selected_ids:
        service = await db.get_service(service_id)
        if service:
            name = service.get("name_ru") if lang == "ru" else service.get("name_uz")
            name = name or service["name"]
            lines.append(f"• {esc(name)} — {fmt_amount(service['price'])} {CUR_NAME[service['currency']][lang]}")
    for item in custom_services:
        if item.get("selected", True):
            if item.get("price") is None:
                lines.append(f"• {esc(item['name'])} — {t(lang, 'price_pending_short')}")
            else:
                lines.append(f"• {esc(item['name'])} — {fmt_amount(item['price'])} {CUR_NAME[item['currency']][lang]}")
    return lines


_CYR_TO_LAT_PLATE = str.maketrans({
    "А": "A",
    "В": "B",
    "Е": "E",
    "Ё": "E",
    "К": "K",
    "М": "M",
    "Н": "H",
    "О": "O",
    "Р": "P",
    "С": "C",
    "Т": "T",
    "У": "Y",
    "Х": "X",
})


def normalize_plate_key(raw: str) -> str:
    """Mashina raqamini solishtirish uchun yagona ko'rinishga keltiradi (bo'shliq/tire siz, lotin)."""
    cleaned = re.sub(r"[\s\-]+", "", raw or "").upper()
    return cleaned.translate(_CYR_TO_LAT_PLATE)


_CUSTOM_SVC_RE = re.compile(
    r"^(?P<name>.+?)\s*(?:[-–—:]\s*)?(?P<price>\d[\d\s_]*)"
    r"(?:\s*(?P<cur>rubl|rub|руб\.?|рублей|рубля|₽|so['ʻʼ’`]?m|som|sum|uzs|сум(?:ов|а)?|р\.?|r))?\.?$",
    re.IGNORECASE,
)

_UZS_CURS = ("so", "som", "sum", "uzs", "сум")


def parse_custom_services(raw: str, allow_unpriced: bool = False):
    """'kraskalash 500 rubl, tozalash 100 rubl' yoki faqat 'svarkalash, kraskalash' matnini ajratadi."""
    parts = [p.strip() for p in re.split(r"[,;\n]+", raw or "") if p.strip()]
    if not parts:
        return None

    items = []
    for part in parts:
        m = _CUSTOM_SVC_RE.match(part)
        if m:
            name = " ".join(m.group("name").rstrip("-–—: ").split())
            price = parse_price(m.group("price"))
            if not 2 <= len(name) <= 80 or price is None:
                return None
            cur_raw = (m.group("cur") or "").casefold()
            currency = "UZS" if any(cur_raw.startswith(prefix) for prefix in _UZS_CURS) else "RUB"
            items.append({"name": name, "price": price, "currency": currency})
        elif allow_unpriced:
            name = " ".join(part.rstrip("-–—: ").split())
            if not 2 <= len(name) <= 80 or name.isdigit():
                return None
            items.append({"name": name, "price": None, "currency": "RUB"})
        else:
            return None
    return items


_MANUAL_PRICE_RE = re.compile(
    r"^(?P<price>\d[\d\s_]*)(?:\s*(?P<cur>rubl|rub|руб\.?|рублей|рубля|₽|so['ʻʼ’`]?m|som|sum|uzs|сум(?:ов|а)?|р\.?|r))?\.?$",
    re.IGNORECASE,
)


def parse_price_and_currency(raw: str):
    """'1500' -> (1500, 'RUB'), '150 000 so'm' -> (150000, 'UZS'). Noto'g'ri bo'lsa None."""
    m = _MANUAL_PRICE_RE.match((raw or "").strip())
    if not m:
        return None
    price = parse_price(m.group("price"))
    if price is None:
        return None
    cur_raw = (m.group("cur") or "").casefold()
    currency = "UZS" if any(cur_raw.startswith(prefix) for prefix in _UZS_CURS) else "RUB"
    return price, currency


async def attach_display_names(db, items: list, lang: str) -> list:
    """Buyurtma xizmatlariga tilga mos ko'rinish nomini biriktiradi."""
    result = []
    for item in items:
        service = await db.get_service(item["service_id"]) if item.get("service_id") else None
        name = None
        if service:
            name = service.get("name_ru") if lang == "ru" else service.get("name_uz")
            name = name or service["name"]
        result.append({**item, "display_name": name or item["service_name"]})
    return result


def format_order_items_lines(items: list, lang: str, with_status: bool = False) -> str:
    lines = []
    for item in items:
        prefix = ""
        if with_status:
            tag_key = "order_item_done_tag" if item["status"] == "done" else "order_item_active_tag"
            prefix = f"{t(lang, tag_key)} "
        lines.append(
            f"• {prefix}{esc(item['display_name'])} — {fmt_amount(item['price'])} {CUR_NAME[item['currency']][lang]}"
        )
    return "\n".join(lines)


def find_next_unpriced_idx(custom_services: list):
    """Narxi hali belgilanmagan birinchi faol qo'lda yozilgan xizmat indeksini qaytaradi."""
    for idx, item in enumerate(custom_services):
        if item.get("selected", True) and item.get("price") is None:
            return idx
    return None


def format_duration_seconds(total_seconds: int, lang: str) -> str:
    total_seconds = max(0, int(total_seconds))
    hours, rem = divmod(total_seconds, 3600)
    minutes, seconds = divmod(rem, 60)
    if lang == "ru":
        return f"{hours} ч {minutes} мин {seconds} сек"
    return f"{hours} soat {minutes} daqiqa {seconds} soniya"


def chunk_lines(lines, limit: int = 3500):
    """Uzun ro'yxatni Telegram limiti (4096 belgi) dan oshmaydigan bo'laklarga bo'ladi."""
    chunks, current, size = [], [], 0
    for line in lines:
        if current and size + len(line) + 1 > limit:
            chunks.append("\n".join(current))
            current, size = [], 0
        current.append(line)
        size += len(line) + 1
    if current:
        chunks.append("\n".join(current))
    return chunks
