import unittest

from scraper.allergens import AllergenMatcher
from scraper.cuisine import CuisineMatcher


class AllergenTests(unittest.TestCase):
    matcher = AllergenMatcher()

    def test_finds_allergens_in_ingredients(self):
        item = {"title": "Cake", "materials": ["2 cups all-purpose flour", "3 eggs", "1 cup butter", "½ cup chopped walnuts"]}
        self.assertEqual(self.matcher.match(item)["found"], ["milk", "egg", "tree-nuts", "wheat"])

    def test_ignore_phrases(self):
        item = {"title": "Curry", "materials": ["1 can coconut milk", "1 eggplant", "1 tsp nutmeg", "1 cup rice flour",
                                                "2 tbsp peanut butter", "200 g oyster mushrooms", "1 tsp cream of tartar"]}
        self.assertEqual(self.matcher.match(item)["found"], ["peanut"])

    def test_no_ingredient_list_is_not_checked(self):
        result = self.matcher.match({"title": "Peanut Brittle", "materials": []})
        self.assertEqual((result["checked"], result["found"]), (False, ["peanut"]))

    def test_recipes_using_categories_count(self):
        item = {"title": "Stir Fry", "materials": ["rice"], "tags": ["Recipes using soy sauce", "Easy recipes"]}
        self.assertEqual(self.matcher.match(item)["found"], ["wheat", "soy"])


class DairyAndGlutenTests(unittest.TestCase):
    matcher = AllergenMatcher()

    def test_hidden_dairy_and_gluten(self):
        r = self.matcher.match({"title": "Stew", "materials": ["1 tbsp ghee", "2 tbsp malt vinegar", "100 g halloumi"]})
        self.assertEqual(r["found"], ["milk", "wheat"])

    def test_may_contain(self):
        r = self.matcher.match({"title": "Flapjacks", "materials": ["2 cups rolled oats", "1/2 cup margarine", "honey"]})
        self.assertEqual(r["found"], [])
        self.assertEqual(r["may"], {"milk": "margarine", "wheat": "rolled oats"})

    def test_free_versions_are_not_flagged(self):
        r = self.matcher.match({"title": "Pancakes", "materials": [
            "1 cup gluten-free flour blend", "1 cup oat milk", "1 tbsp vegan butter", "1/2 cup rice flour", "1 cup almond milk"]})
        self.assertNotIn("milk", r["found"])
        self.assertNotIn("wheat", r["found"])

    def test_labelled_free_by_category(self):
        r = self.matcher.match({"title": "Rice Pudding", "materials": [], "tags": ["Gluten-free recipes", "Vegan recipes"]})
        self.assertEqual(set(r["labelled_free"]), {"wheat", "milk", "egg", "fish", "shellfish"})
        # a label never hides an allergen that is actually listed
        r = self.matcher.match({"title": "Soy Glazed Tofu", "materials": ["2 tbsp soy sauce"], "tags": ["Gluten-free recipes"]})
        self.assertIn("wheat", r["found"])
        self.assertNotIn("wheat", r["labelled_free"])


class WikibooksOriginCategoryTests(unittest.TestCase):
    matcher = CuisineMatcher()

    def check(self, tag, region, name):
        self.assertEqual(self.matcher.match({"title": "Something", "tags": [tag]}), {"region": region, "name": name})

    def test_origin_categories(self):
        self.check("Japanese recipes", "Asian", "Japanese")
        self.check("Central American recipes", "Latin American", "Central American")
        self.check("West Asian recipes", "Middle Eastern", "Other Middle Eastern")
        self.check("Southeast Asian recipes", "Asian", "Other Asian")
        self.check("Yoruba recipes", "African", "Nigerian")
        self.check("Sylheti recipes", "Asian", "Bangladeshi")
        self.check("Mediterranean recipes", "Mediterranean", "Other Mediterranean")


if __name__ == "__main__":
    unittest.main()
