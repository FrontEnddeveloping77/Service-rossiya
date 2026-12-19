import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher

from config import load_config
from handlers.common import router as language_router


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        stream=sys.stdout,
    )


async def main() -> None:
    setup_logging()
    config = load_config()
    bot = Bot(token=config.token)
    dispatcher = Dispatcher()
    dispatcher.include_router(language_router)

    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dispatcher.start_polling(
            bot,
            allowed_updates=dispatcher.resolve_used_update_types(),
            config=config,
        )
    finally:
        await bot.session.close()


if __name__ == "__main__":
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
