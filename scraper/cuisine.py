"""
Works out where a cooking or baking entry comes from (its cuisine), using the
region -> cuisine list in data/cuisines.json.

The entry's categories/subjects are checked first, then its title. Longer
keywords are tried before shorter ones, so "latin american" wins over
"american" and "south african" over "african". Tags that only name an
ingredient ("Recipes using ...") are ignored.
"""
import json
import re
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_cuisines(data_dir=DATA_DIR):
    path = Path(data_dir) / "cuisines.json"
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)["regions"]


def _patterns(regions):
    rules = []
    for region in regions:
        for cuisine in region["cuisines"]:
            for keyword in cuisine["keywords"]:
                pattern = re.compile(r"(?<![\w])" + re.escape(keyword.lower()) + r"(?![\w])")
                rules.append((len(keyword), pattern, region["name"], cuisine["name"]))
    rules.sort(key=lambda r: -r[0])
    return rules


class CuisineMatcher:
    def __init__(self, regions=None):
        self.regions = load_cuisines() if regions is None else regions
        self.rules = _patterns(self.regions)

    def _search(self, text):
        text = text.lower()
        for _, pattern, region, cuisine in self.rules:
            if pattern.search(text):
                return {"region": region, "name": cuisine}
        return None

    def match(self, item):
        tags = [t for t in item.get("tags") or [] if not t.lower().startswith("recipes using")]
        for tag in tags:
            found = self._search(tag)
            if found:
                return found
        return self._search(item.get("title") or "")
