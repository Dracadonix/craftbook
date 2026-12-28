"""
Builds the files the website reads (docs/data/) from the saved data (data/).

The website only ever reads these generated files; it never contacts any other site.
catalog.json is Craftbook; fixitbook.json is Fixitbook (car and motorcycle repair).
"""
import re
from pathlib import Path

from .allergens import AllergenMatcher, load_allergens
from .classify import is_excluded
from .eras import EraMatcher, load_eras
from .cuisine import CuisineMatcher, load_cuisines
from .store import DataStore, read_json, write_json

SITE_DATA_DIR = Path(__file__).resolve().parent.parent / "docs" / "data"

# Fields the website needs. Everything else stays in data/ for later use.
SITE_FIELDS = ["id", "title", "description", "url", "source", "creator", "category", "hobby",
               "project_type", "difficulty", "estimated_time", "servings", "materials", "tools",
               "techniques", "tags", "image_url", "first_seen", "cuisine", "allergens", "era", "nutrition"]
FOOD_CATEGORY = "cooking-and-baking"
SECTIONS = {"craftbook": "catalog.json", "fixitbook": "fixitbook.json"}


def _drop_renamed_copies(items, same_page):
    """Show one entry per page when a source renamed its URL.

    The shown entry keeps the id of the copy seen first, so a visitor's saved
    list (which stores ids) doesn't lose it when the source renames the page
    again, but it takes the title, link and details of the most recently
    checked copy.
    """
    groups = {}
    for item in items:
        pattern = same_page.get(item["source"])
        match = re.search(pattern, item.get("url") or "") if pattern else None
        if match:
            groups.setdefault((item["source"], match.group(1)), []).append(item)
    drop = set()
    for copies in groups.values():
        if len(copies) < 2:
            continue
        oldest = min(copies, key=lambda i: (i.get("first_seen") or "", i["id"]))
        newest = max(copies, key=lambda i: (i.get("last_checked") or "", i.get("first_seen") or "", i["id"]))
        if newest is not oldest:
            fresh = {k: v for k, v in newest.items() if k not in ("id", "first_seen")}
            oldest.update(fresh)
        drop.update(id(i) for i in copies if i is not oldest)
    return [i for i in items if id(i) not in drop]


def build_site_data(store=None, out_dir=SITE_DATA_DIR):
    store = store or DataStore()
    rejected = store.rejected_ids()
    sources = {s["key"]: {"name": s["name"], "homepage": s.get("homepage"), "license": s.get("license")}
               for s in store.sources_config()["sources"]}
    # Entries from a source that was removed from data/sources.json are kept in data/ but not shown.
    items = [i for i in store.all_items() if i["id"] not in rejected and i["source"] in sources]
    # Entries matching a source's "exclude_patterns" stay in data/ but are not shown on the site.
    exclude = {s["key"]: s.get("settings", {}).get("exclude_patterns") for s in store.sources_config()["sources"]}
    items = [i for i in items if not is_excluded(i, exclude.get(i["source"]))]
    # A source can relabel all its entries' type (e.g. Adafruit's build guides are "projects",
    # so the site's "Guides" section is kept for learning guides).
    force_type = {s["key"]: s.get("settings", {}).get("force_project_type") for s in store.sources_config()["sources"]}
    for item in items:
        if force_type.get(item["source"]):
            item["project_type"] = force_type[item["source"]]
    # A source can say how to spot the same page under two addresses, e.g. iFixit
    # renames a guide's URL but keeps its number: "same_page_pattern" is a regex
    # whose first group is that stable key. Only the most recently checked copy is shown.
    same_page = {s["key"]: s.get("settings", {}).get("same_page_pattern") for s in store.sources_config()["sources"]}
    items = _drop_renamed_copies(items, same_page)
    items.sort(key=lambda i: (i.get("first_seen") or "", i["title"].lower()), reverse=True)
    categories = read_json(store.dir / "categories.json", {"categories": []})["categories"]
    regions = load_cuisines(store.dir)
    matcher = CuisineMatcher(regions)
    allergens = load_allergens(store.dir)
    allergen_matcher = AllergenMatcher(allergens)
    settings = {s["key"]: s.get("settings", {}) for s in store.sources_config()["sources"]}
    themes = load_eras(store.dir)
    era_matcher = EraMatcher(themes)
    for item in items:
        st = settings.get(item["source"], {})
        item["era"] = era_matcher.match(item, bool(st.get("dated_by_publication")), st.get("modern_since"))
    for item in items:
        food = item.get("category") == FOOD_CATEGORY
        item["cuisine"] = matcher.match(item) if food else None
        item["allergens"] = allergen_matcher.match(item) if food and allergens and item.get("project_type") == "recipe" else None
    out_dir = Path(out_dir)
    # Each part of the site gets its own file: Craftbook reads catalog.json, Fixitbook
    # (car and motorcycle repair) reads fixitbook.json. A category's "section" decides.
    section_of = {c["slug"]: c.get("section", "craftbook") for c in categories}
    for section, filename in SECTIONS.items():
        cats = [c for c in categories if c.get("section", "craftbook") == section]
        part = [i for i in items if section_of.get(i.get("category"), "craftbook") == section]
        food = section == "craftbook"
        write_json(out_dir / filename, {
            "count": len(part),
            "sources": sources,
            "categories": cats,
            "allergens": [{"key": a["key"], "name": a["name"]} for a in allergens] if food else [],
            "eras": [{"key": t["key"], "name": t["name"]} for t in themes],
        "cuisines": [{"name": r["name"], "cuisines": [c["name"] for c in r["cuisines"]]} for r in regions] if food else [],
            "items": [{k: item.get(k) for k in SITE_FIELDS} for item in part],
        })
    return len(items)
