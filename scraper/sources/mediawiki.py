"""
Wiki sites built on MediaWiki (such as Wikibooks), read through their normal
public /wiki/ pages.

1. Walk the configured category pages (and their sub-categories) to list the
   pages in them. Sub-category names become tags.
2. Visit up to `max_detail_pages` of those pages per run, newest-to-us first,
   and read the summary paragraph, the recipe summary box (servings, time,
   difficulty), the ingredient and equipment lists, and the page categories.
   The method/procedure section is never stored.
"""
import re
from collections import deque
from urllib.parse import parse_qsl, quote, unquote, urlencode, urljoin, urlsplit

from bs4 import BeautifulSoup

from ..items import DESCRIPTION_LIMIT, clean_list, clean_text, make_item
from .base import BaseSource, StopSource, register

SECTION_MATERIALS = re.compile(r"^ingredients?\b", re.I)
SECTION_TOOLS = re.compile(r"^(equipment|tools|utensils)\b", re.I)
SKIP_CATEGORY = re.compile(r"(pages|stubs|needing|articles|wikibooks|book:|templates?|hidden)", re.I)


def _title_from_href(href):
    return unquote(urlsplit(href).path.split("/wiki/", 1)[-1]).replace("_", " ")


def wiki_path_url(base_url, href):
    """
    MediaWiki links "next page" to /w/index.php?title=..., a path many wikis block
    in robots.txt. The same page is also served at /wiki/<title>?pagefrom=...,
    so use that form instead.
    """
    parts = urlsplit(urljoin(base_url, href))
    if parts.path.endswith("/index.php"):
        params = dict(parse_qsl(parts.query))
        title = params.pop("title", None)
        if title:
            query = urlencode(sorted(params.items()))
            return urljoin(base_url, "/wiki/" + quote(title.replace(" ", "_"), safe=":/")) + (f"?{query}" if query else "")
    return urljoin(base_url, href.split("#", 1)[0])


def parse_category_page(html_text, base_url, title_prefix):
    """Return (page_titles_and_urls, subcategory_urls, next_page_url) for one category page."""
    soup = BeautifulSoup(html_text, "lxml")
    pages, subcats, next_url = [], [], None
    block = soup.select_one("#mw-pages")
    if block:
        for link in block.select(".mw-category a[href], .mw-content-ltr li a[href]"):
            title = _title_from_href(link["href"])
            if link["href"].startswith("/wiki/") and title.startswith(title_prefix):
                pages.append((title, urljoin(base_url, link["href"])))
        for link in block.find_all("a", href=True):
            if link.get_text(strip=True).lower() == "next page":
                next_url = wiki_path_url(base_url, link["href"])
                break
    sub_block = soup.select_one("#mw-subcategories")
    if sub_block:
        for link in sub_block.select("a[href^='/wiki/Category:']"):
            subcats.append(urljoin(base_url, link["href"]))
    # keep order but drop repeats
    seen = set()
    pages = [p for p in pages if not (p[1] in seen or seen.add(p[1]))]
    return pages, list(dict.fromkeys(subcats)), next_url


def _section_items(soup, pattern):
    """List items under the first heading whose text matches `pattern`."""
    for heading in soup.select(".mw-parser-output h2, .mw-parser-output h3"):
        text = heading.get_text(" ", strip=True).replace("[edit]", "").strip()
        if not pattern.search(text):
            continue
        level = heading.name
        start = heading.parent if "mw-heading" in (heading.parent.get("class") or []) else heading
        out = []
        for sibling in start.find_next_siblings():
            if sibling.name in ("h2", level) or sibling.find(["h2", level]) is not None:
                break  # reached the next section
            lists = [sibling] if sibling.name in ("ul", "ol") else sibling.find_all(["ul", "ol"])
            for lst in lists:
                if lst.find_parent(["ul", "ol"]) is not None and lst is not sibling:
                    continue  # nested lists are read through their parent
                out.extend(li.get_text(" ", strip=True) for li in lst.find_all("li"))
        return out
    return []


def _summary_box(soup):
    """Read label/value rows from the recipe summary table, if there is one."""
    for table in soup.select(".mw-parser-output table"):
        rows = {}
        for row in table.find_all("tr"):
            cells = row.find_all(["th", "td"])
            if len(cells) < 2:
                continue
            label = cells[0].get_text(" ", strip=True).rstrip(":").lower()
            value_cell = cells[1]
            value = value_cell.get_text(" ", strip=True)
            if not value:
                img = value_cell.find("img")
                value = (img.get("alt") or img.get("title") or "") if img else ""
            rows[label] = value
        if {"servings", "time", "difficulty"} & set(rows):
            return rows
    return {}


def _difficulty(value):
    match = re.search(r"(\d)\s*(?:/\s*5|out of 5)?", value or "")
    return f"{match.group(1)}/5" if match else (value or None)


def parse_detail_page(html_text):
    """Pull the useful metadata out of one wiki page."""
    soup = BeautifulSoup(html_text, "lxml")
    content = soup.select_one(".mw-parser-output") or soup
    description = ""
    for para in content.find_all("p", recursive=True):
        if para.find_parent("table"):
            continue
        text = para.get_text(" ", strip=True)
        if text.count(" | ") >= 2:
            continue  # the "Cookbook | Recipes | Ingredients | ..." menu bar, not a summary
        if len(text) > 40:
            description = text
            break
    box = _summary_box(soup)
    categories = [a.get_text(strip=True) for a in soup.select("#catlinks #mw-normal-catlinks li a")]
    categories = [c for c in categories if not SKIP_CATEGORY.search(c)]
    heading = soup.select_one("#firstHeading")
    image = soup.select_one(".mw-parser-output img[src]")
    return {
        "title": heading.get_text(" ", strip=True) if heading else None,
        "description": re.sub(r"\[\d+\]", "", description),
        "servings": box.get("servings"),
        "estimated_time": box.get("time"),
        "difficulty": _difficulty(box.get("difficulty")),
        "box_category": box.get("category"),
        "materials": _section_items(soup, SECTION_MATERIALS),
        "tools": _section_items(soup, SECTION_TOOLS),
        "tags": categories,
        "image_url": urljoin("https:", image["src"]) if image and "upload.wikimedia.org" in image["src"] else None,
    }


@register
class MediaWikiCategory(BaseSource):
    parser_key = "mediawiki_category"

    def collect(self):
        base = self.settings["base_url"]
        prefix = self.settings.get("title_prefix", "")
        try:
            listing = self.list_pages(base, prefix)
        except StopSource:
            return []
        items = {}
        separator = self.settings.get("subpage_separator")  # e.g. ": " shows "Book/Chapter" as "Book: Chapter"
        for title, url, tags in listing:
            shown = title.removeprefix(prefix)
            if separator:
                shown = shown.replace("/", separator)
            item = make_item(
                self.config, title=shown, url=url,
                creator=self.settings.get("creator"), project_type=self.settings.get("project_type"),
                tags=tags,
            )
            items[item["id"]] = item
        try:
            self.add_details(items)
        except StopSource:
            pass  # keep everything listed and detailed so far
        return list(items.values())

    def list_pages(self, base, prefix):
        """Breadth-first walk of the category tree, within the page limit."""
        limit = int(self.settings.get("max_listing_pages", 20))
        queue = deque((urljoin(base, path), None) for path in self.settings.get("category_pages", []))
        visited, found = set(), {}
        while queue and len(visited) < limit:
            url, tag = queue.popleft()
            if url in visited:
                continue
            visited.add(url)
            response = self.fetch(url, conditional=False)
            if not response:
                continue
            pages, subcats, next_url = parse_category_page(response.text, base, prefix)
            for title, page_url in pages:
                entry = found.setdefault(page_url, (title, page_url, []))
                if tag and tag not in entry[2]:
                    entry[2].append(tag)
            if next_url:
                queue.appendleft((next_url, tag))
            for sub in subcats:
                queue.append((sub, _title_from_href(sub).removeprefix("Category:")))
        if queue:
            self.error(None, f"stopped listing after {limit} category pages; {len(queue)} not visited this run")
        return list(found.values())

    def add_details(self, items):
        """Visit detail pages: never-visited first, then the longest-unchecked."""
        limit = int(self.settings.get("max_detail_pages", 100))
        detailed = {i for i, old in self.existing.items() if old.get("description")}

        # Recipes in these categories are read first (e.g. gluten-free and vegan, so their
        # ingredient lists can be checked for allergens).
        wanted = {t.lower() for t in self.settings.get("priority_tags", [])}

        def priority(item_id):
            old = self.existing.get(item_id, {})
            tags = {t.lower() for t in items[item_id].get("tags", [])}
            return (item_id in detailed, not (tags & wanted), old.get("last_checked") or "")

        for item_id in sorted(items, key=priority)[:limit]:
            item = items[item_id]
            response = self.fetch(item["url"])
            if response is False:
                continue
            if response is None:
                continue  # unchanged since the last run; keep saved details
            try:
                details = parse_detail_page(response.text)
            except Exception as exc:  # a page with an unexpected layout shouldn't stop the run
                self.error(item["url"], f"could not read page: {exc}")
                continue
            for key in ("description", "servings", "estimated_time", "difficulty", "image_url"):
                if details.get(key):
                    item[key] = details[key]
            for key in ("materials", "tools"):
                if details.get(key):
                    item[key] = clean_list(details[key])
            extra = [t for t in details["tags"] + [details.get("box_category")] if t]
            item["tags"] = clean_list(item["tags"] + extra)
            item["description"] = clean_text(item["description"], limit=DESCRIPTION_LIMIT)
