"""Admin paneli: hisobot, ishchi qo'shish, ish qo'shish, ro'yxatlar."""
import logging
from datetime import datetime, timedelta, timezone

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.filters import BaseFilter, Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Message

import keyboards as kb
from config import Config
from db import Database
from states import AddService, AddWorker, AdminAddCustomer, AssignWorker, EditOrder, EditService, EditWorker
from texts import CUR_NAME, t, variants
from utils import (
    attach_display_names,
    chunk_lines,
    esc,
    find_next_unpriced_idx,
    fmt_amount,
    format_draft_services,
    format_duration_seconds,
    format_order_items_lines,
    normalize_phone,
    normalize_plate_key,
    parse_custom_services,
    parse_price,
    parse_price_and_currency,
)

logger = logging.getLogger(__name__)


class IsAdmin(BaseFilter):
    async def __call__(self, event: Message | CallbackQuery, config: Config) -> bool:
        return event.from_user is not None and event.from_user.id in config.admin_ids


router = Router(name="admin")
router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())


# ============ Bekor qilish (istalgan bosqichda) ============
@router.message(F.text.in_(variants("btn_cancel")))
async def cancel(message: Message, state: FSMContext, db: Database):
    await state.clear()
    lang = await db.get_lang(message.from_user.id)
    await message.answer(t(lang, "cancelled"), reply_markup=kb.admin_menu(lang))


# ============ Bugungi hisobot ============
@router.message(F.text.in_(variants("btn_report")))
async def report(message: Message, state: FSMContext, db: Database, config: Config):
    await state.clear()
    lang = await db.get_lang(message.from_user.id)

    # "Bugun" = mahalliy vaqt bo'yicha 00:00 dan 24:00 gacha. Bazadagi UTC ga o'giriladi.
    now_local = datetime.now(config.tz)
    start_local = now_local.replace(hour=0, minute=0, second=0, microsecond=0)
    end_local = start_local + timedelta(days=1)
    fmt = "%Y-%m-%d %H:%M:%S"
    start_utc = start_local.astimezone(timezone.utc).strftime(fmt)
    end_utc = end_local.astimezone(timezone.utc).strftime(fmt)

    rep = await db.report(start_utc, end_utc, tz=config.tz)

    if rep["income"]:
        # Rubl va so'm alohida ko'rsatiladi: ularni qo'shib bo'lmaydi
        income = "\n".join(
            f"   • <b>{fmt_amount(r['total'])}</b> {CUR_NAME[r['currency']][lang]}" for r in rep["income"]
        )
    else:
        income = "   • 0"

    text = "\n".join([
        t(lang, "report_title", date=now_local.strftime("%d.%m.%Y")),
        "",
        t(lang, "report_arrived", n=rep["arrived"]),
        t(lang, "report_done", n=rep["done"]),
        "",
        t(lang, "report_income"),
        income,
    ])
    await message.answer(text, reply_markup=kb.admin_menu(lang))


# ============ Oylik va umumiy hisobotlar ============
@router.message(F.text.in_(variants("btn_month_report")))
async def month_report(message: Message, state: FSMContext, db: Database, config: Config):
    await state.clear()
    lang = await db.get_lang(message.from_user.id)
    now_local = datetime.now(config.tz)
    start_local = now_local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    end_local = now_local.replace(hour=0, minute=0, second=0, microsecond=0)
    if now_local.date() == now_local.replace(day=1).date():
        end_local = start_local + timedelta(days=32)
        end_local = end_local.replace(day=1)
    else:
        end_local = (start_local + timedelta(days=32)).replace(day=1)
    fmt = "%Y-%m-%d %H:%M:%S"
    rep = await db.report(start_local.astimezone(timezone.utc).strftime(fmt), end_local.astimezone(timezone.utc).strftime(fmt), tz=config.tz)
    income = "\n".join(f"   • <b>{fmt_amount(r['total'])}</b> {CUR_NAME[r['currency']][lang]}" for r in rep["income"])
    if not income:
        income = "   • 0"
    text = "\n".join([
        t(lang, "report_month_title", month=now_local.strftime("%m.%Y")),
        "",
        t(lang, "report_arrived", n=rep["arrived"]),
        t(lang, "report_done", n=rep["done"]),
        "",
        t(lang, "report_income"),
        income,
    ])
    await message.answer(text, reply_markup=kb.admin_menu(lang))


@router.message(F.text.in_(variants("btn_all_report")))
async def all_report(message: Message, state: FSMContext, db: Database):
    await state.clear()
    lang = await db.get_lang(message.from_user.id)
    rep = await db.report("1970-01-01 00:00:00", "2999-12-31 23:59:59")
    income = "\n".join(f"   • <b>{fmt_amount(r['total'])}</b> {CUR_NAME[r['currency']][lang]}" for r in rep["income"])
    if not income:
        income = "   • 0"
    text = "\n".join([
        t(lang, "report_all_title"),
        "",
        t(lang, "report_arrived", n=rep["arrived"]),
        t(lang, "report_done", n=rep["done"]),
        "",
        t(lang, "report_income"),
        income,
    ])
    await message.answer(text, reply_markup=kb.admin_menu(lang))


# ============ Ishchilarning oylik ishlari ============
@router.message(F.text.in_(variants("btn_worker_stats")))
async def worker_stats_menu(message: Message, state: FSMContext, db: Database):
    await state.clear()
    lang = await db.get_lang(message.from_user.id)
    workers = await db.list_workers()
    if not workers:
        await message.answer(t(lang, "workers_empty"), reply_markup=kb.admin_menu(lang))
        return
    await message.answer(
        t(lang, "worker_stats_select"),
        reply_markup=kb.worker_stats_select_kb(workers),
    )


@router.callback_query(F.data.startswith("wstat:"))
async def worker_stats_detail(call: CallbackQuery, db: Database, config: Config):
    worker_id = int(call.data.split(":", 1)[1])
    lang = await db.get_lang(call.from_user.id)
    worker = await db.get_worker(worker_id)
    await call.answer()
    if not worker:
        await call.message.answer(t(lang, "edit_not_found"), reply_markup=kb.admin_menu(lang))
        return

    now_local = datetime.now(config.tz)
    start_local = now_local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    end_local = (start_local + timedelta(days=32)).replace(day=1)
    fmt = "%Y-%m-%d %H:%M:%S"
    stats = await db.worker_month_stats(
        worker_id,
        start_local.astimezone(timezone.utc).strftime(fmt),
        end_local.astimezone(timezone.utc).strftime(fmt),
        config.tz,
    )
    income = "\n".join(
        f"   • <b>{fmt_amount(r['total'])}</b> {CUR_NAME[r['currency']][lang]}"
        for r in stats["income"]
    )
    if not income:
        income = "   • 0"

    await call.message.answer(
        t(
            lang,
            "worker_stats_card",
            month=now_local.strftime("%m.%Y"),
            name=esc(worker["full_name"]),
            specialty=esc(worker["specialty"]),
            days=stats["days_came"],
            worked=format_duration_seconds(stats["worked_seconds"], lang),
            cars=stats["cars_done"],
            income=income,
        ),
        reply_markup=kb.admin_menu(lang),
    )


# ============ Ishchi qo'shish ============
@router.message(F.text.in_(variants("btn_add_worker")))
async def add_worker_start(message: Message, state: FSMContext, db: Database):
    await state.clear()
    lang = await db.get_lang(message.from_user.id)
    await state.set_state(AddWorker.full_name)
    await message.answer(t(lang, "aw_ask_name"), reply_markup=kb.cancel_kb(lang))


@router.message(AddWorker.full_name, F.text)
async def aw_full_name(message: Message, state: FSMContext, db: Database):
    lang = await db.get_lang(message.from_user.id)
    name = " ".join(message.text.split())
    if not 3 <= len(name) <= 100:
        await message.answer(t(lang, "aw_bad_name"))
        return
    await state.update_data(full_name=name)
    await state.set_state(AddWorker.specialty)
    await message.answer(t(lang, "aw_ask_specialty"))


@router.message(AddWorker.specialty, F.text)
async def aw_specialty(message: Message, state: FSMContext, db: Database):
    lang = await db.get_lang(message.from_user.id)
    specialty = " ".join(message.text.split())
    if not 2 <= len(specialty) <= 60:
        await message.answer(t(lang, "aw_bad_specialty"))
        return
    await state.update_data(specialty=specialty)
    await state.set_state(AddWorker.phone)
    await message.answer(t(lang, "aw_ask_phone"))


async def _save_worker(message: Message, state: FSMContext, bot: Bot, db: Database, raw_phone: str):
    lang = await db.get_lang(message.from_user.id)
    phone = normalize_phone(raw_phone)
    if phone is None:
        await message.answer(t(lang, "aw_bad_phone"))
        return

    data = await state.get_data()
    worker_id = await db.add_worker(data["full_name"], data["specialty"], phone)
    if worker_id is None:
        await message.answer(t(lang, "aw_duplicate"))
        return

    # Agar bu raqamli odam botga allaqachon kirgan bo'lsa, darhol ulaymiz va xabar beramiz
    linked = False
    user = await db.find_user_by_phone(phone)
    if user and await db.link_worker_tg(worker_id, user["tg_id"]):
        linked = True
        user_lang = user["lang"] or "ru"
        try:
            await bot.send_message(
                user["tg_id"],
                t(user_lang, "worker_linked_notice", specialty=esc(data["specialty"])),
                reply_markup=kb.basic_menu(user_lang),
            )
        except TelegramAPIError:
            logger.warning("Ishchiga xabar yuborib bo'lmadi: %s", user["tg_id"])

    await state.clear()
    await message.answer(
        t(
            lang,
            "aw_done_linked" if linked else "aw_done",
            name=esc(data["full_name"]),
            specialty=esc(data["specialty"]),
            phone="+" + phone,
        ),
        reply_markup=kb.admin_menu(lang),
    )


@router.message(AddWorker.phone, F.contact)
async def aw_phone_contact(message: Message, state: FSMContext, bot: Bot, db: Database):
    await _save_worker(message, state, bot, db, message.contact.phone_number)


@router.message(AddWorker.phone, F.text)
async def aw_phone_text(message: Message, state: FSMContext, bot: Bot, db: Database):
    await _save_worker(message, state, bot, db, message.text)


# ============ Admin orqali yangi mashina qabul qilish ==========
@router.message(F.text.in_(variants("btn_admin_add_customer")))
async def admin_add_customer_start(message: Message, state: FSMContext, db: Database):
    await state.clear()
    lang = await db.get_lang(message.from_user.id)
    await state.set_state(AdminAddCustomer.car_plate)
    await message.answer(t(lang, "customer_plate_ask"), reply_markup=kb.cancel_kb(lang))


@router.message(AdminAddCustomer.car_plate, F.text)
async def admin_add_customer_plate(message: Message, state: FSMContext, db: Database):
    lang = await db.get_lang(message.from_user.id)
    plate = " ".join(message.text.split()).upper()
    if not 3 <= len(normalize_plate_key(plate)) <= 30 or len(plate) > 50:
        await message.answer(t(lang, "customer_plate_bad"))
        return
    services = await db.list_services()
    await state.set_state(AdminAddCustomer.services)
    sent = await message.answer(
        t(lang, "admin_services_ask"),
        reply_markup=kb.admin_customer_services_kb(lang, services, set(), []),
    )
    await state.update_data(
        car_plate=plate,
        selected_services=[],
        custom_services=[],
        kb_msg_id=sent.message_id,
    )


@router.callback_query(AdminAddCustomer.services, F.data.startswith("adcsvc:"))
async def admin_toggle_customer_service(call: CallbackQuery, state: FSMContext, db: Database):
    service_id = int(call.data.split(":", 1)[1])
    lang = await db.get_lang(call.from_user.id)
    data = await state.get_data()
    selected = set(data.get("selected_services", []))
    if service_id in selected:
        selected.remove(service_id)
    else:
        selected.add(service_id)
    custom_services = data.get("custom_services", [])
    await state.update_data(selected_services=list(selected))
    await call.answer()
    await call.message.edit_reply_markup(
        reply_markup=kb.admin_customer_services_kb(lang, await db.list_services(), selected, custom_services)
    )


@router.callback_query(AdminAddCustomer.services, F.data.startswith("adccustom:"))
async def admin_toggle_custom_service(call: CallbackQuery, state: FSMContext, db: Database):
    idx = int(call.data.split(":", 1)[1])
    lang = await db.get_lang(call.from_user.id)
    data = await state.get_data()
    custom_services = list(data.get("custom_services", []))
    if 0 <= idx < len(custom_services):
        custom_services[idx] = {**custom_services[idx], "selected": not custom_services[idx].get("selected", True)}
        await state.update_data(custom_services=custom_services)
    selected = set(data.get("selected_services", []))
    await call.answer()
    await call.message.edit_reply_markup(
        reply_markup=kb.admin_customer_services_kb(lang, await db.list_services(), selected, custom_services)
    )


@router.message(AdminAddCustomer.services, F.text)
async def admin_add_custom_services_text(message: Message, state: FSMContext, bot: Bot, db: Database):
    lang = await db.get_lang(message.from_user.id)
    parsed = parse_custom_services(message.text, allow_unpriced=True)
    if not parsed:
        await message.answer(t(lang, "admin_custom_services_bad"))
        return

    data = await state.get_data()
    custom_services = list(data.get("custom_services", []))
    for item in parsed:
        custom_services.append({**item, "selected": True})

    kb_msg_id = data.get("kb_msg_id")
    if kb_msg_id:
        try:
            await bot.edit_message_reply_markup(
                chat_id=message.chat.id, message_id=kb_msg_id, reply_markup=None
            )
        except TelegramBadRequest:
            pass

    selected_ids = list(data.get("selected_services", []))
    lines = await format_draft_services(lang, db, selected_ids, custom_services)
    services = await db.list_services()
    sent = await message.answer(
        t(lang, "admin_custom_services_added", services="\n".join(lines)),
        reply_markup=kb.admin_customer_services_kb(lang, services, set(selected_ids), custom_services),
    )
    await state.update_data(custom_services=custom_services, kb_msg_id=sent.message_id)


async def _ask_next_admin_custom_price(message: Message, state: FSMContext, lang: str, custom_services: list, idx: int):
    item = custom_services[idx]
    await state.set_state(AdminAddCustomer.custom_price)
    sent = await message.answer(
        t(lang, "ask_custom_service_price", name=esc(item["name"])),
        reply_markup=kb.price_presets_kb(lang, prefix="adc"),
    )
    await state.update_data(custom_services=custom_services, price_target_idx=idx, price_kb_msg_id=sent.message_id)


async def _finalize_admin_car_order(message: Message, state: FSMContext, db: Database, lang: str, plate: str, selected: list, custom_services: list):
    active_custom = [c for c in custom_services if c.get("selected", True)]
    order = await db.create_admin_car_order(plate, selected, active_custom)
    if not order:
        await message.answer(t(lang, "edit_failed"), reply_markup=kb.admin_menu(lang))
        await state.clear()
        return

    service_lines = await format_draft_services(lang, db, selected, active_custom)
    await message.answer(
        t(lang, "admin_customer_added", plate=esc(plate), services="\n".join(service_lines)),
        reply_markup=kb.admin_menu(lang),
    )
    await state.clear()


@router.callback_query(AdminAddCustomer.services, F.data == "adcsvc_done")
async def admin_finish_customer_service(call: CallbackQuery, state: FSMContext, db: Database):
    lang = await db.get_lang(call.from_user.id)
    data = await state.get_data()
    selected = list(data.get("selected_services", []))
    custom_services = list(data.get("custom_services", []))
    active_custom = [c for c in custom_services if c.get("selected", True)]
    if not selected and not active_custom:
        await call.answer(t(lang, "customer_no_services"), show_alert=True)
        return

    plate = data.get("car_plate")
    if not plate:
        await call.answer(t(lang, "edit_failed"), show_alert=True)
        await state.clear()
        return

    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    next_idx = find_next_unpriced_idx(custom_services)
    if next_idx is not None:
        await _ask_next_admin_custom_price(call.message, state, lang, custom_services, next_idx)
        return

    await _finalize_admin_car_order(call.message, state, db, lang, plate, selected, custom_services)


@router.callback_query(AdminAddCustomer.custom_price, F.data.startswith("adcprice:"))
async def admin_pick_custom_price(call: CallbackQuery, state: FSMContext, db: Database):
    lang = await db.get_lang(call.from_user.id)
    value = call.data.split(":", 1)[1]
    data = await state.get_data()
    custom_services = list(data.get("custom_services", []))
    idx = data.get("price_target_idx")
    if idx is None or not 0 <= idx < len(custom_services):
        await call.answer(t(lang, "edit_failed"), show_alert=True)
        await state.clear()
        return

    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    if value == "custom":
        await state.update_data(price_kb_msg_id=None)
        await call.message.answer(
            t(lang, "ask_manual_service_price", name=esc(custom_services[idx]["name"])),
            reply_markup=kb.cancel_kb(lang),
        )
        return

    custom_services[idx] = {**custom_services[idx], "price": int(value), "currency": "RUB"}
    next_idx = find_next_unpriced_idx(custom_services)
    if next_idx is not None:
        await _ask_next_admin_custom_price(call.message, state, lang, custom_services, next_idx)
        return

    await _finalize_admin_car_order(
        call.message, state, db, lang, data["car_plate"], list(data.get("selected_services", [])), custom_services
    )


@router.message(AdminAddCustomer.custom_price, F.text)
async def admin_manual_custom_price(message: Message, state: FSMContext, bot: Bot, db: Database):
    lang = await db.get_lang(message.from_user.id)
    parsed = parse_price_and_currency(message.text)
    if parsed is None:
        await message.answer(t(lang, "as_bad_price"))
        return

    price, currency = parsed
    data = await state.get_data()
    price_kb_msg_id = data.get("price_kb_msg_id")
    if price_kb_msg_id:
        try:
            await bot.edit_message_reply_markup(
                chat_id=message.chat.id, message_id=price_kb_msg_id, reply_markup=None
            )
        except TelegramBadRequest:
            pass

    custom_services = list(data.get("custom_services", []))
    idx = data.get("price_target_idx")
    if idx is None or not 0 <= idx < len(custom_services):
        await message.answer(t(lang, "edit_failed"), reply_markup=kb.admin_menu(lang))
        await state.clear()
        return

    custom_services[idx] = {**custom_services[idx], "price": price, "currency": currency}
    next_idx = find_next_unpriced_idx(custom_services)
    if next_idx is not None:
        await _ask_next_admin_custom_price(message, state, lang, custom_services, next_idx)
        return

    await _finalize_admin_car_order(
        message, state, db, lang, data["car_plate"], list(data.get("selected_services", [])), custom_services
    )


@router.callback_query(F.data == "adcsvc_cancel")
async def admin_cancel_customer_service(call: CallbackQuery, state: FSMContext, db: Database):
    await state.clear()
    lang = await db.get_lang(call.from_user.id)
    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await call.message.answer(t(lang, "cancelled"), reply_markup=kb.admin_menu(lang))


# ============ Ish (xizmat) qo'shish ============
@router.message(F.text.in_(variants("btn_add_service")))
async def add_service_start(message: Message, state: FSMContext, db: Database):
    await state.clear()
    lang = await db.get_lang(message.from_user.id)
    await state.set_state(AddService.name_uz)
    await message.answer(t(lang, "as_ask_name_uz"), reply_markup=kb.cancel_kb(lang))


@router.message(AddService.name_uz, F.text)
async def as_name_uz(message: Message, state: FSMContext, db: Database):
    lang = await db.get_lang(message.from_user.id)
    name_uz = " ".join(message.text.split())
    if not 2 <= len(name_uz) <= 80:
        await message.answer(t(lang, "as_bad_name"))
        return
    await state.update_data(name_uz=name_uz)
    await state.set_state(AddService.name_ru)
    await message.answer(t(lang, "as_ask_name_ru"), reply_markup=kb.cancel_kb(lang))


@router.message(AddService.name_ru, F.text)
async def as_name_ru(message: Message, state: FSMContext, db: Database):
    lang = await db.get_lang(message.from_user.id)
    name_ru = " ".join(message.text.split())
    if not 2 <= len(name_ru) <= 80:
        await message.answer(t(lang, "as_bad_name"))
        return
    await state.set_state(AddService.price)
    sent = await message.answer(t(lang, "as_ask_price"), reply_markup=kb.price_presets_kb(lang, prefix="as"))
    await state.update_data(name_ru=name_ru, price_kb_msg_id=sent.message_id)


async def _save_new_service(bot: Bot, uid: int, state: FSMContext, db: Database, lang: str, price: int, currency: str) -> None:
    data = await state.get_data()
    service_id = await db.add_service(data["name_uz"], data["name_ru"], price, currency)
    await state.clear()
    if service_id is None:
        await bot.send_message(
            uid, t(lang, "as_duplicate", name=esc(data["name_uz"])), reply_markup=kb.admin_menu(lang)
        )
        return
    display_name = data["name_ru"] if lang == "ru" else data["name_uz"]
    await bot.send_message(
        uid,
        t(lang, "as_done", name=esc(display_name), price=fmt_amount(price), cur=CUR_NAME[currency][lang]),
        reply_markup=kb.admin_menu(lang),
    )


@router.callback_query(AddService.price, F.data.startswith("asprice:"))
async def as_price_preset(call: CallbackQuery, state: FSMContext, bot: Bot, db: Database):
    uid = call.from_user.id
    lang = await db.get_lang(uid)
    value = call.data.split(":", 1)[1]
    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    if value == "custom":
        await state.update_data(price_kb_msg_id=None)
        await call.message.answer(t(lang, "as_ask_price_manual"), reply_markup=kb.cancel_kb(lang))
        return

    await _save_new_service(bot, uid, state, db, lang, int(value), "RUB")


@router.message(AddService.price, F.text)
async def as_price(message: Message, state: FSMContext, bot: Bot, db: Database):
    lang = await db.get_lang(message.from_user.id)
    price = parse_price(message.text)
    if price is None:
        await message.answer(t(lang, "as_bad_price"))
        return
    data = await state.get_data()
    price_kb_msg_id = data.get("price_kb_msg_id")
    if price_kb_msg_id:
        try:
            await bot.edit_message_reply_markup(
                chat_id=message.chat.id, message_id=price_kb_msg_id, reply_markup=None
            )
        except TelegramBadRequest:
            pass
    await state.update_data(price=price, price_kb_msg_id=None)
    await state.set_state(AddService.currency)
    await message.answer(t(lang, "as_ask_currency"), reply_markup=kb.currency_kb(lang))


@router.message(AddService.currency)
async def as_currency_text(message: Message, db: Database):
    lang = await db.get_lang(message.from_user.id)
    await message.answer(t(lang, "as_use_buttons"))


@router.callback_query(AddService.currency, F.data.in_({"cur:RUB", "cur:UZS"}))
async def as_currency(call: CallbackQuery, state: FSMContext, bot: Bot, db: Database):
    uid = call.from_user.id
    lang = await db.get_lang(uid)
    currency = call.data.split(":", 1)[1]
    data = await state.get_data()
    await call.answer()

    try:
        await bot.edit_message_reply_markup(
            chat_id=uid, message_id=call.message.message_id, reply_markup=None
        )
    except TelegramBadRequest:
        pass

    await _save_new_service(bot, uid, state, db, lang, data["price"], currency)


# ============ Ro'yxatlar ============
@router.message(F.text.in_(variants("btn_workers")))
async def list_workers(message: Message, state: FSMContext, db: Database):
    await state.clear()
    lang = await db.get_lang(message.from_user.id)
    workers = await db.list_workers()
    if not workers:
        await message.answer(t(lang, "workers_empty"), reply_markup=kb.admin_menu(lang))
        return
    await message.answer(t(lang, "workers_title", n=len(workers)), reply_markup=kb.admin_menu(lang))
    for i, w in enumerate(workers, 1):
        status = t(lang, "worker_linked" if w["tg_id"] else "worker_pending")
        text = f"{i}. <b>{esc(w['full_name'])}</b> — {esc(w['specialty'])}\n    📱 +{w['phone']} · {status}"
        await message.answer(text)


@router.message(F.text.in_(variants("btn_services")))
async def list_services(message: Message, state: FSMContext, db: Database):
    await state.clear()
    lang = await db.get_lang(message.from_user.id)
    services = await db.list_services()
    if not services:
        await message.answer(t(lang, "services_empty"), reply_markup=kb.admin_menu(lang))
        return
    await message.answer(t(lang, "services_title", n=len(services)), reply_markup=kb.admin_menu(lang))
    for i, s in enumerate(services, 1):
        text = f"{i}. {esc(s['name'])} — <b>{fmt_amount(s['price'])}</b> {CUR_NAME[s['currency']][lang]}"
        await message.answer(text)


# ============ Ishchilarni va ishlarni tahrirlash ==========
@router.message(F.text.in_(variants("btn_edit_workers")))
async def edit_workers_list(message: Message, state: FSMContext, db: Database):
    await state.clear()
    lang = await db.get_lang(message.from_user.id)
    workers = await db.list_workers()
    if not workers:
        await message.answer(t(lang, "workers_empty"), reply_markup=kb.admin_menu(lang))
        return
    await message.answer(t(lang, "edit_workers_title", n=len(workers)), reply_markup=kb.admin_menu(lang))
    for i, w in enumerate(workers, 1):
        text = f"{i}. <b>{esc(w['full_name'])}</b> — {esc(w['specialty'])}\n    📱 +{w['phone']}"
        await message.answer(text, reply_markup=kb.worker_item_kb(lang, w["id"]))


@router.message(F.text.in_(variants("btn_edit_services")))
async def edit_services_list(message: Message, state: FSMContext, db: Database):
    await state.clear()
    lang = await db.get_lang(message.from_user.id)
    services = await db.list_services()
    if not services:
        await message.answer(t(lang, "services_empty"), reply_markup=kb.admin_menu(lang))
        return
    await message.answer(t(lang, "edit_services_title", n=len(services)), reply_markup=kb.admin_menu(lang))
    for i, s in enumerate(services, 1):
        text = f"{i}. {esc(s['name'])} — <b>{fmt_amount(s['price'])}</b> {CUR_NAME[s['currency']][lang]}"
        await message.answer(text, reply_markup=kb.service_item_kb(lang, s["id"]))


@router.callback_query(F.data.startswith("ewmenu:"))
async def edit_worker_menu(call: CallbackQuery, state: FSMContext, db: Database):
    await state.clear()
    worker_id = int(call.data.split(":", 1)[1])
    lang = await db.get_lang(call.from_user.id)
    worker = await db.get_worker(worker_id)
    await call.answer()
    if not worker:
        await call.message.answer(t(lang, "edit_not_found"))
        return
    await call.message.answer(
        t(lang, "edit_worker_title", name=esc(worker["full_name"]), specialty=esc(worker["specialty"]), phone=worker["phone"]),
        reply_markup=kb.edit_worker_menu(lang, worker_id),
    )


@router.callback_query(F.data.startswith("esmenu:"))
async def edit_service_menu(call: CallbackQuery, state: FSMContext, db: Database):
    await state.clear()
    service_id = int(call.data.split(":", 1)[1])
    lang = await db.get_lang(call.from_user.id)
    service = await db.get_service(service_id)
    await call.answer()
    if not service:
        await call.message.answer(t(lang, "edit_not_found"))
        return
    await call.message.answer(
        t(lang, "edit_service_title", name=esc(service["name"]), price=fmt_amount(service["price"]), cur=CUR_NAME[service["currency"]][lang]),
        reply_markup=kb.edit_service_menu(lang, service_id),
    )


@router.callback_query(F.data.startswith("dw:"))
async def delete_worker(call: CallbackQuery, state: FSMContext, db: Database):
    _, worker_id, action = call.data.split(":")
    lang = await db.get_lang(call.from_user.id)
    worker_id = int(worker_id)
    worker = await db.get_worker(worker_id)
    await call.answer()
    if not worker:
        await call.message.answer(t(lang, "edit_not_found"))
        return
    if action == "confirm":
        await call.message.answer(
            t(lang, "delete_worker_confirm"),
            reply_markup=kb.confirm_delete_worker_kb(lang, worker_id),
        )
    elif action == "no":
        await call.message.answer(t(lang, "cancelled"), reply_markup=kb.admin_menu(lang))
    elif action == "yes":
        if await db.deactivate_worker(worker_id):
            await call.message.answer(t(lang, "delete_done", value=esc(worker["full_name"])), reply_markup=kb.admin_menu(lang))
        else:
            await call.message.answer(t(lang, "edit_failed"), reply_markup=kb.admin_menu(lang))
    await state.clear()


@router.callback_query(F.data.startswith("ds:"))
async def delete_service(call: CallbackQuery, state: FSMContext, db: Database):
    _, service_id, action = call.data.split(":")
    lang = await db.get_lang(call.from_user.id)
    service_id = int(service_id)
    service = await db.get_service(service_id)
    await call.answer()
    if not service:
        await call.message.answer(t(lang, "edit_not_found"))
        return
    if action == "confirm":
        await call.message.answer(
            t(lang, "delete_service_confirm"),
            reply_markup=kb.confirm_delete_service_kb(lang, service_id),
        )
    elif action == "no":
        await call.message.answer(t(lang, "cancelled"), reply_markup=kb.admin_menu(lang))
    elif action == "yes":
        if await db.deactivate_service(service_id):
            await call.message.answer(t(lang, "delete_done", value=esc(service["name"])), reply_markup=kb.admin_menu(lang))
        else:
            await call.message.answer(t(lang, "edit_failed"), reply_markup=kb.admin_menu(lang))
    await state.clear()


@router.callback_query(F.data.startswith("ew:"))
async def start_edit_worker(call: CallbackQuery, state: FSMContext, db: Database):
    _, worker_id, field = call.data.split(":")
    lang = await db.get_lang(call.from_user.id)
    if not await db.get_worker(int(worker_id)):
        await call.answer(t(lang, "edit_not_found"), show_alert=True)
        return
    await state.update_data(worker_id=int(worker_id))
    await call.answer()
    if field == "name":
        await state.set_state(EditWorker.full_name)
        await call.message.answer(t(lang, "edit_worker_ask_name"), reply_markup=kb.cancel_kb(lang))
    elif field == "specialty":
        await state.set_state(EditWorker.specialty)
        await call.message.answer(t(lang, "edit_worker_ask_specialty"), reply_markup=kb.cancel_kb(lang))
    elif field == "phone":
        await state.set_state(EditWorker.phone)
        await call.message.answer(t(lang, "edit_worker_ask_phone"), reply_markup=kb.cancel_kb(lang))


@router.message(EditWorker.full_name, F.text)
async def save_worker_name(message: Message, state: FSMContext, db: Database):
    lang = await db.get_lang(message.from_user.id)
    name = " ".join(message.text.split())
    if not 3 <= len(name) <= 100:
        await message.answer(t(lang, "aw_bad_name"))
        return
    data = await state.get_data()
    if not await db.update_worker(data["worker_id"], full_name=name):
        await message.answer(t(lang, "edit_failed"), reply_markup=kb.admin_menu(lang))
    else:
        await message.answer(t(lang, "edit_done", value=esc(name)), reply_markup=kb.admin_menu(lang))
    await state.clear()


@router.message(EditWorker.specialty, F.text)
async def save_worker_specialty(message: Message, state: FSMContext, db: Database):
    lang = await db.get_lang(message.from_user.id)
    specialty = " ".join(message.text.split())
    if not 2 <= len(specialty) <= 60:
        await message.answer(t(lang, "aw_bad_specialty"))
        return
    data = await state.get_data()
    if not await db.update_worker(data["worker_id"], specialty=specialty):
        await message.answer(t(lang, "edit_failed"), reply_markup=kb.admin_menu(lang))
    else:
        await message.answer(t(lang, "edit_done", value=esc(specialty)), reply_markup=kb.admin_menu(lang))
    await state.clear()


@router.message(EditWorker.phone)
async def save_worker_phone(message: Message, state: FSMContext, db: Database):
    lang = await db.get_lang(message.from_user.id)
    raw_phone = message.contact.phone_number if message.contact else message.text
    phone = normalize_phone(raw_phone)
    if phone is None:
        await message.answer(t(lang, "aw_bad_phone"))
        return
    data = await state.get_data()
    if not await db.update_worker(data["worker_id"], phone=phone):
        await message.answer(t(lang, "edit_failed"), reply_markup=kb.admin_menu(lang))
    else:
        await message.answer(t(lang, "edit_done", value="+" + phone), reply_markup=kb.admin_menu(lang))
    await state.clear()


@router.callback_query(F.data.startswith("es:"))
async def start_edit_service(call: CallbackQuery, state: FSMContext, db: Database):
    _, service_id, field = call.data.split(":")
    lang = await db.get_lang(call.from_user.id)
    if not await db.get_service(int(service_id)):
        await call.answer(t(lang, "edit_not_found"), show_alert=True)
        return
    await state.update_data(service_id=int(service_id))
    await call.answer()
    if field == "name":
        await state.set_state(EditService.name_uz)
        await call.message.answer(t(lang, "edit_service_ask_name_uz"), reply_markup=kb.cancel_kb(lang))
    elif field == "price":
        await state.set_state(EditService.price)
        await call.message.answer(t(lang, "edit_service_ask_price"), reply_markup=kb.cancel_kb(lang))
    elif field == "currency":
        await call.message.answer(t(lang, "as_ask_currency"), reply_markup=kb.service_currency_kb(lang, int(service_id)))


@router.message(EditService.name_uz, F.text)
async def save_service_name_uz(message: Message, state: FSMContext, db: Database):
    lang = await db.get_lang(message.from_user.id)
    name_uz = " ".join(message.text.split())
    if not 2 <= len(name_uz) <= 80:
        await message.answer(t(lang, "as_bad_name"))
        return
    await state.update_data(name_uz=name_uz)
    await state.set_state(EditService.name_ru)
    await message.answer(t(lang, "edit_service_ask_name_ru"), reply_markup=kb.cancel_kb(lang))


@router.message(EditService.name_ru, F.text)
async def save_service_name_ru(message: Message, state: FSMContext, db: Database):
    lang = await db.get_lang(message.from_user.id)
    name_ru = " ".join(message.text.split())
    if not 2 <= len(name_ru) <= 80:
        await message.answer(t(lang, "as_bad_name"))
        return
    data = await state.get_data()
    name_uz = data["name_uz"]
    if not await db.update_service(
        data["service_id"],
        name=name_uz,
        name_key=name_uz.casefold(),
        name_uz=name_uz,
        name_ru=name_ru,
    ):
        await message.answer(t(lang, "edit_failed"), reply_markup=kb.admin_menu(lang))
    else:
        await message.answer(t(lang, "edit_done", value=esc(name_uz if lang == "uz" else name_ru)), reply_markup=kb.admin_menu(lang))
    await state.clear()


@router.message(EditService.price, F.text)
async def save_service_price(message: Message, state: FSMContext, db: Database):
    lang = await db.get_lang(message.from_user.id)
    price = parse_price(message.text)
    if price is None:
        await message.answer(t(lang, "as_bad_price"))
        return
    data = await state.get_data()
    if not await db.update_service(data["service_id"], price=price):
        await message.answer(t(lang, "edit_failed"), reply_markup=kb.admin_menu(lang))
    else:
        await message.answer(t(lang, "edit_done", value=fmt_amount(price)), reply_markup=kb.admin_menu(lang))
    await state.clear()


@router.callback_query(F.data.startswith("escurrency:"))
async def save_service_currency(call: CallbackQuery, state: FSMContext, db: Database):
    _, service_id, currency = call.data.split(":")
    lang = await db.get_lang(call.from_user.id)
    await call.answer()
    if not await db.update_service(int(service_id), currency=currency):
        await call.message.answer(t(lang, "edit_failed"), reply_markup=kb.admin_menu(lang))
    else:
        await call.message.answer(t(lang, "edit_done", value=CUR_NAME[currency][lang]), reply_markup=kb.admin_menu(lang))
    await state.clear()


# ============ Test buyruqlari (faqat DEBUG=1) ============
@router.message(Command("demo_order"))
async def demo_order(message: Message, db: Database, config: Config):
    if not config.debug:
        return
    lang = await db.get_lang(message.from_user.id)
    await db.create_demo_data()
    await message.answer(t(lang, "demo_added"))


@router.message(Command("demo_clear"))
async def demo_clear(message: Message, db: Database, config: Config):
    if not config.debug:
        return
    lang = await db.get_lang(message.from_user.id)
    await db.clear_demo_data()
    await message.answer(t(lang, "demo_cleared"))


# ============ Qabul qilingan mashinalarni tahrirlash / o'chirish ============
@router.message(F.text.in_(variants("btn_edit_orders")))
async def admin_edit_orders_list(message: Message, state: FSMContext, db: Database):
    await state.clear()
    lang = await db.get_lang(message.from_user.id)
    orders = await db.list_active_orders()
    if not orders:
        await message.answer(t(lang, "edit_orders_empty"), reply_markup=kb.admin_menu(lang))
        return
    await message.answer(t(lang, "edit_orders_title", n=len(orders)), reply_markup=kb.admin_menu(lang))
    for order in orders:
        items = await attach_display_names(db, await db.list_order_items(order["id"]), lang)
        text = t(
            lang,
            "edit_order_title",
            plate=esc(order["car_plate"]),
            services=format_order_items_lines(items, lang, with_status=True),
        )
        await message.answer(text, reply_markup=kb.order_item_kb(lang, order["id"], prefix="a"))


@router.callback_query(F.data.startswith("aomenu:"))
async def admin_edit_order_menu(call: CallbackQuery, state: FSMContext, db: Database):
    await state.clear()
    order_id = int(call.data.split(":", 1)[1])
    lang = await db.get_lang(call.from_user.id)
    order = await db.get_order(order_id)
    await call.answer()
    if not order or order["status"] not in ("new", "in_progress"):
        await call.message.answer(t(lang, "edit_not_found"))
        return
    items = await attach_display_names(db, await db.list_order_items(order_id), lang)
    await call.message.answer(
        t(lang, "edit_order_title", plate=esc(order["car_plate"]), services=format_order_items_lines(items, lang, with_status=True)),
        reply_markup=kb.edit_order_menu(lang, order_id, prefix="a"),
    )


@router.callback_query(F.data.startswith("ado:"))
async def admin_delete_order(call: CallbackQuery, state: FSMContext, db: Database):
    _, order_id_str, action = call.data.split(":")
    order_id = int(order_id_str)
    lang = await db.get_lang(call.from_user.id)
    order = await db.get_order(order_id)
    await call.answer()
    if not order or order["status"] not in ("new", "in_progress"):
        await call.message.answer(t(lang, "edit_not_found"))
        return
    if action == "confirm":
        await call.message.answer(
            t(lang, "delete_order_confirm"),
            reply_markup=kb.confirm_delete_order_kb(lang, order_id, prefix="a"),
        )
    elif action == "no":
        await call.message.answer(t(lang, "cancelled"), reply_markup=kb.admin_menu(lang))
    elif action == "yes":
        if await db.delete_order(order_id):
            await call.message.answer(t(lang, "delete_done", value=esc(order["car_plate"])), reply_markup=kb.admin_menu(lang))
        else:
            await call.message.answer(t(lang, "edit_failed"), reply_markup=kb.admin_menu(lang))
    await state.clear()


@router.callback_query(F.data.startswith("ao:"))
async def admin_edit_order_action(call: CallbackQuery, state: FSMContext, db: Database):
    _, order_id_str, action = call.data.split(":")
    order_id = int(order_id_str)
    lang = await db.get_lang(call.from_user.id)
    order = await db.get_order(order_id)
    if not order or order["status"] not in ("new", "in_progress"):
        await call.answer(t(lang, "edit_not_found"), show_alert=True)
        return
    await call.answer()
    if action == "plate":
        await state.set_state(EditOrder.car_plate)
        await state.update_data(edit_order_id=order_id)
        await call.message.answer(t(lang, "edit_order_ask_plate"), reply_markup=kb.cancel_kb(lang))
    elif action == "services":
        items = await attach_display_names(db, await db.list_order_items(order_id), lang)
        await call.message.answer(
            t(lang, "edit_order_services_title", plate=esc(order["car_plate"])),
            reply_markup=kb.edit_order_services_kb(lang, order_id, items, prefix="a"),
        )
    elif action == "addsvc":
        services = await db.list_services()
        await state.set_state(EditOrder.add_services)
        sent = await call.message.answer(
            t(lang, "admin_services_ask"),
            reply_markup=kb.admin_customer_services_kb(lang, services, set(), [], prefix="aeoa"),
        )
        await state.update_data(
            edit_order_id=order_id,
            edit_order_plate=order["car_plate"],
            selected_services=[],
            custom_services=[],
            kb_msg_id=sent.message_id,
        )


@router.message(EditOrder.car_plate, F.text)
async def admin_save_order_plate(message: Message, state: FSMContext, db: Database):
    lang = await db.get_lang(message.from_user.id)
    plate = " ".join(message.text.split()).upper()
    if not 3 <= len(normalize_plate_key(plate)) <= 30 or len(plate) > 50:
        await message.answer(t(lang, "customer_plate_bad"))
        return
    data = await state.get_data()
    if not await db.update_order_plate(data["edit_order_id"], plate):
        await message.answer(t(lang, "edit_failed"), reply_markup=kb.admin_menu(lang))
    else:
        await message.answer(t(lang, "edit_done", value=esc(plate)), reply_markup=kb.admin_menu(lang))
    await state.clear()


@router.callback_query(F.data.startswith("aoidel:"))
async def admin_delete_order_item(call: CallbackQuery, db: Database):
    _, order_id_str, item_id_str = call.data.split(":")
    order_id, item_id = int(order_id_str), int(item_id_str)
    lang = await db.get_lang(call.from_user.id)
    res = await db.delete_order_item(item_id, order_id)
    if res == "last":
        await call.answer(t(lang, "edit_order_item_last"), show_alert=True)
        return
    if res != "ok":
        await call.answer(t(lang, "edit_not_found"), show_alert=True)
        return
    await call.answer(t(lang, "edit_order_item_deleted"))
    items = await attach_display_names(db, await db.list_order_items(order_id), lang)
    await call.message.edit_reply_markup(
        reply_markup=kb.edit_order_services_kb(lang, order_id, items, prefix="a")
    )


@router.callback_query(F.data.startswith("aoiprice:"))
async def admin_start_edit_order_item_price(call: CallbackQuery, state: FSMContext, db: Database):
    _, order_id_str, item_id_str = call.data.split(":")
    order_id, item_id = int(order_id_str), int(item_id_str)
    lang = await db.get_lang(call.from_user.id)
    item = await db.get_order_item(item_id)
    if not item or item["order_id"] != order_id or item["status"] != "in_progress":
        await call.answer(t(lang, "edit_not_found"), show_alert=True)
        return
    await call.answer()
    items = await attach_display_names(db, [item], lang)
    await state.set_state(EditOrder.item_price)
    sent = await call.message.answer(
        t(lang, "ask_custom_service_price", name=esc(items[0]["display_name"])),
        reply_markup=kb.price_presets_kb(lang, prefix="aeoi"),
    )
    await state.update_data(
        edit_order_id=order_id,
        edit_item_id=item_id,
        edit_item_name=items[0]["display_name"],
        price_kb_msg_id=sent.message_id,
    )


@router.callback_query(EditOrder.item_price, F.data.startswith("aeoiprice:"))
async def admin_pick_edit_order_item_price(call: CallbackQuery, state: FSMContext, db: Database):
    lang = await db.get_lang(call.from_user.id)
    value = call.data.split(":", 1)[1]
    data = await state.get_data()
    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    if value == "custom":
        await state.update_data(price_kb_msg_id=None)
        await call.message.answer(
            t(lang, "ask_manual_service_price", name=esc(data["edit_item_name"])),
            reply_markup=kb.cancel_kb(lang),
        )
        return
    price = int(value)
    if not await db.update_order_item_price(data["edit_item_id"], data["edit_order_id"], price, "RUB"):
        await call.message.answer(t(lang, "edit_failed"), reply_markup=kb.admin_menu(lang))
    else:
        await call.message.answer(
            t(lang, "edit_done", value=f"{fmt_amount(price)} {CUR_NAME['RUB'][lang]}"),
            reply_markup=kb.admin_menu(lang),
        )
    await state.clear()


@router.message(EditOrder.item_price, F.text)
async def admin_manual_edit_order_item_price(message: Message, state: FSMContext, bot: Bot, db: Database):
    lang = await db.get_lang(message.from_user.id)
    parsed = parse_price_and_currency(message.text)
    if parsed is None:
        await message.answer(t(lang, "as_bad_price"))
        return
    price, currency = parsed
    data = await state.get_data()
    price_kb_msg_id = data.get("price_kb_msg_id")
    if price_kb_msg_id:
        try:
            await bot.edit_message_reply_markup(
                chat_id=message.chat.id, message_id=price_kb_msg_id, reply_markup=None
            )
        except TelegramBadRequest:
            pass
    if not await db.update_order_item_price(data["edit_item_id"], data["edit_order_id"], price, currency):
        await message.answer(t(lang, "edit_failed"), reply_markup=kb.admin_menu(lang))
    else:
        await message.answer(
            t(lang, "edit_done", value=f"{fmt_amount(price)} {CUR_NAME[currency][lang]}"),
            reply_markup=kb.admin_menu(lang),
        )
    await state.clear()


@router.callback_query(EditOrder.add_services, F.data.startswith("aeoasvc:"))
async def admin_edit_order_toggle_service(call: CallbackQuery, state: FSMContext, db: Database):
    service_id = int(call.data.split(":", 1)[1])
    lang = await db.get_lang(call.from_user.id)
    data = await state.get_data()
    selected = set(data.get("selected_services", []))
    if service_id in selected:
        selected.remove(service_id)
    else:
        selected.add(service_id)
    await state.update_data(selected_services=list(selected))
    await call.answer()
    await call.message.edit_reply_markup(
        reply_markup=kb.admin_customer_services_kb(lang, await db.list_services(), selected, data.get("custom_services", []), prefix="aeoa")
    )


@router.callback_query(EditOrder.add_services, F.data.startswith("aeoacustom:"))
async def admin_edit_order_toggle_custom(call: CallbackQuery, state: FSMContext, db: Database):
    idx = int(call.data.split(":", 1)[1])
    lang = await db.get_lang(call.from_user.id)
    data = await state.get_data()
    custom_services = list(data.get("custom_services", []))
    if 0 <= idx < len(custom_services):
        custom_services[idx] = {**custom_services[idx], "selected": not custom_services[idx].get("selected", True)}
        await state.update_data(custom_services=custom_services)
    selected = set(data.get("selected_services", []))
    await call.answer()
    await call.message.edit_reply_markup(
        reply_markup=kb.admin_customer_services_kb(lang, await db.list_services(), selected, custom_services, prefix="aeoa")
    )


@router.message(EditOrder.add_services, F.text)
async def admin_edit_order_add_custom_text(message: Message, state: FSMContext, bot: Bot, db: Database):
    lang = await db.get_lang(message.from_user.id)
    parsed = parse_custom_services(message.text, allow_unpriced=True)
    if not parsed:
        await message.answer(t(lang, "admin_custom_services_bad"))
        return
    data = await state.get_data()
    custom_services = list(data.get("custom_services", []))
    for item in parsed:
        custom_services.append({**item, "selected": True})
    kb_msg_id = data.get("kb_msg_id")
    if kb_msg_id:
        try:
            await bot.edit_message_reply_markup(chat_id=message.chat.id, message_id=kb_msg_id, reply_markup=None)
        except TelegramBadRequest:
            pass
    selected_ids = list(data.get("selected_services", []))
    lines = await format_draft_services(lang, db, selected_ids, custom_services)
    sent = await message.answer(
        t(lang, "admin_custom_services_added", services="\n".join(lines)),
        reply_markup=kb.admin_customer_services_kb(lang, await db.list_services(), set(selected_ids), custom_services, prefix="aeoa"),
    )
    await state.update_data(custom_services=custom_services, kb_msg_id=sent.message_id)


async def _ask_next_admin_edit_add_price(message: Message, state: FSMContext, lang: str, custom_services: list, idx: int):
    await state.set_state(EditOrder.add_custom_price)
    sent = await message.answer(
        t(lang, "ask_custom_service_price", name=esc(custom_services[idx]["name"])),
        reply_markup=kb.price_presets_kb(lang, prefix="aeoa"),
    )
    await state.update_data(custom_services=custom_services, price_target_idx=idx, price_kb_msg_id=sent.message_id)


async def _finalize_admin_edit_add_items(message: Message, state: FSMContext, db: Database, lang: str, data: dict, custom_services: list):
    selected = list(data.get("selected_services", []))
    active_custom = [c for c in custom_services if c.get("selected", True)]
    added = await db.add_items_to_order(data["edit_order_id"], selected, active_custom, worker_id=None)
    if not added:
        await message.answer(t(lang, "edit_failed"), reply_markup=kb.admin_menu(lang))
    else:
        await message.answer(
            t(lang, "edit_order_items_added", plate=esc(data["edit_order_plate"])),
            reply_markup=kb.admin_menu(lang),
        )
    await state.clear()


@router.callback_query(EditOrder.add_services, F.data == "aeoasvc_done")
async def admin_edit_order_add_done(call: CallbackQuery, state: FSMContext, db: Database):
    lang = await db.get_lang(call.from_user.id)
    data = await state.get_data()
    selected = list(data.get("selected_services", []))
    custom_services = list(data.get("custom_services", []))
    if not selected and not [c for c in custom_services if c.get("selected", True)]:
        await call.answer(t(lang, "customer_no_services"), show_alert=True)
        return
    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    next_idx = find_next_unpriced_idx(custom_services)
    if next_idx is not None:
        await _ask_next_admin_edit_add_price(call.message, state, lang, custom_services, next_idx)
        return
    await _finalize_admin_edit_add_items(call.message, state, db, lang, data, custom_services)


@router.callback_query(F.data == "aeoasvc_cancel")
async def admin_edit_order_add_cancel(call: CallbackQuery, state: FSMContext, db: Database):
    await state.clear()
    lang = await db.get_lang(call.from_user.id)
    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await call.message.answer(t(lang, "cancelled"), reply_markup=kb.admin_menu(lang))


@router.callback_query(EditOrder.add_custom_price, F.data.startswith("aeoaprice:"))
async def admin_edit_order_pick_add_price(call: CallbackQuery, state: FSMContext, db: Database):
    lang = await db.get_lang(call.from_user.id)
    value = call.data.split(":", 1)[1]
    data = await state.get_data()
    custom_services = list(data.get("custom_services", []))
    idx = data.get("price_target_idx")
    if idx is None or not 0 <= idx < len(custom_services):
        await call.answer(t(lang, "edit_failed"), show_alert=True)
        await state.clear()
        return
    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    if value == "custom":
        await state.update_data(price_kb_msg_id=None)
        await call.message.answer(
            t(lang, "ask_manual_service_price", name=esc(custom_services[idx]["name"])),
            reply_markup=kb.cancel_kb(lang),
        )
        return
    custom_services[idx] = {**custom_services[idx], "price": int(value), "currency": "RUB"}
    next_idx = find_next_unpriced_idx(custom_services)
    if next_idx is not None:
        await _ask_next_admin_edit_add_price(call.message, state, lang, custom_services, next_idx)
        return
    await _finalize_admin_edit_add_items(call.message, state, db, lang, data, custom_services)


@router.message(EditOrder.add_custom_price, F.text)
async def admin_edit_order_manual_add_price(message: Message, state: FSMContext, bot: Bot, db: Database):
    lang = await db.get_lang(message.from_user.id)
    parsed = parse_price_and_currency(message.text)
    if parsed is None:
        await message.answer(t(lang, "as_bad_price"))
        return
    price, currency = parsed
    data = await state.get_data()
    price_kb_msg_id = data.get("price_kb_msg_id")
    if price_kb_msg_id:
        try:
            await bot.edit_message_reply_markup(chat_id=message.chat.id, message_id=price_kb_msg_id, reply_markup=None)
        except TelegramBadRequest:
            pass
    custom_services = list(data.get("custom_services", []))
    idx = data.get("price_target_idx")
    if idx is None or not 0 <= idx < len(custom_services):
        await message.answer(t(lang, "edit_failed"), reply_markup=kb.admin_menu(lang))
        await state.clear()
        return
    custom_services[idx] = {**custom_services[idx], "price": price, "currency": currency}
    next_idx = find_next_unpriced_idx(custom_services)
    if next_idx is not None:
        await _ask_next_admin_edit_add_price(message, state, lang, custom_services, next_idx)
        return
    await _finalize_admin_edit_add_items(message, state, db, lang, data, custom_services)


# ============ Mashinaga usta biriktirish (Navbat / Ochered) ============
@router.message(F.text.in_(variants("btn_assign_worker")))
async def admin_assign_worker_queue(message: Message, state: FSMContext, db: Database):
    await state.clear()
    lang = await db.get_lang(message.from_user.id)
    orders = await db.list_queued_cars()
    if not orders:
        await message.answer(t(lang, "assign_queue_empty"), reply_markup=kb.admin_menu(lang))
        return
    await message.answer(
        t(lang, "assign_queue_title", n=len(orders)),
        reply_markup=kb.assign_queue_kb(lang, orders),
    )


@router.callback_query(F.data == "asgback")
async def admin_assign_back_to_queue(call: CallbackQuery, state: FSMContext, db: Database):
    await state.clear()
    lang = await db.get_lang(call.from_user.id)
    orders = await db.list_queued_cars()
    await call.answer()
    if not orders:
        try:
            await call.message.edit_text(t(lang, "assign_queue_empty"))
        except TelegramBadRequest:
            await call.message.answer(t(lang, "assign_queue_empty"), reply_markup=kb.admin_menu(lang))
        return
    try:
        await call.message.edit_text(
            t(lang, "assign_queue_title", n=len(orders)),
            reply_markup=kb.assign_queue_kb(lang, orders),
        )
    except TelegramBadRequest:
        await call.message.answer(
            t(lang, "assign_queue_title", n=len(orders)),
            reply_markup=kb.assign_queue_kb(lang, orders),
        )


@router.callback_query(F.data.startswith("asgcar:"))
async def admin_assign_select_car(call: CallbackQuery, state: FSMContext, db: Database):
    order_id = int(call.data.split(":", 1)[1])
    lang = await db.get_lang(call.from_user.id)
    order = await db.get_order(order_id)
    if not order or order["status"] not in ("new", "in_progress"):
        await call.answer(t(lang, "edit_not_found"), show_alert=True)
        return

    unassigned = await db.list_unassigned_order_items(order_id)
    await call.answer()
    if not unassigned:
        all_items = await db.list_order_items(order_id)
        workers = {w["id"]: w["full_name"] for w in await db.list_workers()}
        localized_all = await attach_display_names(db, [it for it in all_items if it["status"] == "in_progress"], lang)
        assigned_lines = [
            f"• {esc(it['display_name'])} — 👷 {esc(workers.get(it['worker_id'], '-'))}"
            for it in localized_all
            if it.get("worker_id")
        ]
        back_kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=t(lang, "edit_order_back"), callback_data="asgback")
        ]])
        text = t(
            lang,
            "assign_no_unassigned_items",
            plate=esc(order["car_plate"]),
            assigned="\n".join(assigned_lines) or "• —",
        )
        try:
            await call.message.edit_text(text, reply_markup=back_kb)
        except TelegramBadRequest:
            await call.message.answer(text, reply_markup=back_kb)
        return

    localized = await attach_display_names(db, unassigned, lang)
    await state.set_state(AssignWorker.selecting_items)
    await state.update_data(order_id=order_id, car_plate=order["car_plate"], selected_items=[])
    text = t(lang, "assign_select_items", plate=esc(order["car_plate"]))
    markup = kb.assign_items_kb(lang, order_id, localized, set())
    try:
        await call.message.edit_text(text, reply_markup=markup)
    except TelegramBadRequest:
        await call.message.answer(text, reply_markup=markup)


@router.callback_query(AssignWorker.selecting_items, F.data.startswith("asgitem:"))
async def admin_assign_toggle_item(call: CallbackQuery, state: FSMContext, db: Database):
    _, order_id_str, item_id_str = call.data.split(":")
    order_id, item_id = int(order_id_str), int(item_id_str)
    lang = await db.get_lang(call.from_user.id)
    data = await state.get_data()
    if data.get("order_id") != order_id:
        await call.answer(t(lang, "edit_not_found"), show_alert=True)
        return

    items = await db.list_unassigned_order_items(order_id)
    available_ids = {it["id"] for it in items}
    selected = {sid for sid in data.get("selected_items", []) if sid in available_ids}
    if item_id in available_ids:
        if item_id in selected:
            selected.remove(item_id)
        else:
            selected.add(item_id)
    await state.update_data(selected_items=list(selected))
    localized = await attach_display_names(db, items, lang)
    await call.answer()
    await call.message.edit_reply_markup(
        reply_markup=kb.assign_items_kb(lang, order_id, localized, selected)
    )


@router.callback_query(AssignWorker.selecting_items, F.data.startswith("asgnext:"))
async def admin_assign_choose_worker(call: CallbackQuery, state: FSMContext, db: Database):
    order_id = int(call.data.split(":", 1)[1])
    lang = await db.get_lang(call.from_user.id)
    data = await state.get_data()
    selected = list(data.get("selected_items", []))
    if not selected:
        await call.answer(t(lang, "assign_no_items_selected"), show_alert=True)
        return
    workers = await db.list_workers()
    if not workers:
        await call.answer(t(lang, "workers_empty"), show_alert=True)
        return
    await call.answer()
    text = t(lang, "assign_select_worker", plate=esc(data.get("car_plate", "")))
    markup = kb.assign_workers_kb(lang, order_id, workers)
    try:
        await call.message.edit_text(text, reply_markup=markup)
    except TelegramBadRequest:
        await call.message.answer(text, reply_markup=markup)


@router.callback_query(AssignWorker.selecting_items, F.data.startswith("asgwrk:"))
async def admin_assign_confirm_worker(call: CallbackQuery, state: FSMContext, bot: Bot, db: Database):
    _, order_id_str, worker_id_str = call.data.split(":")
    order_id, worker_id = int(order_id_str), int(worker_id_str)
    lang = await db.get_lang(call.from_user.id)
    data = await state.get_data()
    selected = list(data.get("selected_items", []))
    worker = await db.get_worker(worker_id)
    order = await db.get_order(order_id)
    if not worker or not order or not selected:
        await call.answer(t(lang, "edit_not_found"), show_alert=True)
        await state.clear()
        return

    assigned = await db.assign_order_items_to_worker(order_id, worker_id, selected)
    if not assigned:
        remaining = await db.list_unassigned_order_items(order_id)
        if remaining:
            localized = await attach_display_names(db, remaining, lang)
            await state.update_data(selected_items=[])
            await call.answer(t(lang, "edit_failed"), show_alert=True)
            await call.message.edit_text(
                t(lang, "assign_select_items", plate=esc(order["car_plate"])),
                reply_markup=kb.assign_items_kb(lang, order_id, localized, set()),
            )
            return
        await call.answer(t(lang, "edit_not_found"), show_alert=True)
        await state.clear()
        return

    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    plate = order["car_plate"]
    admin_items = await attach_display_names(db, assigned, lang)
    await call.message.answer(
        t(
            lang,
            "assign_done_admin",
            plate=esc(plate),
            worker=esc(worker["full_name"]),
            services=format_order_items_lines(admin_items, lang),
        ),
        reply_markup=kb.admin_menu(lang),
    )

    if worker.get("tg_id"):
        w_lang = await db.get_lang(worker["tg_id"])
        w_items = await attach_display_names(db, assigned, w_lang)
        try:
            await bot.send_message(
                worker["tg_id"],
                t(
                    w_lang,
                    "worker_assigned_notice",
                    plate=esc(plate),
                    services=format_order_items_lines(w_items, w_lang),
                ),
                reply_markup=kb.worker_assigned_items_kb(w_lang, w_items),
            )
        except TelegramAPIError:
            logger.warning("Ustaga ish xabari yuborilmadi: %s", worker["tg_id"])
    else:
        await call.message.answer(t(lang, "assign_done_worker_not_linked"), reply_markup=kb.admin_menu(lang))

    await state.clear()


# ============ Ustalar tuzatayotgan mashinalar va tasdiqlash ============
@router.message(F.text.in_(variants("btn_repairing_cars")))
async def admin_repairing_cars(message: Message, state: FSMContext, db: Database):
    await state.clear()
    lang = await db.get_lang(message.from_user.id)
    orders = await db.list_repairing_orders_with_items()
    if not orders:
        await message.answer(t(lang, "repairing_cars_empty"), reply_markup=kb.admin_menu(lang))
        return
    await message.answer(t(lang, "repairing_cars_title", n=len(orders)), reply_markup=kb.admin_menu(lang))
    for order in orders:
        items = await attach_display_names(db, order["repairing_items"], lang)
        lines = []
        for it in items:
            badge = t(lang, "repairing_reported_badge" if it.get("worker_reported_done") else "repairing_in_progress_badge")
            lines.append(
                f"• {esc(it['display_name'])} ({fmt_amount(it['price'])} {CUR_NAME[it['currency']][lang]}) — "
                f"👷 {esc(it['worker_name'])} [{badge}]"
            )
        await message.answer(
            t(lang, "repairing_car_card", plate=esc(order["car_plate"]), lines="\n".join(lines)),
            reply_markup=kb.admin_repairing_car_kb(lang, items),
        )


@router.callback_query(F.data.startswith("admdone:"))
async def admin_confirm_item_done(call: CallbackQuery, bot: Bot, db: Database):
    item_id = int(call.data.split(":", 1)[1])
    lang = await db.get_lang(call.from_user.id)
    item = await db.confirm_order_item_done(item_id)

    remaining_rows = []
    if call.message and call.message.reply_markup:
        target_cb = f"admdone:{item_id}"
        for row in call.message.reply_markup.inline_keyboard:
            new_row = [btn for btn in row if btn.callback_data != target_cb]
            if new_row:
                remaining_rows.append(new_row)
    new_markup = InlineKeyboardMarkup(inline_keyboard=remaining_rows) if remaining_rows else None
    try:
        await call.message.edit_reply_markup(reply_markup=new_markup)
    except TelegramBadRequest:
        pass

    if not item:
        await call.answer(t(lang, "edit_not_found"), show_alert=True)
        return

    await call.answer()
    admin_items = await attach_display_names(db, [item], lang)
    service_name = admin_items[0]["display_name"]
    worker_name = item.get("worker_name") or "-"

    if item["completed_order"]:
        totals = await db._all(
            "SELECT currency, SUM(price) AS total FROM order_items WHERE order_id = ? GROUP BY currency",
            (item["order_id"],),
        )
        totals_text = "\n".join(
            f"   • <b>{fmt_amount(r['total'])}</b> {CUR_NAME[r['currency']][lang]}"
            for r in totals
        ) or "   • 0"
        await call.message.answer(
            t(
                lang,
                "admin_confirmed_car_completed",
                plate=esc(item["car_plate"]),
                worker=esc(worker_name),
                service=esc(service_name),
                totals=totals_text,
            ),
            reply_markup=kb.admin_menu(lang),
        )
    else:
        await call.message.answer(
            t(
                lang,
                "admin_confirmed_item_done",
                plate=esc(item["car_plate"]),
                worker=esc(worker_name),
                service=esc(service_name),
            ),
            reply_markup=kb.admin_menu(lang),
        )

    if item.get("worker_tg_id"):
        w_lang = await db.get_lang(item["worker_tg_id"])
        w_items = await attach_display_names(db, [item], w_lang)
        try:
            await bot.send_message(
                item["worker_tg_id"],
                t(
                    w_lang,
                    "worker_admin_confirmed_notice",
                    plate=esc(item["car_plate"]),
                    service=esc(w_items[0]["display_name"]),
                ),
            )
        except TelegramAPIError:
            logger.warning("Ustaga tasdiq xabari yuborilmadi: %s", item["worker_tg_id"])
