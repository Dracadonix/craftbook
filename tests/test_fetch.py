import unittest

from scraper.fetch import DisallowedByRobots, PoliteFetcher, RequestLimitReached, SourceBlocked
from tests.helpers import FakeResponse, FakeSession


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.slept = []

    def sleep(self, seconds):
        self.slept.append(round(seconds, 2))
        self.now += seconds

    def __call__(self):
        return self.now


def make_fetcher(session, delay=2, max_requests=10, cache=None):
    clock = FakeClock()
    fetcher = PoliteFetcher("TestBot", delay, max_requests, http_cache=cache, session=session,
                            sleep=clock.sleep, clock=clock)
    return fetcher, clock


class PoliteFetcherTests(unittest.TestCase):
    def test_robots_txt_is_respected(self):
        session = FakeSession({}, robots="User-agent: *\nDisallow: /private/\n")
        fetcher, _ = make_fetcher(session)
        with self.assertRaises(DisallowedByRobots):
            fetcher.get("https://site.test/private/page")
        self.assertEqual(session.page_calls(), [])  # the page itself was never requested

    def test_robots_403_means_stay_out(self):
        session = FakeSession({"https://site.test/robots.txt": FakeResponse(403, "")})
        fetcher, _ = make_fetcher(session)
        with self.assertRaises(DisallowedByRobots):
            fetcher.get("https://site.test/page")

    def test_waits_between_requests(self):
        session = FakeSession({"https://site.test/a": FakeResponse(200, "a"),
                               "https://site.test/b": FakeResponse(200, "b")})
        fetcher, clock = make_fetcher(session, delay=3)
        fetcher.get("https://site.test/a")
        fetcher.get("https://site.test/b")
        self.assertIn(3.0, clock.slept)

    def test_robots_crawl_delay_wins_when_longer(self):
        session = FakeSession({"https://site.test/a": FakeResponse(200, "a"),
                               "https://site.test/b": FakeResponse(200, "b")},
                              robots="User-agent: *\nCrawl-delay: 10\n")
        fetcher, clock = make_fetcher(session, delay=1)
        fetcher.get("https://site.test/a")
        fetcher.get("https://site.test/b")
        self.assertIn(10.0, clock.slept)

    def test_request_limit(self):
        session = FakeSession({"https://site.test/a": FakeResponse(200, "a")})
        fetcher, _ = make_fetcher(session, max_requests=2)  # robots.txt + one page
        fetcher.get("https://site.test/a")
        with self.assertRaises(RequestLimitReached):
            fetcher.get("https://site.test/a")

    def test_blocked_status_stops_source(self):
        for status in (403, 429):
            session = FakeSession({"https://site.test/a": FakeResponse(status, "no")})
            fetcher, _ = make_fetcher(session)
            with self.assertRaises(SourceBlocked):
                fetcher.get("https://site.test/a")

    def test_captcha_page_stops_source(self):
        page = "<html><form><div class='g-recaptcha'>Please complete the CAPTCHA</div></form></html>"
        session = FakeSession({"https://site.test/a": FakeResponse(200, page)})
        fetcher, _ = make_fetcher(session)
        with self.assertRaises(SourceBlocked):
            fetcher.get("https://site.test/a")

    def test_conditional_request_skips_unchanged_page(self):
        url = "https://site.test/a"
        session = FakeSession({url: [FakeResponse(200, "a", {"ETag": '"v1"'}), FakeResponse(304, "")]})
        cache = {}
        fetcher, _ = make_fetcher(session, cache=cache)
        self.assertIsNotNone(fetcher.get(url))
        self.assertEqual(cache[url]["etag"], '"v1"')
        self.assertIsNone(fetcher.get(url))
        self.assertEqual(session.calls[-1][1].get("If-None-Match"), '"v1"')
