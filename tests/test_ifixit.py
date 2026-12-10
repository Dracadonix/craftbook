import json
import unittest
from urllib.parse import quote

from scraper.build import build_site_data
from scraper.fetch import PoliteFetcher
from scraper.sources.ifixit import IFixitCategories, format_minutes, subtree
from scraper.store import DataStore
from tests.helpers import FakeResponse, FakeSession, fixture, source_config, temp_data_dir

API = "https://www.ifixit.com/api/2.0"


def ifixit_session(extra=None):
    tree = fixture("ifixit_hierarchy.json")
    cats = json.loads(fixture("ifixit_categories.json"))
    routes = {API + "/categories?display=hierarchy": FakeResponse(200, tree)}
    for name, body in cats.items():
        routes[f"{API}/categories/{quote(name, safe='')}"] = FakeResponse(200, json.dumps(body))
    routes.update(extra or {})
    return FakeSession(routes)


def fetcher_for(session, max_requests=100):
    return PoliteFetcher("TestBot", 0, max_requests, http_cache={}, session=session, sleep=lambda s: None)


class IFixitTests(unittest.TestCase):
    def test_subtree_finds_nested_roots(self):
        tree = json.loads(fixture("ifixit_hierarchy.json"))
        self.assertEqual(subtree(tree, "Motorcycle"), ["Motorcycle", "Honda Motorcycle"])
        self.assertEqual(set(subtree(tree, "Car and Truck")),
                         {"Car and Truck", "Honda", "Ford", "Honda Civic", "2006-2011 Honda Civic"})
        self.assertEqual(subtree(tree, "Boat"), [])

    def test_time_in_words(self):
        self.assertEqual(format_minutes(2100), "Up to 35 minutes")
        self.assertEqual(format_minutes(5400), "Up to 1 hour 30 minutes")
        self.assertEqual(format_minutes(7200), "Up to 2 hours")
        self.assertIsNone(format_minutes(0))
        self.assertIsNone(format_minutes(None))

    def test_collect_cars_and_motorcycles(self):
        session = ifixit_session()
        source = IFixitCategories(source_config("ifixit-vehicles"), fetcher_for(session))
        items = {i["title"]: i for i in source.collect()}
        self.assertEqual(set(items), {
            "Car Window Cleaning Hack",
            "2023 Honda Civic Side Mirror Replacement",       # listed twice, kept once
            "2006-2011 Honda Civic Brake Pads Replacement",
            "How to Replace the Front Brake Pads on a 1994 Honda VFR 750",
        })  # the German guide and the private draft are skipped
        brake = items["2006-2011 Honda Civic Brake Pads Replacement"]
        self.assertEqual(brake["hobby"], "car-repair")
        self.assertEqual(brake["project_type"], "guide")
        self.assertEqual(brake["difficulty"], "Moderate")
        self.assertEqual(brake["estimated_time"], "Up to 1 hour 30 minutes")
        self.assertEqual(brake["tags"], ["Replacement", "Honda", "2006-2011 Honda Civic"])
        self.assertEqual(brake["creator"], {"name": "yifan shi", "url": "https://www.ifixit.com/User/4387720"})
        self.assertTrue(brake["license"].startswith("CC BY-NC-SA 3.0"))
        self.assertEqual(brake["url"], "https://www.ifixit.com/Guide/2006-2011+Honda+Civic+Brake+Pads+Replacement/50001")
        moto = items["How to Replace the Front Brake Pads on a 1994 Honda VFR 750"]
        self.assertEqual(moto["hobby"], "motorcycle-repair")
        self.assertEqual(moto["tags"], ["Replacement", "Honda Motorcycle"])
        mirror = items["2023 Honda Civic Side Mirror Replacement"]
        self.assertEqual(mirror["image_url"], "https://guide-images.cdn.ifixit.com/igi/bmdXu1A5QZgjCDtj.standard")
        self.assertEqual(mirror["updated"], "2024-08-15")
        # phones and bicycles are outside the configured roots and are never requested
        calls = session.page_calls()
        self.assertFalse(any("iPhone" in u or "Bike" in u or "Bicycle" in u for u in calls))
        self.assertEqual(len(calls), 1 + 7)  # the tree, then one request per category (Ford has no saved copy)
        self.assertEqual(len(source.errors), 1)

    def test_only_allowed_api_paths_are_used(self):
        # iFixit's robots.txt blocks /api/* except /api/2.0/categories*, guides* and wikis*.
        # These are the real lines from https://www.ifixit.com/robots.txt (checked 2026-12-10).
        robots = ("User-agent: *\nDisallow: /api/*\nAllow: /api/2.0/categories*\nAllow: /api/2.0/guides*\n"
                  "Allow: /api/2.0/wikis*\nAllow: /\n")
        session = ifixit_session()
        session.robots = robots
        items = IFixitCategories(source_config("ifixit-vehicles"), fetcher_for(session)).collect()
        self.assertEqual(len(items), 4)
        # Every request the collector makes is on a path iFixit explicitly allows.
        api_calls = [u for u in session.page_calls()]
        self.assertTrue(all(u.startswith(API + "/categories") for u in api_calls))

    def test_blocked_mid_run_keeps_what_was_found(self):
        session = ifixit_session({f"{API}/categories/Honda": FakeResponse(429, "slow down")})
        source = IFixitCategories(source_config("ifixit-vehicles"), fetcher_for(session))
        items = source.collect()
        self.assertTrue(source.stopped)
        self.assertEqual([i["title"] for i in items], ["Car Window Cleaning Hack"])

    def test_request_limit_is_respected(self):
        session = ifixit_session()
        source = IFixitCategories(source_config("ifixit-vehicles"), fetcher_for(session, max_requests=3))
        source.collect()
        self.assertLessEqual(len(session.page_calls()), 3)
        self.assertIn("limit", source.stopped)


class FixitbookBuildTests(unittest.TestCase):
    def test_repair_guides_go_to_fixitbook_only(self):
        ifixit, wiki = source_config("ifixit-vehicles"), source_config("wikibooks-cookbook")
        data_dir = temp_data_dir([ifixit, wiki])
        store = DataStore(data_dir)
        base = {"description": "", "creator": {"name": "A", "url": None}, "tags": [], "first_seen": None}
        store.save_items(ifixit, {"car": dict(base, id="car", title="Brake pads", source="ifixit-vehicles",
                                              hobby="car-repair", category="vehicle-repair")})
        store.save_items(wiki, {"pie": dict(base, id="pie", title="Apple pie", source="wikibooks-cookbook",
                                            hobby="baking", category="cooking-and-baking")})
        out = data_dir / "site"
        self.assertEqual(build_site_data(store, out), 2)
        craft = json.loads((out / "catalog.json").read_text())
        fix = json.loads((out / "fixitbook.json").read_text())
        self.assertEqual([i["id"] for i in craft["items"]], ["pie"])
        self.assertEqual([i["id"] for i in fix["items"]], ["car"])
        self.assertEqual([c["slug"] for c in fix["categories"]], ["vehicle-repair"])
        self.assertNotIn("vehicle-repair", [c["slug"] for c in craft["categories"]])
        self.assertEqual(fix["allergens"], [])
        self.assertEqual(fix["cuisines"], [])
        self.assertIsNone(fix["items"][0]["allergens"])


if __name__ == "__main__":
    unittest.main()
