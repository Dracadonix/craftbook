"""
The only place the scraper talks to the internet.

`PoliteFetcher` makes sure every request:
- is allowed by the site's robots.txt,
- waits the source's delay since the previous request,
- stays under the source's per-run request limit,
- skips pages that have not changed since last time (conditional requests),
- stops the whole source if the site blocks us (403, 429, login or CAPTCHA pages).
"""
import time
import urllib.robotparser
from urllib.parse import urlsplit

import requests


class SourceBlocked(Exception):
    """The site refused us or showed a login/CAPTCHA page. Stop this source for this run."""


class RequestLimitReached(Exception):
    """This source used up its request budget for this run."""


class DisallowedByRobots(Exception):
    """robots.txt says this URL is off limits."""


BLOCK_MARKERS = ("captcha", "are you a robot", "access denied", "cf-challenge", "verify you are human")


class PoliteFetcher:
    def __init__(self, user_agent, delay_seconds, max_requests, http_cache=None,
                 session=None, sleep=time.sleep, clock=time.monotonic, timeout=30):
        self.user_agent = user_agent
        self.delay = float(delay_seconds)
        self.max_requests = int(max_requests)
        self.cache = http_cache if http_cache is not None else {}
        self.session = session or requests.Session()
        self.session.headers["User-Agent"] = user_agent
        self.sleep = sleep
        self.clock = clock
        self.timeout = timeout
        self.requests_made = 0
        self._last_request = None
        self._robots = {}

    # -- robots.txt -----------------------------------------------------------

    def _robots_for(self, url):
        parts = urlsplit(url)
        root = f"{parts.scheme}://{parts.netloc}"
        if root not in self._robots:
            parser = urllib.robotparser.RobotFileParser()
            response = self._raw_get(root + "/robots.txt", count=True)
            if response.status_code in (401, 403):
                # The site hides robots.txt from us: treat as "do not crawl".
                parser.parse(["User-agent: *", "Disallow: /"])
            elif response.status_code >= 400:
                parser.parse([])  # no robots.txt means no rules
            else:
                parser.parse(response.text.splitlines())
            self._robots[root] = parser
        return self._robots[root]

    def allowed(self, url):
        return self._robots_for(url).can_fetch(self.user_agent, url)

    def crawl_delay(self, url):
        delay = self._robots_for(url).crawl_delay(self.user_agent)
        return max(self.delay, float(delay or 0))

    # -- requests -------------------------------------------------------------

    def _wait(self, delay):
        if self._last_request is not None:
            remaining = delay - (self.clock() - self._last_request)
            if remaining > 0:
                self.sleep(remaining)

    def _raw_get(self, url, headers=None, count=True, delay=None):
        if count:
            if self.requests_made >= self.max_requests:
                raise RequestLimitReached(f"limit of {self.max_requests} requests reached")
            self.requests_made += 1
        self._wait(self.delay if delay is None else delay)
        try:
            response = self.session.get(url, headers=headers or {}, timeout=self.timeout)
        finally:
            self._last_request = self.clock()
        return response

    def get(self, url, conditional=True):
        """
        Fetch a URL politely. Returns the response, or None when the page has not
        changed since the last run (HTTP 304).
        """
        if not self.allowed(url):
            raise DisallowedByRobots(url)
        headers = {}
        cached = self.cache.get(url) if conditional else None
        if cached:
            if cached.get("etag"):
                headers["If-None-Match"] = cached["etag"]
            if cached.get("last_modified"):
                headers["If-Modified-Since"] = cached["last_modified"]
        response = self._raw_get(url, headers=headers, delay=self.crawl_delay(url))
        if response.status_code == 304:
            return None
        if response.status_code in (401, 403, 429):
            raise SourceBlocked(f"HTTP {response.status_code} from {url}")
        response.raise_for_status()
        sample = response.text[:5000].lower()
        if any(marker in sample for marker in BLOCK_MARKERS) and "<form" in sample:
            raise SourceBlocked(f"login or CAPTCHA page at {url}")
        validators = {k: v for k, v in (("etag", response.headers.get("ETag")),
                                        ("last_modified", response.headers.get("Last-Modified"))) if v}
        if validators:
            self.cache[url] = validators
        return response
