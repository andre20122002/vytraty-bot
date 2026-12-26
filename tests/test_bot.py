"""Перевірка обробників бота без мережі (якщо встановлено python-telegram-bot)."""

import asyncio
import importlib.util
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock

from vytraty.storage import Storage

HAS_PTB = importlib.util.find_spec("telegram") is not None


def fake(text, user_id=1):
    message = SimpleNamespace(text=text, reply_text=AsyncMock(), reply_photo=AsyncMock())
    update = SimpleNamespace(effective_message=message, effective_user=SimpleNamespace(id=user_id))
    return update, message


@unittest.skipUnless(HAS_PTB, "python-telegram-bot не встановлено")
class BotFlowTest(unittest.TestCase):
    def setUp(self):
        import bot
        self.bot = bot
        self.db = Storage(":memory:")
        self.context = SimpleNamespace(application=SimpleNamespace(bot_data={"storage": self.db}),
                                       args=[])

    def tearDown(self):
        self.db.close()

    def run_handler(self, handler, text, args=()):
        update, message = fake(text)
        self.context.args = list(args)
        asyncio.run(handler(update, self.context))
        self.last_message = message
        return message.reply_text.call_args.args[0] if message.reply_text.called else None

    def test_add_report_cat_undo(self):
        self.assertIn("кава — 80 грн · Кафе й кава", self.run_handler(self.bot.on_text, "кава 80"))
        self.assertIn("Транспорт", self.run_handler(self.bot.on_text, "150 таксі"))
        self.assertIn("Не зрозумів", self.run_handler(self.bot.on_text, "привіт"))
        self.assertIn("Разом: 230 грн", self.run_handler(self.bot.report_command("today"), "/today"))

        reply = self.run_handler(self.bot.set_category, "/cat робота", ["робота"])
        self.assertIn("таксі → Робота", reply)
        # бот запам'ятав слово: наступне таксі одразу йде в «Робота»
        self.assertIn("Робота", self.run_handler(self.bot.on_text, "таксі 90"))

        self.assertIn("Видалив: таксі — 90 грн", self.run_handler(self.bot.undo, "/undo"))
        self.assertIn("кава — 80 грн", self.run_handler(self.bot.last, "/last"))

    @unittest.skipUnless(importlib.util.find_spec("matplotlib"), "matplotlib не встановлено")
    def test_chart_sends_picture(self):
        self.assertIn("малювати нічого", self.run_handler(self.bot.chart, "/chart"))
        self.run_handler(self.bot.on_text, "кава 80")
        self.run_handler(self.bot.on_text, "таксі 150")
        self.assertIsNone(self.run_handler(self.bot.chart, "/chart"))
        picture = self.last_message.reply_photo.call_args.args[0]
        self.assertTrue(picture.startswith(b"\x89PNG"))
        self.assertIsNone(self.run_handler(self.bot.chart, "/chart тиждень", ["тиждень"]))
        self.assertIn("/chart тиждень", self.run_handler(self.bot.chart, "/chart рік", ["рік"]))

    def test_manual_tag_is_remembered(self):
        self.assertIn("Подарунки", self.run_handler(self.bot.on_text, "троянди 500 #подарунки"))
        self.assertIn("Подарунки", self.run_handler(self.bot.on_text, "троянди 300"))


if __name__ == "__main__":
    unittest.main()
