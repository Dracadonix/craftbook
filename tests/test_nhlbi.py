import json
import unittest

from scraper.sources.nhlbi import NhlbiRecipes, parse_listing, parse_recipe
from tests.helpers import FakeResponse, FakeSession, fixture, source_config
from scraper.fetch import PoliteFetcher

BASE = "https://www.nhlbi.nih.gov"
PATH = "/health/heart-healthy-living/healthy-foods/healthy-eating-recipes"


class NhlbiTests(unittest.TestCase):
    def test_listing_links(self):
        recipes, pages = parse_listing(fixture("nhlbi_listing.html"), BASE, PATH)
        self.assertEqual(recipes, [BASE + PATH + "/test-fish-bake", BASE + PATH + "/test-bean-salad"])
        self.assertEqual(pages, [BASE + PATH + "?page=1"])

    def test_recipe_page(self):
        data = parse_recipe(fixture("nhlbi_recipe.html"))
        self.assertEqual(data["title"], "Test Fish Bake")
        self.assertEqual(data["servings"], "4")
        self.assertEqual(data["estimated_time"], "Prep 10 minutes, cook 20 minutes")
        self.assertEqual(data["materials"], ["1 lb white fish fillets", "1 Tbsp olive oil", "2 tsp lemon juice"])
        self.assertEqual(data["nutrition"]["calories"], 196)   # not the 999 in the page header
        self.assertEqual(data["nutrition"]["protein_g"], 27)
        self.assertEqual(data["nutrition"]["sodium_mg"], 229)
        self.assertEqual(data["credit"], "Deliciously Healthy Dinners")
        self.assertNotIn("SECRET STEP", json.dumps(data))

    def test_collect(self):
        session = FakeSession({
            BASE + PATH: FakeResponse(200, fixture("nhlbi_listing.html")),
            BASE + PATH + "?page=1": FakeResponse(200, fixture("nhlbi_listing_page2.html")),
            BASE + PATH + "?page=0": FakeResponse(200, fixture("nhlbi_listing.html")),
            BASE + PATH + "/test-fish-bake": FakeResponse(200, fixture("nhlbi_recipe.html")),
        })
        fetcher = PoliteFetcher("TestBot", 0, 50, http_cache={}, session=session, sleep=lambda s: None)
        items = NhlbiRecipes(source_config("nhlbi-recipes"), fetcher).collect()
        self.assertEqual([i["title"] for i in items], ["Test Fish Bake"])  # the other two pages 404 in the fake site
        item = items[0]
        self.assertEqual(item["nutrition"]["protein_g"], 27)
        self.assertEqual(item["creator"]["name"], "National Heart, Lung, and Blood Institute")
        self.assertEqual(item["project_type"], "recipe")


if __name__ == "__main__":
    unittest.main()
