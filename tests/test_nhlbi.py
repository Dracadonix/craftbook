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

    def test_relative_page_links(self):
        # The live listing writes page links as "?page=1", relative to the listing page.
        html = '<a href="?page=1">2</a><a href="?page=5">Last</a><a href="/?page=2">home</a>'
        recipes, pages = parse_listing(html, BASE, PATH, page_url=BASE + PATH + "?page=0")
        self.assertEqual(pages, [BASE + PATH + "?page=1", BASE + PATH + "?page=5"])

    def test_live_layout(self):
        data = parse_recipe(fixture("nhlbi_recipe_live_layout.html"))
        self.assertEqual(data["title"], "Test Salmon Dijon")   # not the section heading
        self.assertEqual(data["description"], "A quick test salmon for the parser.")
        self.assertEqual(data["servings"], "6")
        self.assertEqual(data["estimated_time"], "Prep 10 minutes, cook 20 minutes")
        self.assertEqual(data["materials"], ["1 cup fat-free sour cream", "24 oz salmon fillet"])
        self.assertEqual(data["nutrition"]["calories"], 196)
        self.assertEqual(data["nutrition"]["protein_g"], 27)
        self.assertEqual(data["nutrition"]["fiber_g"], 0)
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

    def test_refetches_entries_with_the_section_title(self):
        url = BASE + PATH + "/test-fish-bake"
        session = FakeSession({
            BASE + PATH: FakeResponse(200, fixture("nhlbi_listing.html")),
            url: FakeResponse(200, fixture("nhlbi_recipe.html")),
        })
        fetcher = PoliteFetcher("TestBot", 0, 50, http_cache={url: {"etag": "x"}}, session=session, sleep=lambda s: None)
        source = NhlbiRecipes(source_config("nhlbi-recipes"), fetcher)
        source.existing = {"old": {"id": "old", "url": url, "title": "Healthy Eating Recipes"}}
        items = source.collect()
        self.assertEqual([i["title"] for i in items], ["Test Fish Bake"])
        sent = [h for (u, h) in session.calls if u == url]
        self.assertTrue(sent)
        for headers in sent:
            self.assertNotIn("If-None-Match", headers or {})


if __name__ == "__main__":
    unittest.main()
