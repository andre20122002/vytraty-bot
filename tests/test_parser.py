import unittest

from vytraty.parser import format_amount, parse_expense


class ParseExpenseTest(unittest.TestCase):
    def check(self, text, description, kop, category=None):
        parsed = parse_expense(text)
        self.assertIsNotNone(parsed, text)
        self.assertEqual(parsed.description, description, text)
        self.assertEqual(parsed.amount_kop, kop, text)
        self.assertEqual(parsed.category, category, text)

    def test_name_then_amount(self):
        self.check("кава 80", "кава", 8000)

    def test_amount_then_name(self):
        self.check("80 таксі", "таксі", 8000)

    def test_several_words(self):
        self.check("обід з колегами 450", "обід з колегами", 45000)
        self.check("2 кави 120", "2 кави", 12000)

    def test_decimal_comma_and_dot(self):
        self.check("кава 80,50", "кава", 8050)
        self.check("кава 80.5", "кава", 8050)

    def test_currency(self):
        self.check("кава 80 грн", "кава", 8000)
        self.check("кава 80грн", "кава", 8000)
        self.check("80₴ кава", "кава", 8000)
        self.check("таксі 150 UAH", "таксі", 15000)

    def test_separators(self):
        self.check("кава - 80", "кава", 8000)
        self.check("кава: 80", "кава", 8000)
        self.check("  Кава   80  ", "Кава", 8000)

    def test_manual_category(self):
        self.check("квіти 300 #подарунки", "квіти", 30000, "подарунки")
        self.check("#робота таксі 200", "таксі", 20000, "робота")

    def test_not_an_expense(self):
        for text in ["", "привіт", "80", "кава", "кава 0", "кава -5", "/start",
                     "кава 80.555", "80 90", "кава 999999999999"]:
            self.assertIsNone(parse_expense(text), text)


class FormatAmountTest(unittest.TestCase):
    def test_format(self):
        self.assertEqual(format_amount(8000), "80 грн")
        self.assertEqual(format_amount(8050), "80,50 грн")
        self.assertEqual(format_amount(123456700), "1 234 567 грн")
        self.assertEqual(format_amount(5), "0,05 грн")


if __name__ == "__main__":
    unittest.main()
