import unittest

from scraper.classify import classify, guess_hobby, load_categories

COOKING = {"cooking", "baking", "breadmaking", "cake-decorating", "food-preservation"}


class ClassifyTests(unittest.TestCase):
    def test_keywords(self):
        self.assertEqual(guess_hobby("Soda Bread", "cooking", COOKING), "breadmaking")
        self.assertEqual(guess_hobby("Apple Pie", "cooking", COOKING), "baking")
        self.assertEqual(guess_hobby("Bread and Butter Pickles", "cooking", COOKING), "food-preservation")
        self.assertEqual(guess_hobby("Aloo Gobi", "cooking", COOKING), "cooking")
        self.assertEqual(guess_hobby("Knitting -- Patterns", "cooking"), "knitting")
        self.assertEqual(guess_hobby("A Necklace of Pearls", "sewing"), "sewing")  # "lace" inside a word doesn't count

    def test_allowed_list_keeps_guesses_in_range(self):
        # "knit" would mean knitting, but a recipe source can only produce cooking hobbies
        self.assertEqual(guess_hobby("Knitted dough twists", "cooking", COOKING), "cooking")

    def test_category_comes_from_categories_file(self):
        item = classify({"title": "Granny square", "tags": ["crochet"]}, "sewing")
        self.assertEqual((item["hobby"], item["category"]), ("crochet", "fiber-arts"))

    def test_every_rule_names_a_real_hobby(self):
        from scraper.classify import KEYWORD_RULES
        hobbies = load_categories()
        for hobby, _ in KEYWORD_RULES:
            self.assertIn(hobby, hobbies)
