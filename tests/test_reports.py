import unittest
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from vytraty.reports import build_report, format_list, period_bounds, totals_by_category
from vytraty.storage import Storage

KYIV = ZoneInfo("Europe/Kyiv")
NOW = datetime(2026, 12, 26, 18, 0, tzinfo=KYIV)  # субота
USER = 1


class PeriodBoundsTest(unittest.TestCase):
    def test_today(self):
        start, end = period_bounds("today", NOW)
        self.assertEqual(start, datetime(2026, 12, 26, tzinfo=KYIV))
        self.assertEqual(end, datetime(2026, 12, 27, tzinfo=KYIV))

    def test_week_starts_on_monday(self):
        start, end = period_bounds("week", NOW)
        self.assertEqual(start, datetime(2026, 12, 21, tzinfo=KYIV))
        self.assertEqual(end, datetime(2026, 12, 28, tzinfo=KYIV))

    def test_month_and_year_change(self):
        start, end = period_bounds("month", NOW)
        self.assertEqual(start, datetime(2026, 12, 1, tzinfo=KYIV))
        self.assertEqual(end, datetime(2027, 1, 1, tzinfo=KYIV))
        start, end = period_bounds("month", datetime(2027, 2, 10, tzinfo=KYIV))
        self.assertEqual(end, datetime(2027, 3, 1, tzinfo=KYIV))

    def test_bad_period(self):
        with self.assertRaises(ValueError):
            period_bounds("year", NOW)


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.db = Storage(":memory:")
        add = lambda d, kop, cat, when: self.db.add(USER, d, kop, cat, when)
        add("кава", 8000, "Кафе й кава", NOW - timedelta(hours=2))
        add("таксі", 15000, "Транспорт", NOW - timedelta(hours=1))
        add("кава", 7000, "Кафе й кава", NOW - timedelta(days=1))       # п'ятниця
        add("продукти", 50000, "Продукти", NOW - timedelta(days=10))   # 16.12, цей місяць
        add("подарунок", 99900, "Подарунки", datetime(2026, 11, 30, 23, 30, tzinfo=KYIV))
        # 00:30 1 грудня за Києвом — це ще 30 листопада за UTC, але в звіт за грудень потрапляє
        add("вечеря", 30000, "Кафе й кава", datetime(2026, 12, 1, 0, 30, tzinfo=KYIV))
        self.db.add(2, "чужа кава", 100000, "Кафе й кава", NOW)        # інша людина

    def tearDown(self):
        self.db.close()

    def test_today(self):
        text = build_report(self.db, USER, "today", NOW)
        self.assertIn("Сьогодні, 26.12", text)
        self.assertIn("• Транспорт: 150 грн (65%)", text)
        self.assertIn("• Кафе й кава: 80 грн (35%)", text)
        self.assertIn("Разом: 230 грн, записів: 2", text)
        self.assertNotIn("1 000 грн", text)  # чужі записи не видно

    def test_week(self):
        text = build_report(self.db, USER, "week", NOW)
        self.assertIn("Тиждень 21.12–27.12", text)
        self.assertIn("Разом: 300 грн, записів: 3", text)

    def test_month_uses_local_time(self):
        text = build_report(self.db, USER, "month", NOW)
        self.assertIn("Грудень 2026", text)
        self.assertIn("Разом: 1 100 грн, записів: 5", text)
        self.assertNotIn("Подарунки", text)
        # категорії від більшої суми до меншої
        self.assertLess(text.index("Кафе й кава"), text.index("Транспорт"))
        self.assertIn("У середньому за день: 42,31 грн", text)  # 1100 / 26

    def test_empty(self):
        text = build_report(self.db, 99, "month", NOW)
        self.assertIn("Витрат поки немає", text)

    def test_totals_order(self):
        items = self.db.between(USER, *period_bounds("month", NOW))
        self.assertEqual(totals_by_category(items)[:2],
                         [("Продукти", 50000), ("Кафе й кава", 45000)])


class StorageTest(unittest.TestCase):
    def setUp(self):
        self.db = Storage(":memory:")

    def tearDown(self):
        self.db.close()

    def test_undo_removes_only_own_last(self):
        self.db.add(USER, "кава", 8000, "Кафе й кава", NOW - timedelta(minutes=5))
        self.db.add(USER, "таксі", 15000, "Транспорт", NOW)
        self.db.add(2, "чуже", 100, "Інше", NOW + timedelta(minutes=1))
        removed = self.db.delete_last(USER)
        self.assertEqual(removed.description, "таксі")
        self.assertEqual([e.description for e in self.db.last(USER)], ["кава"])
        self.assertEqual(len(self.db.last(2)), 1)
        self.db.delete_last(USER)
        self.assertIsNone(self.db.delete_last(USER))

    def test_last_order_and_list(self):
        for i in range(12):
            self.db.add(USER, f"запис {i}", 100 * (i + 1), "Інше", NOW + timedelta(minutes=i))
        items = self.db.last(USER, 10)
        self.assertEqual(len(items), 10)
        self.assertEqual(items[0].description, "запис 11")
        text = format_list(items[:1], KYIV)
        self.assertIn("26.12 18:11 · запис 11 — 12 грн (Інше)", text)

    def test_rules_and_set_category(self):
        expense = self.db.add(USER, "кава", 8000, "Кафе й кава", NOW)
        self.db.set_category(expense.id, "Робота")
        self.assertEqual(self.db.get(expense.id).category, "Робота")
        self.db.remember_rule(USER, "кава", "Робота")
        self.db.remember_rule(USER, "кава", "Свято")
        self.assertEqual(self.db.rules(USER), {"кава": "Свято"})
        self.assertEqual(self.db.rules(2), {})

    def test_naive_time_rejected(self):
        with self.assertRaises(ValueError):
            self.db.add(USER, "кава", 8000, "Інше", datetime(2026, 1, 1))


if __name__ == "__main__":
    unittest.main()
