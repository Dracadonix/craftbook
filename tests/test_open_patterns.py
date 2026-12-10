"""FreeSewing, Valhalla (Sphinx) pattern collections and Wikibooks book guides."""
import unittest
import urllib.robotparser

from scraper.fetch import PoliteFetcher
from scraper.sources.freesewing import FreeSewingDesigns
from scraper.sources.mediawiki import MediaWikiCategory
from scraper.sources.sphinx_docs import SphinxSearchIndex, parse_searchindex
from tests.helpers import FakeResponse, FakeSession, fixture, source_config

FIBER = "https://fiber-patterns.trueelena.org"
SEWING = "https://sewing-patterns.trueelena.org"


def fetcher_for(session, max_requests=50, agent="CraftbookBot/0.1 (test)"):
    return PoliteFetcher(agent, 0, max_requests, http_cache={}, session=session, sleep=lambda s: None)


class FreeSewingTests(unittest.TestCase):
    def collect(self):
        config = source_config("freesewing")
        session = FakeSession({config["settings"]["designs_url"]: FakeResponse(200, fixture("freesewing_designs.json"))})
        source = FreeSewingDesigns(config, fetcher_for(session))
        return {i["url"]: i for i in source.collect()}, session

    def test_one_request_gives_every_real_design(self):
        items, session = self.collect()
        self.assertEqual(len(session.page_calls()), 1)
        # documentation/test designs without a designer are skipped
        self.assertEqual(sorted(items), [
            "https://freesewing.eu/designs/aaron", "https://freesewing.eu/designs/bella",
            "https://freesewing.eu/designs/bonny", "https://freesewing.eu/designs/onyx",
        ])

    def test_metadata(self):
        items, _ = self.collect()
        aaron = items["https://freesewing.eu/designs/aaron"]
        self.assertEqual(aaron["title"], "Aaron: A-shirt or tank top")
        self.assertEqual(aaron["creator"]["name"], "Joost De Cock")
        self.assertEqual(aaron["difficulty"], "2/5")
        self.assertEqual(aaron["hobby"], "sewing")
        self.assertEqual(aaron["project_type"], "pattern")
        self.assertIn("knit binding", aaron["techniques"])
        self.assertIn("MIT", aaron["license"])
        self.assertEqual(items["https://freesewing.eu/designs/bella"]["creator"]["name"], "Bella Incognito, Joost De Cock")
        self.assertEqual(items["https://freesewing.eu/designs/bonny"]["title"], "Bonny")  # no "for a ..." to shorten
        self.assertIn("one piece", items["https://freesewing.eu/designs/onyx"]["tags"])


class SphinxTests(unittest.TestCase):
    def run_source(self, key, base, name):
        session = FakeSession({base + "/searchindex.js": FakeResponse(200, fixture(name))})
        source = SphinxSearchIndex(source_config(key), fetcher_for(session))
        items = {i["title"]: i for i in source.collect()}
        self.assertEqual(len(session.page_calls()), 1)
        self.assertEqual(source.errors, [])
        return items

    def test_parse_searchindex(self):
        index = parse_searchindex(fixture("sphinx_fiber_searchindex.js"))
        self.assertIn("legs/1862_garters/index", index["docnames"])
        with self.assertRaises(ValueError):
            parse_searchindex("<html>nope</html>")

    def test_fiber_patterns(self):
        items = self.run_source("valhalla-fiber-patterns", FIBER, "sphinx_fiber_searchindex.js")
        # section pages (Feet, Shoulders, Techniques...) and the home page are not entries
        self.assertEqual(set(items), {"Braided Twine Soles", "1862 Garters", "Confcall Safe Lace Shawl",
                                      "Crescent Shawl", "List of abbreviations"})
        shawl = items["Crescent Shawl"]
        self.assertEqual(shawl["url"], FIBER + "/shoulders/crescent_shawl/index.html")
        self.assertEqual(shawl["hobby"], "knitting")
        self.assertEqual(shawl["tags"], ["Shoulders"])
        self.assertEqual(shawl["creator"]["name"], "Elena Grandi")
        self.assertEqual(shawl["license"], "CC BY-SA 4.0 (Elena Grandi)")
        self.assertEqual(items["Braided Twine Soles"]["hobby"], "crochet")
        self.assertEqual(items["List of abbreviations"]["project_type"], "guide")
        self.assertEqual(shawl["project_type"], "pattern")

    def test_sewing_patterns_and_guides(self):
        items = self.run_source("valhalla-sewing-patterns", SEWING, "sphinx_sewing_searchindex.js")
        self.assertNotIn("Bibliography", items)
        self.assertNotIn("Bags and Backpacks", items)  # a section
        self.assertEqual(items["Roll Top Backpack"]["tags"], ["Accessories", "Bags and Backpacks"])
        self.assertEqual(items["Roll Top Backpack"]["project_type"], "pattern")
        self.assertEqual(items["Handsewing"]["project_type"], "guide")
        self.assertEqual(items["Aldrich Drafting System"]["project_type"], "guide")
        self.assertEqual(items["1880s Shirt"]["hobby"], "sewing")
        self.assertGreater(sum(1 for i in items.values() if i["project_type"] == "pattern"), 35)

    def test_ai_only_robots_rules_do_not_block_craftbook(self):
        # Shortened copy of the trueelena.org robots.txt: it lists AI crawlers by name, nothing for others.
        rules = ["User-agent: ClaudeBot", "User-agent: GPTBot", "User-agent: Code", "User-agent: Spider",
                 "User-agent: Scrapy", "User-agent: YaK", "Disallow: /"]
        parser = urllib.robotparser.RobotFileParser()
        parser.parse(rules)
        agent = "CraftbookBot/0.1 (personal hobby catalog)"
        self.assertTrue(parser.can_fetch(agent, FIBER + "/searchindex.js"))
        self.assertFalse(parser.can_fetch("GPTBot", FIBER + "/searchindex.js"))


class WikibooksBookGuidesTests(unittest.TestCase):
    def test_book_chapters_become_guides(self):
        page = """<html><body><div id="mw-pages"><div class="mw-category">
          <ul><li><a href="/wiki/Introduction_to_Crochet">Introduction to Crochet</a></li>
          <li><a href="/wiki/Introduction_to_Crochet/Stitches">Introduction to Crochet/Stitches</a></li></ul>
        </div></div></body></html>"""
        config = source_config("wikibooks-craft-guides")
        config["settings"]["category_pages"] = ["/wiki/Category:Book:Introduction_to_Crochet"]
        session = FakeSession({"https://en.wikibooks.org/wiki/Category:Book:Introduction_to_Crochet": FakeResponse(200, page)})
        source = MediaWikiCategory(config, fetcher_for(session))
        items = {i["title"]: i for i in source.collect()}
        self.assertEqual(set(items), {"Introduction to Crochet", "Introduction to Crochet: Stitches"})
        self.assertEqual(items["Introduction to Crochet: Stitches"]["project_type"], "guide")


if __name__ == "__main__":
    unittest.main()
