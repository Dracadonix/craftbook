import json
import unittest

from scraper.classify import classify
from scraper.fetch import PoliteFetcher
from scraper.sources.drops import BASE, DropsPatterns, parse_listing, parse_pattern
from tests.helpers import FakeResponse, FakeSession, fixture, source_config

LIST = BASE + "/search.php?action=browse&lang=en&page={}"


class DropsParsingTests(unittest.TestCase):
    def test_listing(self):
        self.assertEqual(parse_listing(fixture("drops_listing.html")),
                         [("101", "DROPS 1-1"), ("102", "DROPS Baby")])

    def test_pattern_page_keeps_allowed_metadata_only(self):
        details = parse_pattern(fixture("drops_pattern.html"))
        self.assertEqual(details["title"], "Test Jumper")
        self.assertEqual(details["number"], "DROPS 999-1")
        self.assertEqual(details["image_url"], "https://images.garnstudio.com/drops/mag/999/1/1-2.jpg")
        self.assertEqual(details["sizes"], "S - M - L")
        self.assertEqual(details["materials"], [
            "DROPS EXAMPLE from Garnstudio (belongs to yarn group C)",
            "300-350-400 g colour 01, off white",
            "DROPS BUTTON: NO 521, 5 pieces.",
        ])
        self.assertEqual(details["tools"], ["DROPS CIRCULAR NEEDLE SIZE 5 MM: Length 80 cm.",
                                            "DROPS DOUBLE POINTED NEEDLES SIZE 5 MM."])
        self.assertEqual(details["tags"][:3], ["Knitting", "Women", "Jumpers"])
        self.assertIn("Yarn group C", details["tags"])
        self.assertNotIn("SECRET", json.dumps(details))  # tension and instructions are never kept


class DropsSourceTests(unittest.TestCase):
    def test_full_run(self):
        config = source_config("drops-design")
        cid = config["settings"]["cid"]
        session = FakeSession({
            LIST.format(1): FakeResponse(200, fixture("drops_listing.html")),
            LIST.format(2): FakeResponse(200, fixture("drops_listing_last.html")),
            f"{BASE}/pattern.php?id=101&cid={cid}": FakeResponse(200, fixture("drops_pattern.html")),
        })
        fetcher = PoliteFetcher("TestBot", 0, 50, http_cache={}, session=session, sleep=lambda s: None)
        source = DropsPatterns(config, fetcher)
        items = source.collect()
        self.assertEqual(len(items), 1)  # pattern 102 had no saved page (404) and is logged
        item = classify(items[0], "knitting")
        self.assertEqual(item["hobby"], "knitting")
        self.assertEqual(item["creator"]["name"], "DROPS Design")
        self.assertIn("DROPS 999-1", item["tags"])
        self.assertIn("Sizes: S - M - L", item["tags"])
        self.assertEqual(len(source.errors), 1)
        # listing stopped at page 2 because it had nothing new
        self.assertNotIn(LIST.format(3), session.page_calls())

    def test_blocked_site_stops_cleanly(self):
        config = source_config("drops-design")
        session = FakeSession({LIST.format(1): FakeResponse(403, "Forbidden")})
        fetcher = PoliteFetcher("TestBot", 0, 50, http_cache={}, session=session, sleep=lambda s: None)
        source = DropsPatterns(config, fetcher)
        self.assertEqual(source.collect(), [])
        self.assertIn("403", source.stopped)
