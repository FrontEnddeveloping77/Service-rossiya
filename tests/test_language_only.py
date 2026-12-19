import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from aiogram.types import ReplyKeyboardRemove

from config import Config
from handlers.common import LANGUAGE_TEXTS, cmd_language, cmd_start, on_lang, router
from main import register_admin_commands, remove_old_menus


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

    async def test_language_command_opens_language_selector_for_admin(self):
        message = SimpleNamespace(
            from_user=SimpleNamespace(id=123),
            answer=AsyncMock(),
        )

        await cmd_language(message, self.config)

        message.answer.assert_awaited_once()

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
        self.assertEqual(len(router.message.handlers), 2)
        self.assertEqual(len(router.callback_query.handlers), 1)

    async def test_startup_removes_old_bottom_menus_for_all_admins(self):
        bot = SimpleNamespace(send_message=AsyncMock())
        config = Config(token="test-token", admin_ids=frozenset({123, 456}))

        await remove_old_menus(bot, config)

        self.assertEqual(bot.send_message.await_count, 2)
        for call in bot.send_message.await_args_list:
            self.assertIsInstance(call.kwargs["reply_markup"], ReplyKeyboardRemove)
            self.assertTrue(call.kwargs["reply_markup"].remove_keyboard)

    async def test_command_menu_is_registered_only_for_admin_chats(self):
        bot = SimpleNamespace(set_my_commands=AsyncMock())
        config = Config(token="test-token", admin_ids=frozenset({123, 456}))

        await register_admin_commands(bot, config)

        self.assertEqual(bot.set_my_commands.await_count, 2)
        for call in bot.set_my_commands.await_args_list:
            commands = call.args[0]
            self.assertEqual([command.command for command in commands], ["start", "language"])
        self.assertEqual(
            [call.kwargs["scope"].chat_id for call in bot.set_my_commands.await_args_list],
            [123, 456],
        )


if __name__ == "__main__":
    unittest.main()
