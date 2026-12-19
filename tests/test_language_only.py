import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from config import Config
from handlers.common import LANGUAGE_TEXTS, cmd_start, on_lang, router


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


if __name__ == "__main__":
    unittest.main()
