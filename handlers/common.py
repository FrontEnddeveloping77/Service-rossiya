"""Hamma uchun umumiy: /start, til almashtirish, telefon raqami, ishchi keldi-ketdi va ish yakunlash xabari."""
from datetime import datetime, timezone
import logging

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

import keyboards as kb
from config import Config
from db import Database
from states import WorkerAttendance
from texts import CHOOSE_LANG, LANGS, t, variants
from utils import (
    attach_display_names,
    clean_digits,
    esc,
    format_duration_seconds,
    normalize_phone,
)

logger = logging.getLogger(__name__)
router = Router(name="common")


async def send_home(bot: Bot, db: Database, config: Config, user_id: int, lang: str) -> None:
    """Foydalanuvchi rolini aniqlaydi (admin / ishchi / oddiy) va mos menyuni yuboradi."""
    if user_id in config.admin_ids:
        await bot.send_message(user_id, t(lang, "welcome_admin"), reply_markup=kb.admin_menu(lang))
        return

    worker = await db.get_worker_by_tg(user_id)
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

    if not user or not user["phone"]:
        await bot.send_message(user_id, t(lang, "share_phone_ask"), reply_markup=kb.contact_kb(lang))
        return

    await bot.send_message(user_id, t(lang, "welcome_customer"), reply_markup=kb.basic_menu(lang))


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

    if contact.user_id != uid:
        await message.answer(t(lang, "phone_not_yours"), reply_markup=kb.contact_kb(lang))
        return

    phone = normalize_phone(contact.phone_number) or clean_digits(contact.phone_number)
    await db.upsert_user(uid, message.from_user.first_name or "")
    await db.set_user_phone(uid, phone)
    await send_home(bot, db, config, uid, lang)


# ============ Ishchi keldi-ketdi ============
@router.message(StateFilter(WorkerAttendance), F.text.in_(variants("btn_cancel")))
async def cancel_worker_attendance(message: Message, state: FSMContext, db: Database):
    await state.clear()
    lang = await db.get_lang(message.from_user.id)
    worker = await db.get_worker_by_tg(message.from_user.id)
    markup = kb.worker_menu(lang) if worker else kb.basic_menu(lang)
    await message.answer(t(lang, "cancelled"), reply_markup=markup)


def _format_shift_duration(arrived_utc: str, left_utc: str, lang: str) -> str:
    arrived_dt = datetime.strptime(arrived_utc, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    left_dt = datetime.strptime(left_utc, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    return format_duration_seconds(int((left_dt - arrived_dt).total_seconds()), lang)


def _fmt_local_utc_str(utc_str: str, tz) -> str:
    dt = datetime.strptime(utc_str, "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
    return dt.astimezone(tz).strftime("%d.%m.%Y %H:%M:%S")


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


# ============ Usta biriktirilgan ishni tugatganini adminga bildirishi ============
@router.callback_query(F.data.startswith("wfin:"))
async def worker_report_item_finished(call: CallbackQuery, bot: Bot, db: Database, config: Config):
    worker = await db.get_worker_by_tg(call.from_user.id)
    lang = await db.get_lang(call.from_user.id)
    if not worker:
        await call.answer()
        return

    item_id = int(call.data.split(":", 1)[1])
    item = await db.mark_item_worker_reported_done(item_id, worker["id"])
    if not item:
        await call.answer(t(lang, "edit_not_found"), show_alert=True)
        return

    remaining_rows = []
    if call.message and call.message.reply_markup:
        target_cb = f"wfin:{item_id}"
        for row in call.message.reply_markup.inline_keyboard:
            new_row = [btn for btn in row if btn.callback_data != target_cb]
            if new_row:
                remaining_rows.append(new_row)
    new_markup = InlineKeyboardMarkup(inline_keyboard=remaining_rows) if remaining_rows else None
    try:
        await call.message.edit_reply_markup(reply_markup=new_markup)
    except TelegramBadRequest:
        pass

    if item.get("already_reported"):
        await call.answer(t(lang, "worker_already_reported"), show_alert=True)
        return

    await call.answer()
    worker_items = await attach_display_names(db, [item], lang)
    service_name = worker_items[0]["display_name"]
    await call.message.answer(
        t(lang, "worker_reported_done_reply", plate=esc(item["car_plate"]), service=esc(service_name)),
        reply_markup=kb.worker_menu(lang),
    )

    for admin_id in config.admin_ids:
        admin_lang = await db.get_lang(admin_id)
        admin_items = await attach_display_names(db, [item], admin_lang)
        admin_text = t(
            admin_lang,
            "admin_worker_reported_done_notice",
            worker=esc(worker["full_name"]),
            plate=esc(item["car_plate"]),
            service=esc(admin_items[0]["display_name"]),
        )
        try:
            await bot.send_message(
                admin_id,
                admin_text,
                reply_markup=kb.admin_confirm_worker_done_kb(admin_lang, item_id),
            )
        except TelegramAPIError:
            logger.warning("Adminga ish tugatildi xabari yuborilmadi: %s", admin_id)
