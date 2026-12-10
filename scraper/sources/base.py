"""
Every source parser is a small class with one job: given a PoliteFetcher,
return a list of catalog entries (see scraper/items.py) and a list of errors.

To add a parser for a new kind of site:
1. Create a file in this folder with a class that subclasses BaseSource.
2. Give it a unique `parser_key` and decorate it with @register.
3. Point a source in data/sources.json at that key.
"""

import requests

from ..fetch import DisallowedByRobots, RequestLimitReached, SourceBlocked

REGISTRY = {}


def register(cls):
    REGISTRY[cls.parser_key] = cls
    return cls


class BaseSource:
    parser_key = None

    def __init__(self, config, fetcher, existing=None):
        self.config = config
        self.settings = config.get("settings", {})
        self.fetcher = fetcher
        self.existing = existing or {}   # entries saved by earlier runs, by id
        self.errors = []
        self.stopped = None              # set when the run for this source had to stop early

    def error(self, url, message):
        self.errors.append({"url": url, "error": str(message)[:300]})

    def fetch(self, url, conditional=True):
        """
        Fetch through the polite fetcher. Returns the response, None if unchanged,
        or False if this URL must be skipped (robots.txt or a network error).
        Raises StopSource when the whole source must stop (blocked, or out of requests).
        """
        try:
            return self.fetcher.get(url, conditional=conditional)
        except DisallowedByRobots:
            self.error(url, "skipped: robots.txt does not allow this page")
            return False
        except (SourceBlocked, RequestLimitReached) as exc:
            self.stopped = str(exc)
            raise StopSource(str(exc)) from exc
        except requests.RequestException as exc:
            self.error(url, exc)
            return False

    def collect(self):
        """Return a list of entries. Record problems with self.error(); don't raise for one bad page."""
        raise NotImplementedError


class StopSource(Exception):
    """Raised inside a parser to end this source's run early, keeping what it found."""
