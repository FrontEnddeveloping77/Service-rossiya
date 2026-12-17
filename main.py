import asyncio
import logging
import sys
from datetime import datetime, timedelta, timezone

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from config import load_config
from db import Database
from handlers import admin, common
from texts import CUR_NAME, t
from utils import chunk_lines, esc, fmt_amount, format_duration_seconds


def setup_logging() -> None:
    """Konteyner konsolida barcha loglar darhol ko'rinishi uchun logging sozlaydi."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(line_buffering=True, write_through=True)
            except Exception:
                pass
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        stream=sys.stdout,
        force=True,
    )


async def send_monthly_workers_report(bot: Bot, db: Database, config, now: datetime) -> None:
    workers = await db.list_workers()
    start_local = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    end_local = (start_local + timedelta(days=32)).replace(day=1)
    fmt = "%Y-%m-%d %H:%M:%S"
    start_utc = start_local.astimezone(timezone.utc).strftime(fmt)
    end_utc = end_local.astimezone(timezone.utc).strftime(fmt)

    worker_stats = []
    for w in workers:
        stats = await db.worker_month_stats(w["id"], start_utc, end_utc, config.tz)
        worker_stats.append((w, stats))

    for admin_id in config.admin_ids:
        lang = await db.get_lang(admin_id)
        header = t(lang, "scheduled_workers_month_title", month=now.strftime("%m.%Y"))
        blocks = [header, ""]
        if not worker_stats:
            blocks.append(t(lang, "workers_empty"))
        else:
            for w, stats in worker_stats:
                income = ", ".join(
                    f"<b>{fmt_amount(r['total'])}</b> {CUR_NAME[r['currency']][lang]}"
                    for r in stats["income"]
                ) or "0"
                blocks.append(
                    t(
                        lang,
                        "scheduled_worker_month_item",
                        name=esc(w["full_name"]),
                        specialty=esc(w["specialty"]),
                        days=stats["days_came"],
                        worked=format_duration_seconds(stats["worked_seconds"], lang),
                        cars=stats["cars_done"],
                        income=income,
                    )
                )
        for chunk in chunk_lines(blocks):
            try:
                await bot.send_message(admin_id, chunk)
            except Exception:
                logging.warning("Adminga oylik ishchilar hisoboti yuborilmadi: %s", admin_id)


async def send_daily_report_at_midnight(bot: Bot, db: Database, config) -> None:
    last_sent_date = None
    last_workers_month_sent = None
    last_cleanup_date = datetime.now(config.tz).date()
    while True:
        try:
            now = datetime.now(config.tz)
            if now.hour == 23 and now.minute == 59 and last_sent_date != now.date():
                start_local = now.replace(hour=0, minute=0, second=0, microsecond=0)
                end_local = start_local + timedelta(days=1)
                fmt = "%Y-%m-%d %H:%M:%S"
                rep = await db.report(
                    start_local.astimezone(timezone.utc).strftime(fmt),
                    end_local.astimezone(timezone.utc).strftime(fmt),
                    tz=config.tz,
                )
                for admin_id in config.admin_ids:
                    lang = await db.get_lang(admin_id)
                    income = "\n".join(
                        f"   • <b>{fmt_amount(r['total'])}</b> {CUR_NAME[r['currency']][lang]}"
                        for r in rep["income"]
                    )
                    if not income:
                        income = "   • 0"
                    text = "\n".join([
                        t(lang, "scheduled_report_title", date=now.strftime("%d.%m.%Y")),
                        "",
                        t(lang, "report_arrived", n=rep["arrived"]),
                        t(lang, "report_done", n=rep["done"]),
                        "",
                        t(lang, "report_income"),
                        income,
                    ])
                    try:
                        await bot.send_message(admin_id, text)
                    except Exception:
                        logging.warning("Adminga avtomatik kunlik hisobot yuborilmadi: %s", admin_id)
                last_sent_date = now.date()

            is_month_last_day = (now + timedelta(days=1)).month != now.month
            if (
                now.hour == 23
                and now.minute == 59
                and is_month_last_day
                and last_workers_month_sent != (now.year, now.month)
            ):
                await send_monthly_workers_report(bot, db, config, now)
                last_workers_month_sent = (now.year, now.month)

            if now.hour == 0 and now.minute >= 1 and last_cleanup_date != now.date():
                cleaned = await db.cleanup_old_data(config.tz)
                logging.info("Tungi tozalash bajarildi: %s", cleaned)
                last_cleanup_date = now.date()
        except asyncio.CancelledError:
            raise
        except Exception:
            logging.exception("Kunlik hisobot vazifasida xato yuz berdi")
        await asyncio.sleep(30)


async def main() -> None:
    setup_logging()
    logging.info("Bot ishga tushirilmoqda...")
    config = load_config()
    logging.info("Konfiguratsiya yuklandi (DB_PATH=%s, TIMEZONE=%s)", config.db_path, config.tz)

    db = Database(config.db_path)
    await db.connect()
    logging.info("Ma'lumotlar bazasiga ulandi: %s", config.db_path)
    cleaned = await db.cleanup_old_data(config.tz)
    logging.info("Eski ma'lumotlar tozalandi: %s", cleaned)

    bot = Bot(token=config.token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp["config"] = config
    dp["db"] = db

    # Tartib muhim: common avval (/start va til tanlash har qanday holatda ishlashi uchun)
    dp.include_router(common.router)
    dp.include_router(admin.router)

    daily_report_task = None
    try:
        logging.info("Webhook tozalanmoqda...")
        await bot.delete_webhook(drop_pending_updates=True)
        daily_report_task = asyncio.create_task(send_daily_report_at_midnight(bot, db, config))
        logging.info("Bot ishga tushdi. Polling boshlanmoqda...")
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
        logging.warning("Polling kutilmaganda yakunlandi.")
    finally:
        if daily_report_task is not None:
            daily_report_task.cancel()
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    setup_logging()
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logging.info("Bot foydalanuvchi tomonidan to'xtatildi.")
    except SystemExit as exc:
        logging.critical("Konfiguratsiya xatosi: %s", exc)
        sys.exit(1)
    except Exception:
        logging.exception("Bot kutilmagan xato sababli to'xtadi:")
        sys.exit(1)
