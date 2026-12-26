import unittest

from vytraty.categories import OTHER, categorize, clean_category


class CategorizeTest(unittest.TestCase):
    def test_keywords(self):
        cases = {
            "кава": "Кафе й кава",
            "Каву з собою": "Кафе й кава",
            "таксі": "Транспорт",
            "Bolt додому": "Транспорт",
            "сільпо": "Продукти",
            "кавун": "Продукти",
            "вода": "Продукти",
            "водопостачання": "Житло й комуналка",
            "аптека": "Здоров'я",
            "Netflix": "Підписки",
            "поповнення київстар": "Зв'язок та інтернет",
            "квіти мамі": "Подарунки",
        }
        for text, expected in cases.items():
            self.assertEqual(categorize(text), expected, text)

    def test_unknown(self):
        self.assertEqual(categorize("щось дивне"), OTHER)

    def test_user_rules_win(self):
        self.assertEqual(categorize("кава", {"кава": "Робота"}), "Робота")
        self.assertEqual(categorize("таксі", {"кава": "Робота"}), "Транспорт")

    def test_clean_category(self):
        self.assertEqual(clean_category("транспорт"), "Транспорт")
        self.assertEqual(clean_category("кафе_й_кава"), "Кафе й кава")
        self.assertEqual(clean_category("здоровʼя"), "Здоров'я")
        self.assertEqual(clean_category("робота"), "Робота")


if __name__ == "__main__":
    unittest.main()
