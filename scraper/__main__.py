"""
Command line for the scraper.

    python -m scraper run                 run every enabled source, then rebuild the site data
    python -m scraper run --source KEY    run one source
    python -m scraper build               only rebuild docs/data/ from data/
    python -m scraper status              show what is saved and the last run
"""
import argparse
import sys

from .build import build_site_data
from .run import run_sources
from .store import DataStore, read_json


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m scraper", description="Craftbook metadata scraper")
    sub = parser.add_subparsers(dest="command", required=True)
    run_cmd = sub.add_parser("run", help="collect metadata from enabled sources")
    run_cmd.add_argument("--source", help="run only this source key")
    sub.add_parser("build", help="rebuild the website's data file")
    sub.add_parser("status", help="show saved counts and the last run")
    args = parser.parse_args(argv)

    if args.command == "run":
        run = run_sources(only=args.source)
        total = build_site_data()
        print(f"Site data rebuilt: {total} entries.")
        return 1 if run["sources"] and all(s["found"] == 0 and s["errors"] for s in run["sources"]) else 0
    if args.command == "build":
        print(f"Site data rebuilt: {build_site_data()} entries.")
        return 0
    if args.command == "status":
        store = DataStore()
        for source in store.sources_config()["sources"]:
            count = len(store.load_items(source["key"]))
            state = "enabled" if source.get("enabled") else "disabled"
            print(f"{source['key']:<24} {state:<9} {count} saved")
        runs = read_json(store.dir / "runs.json", {"runs": []})["runs"]
        if runs:
            last = runs[0]
            print(f"\nLast run {last['started']}:")
            for s in last["sources"]:
                print(f"  {s['source']}: {s['new']} new, {s['updated']} updated, "
                      f"{s.get('error_count', len(s['errors']))} errors" + (f", stopped: {s['stopped']}" if s["stopped"] else ""))
            print(f"  possible duplicates: {len(last.get('duplicates', []))}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
