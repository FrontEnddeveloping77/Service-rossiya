from aiogram import F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import CallbackQuery, Message

import keyboards as kb
from config import Config

router = Router(name="language")

LANGUAGE_TEXTS = {
    "uz": "Til tanlandi: O‘zbekcha.",
    "ru": "Выбран язык: Русский.",
}


async def _show_language_menu(message: Message, config: Config) -> None:
    if not message.from_user or message.from_user.id not in config.admin_ids:
        return
    await message.answer("Выберите язык интерфейса:", reply_markup=kb.lang_kb())


@router.message(CommandStart())
async def cmd_start(message: Message, config: Config) -> None:
    await _show_language_menu(message, config)


@router.message(Command("language"))
async def cmd_language(message: Message, config: Config) -> None:
    await _show_language_menu(message, config)


@router.callback_query(F.data.startswith("lang:"))
async def on_lang(call: CallbackQuery, config: Config) -> None:
    if call.from_user.id not in config.admin_ids:
        await call.answer()
        return

    language = call.data.split(":", 1)[1]
    text = LANGUAGE_TEXTS.get(language)
    if not text:
        await call.answer()
        return

    await call.answer()
    if call.message:
        await call.message.edit_text(text, reply_markup=kb.lang_kb())
