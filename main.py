import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BotCommand, BotCommandScopeChat, ReplyKeyboardRemove

from config import Config, load_config
from handlers.common import router as language_router

logger = logging.getLogger(__name__)

ADMIN_COMMANDS = [
    BotCommand(command="start", description="Выбрать язык / Tilni tanlash"),
    BotCommand(command="language", description="Сменить язык / Tilni almashtirish"),
]


def setup_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        stream=sys.stdout,
    )


async def remove_old_menus(bot: Bot, config: Config) -> None:
    for admin_id in sorted(config.admin_ids):
        try:
            await bot.send_message(
                admin_id,
                "Нижнее меню удалено. Для выбора языка отправьте /start.",
                reply_markup=ReplyKeyboardRemove(),
            )
        except TelegramAPIError as exc:
            logger.warning(
                "Не удалось удалить старое меню для admin %s: %s",
                admin_id,
                type(exc).__name__,
            )


async def register_admin_commands(bot: Bot, config: Config) -> None:
    for admin_id in sorted(config.admin_ids):
        try:
            await bot.set_my_commands(
                ADMIN_COMMANDS,
                scope=BotCommandScopeChat(chat_id=admin_id),
            )
        except TelegramAPIError as exc:
            logger.warning(
                "Не удалось добавить команды для admin %s: %s",
                admin_id,
                type(exc).__name__,
            )


async def main() -> None:
    setup_logging()
    config = load_config()
    bot = Bot(token=config.token)
    dispatcher = Dispatcher()
    dispatcher.include_router(language_router)

    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await register_admin_commands(bot, config)
        await remove_old_menus(bot, config)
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
