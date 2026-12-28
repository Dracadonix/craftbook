import json
import unittest

from scraper.build import build_site_data
from scraper.run import run_sources
from scraper.store import DataStore, find_duplicates, merge
from tests.helpers import FakeResponse, FakeSession, fixture, source_config, temp_data_dir


def item(id_, title="T", **extra):
    base = {"id": id_, "title": title, "description": "", "creator": {"name": "A", "url": None},
            "tags": [], "first_seen": None, "last_checked": None}
    base.update(extra)
    return base


class MergeTests(unittest.TestCase):
    def test_new_updated_unchanged_rejected(self):
        existing = {"a": item("a", description="old", first_seen="2026-01-01", last_checked="2026-01-01"),
                    "b": item("b", first_seen="2026-01-01", last_checked="2026-01-01")}
        found = [item("a", description="new"), item("b"), item("c"), item("x")]
        merged, counts = merge(existing, found, rejected={"x"}, timestamp="2026-02-01")
        self.assertEqual(counts, {"new": 1, "updated": 1, "unchanged": 1, "rejected": 1})
        self.assertEqual(merged["a"]["description"], "new")
        self.assertEqual(merged["a"]["first_seen"], "2026-01-01")
        self.assertEqual(merged["a"]["last_checked"], "2026-02-01")
        self.assertNotIn("x", merged)

    def test_blank_values_never_wipe_saved_ones(self):
        existing = {"a": item("a", description="keep me", tags=["t"])}
        merged, _ = merge(existing, [item("a", description="", tags=[])], set(), "now")
        self.assertEqual((merged["a"]["description"], merged["a"]["tags"]), ("keep me", ["t"]))

    def test_saved_tags_are_kept_when_a_run_sees_fewer(self):
        # An unchanged page isn't re-read, so a run may only see the listing's tags.
        existing = {"a": item("a", tags=["United States recipes", "Recipes using bacon"])}
        merged, _ = merge(existing, [item("a", tags=["Easy recipes", "united states recipes"])], set(), "now")
        self.assertEqual(merged["a"]["tags"], ["United States recipes", "Recipes using bacon", "Easy recipes"])

    def test_nothing_is_deleted(self):
        merged, _ = merge({"a": item("a")}, [], set(), "now")
        self.assertIn("a", merged)

    def test_duplicates_by_title_and_creator(self):
        groups = find_duplicates([item("a", "Granny Square!"), item("b", "granny square"), item("c", "Other")])
        self.assertEqual(groups, [["a", "b"]])


class RunTests(unittest.TestCase):
    def setUp(self):
        self.config = source_config("gutenberg-crafts-cooking")
        self.url = self.config["settings"]["catalog_url"]
        disabled = dict(source_config("example-jsonld-site"))
        self.data_dir = temp_data_dir([self.config, disabled])
        self.store = DataStore(self.data_dir)

    def run_once(self, response):
        session = FakeSession({self.url: response})
        run = run_sources(self.store, session=session, sleep=lambda s: None, log=lambda m: None)
        return run, session

    def test_run_saves_entries_log_and_cache(self):
        run, session = self.run_once(FakeResponse(200, fixture("pg_catalog.csv"), {"ETag": '"e1"'}))
        saved = self.store.load_items("gutenberg-crafts-cooking")
        self.assertEqual(len(saved), 3)
        self.assertEqual(sorted(i["category"] for i in saved.values()),
                         ["cooking-and-baking", "fiber-arts", "fiber-arts"])
        self.assertEqual(run["sources"][0]["new"], 3)
        self.assertEqual(len(run["sources"]), 1)  # the disabled source was never run
        self.assertFalse(any("example.com" in u for u, _ in session.calls))
        log = json.loads((self.data_dir / "runs.json").read_text())
        self.assertEqual(len(log["runs"]), 1)
        self.assertEqual(json.loads((self.data_dir / "http-cache.json").read_text())[self.url]["etag"], '"e1"')

    def test_second_run_with_unchanged_page_keeps_data(self):
        self.run_once(FakeResponse(200, fixture("pg_catalog.csv"), {"ETag": '"e1"'}))
        run, session = self.run_once(FakeResponse(304, ""))
        self.assertEqual(session.calls[-1][1].get("If-None-Match"), '"e1"')
        self.assertEqual(run["sources"][0]["found"], 0)
        self.assertEqual(len(self.store.load_items("gutenberg-crafts-cooking")), 3)

    def test_blocked_source_is_logged(self):
        run, _ = self.run_once(FakeResponse(403, "forbidden"))
        self.assertIn("403", run["sources"][0]["stopped"])

    def test_rejected_ids_are_skipped_and_hidden(self):
        self.run_once(FakeResponse(200, fixture("pg_catalog.csv")))
        some_id = next(iter(self.store.load_items("gutenberg-crafts-cooking")))
        (self.data_dir / "rejected.json").write_text(json.dumps({"rejected": {some_id: "test"}}))
        out = self.data_dir / "site"
        self.assertEqual(build_site_data(self.store, out), 2)
        catalog = json.loads((out / "catalog.json").read_text())
        self.assertEqual(catalog["count"], 2)
        self.assertNotIn(some_id, [i["id"] for i in catalog["items"]])
        self.assertIn("gutenberg-crafts-cooking", catalog["sources"])
        self.assertTrue(catalog["categories"])


class BuildTests(unittest.TestCase):
    def test_entries_from_removed_sources_are_not_shown(self):
        data_dir = temp_data_dir([source_config("wikibooks-cookbook")])
        store = DataStore(data_dir)
        store.save_items({"key": "old-source", "name": "Old"}, {"a": item("a", source="old-source")})
        store.save_items(source_config("wikibooks-cookbook"), {"b": item("b", source="wikibooks-cookbook")})
        out = data_dir / "site"
        self.assertEqual(build_site_data(store, out), 1)
        self.assertEqual([i["id"] for i in json.loads((out / "catalog.json").read_text())["items"]], ["b"])

    def test_excluded_entries_are_hidden_but_kept(self):
        config = source_config("adafruit-learn")
        data_dir = temp_data_dir([config])
        store = DataStore(data_dir)
        store.save_items(config, {
            "p": item("p", "3D Printed Lamp", source="adafruit-learn"),
            "q": item("q", "NeoPixel Scarf", source="adafruit-learn", description="Uses PLA filament"),
            "r": item("r", "NeoPixel Scarf Two", source="adafruit-learn", tags=["Sewing"]),
        })
        out = data_dir / "site"
        self.assertEqual(build_site_data(store, out), 1)
        self.assertEqual([i["id"] for i in json.loads((out / "catalog.json").read_text())["items"]], ["r"])
        self.assertEqual(len(store.load_items("adafruit-learn")), 3)  # still saved in data/

    def test_force_project_type(self):
        config = source_config("adafruit-learn")
        data_dir = temp_data_dir([config])
        store = DataStore(data_dir)
        store.save_items(config, {"r": item("r", "LED Mittens", source="adafruit-learn", project_type="guide")})
        out = data_dir / "site"
        build_site_data(store, out)
        self.assertEqual(json.loads((out / "catalog.json").read_text())["items"][0]["project_type"], "project")

    def test_renamed_copies_of_one_page_show_once(self):
        config = source_config("adafruit-learn")
        config["settings"]["same_page_pattern"] = r"/guide/[^/]+/(\d+)$"
        data_dir = temp_data_dir([config])
        store = DataStore(data_dir)
        store.save_items(config, {
            "old": item("old", "Camry Filter", source="adafruit-learn", url="https://x.org/guide/2025+2026+Camry/245",
                        first_seen="2026-11-01", last_checked="2026-12-01"),
            "new": item("new", "Camry Filter", source="adafruit-learn", url="https://x.org/guide/2025-Present+Camry/245",
                        first_seen="2026-12-20", last_checked="2026-12-20"),
            "other": item("other", "Other", source="adafruit-learn", url="https://x.org/guide/Other/246"),
            "plain": item("plain", "No number", source="adafruit-learn", url="https://x.org/about"),
        })
        out = data_dir / "site"
        build_site_data(store, out)
        shown = {i["id"]: i for i in json.loads((out / "catalog.json").read_text())["items"]}
        # The first-seen id stays (saved lists keep working), with the newest link.
        self.assertEqual(sorted(shown), ["old", "other", "plain"])
        self.assertEqual(shown["old"]["url"], "https://x.org/guide/2025-Present+Camry/245")

    def test_run_skips_excluded_new_entries(self):
        config = source_config("adafruit-learn")
        data_dir = temp_data_dir([config])
        store = DataStore(data_dir)
        payload = json.dumps({"guides": [
            {"guide": {"title": "3D Print a Case", "guide_url": "https://learn.adafruit.com/case"}},
            {"guide": {"title": "LED Mittens", "guide_url": "https://learn.adafruit.com/mittens"}},
        ]})
        session = FakeSession({"https://learn.adafruit.com/api/guides.json?count=6000": FakeResponse(200, payload)})
        run = run_sources(store, only="adafruit-learn", session=session, sleep=lambda s: None, log=lambda m: None)
        titles = [i["title"] for i in store.load_items("adafruit-learn").values()]
        self.assertEqual(titles, ["LED Mittens"])
        self.assertEqual(run["sources"][0]["excluded"], 1)
