import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from aiogram.types import ReplyKeyboardRemove

from config import Config
from handlers.common import LANGUAGE_TEXTS, cmd_start, on_lang, router
from main import remove_old_menus


class LanguageOnlyBotTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.config = Config(token="test-token", admin_ids=frozenset({123}))

    async def test_start_shows_russian_selector_to_admin(self):
        message = SimpleNamespace(
            from_user=SimpleNamespace(id=123),
            answer=AsyncMock(),
        )

        await cmd_start(message, self.config)

        message.answer.assert_awaited_once()
        args, kwargs = message.answer.await_args
        self.assertEqual(args[0], "Выберите язык интерфейса:")
        buttons = kwargs["reply_markup"].inline_keyboard[0]
        self.assertEqual([button.callback_data for button in buttons], ["lang:uz", "lang:ru"])

    async def test_start_ignores_non_admin(self):
        message = SimpleNamespace(
            from_user=SimpleNamespace(id=456),
            answer=AsyncMock(),
        )

        await cmd_start(message, self.config)

        message.answer.assert_not_awaited()

    async def test_admin_can_switch_language(self):
        call = SimpleNamespace(
            from_user=SimpleNamespace(id=123),
            data="lang:uz",
            answer=AsyncMock(),
            message=SimpleNamespace(edit_text=AsyncMock()),
        )

        await on_lang(call, self.config)

        call.answer.assert_awaited_once()
        call.message.edit_text.assert_awaited_once()
        self.assertEqual(call.message.edit_text.await_args.args[0], LANGUAGE_TEXTS["uz"])

    async def test_non_admin_cannot_switch_language(self):
        call = SimpleNamespace(
            from_user=SimpleNamespace(id=456),
            data="lang:ru",
            answer=AsyncMock(),
            message=SimpleNamespace(edit_text=AsyncMock()),
        )

        await on_lang(call, self.config)

        call.answer.assert_awaited_once()
        call.message.edit_text.assert_not_awaited()

    def test_only_start_and_language_callback_handlers_are_registered(self):
        self.assertEqual(len(router.message.handlers), 1)
        self.assertEqual(len(router.callback_query.handlers), 1)

    async def test_startup_removes_old_bottom_menus_for_all_admins(self):
        bot = SimpleNamespace(send_message=AsyncMock())
        config = Config(token="test-token", admin_ids=frozenset({123, 456}))

        await remove_old_menus(bot, config)

        self.assertEqual(bot.send_message.await_count, 2)
        for call in bot.send_message.await_args_list:
            self.assertIsInstance(call.kwargs["reply_markup"], ReplyKeyboardRemove)
            self.assertTrue(call.kwargs["reply_markup"].remove_keyboard)


if __name__ == "__main__":
    unittest.main()
