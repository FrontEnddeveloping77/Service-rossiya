import asyncio
import logging
from datetime import datetime, timedelta, timezone

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from config import load_config
from db import Database
from handlers import admin, common
from texts import CUR_NAME, t
from utils import fmt_amount


async def send_daily_report_at_midnight(bot: Bot, db: Database, config) -> None:
    last_sent_date = None
    while True:
        now = datetime.now(config.tz)
        if now.hour == 23 and now.minute == 59 and last_sent_date != now.date():
            start_local = now.replace(hour=0, minute=0, second=0, microsecond=0)
            end_local = start_local + timedelta(days=1)
            fmt = "%Y-%m-%d %H:%M:%S"
            rep = await db.report(start_local.astimezone(timezone.utc).strftime(fmt), end_local.astimezone(timezone.utc).strftime(fmt))
            for admin_id in config.admin_ids:
                lang = await db.get_lang(admin_id)
                income = "\n".join(f"   • <b>{fmt_amount(r['total'])}</b> {CUR_NAME[r['currency']][lang]}" for r in rep["income"])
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
        await asyncio.sleep(30)


async def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    config = load_config()

    db = Database(config.db_path)
    await db.connect()

    bot = Bot(token=config.token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    dp = Dispatcher()
    dp["config"] = config
    dp["db"] = db

    # Tartib muhim: common avval (/start va til tanlash har qanday holatda ishlashi uchun)
    dp.include_router(common.router)
    dp.include_router(admin.router)

    try:
        await bot.delete_webhook(drop_pending_updates=True)
        daily_report_task = asyncio.create_task(send_daily_report_at_midnight(bot, db, config))
        logging.info("Bot ishga tushdi. To'xtatish: Ctrl+C")
        await dp.start_polling(bot)
    finally:
        daily_report_task.cancel()
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
