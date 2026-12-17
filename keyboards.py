from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)

from texts import CUR_NAME, t
from utils import fmt_amount


def lang_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text="🇺🇿 O'zbekcha", callback_data="lang:uz"),
        InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang:ru"),
    ]])


def contact_kb(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=t(lang, "btn_share_phone"), request_contact=True)]],
        resize_keyboard=True,
        one_time_keyboard=True,
    )


def admin_menu(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=t(lang, "btn_admin_add_customer")), KeyboardButton(text=t(lang, "btn_edit_orders"))],
            [KeyboardButton(text=t(lang, "btn_report")), KeyboardButton(text=t(lang, "btn_worker_stats"))],
            [KeyboardButton(text=t(lang, "btn_month_report")), KeyboardButton(text=t(lang, "btn_all_report"))],
            [KeyboardButton(text=t(lang, "btn_workers")), KeyboardButton(text=t(lang, "btn_services"))],
            [KeyboardButton(text=t(lang, "btn_add_worker")), KeyboardButton(text=t(lang, "btn_add_service"))],
            [KeyboardButton(text=t(lang, "btn_edit_workers")), KeyboardButton(text=t(lang, "btn_edit_services"))],
            [KeyboardButton(text=t(lang, "btn_lang"))],
        ],
        resize_keyboard=True,
    )


def basic_menu(lang: str) -> ReplyKeyboardMarkup:
    """Mijoz uchun asosiy menyu."""
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=t(lang, "btn_lang"))]],
        resize_keyboard=True,
    )


def worker_menu(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=t(lang, "btn_worker_arrived")), KeyboardButton(text=t(lang, "btn_worker_left"))],
            [KeyboardButton(text=t(lang, "btn_add_customer")), KeyboardButton(text=t(lang, "btn_worker_add_car"))],
            [KeyboardButton(text=t(lang, "btn_active_orders")), KeyboardButton(text=t(lang, "btn_edit_orders"))],
            [KeyboardButton(text=t(lang, "btn_lang"))],
        ],
        resize_keyboard=True,
    )


def cancel_kb(lang: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=t(lang, "btn_cancel"))]],
        resize_keyboard=True,
    )


def currency_kb(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=t(lang, "btn_cur_rub"), callback_data="cur:RUB"),
        InlineKeyboardButton(text=t(lang, "btn_cur_uzs"), callback_data="cur:UZS"),
    ]])


def worker_item_kb(lang: str, worker_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=t(lang, "btn_edit"), callback_data=f"ewmenu:{worker_id}"),
    ]])


def service_item_kb(lang: str, service_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=t(lang, "btn_edit"), callback_data=f"esmenu:{service_id}"),
    ]])


def edit_worker_menu(lang: str, worker_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t(lang, "edit_worker_name"), callback_data=f"ew:{worker_id}:name")],
        [InlineKeyboardButton(text=t(lang, "edit_worker_specialty"), callback_data=f"ew:{worker_id}:specialty")],
        [InlineKeyboardButton(text=t(lang, "edit_worker_phone"), callback_data=f"ew:{worker_id}:phone")],
        [InlineKeyboardButton(text=t(lang, "btn_delete"), callback_data=f"dw:{worker_id}:confirm")],
    ])


def edit_service_menu(lang: str, service_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t(lang, "edit_service_name"), callback_data=f"es:{service_id}:name")],
        [InlineKeyboardButton(text=t(lang, "edit_service_price"), callback_data=f"es:{service_id}:price")],
        [InlineKeyboardButton(text=t(lang, "edit_service_currency"), callback_data=f"es:{service_id}:currency")],
        [InlineKeyboardButton(text=t(lang, "btn_delete"), callback_data=f"ds:{service_id}:confirm")],
    ])


def confirm_delete_worker_kb(lang: str, worker_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=t(lang, "btn_delete_yes"), callback_data=f"dw:{worker_id}:yes"),
        InlineKeyboardButton(text=t(lang, "btn_cancel_action"), callback_data=f"dw:{worker_id}:no"),
    ]])


def confirm_delete_service_kb(lang: str, service_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=t(lang, "btn_delete_yes"), callback_data=f"ds:{service_id}:yes"),
        InlineKeyboardButton(text=t(lang, "btn_cancel_action"), callback_data=f"ds:{service_id}:no"),
    ]])


def public_customer_services_kb(lang: str, services: list, selected: set) -> InlineKeyboardMarkup:
    rows = []
    for service in services:
        mark = "✅ " if service["id"] in selected else ""
        service_name = service.get("name_ru") if lang == "ru" else service.get("name_uz")
        service_name = service_name or service["name"]
        text = f"{mark}{service_name} — {fmt_amount(service['price'])} {CUR_NAME[service['currency']][lang]}"
        rows.append([InlineKeyboardButton(text=text, callback_data=f"pubsvc:{service['id']}")])
    rows.append([InlineKeyboardButton(text=t(lang, "btn_services_done"), callback_data="pubsvc_done")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def worker_stats_select_kb(workers: list) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(
            text=f"{worker['full_name']} — {worker['specialty']}",
            callback_data=f"wstat:{worker['id']}",
        )]
        for worker in workers
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_worker_select_kb(lang: str, workers: list) -> InlineKeyboardMarkup:
    rows = []
    for worker in workers:
        rows.append([InlineKeyboardButton(
            text=f"{worker['full_name']} — {worker['specialty']}",
            callback_data=f"amworker:{worker['id']}",
        )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def admin_customer_services_kb(
    lang: str,
    services: list,
    selected: set,
    custom_services: list | None = None,
    prefix: str = "adc",
) -> InlineKeyboardMarkup:
    rows = []
    for service in services:
        mark = "✅ " if service["id"] in selected else ""
        name = service.get("name_ru") if lang == "ru" else service.get("name_uz")
        name = name or service["name"]
        rows.append([InlineKeyboardButton(
            text=f"{mark}{name} — {fmt_amount(service['price'])} {CUR_NAME[service['currency']][lang]}",
            callback_data=f"{prefix}svc:{service['id']}",
        )])
    for idx, item in enumerate(custom_services or []):
        mark = "✅ " if item.get("selected", True) else ""
        if item.get("price") is None:
            price_text = t(lang, "price_pending_short")
        else:
            price_text = f"{fmt_amount(item['price'])} {CUR_NAME[item['currency']][lang]}"
        rows.append([InlineKeyboardButton(
            text=f"{mark}{item['name']} — {price_text}",
            callback_data=f"{prefix}custom:{idx}",
        )])
    rows.append([InlineKeyboardButton(text=t(lang, "btn_services_done"), callback_data=f"{prefix}svc_done")])
    rows.append([InlineKeyboardButton(text=t(lang, "btn_cancel_action"), callback_data=f"{prefix}svc_cancel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


PRESET_PRICES = (
    100, 200, 300, 400, 500,
    700, 800, 1000, 1500, 2000,
    2500, 3000, 4000, 5000, 7000,
    10000, 15000, 20000, 30000,
)


def price_presets_kb(lang: str, prefix: str) -> InlineKeyboardMarkup:
    """19 ta tayyor narx tugmasi + 'O'zim yozaman' tugmasi."""
    cur = CUR_NAME["RUB"][lang]
    buttons = [
        InlineKeyboardButton(
            text=f"{fmt_amount(amount)} {cur}",
            callback_data=f"{prefix}price:{amount}",
        )
        for amount in PRESET_PRICES
    ]
    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    rows.append([InlineKeyboardButton(text=t(lang, "btn_price_custom"), callback_data=f"{prefix}price:custom")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def order_item_kb(lang: str, order_id: int, prefix: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=t(lang, "btn_edit"), callback_data=f"{prefix}omenu:{order_id}"),
    ]])


def edit_order_menu(lang: str, order_id: int, prefix: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=t(lang, "edit_order_plate"), callback_data=f"{prefix}o:{order_id}:plate")],
        [InlineKeyboardButton(text=t(lang, "edit_order_services"), callback_data=f"{prefix}o:{order_id}:services")],
        [InlineKeyboardButton(text=t(lang, "btn_delete"), callback_data=f"{prefix}do:{order_id}:confirm")],
    ])


def confirm_delete_order_kb(lang: str, order_id: int, prefix: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=t(lang, "btn_delete_yes"), callback_data=f"{prefix}do:{order_id}:yes"),
        InlineKeyboardButton(text=t(lang, "btn_cancel_action"), callback_data=f"{prefix}do:{order_id}:no"),
    ]])


def edit_order_services_kb(lang: str, order_id: int, items: list, prefix: str) -> InlineKeyboardMarkup:
    rows = []
    for item in items:
        if item["status"] == "in_progress":
            name = item.get("display_name") or item["service_name"]
            price_str = f"{fmt_amount(item['price'])} {CUR_NAME[item['currency']][lang]}"
            rows.append([
                InlineKeyboardButton(
                    text=f"💰 {name} — {price_str}",
                    callback_data=f"{prefix}oiprice:{order_id}:{item['id']}",
                ),
                InlineKeyboardButton(
                    text="🗑️",
                    callback_data=f"{prefix}oidel:{order_id}:{item['id']}",
                ),
            ])
    rows.append([InlineKeyboardButton(text=t(lang, "edit_order_add_service"), callback_data=f"{prefix}o:{order_id}:addsvc")])
    rows.append([InlineKeyboardButton(text=t(lang, "edit_order_back"), callback_data=f"{prefix}omenu:{order_id}")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def worker_order_services_kb(lang: str, items: list, selected: set) -> InlineKeyboardMarkup:
    rows = []
    for item in items:
        mark = "✅ " if item["id"] in selected else ""
        name = item.get("display_name") or item["service_name"]
        text = f"{mark}{name} — {fmt_amount(item['price'])} {CUR_NAME[item['currency']][lang]}"
        rows.append([InlineKeyboardButton(text=text, callback_data=f"custsvc:{item['id']}")])
    rows.append([InlineKeyboardButton(text=t(lang, "btn_services_done"), callback_data="custsvc_done")])
    rows.append([InlineKeyboardButton(text=t(lang, "btn_cancel_action"), callback_data="custsvc_cancel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def worker_open_orders_kb(orders: list) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text=f"🚗 {order['car_plate']}", callback_data=f"pickopenorder:{order['id']}")]
        for order in orders
    ]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def worker_order_item_kb(lang: str, item_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=t(lang, "btn_complete_service"), callback_data=f"oi_done:{item_id}"),
    ]])


def worker_started_items_kb(lang: str, items: list) -> InlineKeyboardMarkup:
    rows = []
    for item in items:
        name = item.get("display_name") or item["service_name"]
        rows.append([InlineKeyboardButton(
            text=t(lang, "btn_complete_named_service", service=name),
            callback_data=f"oi_done:{item['id']}",
        )])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def customer_services_kb(lang: str, services: list, selected: set) -> InlineKeyboardMarkup:
    rows = []
    for service in services:
        mark = "✅ " if service["id"] in selected else ""
        service_name = service.get("name_ru") if lang == "ru" else service.get("name_uz")
        service_name = service_name or service["name"]
        text = f"{mark}{service_name} — {fmt_amount(service['price'])} {CUR_NAME[service['currency']][lang]}"
        rows.append([InlineKeyboardButton(text=text, callback_data=f"custsvc:{service['id']}")])
    rows.append([InlineKeyboardButton(text=t(lang, "btn_services_done"), callback_data="custsvc_done")])
    rows.append([InlineKeyboardButton(text=t(lang, "btn_cancel_action"), callback_data="custsvc_cancel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def service_currency_kb(lang: str, service_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[
        InlineKeyboardButton(text=t(lang, "btn_cur_rub"), callback_data=f"escurrency:{service_id}:RUB"),
        InlineKeyboardButton(text=t(lang, "btn_cur_uzs"), callback_data=f"escurrency:{service_id}:UZS"),
    ]])
