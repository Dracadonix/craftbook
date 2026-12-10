"""
Runs enabled sources one after another and saves what they find.
"""
import time

from .classify import classify, is_excluded, load_categories
from .fetch import PoliteFetcher
from .sources import REGISTRY
from .store import DataStore, find_duplicates, merge, now_iso


def run_sources(store=None, only=None, session=None, sleep=time.sleep, log=print):
    """
    Run every enabled source (or just the one named `only`).
    Returns the run record that is also saved to data/runs.json.
    """
    store = store or DataStore()
    config = store.sources_config()
    user_agent = config["user_agent"]
    rejected = store.rejected_ids()
    hobby_to_category = load_categories(store.dir)
    http_cache = store.http_cache()
    started = now_iso()
    run = {"started": started, "finished": None, "sources": []}

    for source in config["sources"]:
        if only and source["key"] != only:
            continue
        if not source.get("enabled"):
            if only:
                log(f"{source['key']}: disabled in data/sources.json, not contacted.")
            continue
        parser_class = REGISTRY.get(source["parser"])
        record = {"source": source["key"], "requests": 0, "found": 0, "new": 0, "updated": 0,
                  "unchanged": 0, "rejected": 0, "total_saved": 0, "stopped": None, "errors": []}
        run["sources"].append(record)
        if parser_class is None:
            record["errors"].append({"url": None, "error": f"unknown parser '{source['parser']}'"})
            continue

        fetcher = PoliteFetcher(user_agent, source.get("delay_seconds", 5), source.get("max_requests_per_run", 100),
                                http_cache=http_cache, session=session, sleep=sleep)
        existing = store.load_items(source["key"])
        parser = parser_class(source, fetcher, existing)
        log(f"{source['key']}: starting ({len(existing)} saved entries)")
        try:
            found = parser.collect()
        except Exception as exc:  # a bug in one parser must not lose the other sources
            found = []
            parser.error(None, f"parser crashed: {exc!r}")

        allowed = set(source.get("settings", {}).get("allowed_hobbies") or []) or None
        default_hobby = source.get("settings", {}).get("default_hobby")
        for item in found:
            classify(item, default_hobby, allowed, hobby_to_category)
        # Kinds of project this source should never add (see "exclude_patterns" in data/sources.json).
        exclude = source.get("settings", {}).get("exclude_patterns")
        kept = [item for item in found if not is_excluded(item, exclude)]
        record["excluded"] = len(found) - len(kept)
        found = kept

        merged, counts = merge(existing, found, rejected, now_iso())
        store.save_items(source, merged)
        record.update(counts)
        record.update({"requests": fetcher.requests_made, "found": len(found), "total_saved": len(merged),
                       "stopped": parser.stopped, "errors": parser.errors[:100],
                       "error_count": len(parser.errors)})
        log(f"{source['key']}: {len(found)} found, {counts['new']} new, {counts['updated']} updated, "
            f"{len(parser.errors)} errors, {fetcher.requests_made} requests"
            + (f", stopped early: {parser.stopped}" if parser.stopped else ""))

    store.save_http_cache(http_cache)
    run["duplicates"] = find_duplicates(store.all_items())[:200]
    run["finished"] = now_iso()
    store.append_run(run)
    return run
