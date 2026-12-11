import json
import unittest

from scraper.fetch import PoliteFetcher
from scraper.sources.jsonld_sitemap import JsonLdSitemap
from scraper.sources.mediawiki import MediaWikiCategory, parse_category_page, parse_detail_page
from tests.helpers import FakeResponse, FakeSession, fixture, source_config

WB = "https://en.wikibooks.org"


def fetcher_for(session, max_requests=100):
    return PoliteFetcher("TestBot", 0, max_requests, http_cache={}, session=session, sleep=lambda s: None)


class WikibooksTests(unittest.TestCase):
    def test_category_page(self):
        pages, subcats, next_url = parse_category_page(fixture("wikibooks_category.html"), WB, "Cookbook:")
        self.assertEqual([t for t, _ in pages], ["Cookbook:Apple Pie", "Cookbook:Aloo Gobi"])
        self.assertEqual(subcats, [WB + "/wiki/Category:Bread_recipes"])
        # /w/index.php is rewritten to the /wiki/ form that robots.txt allows
        self.assertEqual(next_url, WB + "/wiki/Category:Recipes?pagefrom=Zucchini")

    def test_recipe_page_keeps_metadata_not_method(self):
        details = parse_detail_page(fixture("wikibooks_recipe.html"))
        self.assertTrue(details["description"].startswith("Apple pie is a fruit pie"))
        self.assertNotIn("[1]", details["description"])
        self.assertEqual(details["servings"], "8")
        self.assertEqual(details["estimated_time"], "1 hour 30 minutes")
        self.assertEqual(details["difficulty"], "3/5")
        self.assertEqual(details["materials"], ["2 pie crusts", "6 cups sliced apples", "¾ cup sugar"])
        self.assertEqual(details["tools"], ["9-inch pie dish", "Rolling pin"])
        self.assertEqual(details["tags"], ["Pie recipes", "Recipes using apple"])  # maintenance category dropped
        self.assertNotIn("SECRET STEP", json.dumps(details))

    def test_full_source_run(self):
        session = FakeSession({
            WB + "/wiki/Category:Recipes_by_origin": FakeResponse(200, fixture("wikibooks_category_origin.html")),
            WB + "/wiki/Category:Indian_recipes": FakeResponse(200, fixture("wikibooks_category_indian.html")),
            WB + "/wiki/Category:Recipes": FakeResponse(200, fixture("wikibooks_category.html")),
            WB + "/wiki/Category:Recipes?pagefrom=Zucchini": FakeResponse(200, fixture("wikibooks_category_page2.html")),
            WB + "/wiki/Category:Bread_recipes": FakeResponse(200, fixture("wikibooks_category_bread.html")),
            WB + "/wiki/Cookbook:Apple_Pie": FakeResponse(200, fixture("wikibooks_recipe.html")),
        })
        config = source_config("wikibooks-cookbook")
        config["settings"]["category_pages"] = ["/wiki/Category:Recipes_by_origin", "/wiki/Category:Recipes"]
        source = MediaWikiCategory(config, fetcher_for(session))
        items = {i["title"]: i for i in source.collect()}
        self.assertEqual(set(items), {"Apple Pie", "Aloo Gobi", "Zucchini Fritters", "Soda Bread"})
        self.assertIn("Bread recipes", items["Soda Bread"]["tags"])
        self.assertIn("Indian recipes", items["Aloo Gobi"]["tags"])  # from Category:Recipes_by_origin
        self.assertEqual(items["Apple Pie"]["servings"], "8")
        self.assertEqual(items["Apple Pie"]["creator"]["name"], "Wikibooks contributors")
        # three pages had no saved copy (404 in the fake site) and are logged, not fatal
        self.assertEqual(len(source.errors), 3)

    def test_priority_tags_are_detailed_first(self):
        session = FakeSession({
            WB + "/wiki/Category:Recipes_by_origin": FakeResponse(200, fixture("wikibooks_category_origin.html")),
            WB + "/wiki/Category:Indian_recipes": FakeResponse(200, fixture("wikibooks_category_indian.html")),
            WB + "/wiki/Category:Recipes": FakeResponse(200, fixture("wikibooks_category.html")),
            WB + "/wiki/Cookbook:Aloo_Gobi": FakeResponse(200, fixture("wikibooks_recipe.html")),
        })
        config = source_config("wikibooks-cookbook")
        config["settings"].update({"category_pages": ["/wiki/Category:Recipes", "/wiki/Category:Recipes_by_origin"],
                                   "priority_tags": ["Indian recipes"], "max_detail_pages": 1})
        source = MediaWikiCategory(config, fetcher_for(session))
        source.collect()
        detail_calls = [u for u, _ in session.calls if "/wiki/Cookbook:" in u]
        self.assertEqual(detail_calls, [WB + "/wiki/Cookbook:Aloo_Gobi"])

    def test_blocked_mid_run_keeps_what_was_found(self):
        session = FakeSession({
            WB + "/wiki/Category:Recipes": FakeResponse(200, fixture("wikibooks_category_page2.html")),
            WB + "/wiki/Cookbook:Zucchini_Fritters": FakeResponse(429, "slow down"),
        })
        source = MediaWikiCategory(source_config("wikibooks-cookbook"), fetcher_for(session))
        items = source.collect()
        self.assertEqual([i["title"] for i in items], ["Zucchini Fritters"])
        self.assertIn("429", source.stopped)


class JsonLdSitemapTests(unittest.TestCase):
    def test_only_matching_sitemap_urls_are_visited(self):
        config = {"key": "ex", "name": "Example", "license": "test", "settings": {
            "sitemap_url": "https://example.com/sitemap.xml", "url_pattern": "^https://example\\.com/projects/",
            "max_pages": 10, "project_type": "project"}}
        session = FakeSession({
            "https://example.com/sitemap.xml": FakeResponse(200, fixture("sitemap.xml")),
            "https://example.com/projects/granny-square-coaster": FakeResponse(200, fixture("jsonld_page.html")),
            "https://example.com/projects/no-data": FakeResponse(200, "<html><body>No data</body></html>"),
        })
        source = JsonLdSitemap(config, fetcher_for(session))
        items = source.collect()
        self.assertEqual([i["title"] for i in items], ["Granny Square Coaster"])
        self.assertNotIn("https://example.com/about", session.page_calls())
        self.assertEqual(len(source.errors), 1)
        self.assertIn("no Schema.org", source.errors[0]["error"])


class AdafruitTests(unittest.TestCase):
    def test_guides(self):
        from scraper.sources.adafruit import AdafruitGuides
        config = source_config("adafruit-learn")
        url = f"{config['settings']['api_url']}?count={config['settings']['count']}"
        session = FakeSession({url: FakeResponse(200, fixture("adafruit_guides.json"))})
        source = AdafruitGuides(config, fetcher_for(session))
        items = source.collect()
        self.assertEqual([i["title"] for i in items], ["TTL Serial Camera", "NeoPixel Cake Topper"])
        camera, topper = items
        self.assertEqual(camera["creator"], {"name": "lady ada", "url": "https://learn.adafruit.com/u/adafruit2"})
        self.assertEqual(topper["url"], "https://learn.adafruit.com/neopixel-cake-topper")
        self.assertEqual(topper["tags"], ["CircuitPython", "NeoPixel"])
        self.assertEqual(len(source.errors), 1)  # the guide with no title
