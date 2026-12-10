"""
Flags common allergens in cooking and baking entries, using the keyword
list in data/allergens.json. This is plain word matching, so it is a helper,
not a promise: the site always tells people to check the original recipe.

For each entry it returns {"checked": bool, "found": [allergen keys]}.
"checked" is True only when the entry has an ingredient list, because only
then can "no milk found" mean anything. Allergens named in the title or in
"Recipes using ..." categories are still reported when there is no list.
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
    phrases = sorted(phrases, key=len, reverse=True)
    if not phrases:
        return None
    return re.compile(r"(?<![\w])(?:" + "|".join(re.escape(p.lower()) for p in phrases) + r")(?![\w])")


class AllergenMatcher:
    def __init__(self, allergens=None):
        self.allergens = load_allergens() if allergens is None else allergens
        self.rules = [(a["key"], _words(a["keywords"]), _words(a.get("ignore", []))) for a in self.allergens]

    def find(self, text):
        text = (text or "").lower()
        found = []
        for key, keywords, ignore in self.rules:
            cleaned = ignore.sub(" ", text) if ignore else text
            if keywords and keywords.search(cleaned):
                found.append(key)
        return found

    def match(self, item):
        ingredients = item.get("materials") or []
        using = [t[len("recipes using"):] for t in item.get("tags") or [] if t.lower().startswith("recipes using")]
        text = " \n ".join(ingredients + using + [item.get("title") or ""])
        return {"checked": bool(ingredients), "found": self.find(text)}
