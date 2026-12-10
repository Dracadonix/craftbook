import unittest

from scraper.items import canonicalize_url, clean_list, clean_text, make_id, make_item


class CanonicalUrlTests(unittest.TestCase):
    def test_same_page_spelled_differently_gets_one_url(self):
        variants = [
            "http://Example.com/projects/coaster/",
            "https://example.com/projects/coaster?utm_source=x&fbclid=abc",
            "https://example.com:443/projects//coaster#comments",
        ]
        self.assertEqual({canonicalize_url(u) for u in variants}, {"https://example.com/projects/coaster"})

    def test_real_query_parameters_are_kept_and_sorted(self):
        self.assertEqual(canonicalize_url("https://a.com/p?b=2&a=1&utm_medium=z"), "https://a.com/p?a=1&b=2")

    def test_id_is_stable(self):
        self.assertEqual(make_id("https://a.com/p"), make_id("https://a.com/p"))
        self.assertEqual(len(make_id("https://a.com/p")), 12)


class CleaningTests(unittest.TestCase):
    def test_clean_text_strips_tags_and_limits_length(self):
        self.assertEqual(clean_text("<b>Hi</b>  &amp;\n there"), "Hi & there")
        self.assertTrue(clean_text("word " * 200, limit=50).endswith("…"))
        self.assertLessEqual(len(clean_text("word " * 200, limit=50)), 51)

    def test_clean_list_drops_blanks_and_repeats(self):
        self.assertEqual(clean_list(["Yarn", " yarn ", "", None, "Hook"]), ["Yarn", "Hook"])

    def test_make_item_has_every_field(self):
        item = make_item({"key": "s", "name": "S", "license": "L"}, title=" T ", url="http://x.com/a/")
        self.assertEqual(item["title"], "T")
        self.assertEqual(item["url"], "https://x.com/a")
        self.assertEqual(item["license"], "L")
        self.assertEqual(item["materials"], [])
