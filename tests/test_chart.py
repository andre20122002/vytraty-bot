import importlib.util
import unittest
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from vytraty.chart import MAX_ROWS, chart_rows, render_chart
from vytraty.storage import Storage

KYIV = ZoneInfo("Europe/Kyiv")
NOW = datetime(2026, 12, 26, 18, 0, tzinfo=KYIV)
HAS_MPL = importlib.util.find_spec("matplotlib") is not None


class ChartTest(unittest.TestCase):
    def setUp(self):
        self.db = Storage(":memory:")

    def tearDown(self):
        self.db.close()

    def add_many(self, count):
        for i in range(count):
            self.db.add(1, f"річ {i}", (i + 1) * 1000, f"Категорія {i}", NOW - timedelta(hours=i))
        return self.db.last(1, 100)

    def test_rows_sorted_and_tail_folded(self):
        rows = chart_rows(self.add_many(14))
        self.assertEqual(len(rows), MAX_ROWS)
        self.assertEqual(rows[0], ("Категорія 13", 14000))
        # 5 найменших (1000..5000) складаються в «Решта»
        self.assertEqual(rows[-1], ("Решта", 15000))
        self.assertEqual(sum(a for _, a in rows), sum(range(1, 15)) * 1000)

    def test_few_rows_unchanged(self):
        rows = chart_rows(self.add_many(3))
        self.assertEqual([name for name, _ in rows], ["Категорія 2", "Категорія 1", "Категорія 0"])

    def test_empty_gives_nothing(self):
        self.assertIsNone(render_chart("month", NOW, []))

    @unittest.skipUnless(HAS_MPL, "matplotlib не встановлено")
    def test_png(self):
        picture = render_chart("month", NOW, self.add_many(12))
        self.assertTrue(picture.startswith(b"\x89PNG"))
        self.assertGreater(len(picture), 5000)


if __name__ == "__main__":
    unittest.main()
