import unittest

from scraper.cuisine import CuisineMatcher


class CuisineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = CuisineMatcher()

    def cuisine(self, title="", tags=()):
        found = self.m.match({"title": title, "tags": list(tags)})
        return (found["region"], found["name"]) if found else None

    def test_from_categories(self):
        self.assertEqual(self.cuisine("Char Siu", ["Chinese recipes"]), ("Asian", "Chinese"))
        self.assertEqual(self.cuisine("Chapman", ["Nigerian recipes"]), ("African", "Nigerian"))
        self.assertEqual(self.cuisine("Gumbo", ["Southern U.S. recipes"]), ("North American", "Southern U.S."))
        self.assertEqual(self.cuisine("Pound cake", ["United States recipes"]), ("North American", "American"))
        self.assertEqual(self.cuisine("Book", ["Cooking, French"]), ("European", "French"))

    def test_longer_names_win(self):
        self.assertEqual(self.cuisine("Arepas", ["Latin American recipes"]), ("Latin American", "Other Latin American"))
        self.assertEqual(self.cuisine("Bobotie", ["South African recipes"]), ("African", "South African"))
        self.assertEqual(self.cuisine("Fufu", ["African recipes"]), ("African", "Other African"))

    def test_title_is_used_when_categories_say_nothing(self):
        self.assertEqual(self.cuisine("Japanese Curry", ["Main course recipes"]), ("Asian", "Japanese"))
        self.assertEqual(self.cuisine("Greek Salad"), ("Mediterranean", "Greek"))

    def test_ingredient_tags_and_birds_are_ignored(self):
        self.assertIsNone(self.cuisine("Roast Turkey", ["Recipes using Italian seasoning"]))
        self.assertIsNone(self.cuisine("Apple Pie", ["Recipes for dessert"]))

    def test_whole_words_only(self):
        self.assertIsNone(self.cuisine("Dessert", ["Thailandish recipes"]))
        self.assertIsNone(self.cuisine("Cubanelle peppers"))  # "cuban" inside a longer word
