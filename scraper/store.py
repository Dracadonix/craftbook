"""
Reading and writing the data files in data/.

data/projects/<source>.json   every entry ever found from that source
data/runs.json                a log of recent runs (counts, errors, duplicates)
data/http-cache.json          ETag/Last-Modified values, so unchanged pages are skipped
data/rejected.json            ids you never want again
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
MAX_RUNS_KEPT = 50


def now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def read_json(path, default):
    path = Path(path)
    if not path.exists():
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1, sort_keys=False)
        fh.write("\n")


class DataStore:
    def __init__(self, data_dir=DATA_DIR):
        self.dir = Path(data_dir)

    # -- config ---------------------------------------------------------------

    def sources_config(self):
        return read_json(self.dir / "sources.json", {"sources": []})

    def rejected_ids(self):
        return set(read_json(self.dir / "rejected.json", {"rejected": {}}).get("rejected", {}))

    # -- entries --------------------------------------------------------------

    def project_path(self, source_key):
        return self.dir / "projects" / f"{source_key}.json"

    def load_items(self, source_key):
        data = read_json(self.project_path(source_key), {"items": []})
        return {item["id"]: item for item in data.get("items", [])}

    def save_items(self, source, items_by_id):
        items = sorted(items_by_id.values(), key=lambda i: (i["title"].lower(), i["id"]))
        write_json(self.project_path(source["key"]), {
            "source": source["key"],
            "source_name": source["name"],
            "homepage": source.get("homepage"),
            "license": source.get("license"),
            "count": len(items),
            "items": items,
        })

    def all_items(self):
        items = []
        for path in sorted((self.dir / "projects").glob("*.json")):
            items.extend(read_json(path, {"items": []}).get("items", []))
        return items

    # -- http cache and run log ------------------------------------------------

    def http_cache(self):
        return read_json(self.dir / "http-cache.json", {})

    def save_http_cache(self, cache):
        write_json(self.dir / "http-cache.json", dict(sorted(cache.items())))

    def append_run(self, run):
        log = read_json(self.dir / "runs.json", {"runs": []})
        log["runs"] = ([run] + log.get("runs", []))[:MAX_RUNS_KEPT]
        write_json(self.dir / "runs.json", log)


def _union(first, second):
    seen, out = set(), []
    for tag in list(first) + list(second):
        key = tag.lower() if isinstance(tag, str) else tag
        if key not in seen:
            seen.add(key)
            out.append(tag)
    return out


def merge(existing, found, rejected, timestamp):
    """
    Combine newly found entries into the saved ones.

    - New ids are added with first_seen = now.
    - Known ids are updated, but a blank new value never wipes out a saved one.
    - Rejected ids are skipped.
    - Nothing is ever deleted here; removing entries is a human decision.
    Returns (merged, counts).
    """
    merged = dict(existing)
    counts = {"new": 0, "updated": 0, "unchanged": 0, "rejected": 0}
    for item in found:
        if item["id"] in rejected:
            counts["rejected"] += 1
            continue
        old = merged.get(item["id"])
        if old is None:
            item["first_seen"] = timestamp
            item["last_checked"] = timestamp
            merged[item["id"]] = item
            counts["new"] += 1
            continue
        combined = dict(old)
        for key, value in item.items():
            if key in ("first_seen", "last_checked"):
                continue
            if key == "tags" and isinstance(value, list):
                # Tags come from several places (category listings, the page
                # itself) and a run may not see all of them, e.g. an unchanged
                # page isn't re-read. Keep every tag ever found.
                combined[key] = _union(old.get("tags") or [], value)
            elif value not in (None, "", [], {}) and not (key == "creator" and not value.get("name")):
                combined[key] = value
        combined["last_checked"] = timestamp
        changed = {k: v for k, v in combined.items() if k != "last_checked"} != \
                  {k: v for k, v in old.items() if k != "last_checked"}
        counts["updated" if changed else "unchanged"] += 1
        merged[item["id"]] = combined
    return merged, counts


def _title_key(title):
    return re.sub(r"[^a-z0-9]+", " ", (title or "").lower()).strip()


def find_duplicates(items):
    """
    Entries with different URLs but the same title and creator are probably
    the same project. They are reported (not removed) so a person can decide.
    """
    groups = {}
    for item in items:
        key = (_title_key(item["title"]), ((item.get("creator") or {}).get("name") or "").lower())
        groups.setdefault(key, []).append(item["id"])
    return [ids for ids in groups.values() if len(ids) > 1]
