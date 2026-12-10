import unittest
from urllib.parse import parse_qs, urlsplit

from scraper.fetch import PoliteFetcher
from scraper.classify import is_excluded
from scraper.sources.internet_archive import InternetArchive, build_query, is_public_domain
from tests.helpers import FakeResponse, fixture, source_config


class AnySearchSession:
    """Answers every search request with the fixture (first page only)."""

    def __init__(self):
        self.headers, self.calls = {}, []

    def get(self, url, headers=None, timeout=None):
        self.calls.append(url)
        if url.endswith("/robots.txt"):
            return FakeResponse(200, "User-agent: *\nDisallow: /control/\n")
        return FakeResponse(200, fixture("ia_search.json"))


class InternetArchiveTests(unittest.TestCase):
    def test_query_limits_to_public_domain_and_skips_lending_library(self):
        q = build_query(["knitting"], 1930)
        self.assertIn("year:[1500 TO 1930]", q)
        self.assertIn("licenseurl:*publicdomain*", q)
        self.assertIn("-collection:inlibrary", q)

    def test_public_domain_check(self):
        self.assertTrue(is_public_domain({"year": "1892"}, 1930))
        self.assertFalse(is_public_domain({"year": "2001"}, 1930))
        marked = "https://creativecommons.org/publicdomain/mark/1.0/"
        self.assertTrue(is_public_domain({"year": "1950", "licenseurl": marked}, 1930))
        # an uploader's mark on a recent book isn't trusted
        self.assertFalse(is_public_domain({"year": "2015", "licenseurl": marked}, 1930))
        self.assertFalse(is_public_domain({"licenseurl": marked}, 1930))
        self.assertFalse(is_public_domain({}, 1930))

    def test_collect_keeps_only_public_domain_english_items(self):
        config = source_config("internet-archive")
        config["settings"]["queries"] = config["settings"]["queries"][:2]
        session = AnySearchSession()
        fetcher = PoliteFetcher("TestBot", 0, 50, http_cache={}, session=session, sleep=lambda s: None)
        items = InternetArchive(config, fetcher).collect()
        # "Concerning porches" names no craft or cooking topic, so the parser drops it
        self.assertNotIn("Concerning porches", [i["title"] for i in items])
        # sheet music is dropped by the source's exclude_patterns (applied by the runner)
        exclude = config["settings"]["exclude_patterns"]
        self.assertTrue(any(is_excluded(i, exclude) for i in items if i["title"].startswith("Jenny")))
        items = [i for i in items if not is_excluded(i, exclude)]
        by_title = {i["title"]: i for i in items}
        self.assertEqual(set(by_title), {"The Art of Knitting", "Free Crochet Book"})
        knit = by_title["The Art of Knitting"]
        self.assertEqual(knit["url"], "https://archive.org/details/artofknitting00test")
        self.assertEqual(knit["hobby"], "knitting")
        self.assertEqual(knit["published"], "1892")
        self.assertEqual(knit["creator"]["name"], "Example, Ann")
        self.assertEqual(by_title["Free Crochet Book"]["hobby"], "crochet")
        # one request per query: the fixture has fewer rows than a full page
        searches = [u for u in session.calls if "advancedsearch" in u]
        self.assertEqual(len(searches), 2)
        self.assertEqual(parse_qs(urlsplit(searches[0]).query)["output"], ["json"])


class RepairManualTests(unittest.TestCase):
    def test_repair_queries_need_a_repair_word_and_use_the_query_hobby(self):
        config = source_config("internet-archive-repair")
        fetcher = PoliteFetcher("TestBot", 0, 5, http_cache={}, session=AnySearchSession(), sleep=lambda s: None)
        source = InternetArchive(config, fetcher)
        require = config["settings"]["queries"][0]["require"]
        docs = [
            {"identifier": "autotroubles1911", "title": "Automobile troubles and how to remedy them", "year": "1911",
             "subject": ["Automobiles", "Automobiles -- Maintenance and repair"], "language": "eng"},
            {"identifier": "ctregister1915", "title": "Connecticut motor vehicle register", "year": "1915",
             "subject": ["Automobiles -- Connecticut -- Registers"]},
            {"identifier": "bmwmanual2006", "title": "BMW F 650 CS Motorcycle Service Manual", "year": "2006"},
        ]
        items = source.parse(docs, "car-repair", 1930, require)
        self.assertEqual([i["title"] for i in items], ["Automobile troubles and how to remedy them"])
        self.assertEqual(items[0]["hobby"], "car-repair")
        self.assertEqual(items[0]["license"], "Public domain")
