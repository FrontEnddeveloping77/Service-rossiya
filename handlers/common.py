"""Hamma uchun umumiy: /start, til tanlash, telefon raqamni qabul qilish, rolni aniqlash."""
from datetime import datetime, timezone
import logging
import re

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.filters import BaseFilter, Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

import keyboards as kb
from config import Config
from db import Database
from states import AddCustomer, WorkerAddCar, WorkerAttendance, WorkerEditOrder
from texts import CHOOSE_LANG, LANGS, CUR_NAME, t, variants
from utils import (
    attach_display_names,
    clean_digits,
    esc,
    find_next_unpriced_idx,
    fmt_amount,
    format_draft_services,
    format_duration_seconds,
    format_order_items_lines,
    normalize_phone,
    normalize_plate_key,
    parse_custom_services,
    parse_price_and_currency,
)

logger = logging.getLogger(__name__)
router = Router(name="common")


class NotAdmin(BaseFilter):
    async def __call__(self, event: Message | CallbackQuery, config: Config) -> bool:
        return event.from_user is not None and event.from_user.id not in config.admin_ids


async def send_home(bot: Bot, db: Database, config: Config, user_id: int, lang: str) -> None:
    """Foydalanuvchi rolini aniqlaydi (admin / ishchi / mijoz) va mos menyuni yuboradi."""
    # 1) Admin: ID si .env dagi ADMIN_IDS ro'yxatida bo'lsa
    if user_id in config.admin_ids:
        await bot.send_message(user_id, t(lang, "welcome_admin"), reply_markup=kb.admin_menu(lang))
        return

    # 2) Ishchi: Telegram ID si bo'yicha
    worker = await db.get_worker_by_tg(user_id)

    # 3) Raqami ma'lum bo'lsa, ishchilar ro'yxatidan qidiramiz
    user = await db.get_user(user_id)
    if not worker and user and user["phone"]:
        worker = await db.link_worker_by_phone(user["phone"], user_id)

    if worker:
        await bot.send_message(
            user_id,
            t(lang, "welcome_worker", name=esc(worker["full_name"]), specialty=esc(worker["specialty"])),
            reply_markup=kb.worker_menu(lang),
        )
        return

    # 4) Raqam hali yo'q: so'raymiz (bot shu orqali ishchini taniydi)
    if not user or not user["phone"]:
        await bot.send_message(user_id, t(lang, "share_phone_ask"), reply_markup=kb.contact_kb(lang))
        return

    # 5) Qolganlar: mijoz
    await bot.send_message(user_id, t(lang, "welcome_customer"), reply_markup=kb.basic_menu(lang))
    services = await db.list_services()
    if services:
        await bot.send_message(
            user_id,
            t(lang, "customer_service_ask"),
            reply_markup=kb.public_customer_services_kb(lang, services, set()),
        )


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, bot: Bot, db: Database, config: Config):
    await state.clear()
    uid = message.from_user.id
    await db.upsert_user(uid, message.from_user.first_name or "")
    user = await db.get_user(uid)
    lang = user["lang"] if user and user["lang"] in LANGS else None
    if not lang:
        lang = "ru"
        await db.set_lang(uid, lang, message.from_user.first_name or "")
    await send_home(bot, db, config, uid, lang)


@router.message(Command("id"))
async def cmd_id(message: Message):
    await message.answer(f"Telegram ID / ID: <code>{message.from_user.id}</code>")


@router.message(F.text.in_(variants("btn_lang")))
async def change_lang(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(CHOOSE_LANG, reply_markup=kb.lang_kb())


@router.callback_query(F.data.startswith("lang:"))
async def on_lang(call: CallbackQuery, state: FSMContext, bot: Bot, db: Database, config: Config):
    lang = call.data.split(":", 1)[1]
    if lang not in LANGS:
        await call.answer()
        return
    await state.clear()
    uid = call.from_user.id
    await db.set_lang(uid, lang, call.from_user.first_name or "")
    await call.answer()
    try:
        await bot.delete_message(chat_id=uid, message_id=call.message.message_id)
    except TelegramBadRequest:
        pass
    await send_home(bot, db, config, uid, lang)


@router.message(F.contact, StateFilter(None))
async def on_contact(message: Message, bot: Bot, db: Database, config: Config):
    uid = message.from_user.id
    lang = await db.get_lang(uid)
    contact = message.contact

    # Xavfsizlik: faqat o'zining kontaktini qabul qilamiz (boshqa odamning raqamini yuborib,
    # ishchi bo'lib olishning oldini oladi)
    if contact.user_id != uid:
        await message.answer(t(lang, "phone_not_yours"), reply_markup=kb.contact_kb(lang))
        return

    phone = normalize_phone(contact.phone_number) or clean_digits(contact.phone_number)
    await db.upsert_user(uid, message.from_user.first_name or "")
    await db.set_user_phone(uid, phone)
    await send_home(bot, db, config, uid, lang)


@router.callback_query(F.data.startswith("pubsvc:"))
async def toggle_public_service(call: CallbackQuery, state: FSMContext, db: Database):
    service_id = int(call.data.split(":", 1)[1])
    lang = await db.get_lang(call.from_user.id)
    data = await state.get_data()
    selected = set(data.get("public_services", []))
    if service_id in selected:
        selected.remove(service_id)
    else:
        selected.add(service_id)
    await state.update_data(public_services=list(selected))
    await call.answer()
    await call.message.edit_reply_markup(
        reply_markup=kb.public_customer_services_kb(lang, await db.list_services(), selected)
    )


@router.message(F.text.in_(variants("btn_active_orders")))
async def worker_active_orders(message: Message, state: FSMContext, db: Database):
    await state.clear()
    lang = await db.get_lang(message.from_user.id)
    worker = await db.get_worker_by_tg(message.from_user.id)
    if not worker:
        return
    items = await db.list_worker_order_items(worker["id"])
    if not items:
        await message.answer(t(lang, "worker_active_empty"), reply_markup=kb.worker_menu(lang))
        return
    await message.answer(t(lang, "worker_active_title"), reply_markup=kb.worker_menu(lang))
    for item in items:
        service = await db.get_service(item["service_id"]) if item["service_id"] else None
        service_name = None
        if service:
            service_name = service.get("name_ru") if lang == "ru" else service.get("name_uz")
            service_name = service_name or service["name"]
        service_name = service_name or item["service_name"]
        await message.answer(
            t(lang, "worker_order_item", plate=esc(item["car_plate"]), service=esc(service_name)),
            reply_markup=kb.worker_order_item_kb(lang, item["id"]),
        )


@router.callback_query(F.data.startswith("oi_done:"))
async def complete_worker_order_item(call: CallbackQuery, state: FSMContext, bot: Bot, db: Database, config: Config):
    worker = await db.get_worker_by_tg(call.from_user.id)
    if not worker:
        await call.answer()
        return
    lang = await db.get_lang(call.from_user.id)
    if not await db.is_worker_at_work(worker["id"], config.tz):
        await call.answer(t(lang, "worker_must_check_in"), show_alert=True)
        return
    item_id = int(call.data.split(":", 1)[1])
    item = await db.complete_order_item(item_id, worker["id"])
    await call.answer()
    if not item:
        await call.message.answer(t(lang, "edit_not_found"))
        return

    service = await db.get_service(item["service_id"]) if item["service_id"] else None
    service_name = None
    if service:
        service_name = service.get("name_ru") if lang == "ru" else service.get("name_uz")
        service_name = service_name or service["name"]
    service_name = service_name or item["service_name"]
    remaining_rows = []
    if call.message.reply_markup:
        target_cb = f"oi_done:{item_id}"
        for row in call.message.reply_markup.inline_keyboard:
            new_row = [btn for btn in row if btn.callback_data != target_cb]
            if new_row:
                remaining_rows.append(new_row)
    new_markup = InlineKeyboardMarkup(inline_keyboard=remaining_rows) if remaining_rows else None
    try:
        await call.message.edit_reply_markup(reply_markup=new_markup)
    except TelegramBadRequest:
        pass
    await call.message.answer(t(lang, "worker_item_done", service=esc(service_name)), reply_markup=kb.worker_menu(lang))

    admin_lang = "uz"
    if item["completed_order"]:
        totals = await db._all(
            "SELECT currency, SUM(price) AS total FROM order_items WHERE order_id = ? GROUP BY currency",
            (item["order_id"],),
        )
        total_text = "\n".join(f"• {fmt_amount(r['total'])} {CUR_NAME[r['currency']]['uz']}" for r in totals)
        admin_text = (
            f"🏁 <b>Mashina barcha xizmatlari tugadi</b>\n\n"
            f"🚗 Mashina: <b>{esc(item['car_plate'])}</b>\n"
            f"👷 Oxirgi ishchi: {esc(worker['full_name'])}\n"
            f"🧾 Oxirgi xizmat: {esc(service_name)}\n"
            f"💰 Tushumga qo'shildi:\n{total_text}"
        )
    else:
        admin_text = (
            f"✅ <b>Ishchi xizmatni tugatdi</b>\n\n"
            f"🚗 Mashina: <b>{esc(item['car_plate'])}</b>\n"
            f"👷 Ishchi: {esc(worker['full_name'])}\n"
            f"🧾 Tugatilgan xizmat: {esc(service_name)}"
        )
    for admin_id in config.admin_ids:
        try:
            await bot.send_message(admin_id, admin_text)
        except TelegramBadRequest:
            logger.warning("Adminga ish xabari yuborilmadi: %s", admin_id)


@router.callback_query(F.data == "pubsvc_done")
async def finish_public_service(call: CallbackQuery, state: FSMContext, db: Database):
    lang = await db.get_lang(call.from_user.id)
    data = await state.get_data()
    selected = list(data.get("public_services", []))
    if not selected:
        await call.answer(t(lang, "customer_no_services"), show_alert=True)
        return

    await db.create_public_customer_order(call.from_user.id, selected)
    await call.answer()
    await call.message.edit_reply_markup(reply_markup=None)

    totals = {"RUB": 0, "UZS": 0}
    service_lines = []
    for service_id in selected:
        service = await db.get_service(service_id)
        if service:
            totals[service["currency"]] += service["price"]
            service_name = service.get("name_ru") if lang == "ru" else service.get("name_uz")
            service_name = service_name or service["name"]
            service_lines.append(
                f"• {esc(service_name)} — {fmt_amount(service['price'])} {CUR_NAME[service['currency']][lang]}"
            )
    total_lines = [
        f"{fmt_amount(amount)} {CUR_NAME[currency][lang]}"
        for currency, amount in totals.items() if amount
    ]
    await call.message.answer(
        t(lang, "customer_service_done", services="\n".join(service_lines), totals="\n".join(total_lines)),
        reply_markup=kb.basic_menu(lang),
    )

    await state.clear()


async def _send_worker_started_and_notify(
    bot: Bot,
    db: Database,
    config: Config,
    message: Message,
    worker: dict,
    lang: str,
    plate: str,
    items: list,
) -> None:
    worker_items = await attach_display_names(db, items, lang)
    await message.answer(t(lang, "worker_active_title"), reply_markup=kb.worker_menu(lang))
    await message.answer(
        t(lang, "customer_added_worker", plate=esc(plate), services=format_order_items_lines(worker_items, lang)),
        reply_markup=kb.worker_started_items_kb(lang, worker_items),
    )

    for admin_id in config.admin_ids:
        admin_lang = await db.get_lang(admin_id)
        admin_items = await attach_display_names(db, items, admin_lang)
        admin_text = t(
            admin_lang,
            "customer_admin_notice",
            plate=esc(plate),
            worker=esc(worker["full_name"]),
            services=format_order_items_lines(admin_items, admin_lang),
        )
        try:
            await bot.send_message(admin_id, admin_text)
        except TelegramBadRequest:
            logger.warning("Adminga mijoz xabari yuborilmadi: %s", admin_id)


@router.message(StateFilter(AddCustomer, WorkerAddCar, WorkerAttendance, WorkerEditOrder), F.text.in_(variants("btn_cancel")))
async def cancel_add_customer(message: Message, state: FSMContext, db: Database):
    await state.clear()
    lang = await db.get_lang(message.from_user.id)
    worker = await db.get_worker_by_tg(message.from_user.id)
    markup = kb.worker_menu(lang) if worker else kb.basic_menu(lang)
    await message.answer(t(lang, "cancelled"), reply_markup=markup)


@router.message(F.text.in_(variants("btn_worker_arrived")))
async def worker_arrived_start(message: Message, state: FSMContext, db: Database, config: Config):
    worker = await db.get_worker_by_tg(message.from_user.id)
    if not worker:
        return
    await state.clear()
    lang = await db.get_lang(message.from_user.id)
    if await db.is_worker_at_work(worker["id"], config.tz):
        await message.answer(t(lang, "worker_already_checked_in"), reply_markup=kb.worker_menu(lang))
        return
    await state.set_state(WorkerAttendance.arrived_video)
    await message.answer(t(lang, "worker_arrived_ask_video"), reply_markup=kb.cancel_kb(lang))


def _format_shift_duration(arrived_utc: str, left_utc: str, lang: str) -> str:
    arrived_dt = datetime.strptime(arrived_utc, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    left_dt = datetime.strptime(left_utc, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    return format_duration_seconds(int((left_dt - arrived_dt).total_seconds()), lang)


def _fmt_local_utc_str(utc_str: str, tz) -> str:
    dt = datetime.strptime(utc_str, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    return dt.astimezone(tz).strftime("%d.%m.%Y %H:%M:%S")


@router.message(WorkerAttendance.arrived_video, F.video_note)
async def worker_arrived_video(message: Message, state: FSMContext, bot: Bot, db: Database, config: Config):
    worker = await db.get_worker_by_tg(message.from_user.id)
    lang = await db.get_lang(message.from_user.id)
    await state.clear()
    if not worker:
        return
    if await db.is_worker_at_work(worker["id"], config.tz):
        await message.answer(t(lang, "worker_already_checked_in"), reply_markup=kb.worker_menu(lang))
        return

    arrived_utc = await db.record_worker_arrival(worker["id"])
    now_str = _fmt_local_utc_str(arrived_utc, config.tz)
    await message.answer(t(lang, "worker_arrived_done", time=now_str), reply_markup=kb.worker_menu(lang))

    for admin_id in config.admin_ids:
        admin_lang = await db.get_lang(admin_id)
        admin_text = t(
            admin_lang,
            "worker_arrived_admin_notice",
            worker=esc(worker["full_name"]),
            specialty=esc(worker["specialty"]),
            phone=esc(worker["phone"]),
            time=now_str,
        )
        try:
            await bot.send_message(admin_id, admin_text)
            await bot.send_video_note(admin_id, message.video_note.file_id)
        except TelegramAPIError:
            logger.warning("Adminga ishchi kelgani haqida xabar yuborilmadi: %s", admin_id)


@router.message(F.text.in_(variants("btn_worker_left")))
async def worker_left_start(message: Message, state: FSMContext, db: Database, config: Config):
    worker = await db.get_worker_by_tg(message.from_user.id)
    if not worker:
        return
    await state.clear()
    lang = await db.get_lang(message.from_user.id)
    if not await db.is_worker_at_work(worker["id"], config.tz):
        await message.answer(t(lang, "worker_left_need_check_in"), reply_markup=kb.worker_menu(lang))
        return
    await state.set_state(WorkerAttendance.left_video)
    await message.answer(t(lang, "worker_left_ask_video"), reply_markup=kb.cancel_kb(lang))


@router.message(WorkerAttendance.left_video, F.video_note)
async def worker_left_video(message: Message, state: FSMContext, bot: Bot, db: Database, config: Config):
    worker = await db.get_worker_by_tg(message.from_user.id)
    lang = await db.get_lang(message.from_user.id)
    await state.clear()
    if not worker:
        return
    if not await db.is_worker_at_work(worker["id"], config.tz):
        await message.answer(t(lang, "worker_left_need_check_in"), reply_markup=kb.worker_menu(lang))
        return

    shift_info = await db.record_worker_leave(worker["id"])
    left_str = _fmt_local_utc_str(shift_info["left_at"], config.tz)

    if shift_info["arrived_at"]:
        duration_worker = _format_shift_duration(shift_info["arrived_at"], shift_info["left_at"], lang)
        await message.answer(
            t(lang, "worker_left_done", time=left_str, duration=duration_worker),
            reply_markup=kb.worker_menu(lang),
        )
        arrived_str = _fmt_local_utc_str(shift_info["arrived_at"], config.tz)
    else:
        await message.answer(
            t(lang, "worker_left_done_no_arrival", time=left_str),
            reply_markup=kb.worker_menu(lang),
        )
        arrived_str = None

    for admin_id in config.admin_ids:
        admin_lang = await db.get_lang(admin_id)
        unknown = t(admin_lang, "unknown_time")
        duration_admin = (
            _format_shift_duration(shift_info["arrived_at"], shift_info["left_at"], admin_lang)
            if shift_info["arrived_at"]
            else unknown
        )
        admin_text = t(
            admin_lang,
            "worker_left_admin_notice",
            worker=esc(worker["full_name"]),
            specialty=esc(worker["specialty"]),
            phone=esc(worker["phone"]),
            arrived=arrived_str or unknown,
            left=left_str,
            duration=duration_admin,
            done_count=shift_info["done_count"],
            active_count=shift_info["active_count"],
        )
        try:
            await bot.send_message(admin_id, admin_text)
            await bot.send_video_note(admin_id, message.video_note.file_id)
        except TelegramAPIError:
            logger.warning("Adminga ishchi ketgani haqida xabar yuborilmadi: %s", admin_id)


@router.message(StateFilter(WorkerAttendance.arrived_video, WorkerAttendance.left_video))
async def worker_attendance_invalid(message: Message, db: Database):
    lang = await db.get_lang(message.from_user.id)
    await message.answer(t(lang, "worker_arrived_need_video_note"))


@router.message(F.text.in_(variants("btn_add_customer")))
async def add_customer_start(message: Message, state: FSMContext, db: Database, config: Config):
    worker = await db.get_worker_by_tg(message.from_user.id)
    if not worker:
        return
    await state.clear()
    lang = await db.get_lang(message.from_user.id)
    if not await db.is_worker_at_work(worker["id"], config.tz):
        await message.answer(t(lang, "worker_must_check_in"), reply_markup=kb.worker_menu(lang))
        return
    await state.set_state(AddCustomer.car_plate)
    await message.answer(t(lang, "customer_plate_ask"), reply_markup=kb.cancel_kb(lang))


@router.message(AddCustomer.car_plate, F.text)
async def add_customer_plate(message: Message, state: FSMContext, db: Database):
    lang = await db.get_lang(message.from_user.id)
    plate_input = " ".join(message.text.split()).upper()
    if not 3 <= len(normalize_plate_key(plate_input)) <= 30 or len(plate_input) > 50:
        await message.answer(t(lang, "customer_plate_bad"))
        return

    order, items = await db.find_active_order_by_plate(plate_input)
    if order is None:
        open_orders = await db.list_open_orders()
        if open_orders:
            await message.answer(
                t(lang, "worker_car_not_found_with_list", plate=esc(plate_input)),
                reply_markup=kb.worker_open_orders_kb(open_orders),
            )
        else:
            await message.answer(t(lang, "worker_car_not_found", plate=esc(plate_input)))
        return
    if not items:
        await message.answer(t(lang, "worker_car_all_taken", plate=esc(order["car_plate"])))
        return

    localized_items = await attach_display_names(db, items, lang)
    await state.update_data(order_id=order["id"], car_plate=order["car_plate"], selected_services=[])
    await state.set_state(AddCustomer.services)
    await message.answer(
        t(lang, "worker_select_car_services", plate=esc(order["car_plate"])),
        reply_markup=kb.worker_order_services_kb(lang, localized_items, set()),
    )


@router.callback_query(AddCustomer.car_plate, F.data.startswith("pickopenorder:"))
async def pick_open_order_for_repair(call: CallbackQuery, state: FSMContext, db: Database):
    order_id = int(call.data.split(":", 1)[1])
    lang = await db.get_lang(call.from_user.id)
    order = await db.get_order(order_id)
    items = await db.list_unassigned_order_items(order_id) if order else []
    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    if not order or order["status"] not in ("new", "in_progress"):
        await call.message.answer(t(lang, "edit_not_found"), reply_markup=kb.worker_menu(lang))
        await state.clear()
        return
    if not items:
        await call.message.answer(t(lang, "worker_car_all_taken", plate=esc(order["car_plate"])))
        return
    localized_items = await attach_display_names(db, items, lang)
    await state.update_data(order_id=order["id"], car_plate=order["car_plate"], selected_services=[])
    await state.set_state(AddCustomer.services)
    await call.message.answer(
        t(lang, "worker_select_car_services", plate=esc(order["car_plate"])),
        reply_markup=kb.worker_order_services_kb(lang, localized_items, set()),
    )


@router.callback_query(AddCustomer.services, F.data.startswith("custsvc:"))
async def toggle_customer_service(call: CallbackQuery, state: FSMContext, db: Database):
    item_id = int(call.data.split(":", 1)[1])
    lang = await db.get_lang(call.from_user.id)
    data = await state.get_data()
    order_id = data.get("order_id")
    items = await db.list_unassigned_order_items(order_id) if order_id else []
    available_ids = {item["id"] for item in items}

    selected = {sid for sid in data.get("selected_services", []) if sid in available_ids}
    if item_id in available_ids:
        if item_id in selected:
            selected.remove(item_id)
        else:
            selected.add(item_id)
    await state.update_data(selected_services=list(selected))

    localized_items = await attach_display_names(db, items, lang)
    await call.answer()
    await call.message.edit_reply_markup(
        reply_markup=kb.worker_order_services_kb(lang, localized_items, selected)
    )


@router.callback_query(F.data == "custsvc_cancel")
async def cancel_customer_service(call: CallbackQuery, state: FSMContext, db: Database):
    await state.clear()
    lang = await db.get_lang(call.from_user.id)
    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await call.message.answer(t(lang, "cancelled"), reply_markup=kb.worker_menu(lang))


@router.callback_query(AddCustomer.services, F.data == "custsvc_done")
async def finish_customer_service(call: CallbackQuery, state: FSMContext, bot: Bot, db: Database, config: Config):
    lang = await db.get_lang(call.from_user.id)
    worker = await db.get_worker_by_tg(call.from_user.id)
    if not worker:
        await call.answer()
        return
    if not await db.is_worker_at_work(worker["id"], config.tz):
        await call.answer(t(lang, "worker_must_check_in"), show_alert=True)
        await state.clear()
        return
    data = await state.get_data()
    selected = list(data.get("selected_services", []))
    if not selected:
        await call.answer(t(lang, "customer_no_services"), show_alert=True)
        return

    order_id = data.get("order_id")
    plate = data.get("car_plate")
    claimed = await db.claim_order_items(order_id, worker["id"], selected) if order_id else []
    if not claimed:
        remaining = await db.list_unassigned_order_items(order_id) if order_id else []
        if remaining:
            localized_remaining = await attach_display_names(db, remaining, lang)
            await state.update_data(selected_services=[])
            await call.answer(t(lang, "worker_items_already_taken"), show_alert=True)
            await call.message.edit_reply_markup(
                reply_markup=kb.worker_order_services_kb(lang, localized_remaining, set())
            )
            return
        await call.answer()
        try:
            await call.message.edit_reply_markup(reply_markup=None)
        except TelegramBadRequest:
            pass
        await state.clear()
        await call.message.answer(
            t(lang, "worker_car_all_taken", plate=esc(plate or "")),
            reply_markup=kb.worker_menu(lang),
        )
        return

    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass

    await _send_worker_started_and_notify(bot, db, config, call.message, worker, lang, plate, claimed)
    await state.clear()


@router.message(F.text.in_(variants("btn_worker_add_car")))
async def worker_add_car_start(message: Message, state: FSMContext, db: Database, config: Config):
    worker = await db.get_worker_by_tg(message.from_user.id)
    if not worker:
        return
    await state.clear()
    lang = await db.get_lang(message.from_user.id)
    if not await db.is_worker_at_work(worker["id"], config.tz):
        await message.answer(t(lang, "worker_must_check_in"), reply_markup=kb.worker_menu(lang))
        return
    await state.set_state(WorkerAddCar.car_plate)
    await message.answer(t(lang, "customer_plate_ask"), reply_markup=kb.cancel_kb(lang))


@router.message(WorkerAddCar.car_plate, F.text)
async def worker_add_car_plate(message: Message, state: FSMContext, db: Database):
    lang = await db.get_lang(message.from_user.id)
    plate_input = " ".join(message.text.split()).upper()
    if not 3 <= len(normalize_plate_key(plate_input)) <= 30 or len(plate_input) > 50:
        await message.answer(t(lang, "customer_plate_bad"))
        return
    services = await db.list_services()
    await state.set_state(WorkerAddCar.services)
    sent = await message.answer(
        t(lang, "admin_services_ask"),
        reply_markup=kb.admin_customer_services_kb(lang, services, set(), [], prefix="wcc"),
    )
    await state.update_data(
        car_plate=plate_input,
        selected_services=[],
        custom_services=[],
        kb_msg_id=sent.message_id,
    )


@router.callback_query(WorkerAddCar.services, F.data.startswith("wccsvc:"))
async def worker_toggle_create_service(call: CallbackQuery, state: FSMContext, db: Database):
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
        reply_markup=kb.admin_customer_services_kb(lang, await db.list_services(), selected, custom_services, prefix="wcc")
    )


@router.callback_query(WorkerAddCar.services, F.data.startswith("wcccustom:"))
async def worker_toggle_custom_service(call: CallbackQuery, state: FSMContext, db: Database):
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
        reply_markup=kb.admin_customer_services_kb(lang, await db.list_services(), selected, custom_services, prefix="wcc")
    )


@router.message(WorkerAddCar.services, F.text)
async def worker_add_custom_services_text(message: Message, state: FSMContext, bot: Bot, db: Database):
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
        reply_markup=kb.admin_customer_services_kb(lang, services, set(selected_ids), custom_services, prefix="wcc"),
    )
    await state.update_data(custom_services=custom_services, kb_msg_id=sent.message_id)


async def _ask_next_worker_custom_price(message: Message, state: FSMContext, lang: str, custom_services: list, idx: int):
    item = custom_services[idx]
    await state.set_state(WorkerAddCar.custom_price)
    sent = await message.answer(
        t(lang, "ask_custom_service_price", name=esc(item["name"])),
        reply_markup=kb.price_presets_kb(lang, prefix="wcc"),
    )
    await state.update_data(custom_services=custom_services, price_target_idx=idx, price_kb_msg_id=sent.message_id)


async def _finalize_worker_car_order(
    bot: Bot,
    db: Database,
    config: Config,
    message: Message,
    state: FSMContext,
    worker: dict,
    lang: str,
    plate: str,
    selected: list,
    custom_services: list,
):
    active_custom = [c for c in custom_services if c.get("selected", True)]
    order = await db.create_car_order(plate, selected, active_custom, worker_id=worker["id"], assign_items=False)
    if not order or not order.get("items"):
        await message.answer(t(lang, "edit_failed"), reply_markup=kb.worker_menu(lang))
        await state.clear()
        return

    worker_items = await attach_display_names(db, order["items"], lang)
    await message.answer(
        t(lang, "admin_customer_added", plate=esc(plate), services=format_order_items_lines(worker_items, lang)),
        reply_markup=kb.worker_menu(lang),
    )

    for admin_id in config.admin_ids:
        admin_lang = await db.get_lang(admin_id)
        admin_items = await attach_display_names(db, order["items"], admin_lang)
        admin_text = t(
            admin_lang,
            "worker_added_car_admin_notice",
            worker=esc(worker["full_name"]),
            plate=esc(plate),
            services=format_order_items_lines(admin_items, admin_lang),
        )
        try:
            await bot.send_message(admin_id, admin_text)
        except TelegramBadRequest:
            logger.warning("Adminga ishchi mashina qo'shgani haqida xabar yuborilmadi: %s", admin_id)
    await state.clear()


@router.callback_query(WorkerAddCar.services, F.data == "wccsvc_done")
async def worker_finish_create_services(call: CallbackQuery, state: FSMContext, bot: Bot, db: Database, config: Config):
    lang = await db.get_lang(call.from_user.id)
    worker = await db.get_worker_by_tg(call.from_user.id)
    if not worker:
        await call.answer()
        return
    if not await db.is_worker_at_work(worker["id"], config.tz):
        await call.answer(t(lang, "worker_must_check_in"), show_alert=True)
        await state.clear()
        return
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
        await _ask_next_worker_custom_price(call.message, state, lang, custom_services, next_idx)
        return

    await _finalize_worker_car_order(bot, db, config, call.message, state, worker, lang, plate, selected, custom_services)


@router.callback_query(WorkerAddCar.custom_price, F.data.startswith("wccprice:"))
async def worker_pick_custom_price(call: CallbackQuery, state: FSMContext, bot: Bot, db: Database, config: Config):
    lang = await db.get_lang(call.from_user.id)
    worker = await db.get_worker_by_tg(call.from_user.id)
    if not worker:
        await call.answer()
        return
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
        await _ask_next_worker_custom_price(call.message, state, lang, custom_services, next_idx)
        return

    await _finalize_worker_car_order(
        bot, db, config, call.message, state, worker, lang,
        data["car_plate"], list(data.get("selected_services", [])), custom_services,
    )


@router.message(WorkerAddCar.custom_price, F.text)
async def worker_manual_custom_price(message: Message, state: FSMContext, bot: Bot, db: Database, config: Config):
    lang = await db.get_lang(message.from_user.id)
    worker = await db.get_worker_by_tg(message.from_user.id)
    if not worker:
        return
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
        await message.answer(t(lang, "edit_failed"), reply_markup=kb.worker_menu(lang))
        await state.clear()
        return

    custom_services[idx] = {**custom_services[idx], "price": price, "currency": currency}
    next_idx = find_next_unpriced_idx(custom_services)
    if next_idx is not None:
        await _ask_next_worker_custom_price(message, state, lang, custom_services, next_idx)
        return

    await _finalize_worker_car_order(
        bot, db, config, message, state, worker, lang,
        data["car_plate"], list(data.get("selected_services", [])), custom_services,
    )


@router.callback_query(F.data == "wccsvc_cancel")
async def worker_cancel_create_services(call: CallbackQuery, state: FSMContext, db: Database):
    await state.clear()
    lang = await db.get_lang(call.from_user.id)
    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await call.message.answer(t(lang, "cancelled"), reply_markup=kb.worker_menu(lang))


# ============ Ishchi uchun qabul qilingan mashinalarni tahrirlash / o'chirish ============
@router.message(NotAdmin(), F.text.in_(variants("btn_edit_orders")))
async def worker_edit_orders_list(message: Message, state: FSMContext, db: Database):
    worker = await db.get_worker_by_tg(message.from_user.id)
    if not worker:
        return
    await state.clear()
    lang = await db.get_lang(message.from_user.id)
    orders = await db.list_worker_editable_orders(worker["id"])
    if not orders:
        await message.answer(t(lang, "edit_orders_empty"), reply_markup=kb.worker_menu(lang))
        return
    await message.answer(t(lang, "edit_orders_title", n=len(orders)), reply_markup=kb.worker_menu(lang))
    for order in orders:
        items = await attach_display_names(db, await db.list_order_items(order["id"]), lang)
        text = t(
            lang,
            "edit_order_title",
            plate=esc(order["car_plate"]),
            services=format_order_items_lines(items, lang, with_status=True),
        )
        await message.answer(text, reply_markup=kb.order_item_kb(lang, order["id"], prefix="w"))


@router.callback_query(F.data.startswith("womenu:"))
async def worker_edit_order_menu(call: CallbackQuery, state: FSMContext, db: Database):
    await state.clear()
    worker = await db.get_worker_by_tg(call.from_user.id)
    order_id = int(call.data.split(":", 1)[1])
    lang = await db.get_lang(call.from_user.id)
    await call.answer()
    if not worker or not await db.can_worker_edit_order(order_id, worker["id"]):
        await call.message.answer(t(lang, "edit_not_found"))
        return
    order = await db.get_order(order_id)
    items = await attach_display_names(db, await db.list_order_items(order_id), lang)
    await call.message.answer(
        t(lang, "edit_order_title", plate=esc(order["car_plate"]), services=format_order_items_lines(items, lang, with_status=True)),
        reply_markup=kb.edit_order_menu(lang, order_id, prefix="w"),
    )


@router.callback_query(F.data.startswith("wdo:"))
async def worker_delete_order(call: CallbackQuery, state: FSMContext, db: Database):
    _, order_id_str, action = call.data.split(":")
    order_id = int(order_id_str)
    worker = await db.get_worker_by_tg(call.from_user.id)
    lang = await db.get_lang(call.from_user.id)
    await call.answer()
    if not worker or not await db.can_worker_edit_order(order_id, worker["id"]):
        await call.message.answer(t(lang, "edit_not_found"))
        return
    order = await db.get_order(order_id)
    if action == "confirm":
        await call.message.answer(
            t(lang, "delete_order_confirm"),
            reply_markup=kb.confirm_delete_order_kb(lang, order_id, prefix="w"),
        )
    elif action == "no":
        await call.message.answer(t(lang, "cancelled"), reply_markup=kb.worker_menu(lang))
    elif action == "yes":
        if await db.delete_order(order_id):
            await call.message.answer(t(lang, "delete_done", value=esc(order["car_plate"])), reply_markup=kb.worker_menu(lang))
        else:
            await call.message.answer(t(lang, "edit_failed"), reply_markup=kb.worker_menu(lang))
    await state.clear()


@router.callback_query(F.data.startswith("wo:"))
async def worker_edit_order_action(call: CallbackQuery, state: FSMContext, db: Database):
    _, order_id_str, action = call.data.split(":")
    order_id = int(order_id_str)
    worker = await db.get_worker_by_tg(call.from_user.id)
    lang = await db.get_lang(call.from_user.id)
    if not worker or not await db.can_worker_edit_order(order_id, worker["id"]):
        await call.answer(t(lang, "edit_not_found"), show_alert=True)
        return
    order = await db.get_order(order_id)
    await call.answer()
    if action == "plate":
        await state.set_state(WorkerEditOrder.car_plate)
        await state.update_data(edit_order_id=order_id)
        await call.message.answer(t(lang, "edit_order_ask_plate"), reply_markup=kb.cancel_kb(lang))
    elif action == "services":
        items = await attach_display_names(db, await db.list_order_items(order_id), lang)
        await call.message.answer(
            t(lang, "edit_order_services_title", plate=esc(order["car_plate"])),
            reply_markup=kb.edit_order_services_kb(lang, order_id, items, prefix="w"),
        )
    elif action == "addsvc":
        services = await db.list_services()
        await state.set_state(WorkerEditOrder.add_services)
        sent = await call.message.answer(
            t(lang, "admin_services_ask"),
            reply_markup=kb.admin_customer_services_kb(lang, services, set(), [], prefix="weoa"),
        )
        await state.update_data(
            edit_order_id=order_id,
            edit_order_plate=order["car_plate"],
            selected_services=[],
            custom_services=[],
            kb_msg_id=sent.message_id,
        )


@router.message(WorkerEditOrder.car_plate, F.text)
async def worker_save_order_plate(message: Message, state: FSMContext, db: Database):
    lang = await db.get_lang(message.from_user.id)
    worker = await db.get_worker_by_tg(message.from_user.id)
    plate = " ".join(message.text.split()).upper()
    if not 3 <= len(normalize_plate_key(plate)) <= 30 or len(plate) > 50:
        await message.answer(t(lang, "customer_plate_bad"))
        return
    data = await state.get_data()
    if not worker or not await db.can_worker_edit_order(data["edit_order_id"], worker["id"]) or not await db.update_order_plate(data["edit_order_id"], plate):
        await message.answer(t(lang, "edit_failed"), reply_markup=kb.worker_menu(lang))
    else:
        await message.answer(t(lang, "edit_done", value=esc(plate)), reply_markup=kb.worker_menu(lang))
    await state.clear()


@router.callback_query(F.data.startswith("woidel:"))
async def worker_delete_order_item(call: CallbackQuery, db: Database):
    _, order_id_str, item_id_str = call.data.split(":")
    order_id, item_id = int(order_id_str), int(item_id_str)
    worker = await db.get_worker_by_tg(call.from_user.id)
    lang = await db.get_lang(call.from_user.id)
    if not worker or not await db.can_worker_edit_order(order_id, worker["id"]):
        await call.answer(t(lang, "edit_not_found"), show_alert=True)
        return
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
        reply_markup=kb.edit_order_services_kb(lang, order_id, items, prefix="w")
    )


@router.callback_query(F.data.startswith("woiprice:"))
async def worker_start_edit_order_item_price(call: CallbackQuery, state: FSMContext, db: Database):
    _, order_id_str, item_id_str = call.data.split(":")
    order_id, item_id = int(order_id_str), int(item_id_str)
    worker = await db.get_worker_by_tg(call.from_user.id)
    lang = await db.get_lang(call.from_user.id)
    item = await db.get_order_item(item_id)
    if not worker or not await db.can_worker_edit_order(order_id, worker["id"]) or not item or item["order_id"] != order_id or item["status"] != "in_progress":
        await call.answer(t(lang, "edit_not_found"), show_alert=True)
        return
    await call.answer()
    items = await attach_display_names(db, [item], lang)
    await state.set_state(WorkerEditOrder.item_price)
    sent = await call.message.answer(
        t(lang, "ask_custom_service_price", name=esc(items[0]["display_name"])),
        reply_markup=kb.price_presets_kb(lang, prefix="weoi"),
    )
    await state.update_data(
        edit_order_id=order_id,
        edit_item_id=item_id,
        edit_item_name=items[0]["display_name"],
        price_kb_msg_id=sent.message_id,
    )


@router.callback_query(WorkerEditOrder.item_price, F.data.startswith("weoiprice:"))
async def worker_pick_edit_order_item_price(call: CallbackQuery, state: FSMContext, db: Database):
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
        await call.message.answer(t(lang, "edit_failed"), reply_markup=kb.worker_menu(lang))
    else:
        await call.message.answer(
            t(lang, "edit_done", value=f"{fmt_amount(price)} {CUR_NAME['RUB'][lang]}"),
            reply_markup=kb.worker_menu(lang),
        )
    await state.clear()


@router.message(WorkerEditOrder.item_price, F.text)
async def worker_manual_edit_order_item_price(message: Message, state: FSMContext, bot: Bot, db: Database):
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
    if not await db.update_order_item_price(data["edit_item_id"], data["edit_order_id"], price, currency):
        await message.answer(t(lang, "edit_failed"), reply_markup=kb.worker_menu(lang))
    else:
        await message.answer(
            t(lang, "edit_done", value=f"{fmt_amount(price)} {CUR_NAME[currency][lang]}"),
            reply_markup=kb.worker_menu(lang),
        )
    await state.clear()


@router.callback_query(WorkerEditOrder.add_services, F.data.startswith("weoasvc:"))
async def worker_edit_order_toggle_service(call: CallbackQuery, state: FSMContext, db: Database):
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
        reply_markup=kb.admin_customer_services_kb(lang, await db.list_services(), selected, data.get("custom_services", []), prefix="weoa")
    )


@router.callback_query(WorkerEditOrder.add_services, F.data.startswith("weoacustom:"))
async def worker_edit_order_toggle_custom(call: CallbackQuery, state: FSMContext, db: Database):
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
        reply_markup=kb.admin_customer_services_kb(lang, await db.list_services(), selected, custom_services, prefix="weoa")
    )


@router.message(WorkerEditOrder.add_services, F.text)
async def worker_edit_order_add_custom_text(message: Message, state: FSMContext, bot: Bot, db: Database):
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
        reply_markup=kb.admin_customer_services_kb(lang, await db.list_services(), set(selected_ids), custom_services, prefix="weoa"),
    )
    await state.update_data(custom_services=custom_services, kb_msg_id=sent.message_id)


async def _ask_next_worker_edit_add_price(message: Message, state: FSMContext, lang: str, custom_services: list, idx: int):
    await state.set_state(WorkerEditOrder.add_custom_price)
    sent = await message.answer(
        t(lang, "ask_custom_service_price", name=esc(custom_services[idx]["name"])),
        reply_markup=kb.price_presets_kb(lang, prefix="weoa"),
    )
    await state.update_data(custom_services=custom_services, price_target_idx=idx, price_kb_msg_id=sent.message_id)


async def _finalize_worker_edit_add_items(message: Message, state: FSMContext, db: Database, worker: dict, lang: str, data: dict, custom_services: list):
    selected = list(data.get("selected_services", []))
    active_custom = [c for c in custom_services if c.get("selected", True)]
    added = await db.add_items_to_order(data["edit_order_id"], selected, active_custom, worker_id=worker["id"])
    if not added:
        await message.answer(t(lang, "edit_failed"), reply_markup=kb.worker_menu(lang))
    else:
        await message.answer(
            t(lang, "edit_order_items_added", plate=esc(data["edit_order_plate"])),
            reply_markup=kb.worker_menu(lang),
        )
    await state.clear()


@router.callback_query(WorkerEditOrder.add_services, F.data == "weoasvc_done")
async def worker_edit_order_add_done(call: CallbackQuery, state: FSMContext, db: Database):
    lang = await db.get_lang(call.from_user.id)
    worker = await db.get_worker_by_tg(call.from_user.id)
    data = await state.get_data()
    selected = list(data.get("selected_services", []))
    custom_services = list(data.get("custom_services", []))
    if not worker or (not selected and not [c for c in custom_services if c.get("selected", True)]):
        await call.answer(t(lang, "customer_no_services"), show_alert=True)
        return
    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    next_idx = find_next_unpriced_idx(custom_services)
    if next_idx is not None:
        await _ask_next_worker_edit_add_price(call.message, state, lang, custom_services, next_idx)
        return
    await _finalize_worker_edit_add_items(call.message, state, db, worker, lang, data, custom_services)


@router.callback_query(F.data == "weoasvc_cancel")
async def worker_edit_order_add_cancel(call: CallbackQuery, state: FSMContext, db: Database):
    await state.clear()
    lang = await db.get_lang(call.from_user.id)
    await call.answer()
    try:
        await call.message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest:
        pass
    await call.message.answer(t(lang, "cancelled"), reply_markup=kb.worker_menu(lang))


@router.callback_query(WorkerEditOrder.add_custom_price, F.data.startswith("weoaprice:"))
async def worker_edit_order_pick_add_price(call: CallbackQuery, state: FSMContext, db: Database):
    lang = await db.get_lang(call.from_user.id)
    worker = await db.get_worker_by_tg(call.from_user.id)
    value = call.data.split(":", 1)[1]
    data = await state.get_data()
    custom_services = list(data.get("custom_services", []))
    idx = data.get("price_target_idx")
    if not worker or idx is None or not 0 <= idx < len(custom_services):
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
        await _ask_next_worker_edit_add_price(call.message, state, lang, custom_services, next_idx)
        return
    await _finalize_worker_edit_add_items(call.message, state, db, worker, lang, data, custom_services)


@router.message(WorkerEditOrder.add_custom_price, F.text)
async def worker_edit_order_manual_add_price(message: Message, state: FSMContext, bot: Bot, db: Database):
    lang = await db.get_lang(message.from_user.id)
    worker = await db.get_worker_by_tg(message.from_user.id)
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
    if not worker or idx is None or not 0 <= idx < len(custom_services):
        await message.answer(t(lang, "edit_failed"), reply_markup=kb.worker_menu(lang))
        await state.clear()
        return
    custom_services[idx] = {**custom_services[idx], "price": price, "currency": currency}
    next_idx = find_next_unpriced_idx(custom_services)
    if next_idx is not None:
        await _ask_next_worker_edit_add_price(message, state, lang, custom_services, next_idx)
        return
    await _finalize_worker_edit_add_items(message, state, db, worker, lang, data, custom_services)
