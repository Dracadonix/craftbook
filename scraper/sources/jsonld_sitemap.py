"""
A general-purpose parser for sites that publish a sitemap and put Schema.org
(JSON-LD) data on their project pages. It only visits URLs that are listed in
the configured sitemap AND match the configured `url_pattern`, so it can never
wander off into the rest of the web.
"""
import gzip
import re

from bs4 import BeautifulSoup

from .. import jsonld
from ..items import make_item
from .base import BaseSource, StopSource, register


def parse_sitemap(content):
    """Return (page_urls, child_sitemap_urls) from sitemap XML (plain or gzipped bytes)."""
    if content[:2] == b"\x1f\x8b":
        content = gzip.decompress(content)
    soup = BeautifulSoup(content, "xml")
    pages = [loc.get_text(strip=True) for loc in soup.select("url > loc")]
    children = [loc.get_text(strip=True) for loc in soup.select("sitemap > loc")]
    return pages, children


@register
class JsonLdSitemap(BaseSource):
    parser_key = "jsonld_sitemap"

    def collect(self):
        pattern = re.compile(self.settings["url_pattern"])
        max_pages = int(self.settings.get("max_pages", 50))
        try:
            urls = self.discover(pattern, max_sitemaps=int(self.settings.get("max_sitemaps", 10)))
        except StopSource:
            return []
        # Visit pages we have never saved first.
        urls.sort(key=lambda u: any(old["url"] == u for old in self.existing.values()))
        items = []
        try:
            for url in urls[:max_pages]:
                response = self.fetch(url)
                if not response:
                    continue
                item = self.parse_page(url, response.text)
                if item:
                    items.append(item)
        except StopSource:
            pass
        return items

    def discover(self, pattern, max_sitemaps):
        queue, seen, found = [self.settings["sitemap_url"]], set(), []
        while queue and len(seen) < max_sitemaps:
            sitemap = queue.pop(0)
            if sitemap in seen:
                continue
            seen.add(sitemap)
            response = self.fetch(sitemap, conditional=False)
            if not response:
                continue
            pages, children = parse_sitemap(response.content)
            found.extend(u for u in pages if pattern.search(u))
            queue.extend(children)
        return list(dict.fromkeys(found))

    def parse_page(self, url, html_text):
        obj = jsonld.best_project(jsonld.find_objects(html_text))
        if obj is None:
            self.error(url, "no Schema.org project data on page (a site-specific parser may be needed)")
            return None
        fields = jsonld.fields_from_object(obj)
        title = fields.pop("title")
        fields.pop("url")  # always link to the page we actually read
        if not title:
            self.error(url, "Schema.org data has no name")
            return None
        fields["project_type"] = fields.get("project_type") or self.settings.get("project_type")
        return make_item(self.config, title=title, url=url, **fields)
