"""
Builds the files the website reads (docs/data/) from the saved data (data/).

The website only ever reads these generated files; it never contacts any other site.
"""
from pathlib import Path

from .store import DataStore, read_json, write_json

SITE_DATA_DIR = Path(__file__).resolve().parent.parent / "docs" / "data"

# Fields the website needs. Everything else stays in data/ for later use.
SITE_FIELDS = ["id", "title", "description", "url", "source", "creator", "category", "hobby",
               "project_type", "difficulty", "estimated_time", "servings", "materials", "tools",
               "techniques", "tags", "image_url", "first_seen"]


def build_site_data(store=None, out_dir=SITE_DATA_DIR):
    store = store or DataStore()
    rejected = store.rejected_ids()
    sources = {s["key"]: {"name": s["name"], "homepage": s.get("homepage"), "license": s.get("license")}
               for s in store.sources_config()["sources"]}
    # Entries from a source that was removed from data/sources.json are kept in data/ but not shown.
    items = [i for i in store.all_items() if i["id"] not in rejected and i["source"] in sources]
    items.sort(key=lambda i: (i.get("first_seen") or "", i["title"].lower()), reverse=True)
    categories = read_json(store.dir / "categories.json", {"categories": []})["categories"]
    out_dir = Path(out_dir)
    write_json(out_dir / "catalog.json", {
        "count": len(items),
        "sources": sources,
        "categories": categories,
        "items": [{k: item.get(k) for k in SITE_FIELDS} for item in items],
    })
    return len(items)
