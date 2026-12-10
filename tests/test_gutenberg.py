import unittest

from scraper.classify import classify
from scraper.fetch import PoliteFetcher
from scraper.sources.gutenberg import GutenbergCatalog, _author_name
from tests.helpers import FakeResponse, FakeSession, fixture, source_config


class GutenbergTests(unittest.TestCase):
    def collect(self, response):
        config = source_config("gutenberg-crafts-cooking")
        session = FakeSession({config["settings"]["catalog_url"]: response})
        fetcher = PoliteFetcher("TestBot", 0, 10, http_cache={}, session=session, sleep=lambda s: None)
        source = GutenbergCatalog(config, fetcher)
        return source.collect(), source, session

    def test_keeps_only_matching_english_text_books(self):
        items, source, _ = self.collect(FakeResponse(200, fixture("pg_catalog.csv")))
        titles = [i["title"] for i in items]
        self.assertEqual(titles, ["The Book of Household Management",
                                  "Crochet and Knitting Lessons: With Diagrams", "The Art of Tatting"])
        # fiction, French, audio and unrelated books are left out
        self.assertEqual(source.errors, [])

    def test_fields_and_classification(self):
        items, _, _ = self.collect(FakeResponse(200, fixture("pg_catalog.csv")))
        beeton, lessons, tatting = items
        self.assertEqual(beeton["url"], "https://www.gutenberg.org/ebooks/10136")
        self.assertEqual(beeton["published"], "2003-11-01")
        self.assertIn("Cooking & Drinking", beeton["tags"])
        self.assertEqual(lessons["creator"]["name"], "Jane Smith")
        hobbies = [classify(i, "cooking")["hobby"] for i in items]
        self.assertEqual(hobbies, ["cooking", "crochet", "lacemaking"])
        self.assertEqual(lessons["category"], "fiber-arts")

    def test_unchanged_catalog_is_not_downloaded_again(self):
        items, _, _ = self.collect(FakeResponse(304, ""))
        self.assertEqual(items, [])

    def test_subject_terms_match_whole_words_only(self):
        config = source_config("gutenberg-crafts-cooking")
        source = GutenbergCatalog(config, fetcher=None)
        self.assertFalse(source.matches("Historic places -- Guidebooks"))   # "lace" inside "places"
        self.assertTrue(source.matches("Lace and lace making"))
        self.assertFalse(source.matches("Cooking -- Fiction"))

    def test_author_names(self):
        self.assertEqual(_author_name("Stevenson, Robert Louis, 1850-1894; Other, A"), "Robert Louis Stevenson")
        self.assertEqual(_author_name("Hoare, Katharin Lady"), "Katharin Lady Hoare")
        self.assertIsNone(_author_name(""))
