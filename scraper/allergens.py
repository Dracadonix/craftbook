"""
Flags common allergens in cooking and baking entries, using the keyword
lists in data/allergens.json. This is word matching, so it is a helper,
not a promise: the site always tells people to check the original recipe.

For each entry it returns:
  {"checked": bool,            # True only when there is an ingredient list
   "found": [keys],            # an ingredient clearly contains it
   "may": {key: "word"},       # often hidden or cross-contaminated (oats, stock cubes...)
   "labelled_free": [keys]}    # the source files it under e.g. "Gluten-free recipes"
"""
import json
import re
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_allergens(data_dir=DATA_DIR):
    path = Path(data_dir) / "allergens.json"
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)["allergens"]


def _words(phrases):
    phrases = sorted(phrases or [], key=len, reverse=True)
    if not phrases:
        return None
    return re.compile(r"(?<![\w])(?:" + "|".join(re.escape(p.lower()) for p in phrases) + r")(?![\w])")


class AllergenMatcher:
    def __init__(self, allergens=None):
        self.allergens = load_allergens() if allergens is None else allergens
        self.rules = []
        for a in self.allergens:
            ignore = [re.compile(p, re.IGNORECASE) for p in a.get("ignore_patterns", [])]
            self.rules.append((a["key"], _words(a["keywords"]), _words(a.get("may")), _words(a.get("ignore")),
                               ignore, {t.lower() for t in a.get("free_tags", [])}))

    def _clean(self, text, ignore_words, ignore_patterns):
        for pattern in ignore_patterns:
            text = pattern.sub(" ", text)
        return ignore_words.sub(" ", text) if ignore_words else text

    def find(self, text):
        """Keys of allergens whose 'contains' keywords appear in text."""
        return self.scan(text)[0]

    def scan(self, text):
        text = (text or "").lower()
        found, may = [], {}
        for key, keywords, may_words, ignore_words, ignore_patterns, _ in self.rules:
            cleaned = self._clean(text, ignore_words, ignore_patterns)
            if keywords and keywords.search(cleaned):
                found.append(key)
            elif may_words:
                hit = may_words.search(cleaned)
                if hit:
                    may[key] = hit.group(0)
        return found, may

    def match(self, item):
        ingredients = item.get("materials") or []
        tags = [t.lower() for t in item.get("tags") or []]
        using = [t[len("recipes using"):] for t in tags if t.startswith("recipes using")]
        found, may = self.scan(" \n ".join(ingredients + using + [item.get("title") or ""]))
        labelled = [key for key, *_, free_tags in self.rules if free_tags & set(tags) and key not in found]
        return {"checked": bool(ingredients), "found": found, "may": may, "labelled_free": labelled}
