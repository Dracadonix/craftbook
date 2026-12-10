"""
DROPS Design (garnstudio.com): free knitting and crochet patterns.

DROPS's copyright note on every pattern says: "You can share DROPS patterns
online, using the pattern original picture, materials, name and number. But
you are NOT ALLOWED to reproduce the complete pattern digitally in any way."
So we keep exactly that: name, number, picture link, materials (yarn,
needles/hooks, sizes), DROPS's own one-line description and categories,
plus the link. The instructions are never stored.

1. Walk the "all free patterns" listing pages to find pattern ids.
2. Visit up to `max_detail_pages` pattern pages per run, new ones first.
"""
import re
from urllib.parse import parse_qs, urljoin, urlsplit

from bs4 import BeautifulSoup

from ..items import make_id, canonicalize_url, make_item
from .base import BaseSource, StopSource, register

BASE = "https://www.garnstudio.com"
# Section headings inside the materials block, and where each line goes.
SECTIONS = {
    "SIZES": "sizes", "YARN": "materials", "ACCESSORIES": "materials", "NOTIONS": "materials",
    "NEEDLES": "tools", "CROCHET HOOK": "tools", "CROCHET HOOKS": "tools", "NEEDLES AND HOOK": "tools",
    "NEEDLES AND CROCHET HOOK": "tools", "HOOK": "tools",
}
# Anything at or after these headings is part of the instructions: stop reading.
STOP = re.compile(r"(TENSION|GAUGE|PATTERN|TIP|EXPLANATION|INSTRUCTIONS|DIAGRAM)\b", re.I)


def pattern_url(pattern_id, cid):
    return f"{BASE}/pattern.php?id={pattern_id}&cid={cid}"


def parse_listing(html_text):
    """Return [(pattern_id, 'DROPS 270-36'), ...] in page order."""
    soup = BeautifulSoup(html_text, "lxml")
    found = {}
    for link in soup.select('a[href*="pattern.php"]'):
        query = parse_qs(urlsplit(link["href"]).query)
        pattern_id = (query.get("id") or [""])[0]
        if not pattern_id.isdigit() or pattern_id in found:
            continue
        img = link.find("img", alt=True)
        number = None
        if img:
            match = re.search(r"DROPS\s+[\w-]+", img["alt"])
            number = match.group(0) if match else None
        found[pattern_id] = number
    return list(found.items())


def _material_lines(block):
    for br in block.find_all("br"):
        br.replace_with("\n")
    text = block.get_text("")
    return [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]


def parse_pattern(html_text):
    """Metadata from one pattern page. Never returns instruction text."""
    soup = BeautifulSoup(html_text, "lxml")

    def meta(prop):
        tag = soup.find("meta", attrs={"property": prop}) or soup.find("meta", attrs={"name": prop})
        return tag.get("content") if tag else None

    title_tag = soup.find("h1")
    title = title_tag.get_text(" ", strip=True) if title_tag else None
    og_title = meta("og:title") or ""
    number = re.search(r"DROPS\s+[\w-]+", og_title)
    crumbs = [li.get_text(" ", strip=True) for li in soup.select("ol.breadcrumb li")]
    categories = [c for c in crumbs[1:] if c and c not in ("DROPS",) and not c.isdigit()]
    keywords = [a.get_text(" ", strip=True) for a in soup.select(".selected-filters a")]

    out = {"sizes": [], "materials": [], "tools": []}
    yarn_group = None
    block = soup.select_one("#material_text")
    if block:
        current = None
        for line in _material_lines(block):
            if not line or set(line) <= {"-"}:
                continue
            group = re.match(r"Yarn group\s+(.+)", line, re.I)
            if group:
                yarn_group = group.group(1)
                continue
            heading = re.match(r"^([A-Z][A-Z &/]+):\s*(.*)$", line)
            if heading and (heading.group(1).strip() in SECTIONS or STOP.search(heading.group(1))):
                name = heading.group(1).strip()
                if STOP.search(name) and name not in SECTIONS:
                    break
                current = SECTIONS.get(name)
                if current and heading.group(2):
                    out[current].append(heading.group(2))
                continue
            if STOP.match(line):
                break
            if current:
                out[current].append(line)

    description = meta("og:description") or meta("description")
    lowered = (description or "").lower()
    craft = None
    positions = {name: lowered.find(word) for name, word in (("Crochet", "crochet"), ("Knitting", "knit"))
                 if lowered.find(word) >= 0}
    if positions:
        craft = min(positions, key=positions.get)
    tags = ([craft] if craft else []) + categories + keywords
    if yarn_group:
        tags.append(f"Yarn group {yarn_group}")
    sizes = " ".join(out["sizes"]).strip() or None
    return {
        "title": title,
        "number": number.group(0) if number else None,
        "description": description,
        "image_url": meta("og:image"),
        "materials": out["materials"],
        "tools": out["tools"],
        "sizes": sizes,
        "tags": tags,
    }


@register
class DropsPatterns(BaseSource):
    parser_key = "drops_patterns"

    def collect(self):
        cid = self.settings.get("cid", 19)
        try:
            listing = self.list_patterns()
        except StopSource:
            return []
        known = set(self.existing)

        def priority(pattern_id):
            item_id = make_id(canonicalize_url(pattern_url(pattern_id, cid)))
            old = self.existing.get(item_id, {})
            return (item_id in known, old.get("last_checked") or "")

        order = sorted((pid for pid, _ in listing), key=priority)
        items = []
        try:
            for pattern_id in order[: int(self.settings.get("max_detail_pages", 300))]:
                url = pattern_url(pattern_id, cid)
                response = self.fetch(url)
                if not response:
                    continue
                try:
                    details = parse_pattern(response.text)
                except Exception as exc:  # unexpected layout on one page
                    self.error(url, f"could not read page: {exc}")
                    continue
                if not details["title"]:
                    self.error(url, "no pattern name on page")
                    continue
                tags = details["tags"] + ([details["number"]] if details["number"] else [])
                items.append(make_item(
                    self.config, title=details["title"], url=url,
                    description=details["description"],
                    creator={"name": "DROPS Design", "url": BASE},
                    project_type=self.settings.get("project_type"),
                    materials=details["materials"], tools=details["tools"],
                    servings=None, estimated_time=None,
                    tags=tags + ([f"Sizes: {details['sizes']}"] if details["sizes"] else []),
                    image_url=details["image_url"],
                ))
        except StopSource:
            pass
        return items

    def list_patterns(self):
        """Pattern ids from the listing pages, stopping at the first page with nothing new."""
        seen, ordered = set(), []
        limit = int(self.settings.get("max_listing_pages", 200))
        for page in range(1, limit + 1):
            url = urljoin(BASE, self.settings.get("listing_path", "/search.php?action=browse&lang=en")) + f"&page={page}"
            response = self.fetch(url, conditional=False)
            if not response:
                break
            new = [(pid, num) for pid, num in parse_listing(response.text) if pid not in seen]
            if not new:
                break
            for pid, num in new:
                seen.add(pid)
                ordered.append((pid, num))
        return ordered
