"""
Guess a hobby for an entry from its title, tags and the source's default.

These are plain keyword rules, checked in order; the first match wins.
Edit KEYWORD_RULES to improve the guesses. Hobby and category names come
from data/categories.json.
"""
import json
import re
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# (hobby slug, keywords). Order matters: more specific hobbies first.
KEYWORD_RULES = [
    ("cake-decorating", ["frosting", "icing", "fondant", "buttercream", "cake decorating", "royal icing"]),
    ("food-preservation", ["pickle", "pickled", "pickling", "preserve", "preserves", "preserving", "canning",
                           "jam", "jelly", "chutney", "fermented", "sauerkraut", "kimchi", "dehydrat", "cured",
                           "confit"]),
    ("breadmaking", ["bread", "sourdough", "loaf", "baguette", "brioche", "focaccia", "bagel", "flatbread",
                     "naan", "pita", "rolls", "challah", "ciabatta", "yeast"]),
    ("baking", ["cake", "cookie", "biscuit", "muffin", "pastry", "pie", "tart", "brownie", "scone",
                "cupcake", "baked", "baking", "dessert", "cheesecake", "pudding", "meringue", "confectionery"]),
    ("cooking", ["cooking", "cookery", "cookbook", "recipe", "cuisine"]),
    ("crochet", ["crochet", "amigurumi"]),
    ("knitting", ["knit", "knitting"]),
    ("cross-stitch", ["cross-stitch", "cross stitch"]),
    ("lacemaking", ["lace", "tatting", "bobbin lace", "netting"]),
    ("embroidery", ["embroider", "needlework", "needlepoint", "crewel", "fancy work"]),
    ("sewing", ["sewing", "sew ", "quilt", "dressmaking", "tailoring", "patchwork", "millinery"]),
    ("weaving", ["weaving", "loom", "spinning", "basketry"]),
]


def load_categories(data_dir=DATA_DIR):
    with open(Path(data_dir) / "categories.json", encoding="utf-8") as fh:
        data = json.load(fh)
    return {hobby["slug"]: category["slug"] for category in data["categories"] for hobby in category["hobbies"]}


def _matches(keyword, text):
    if keyword.endswith(" ") or "-" in keyword or "'" in keyword:
        return keyword.strip() in text
    return re.search(r"\b" + re.escape(keyword), text) is not None


def guess_hobby(text, default, allowed=None):
    """Return the first hobby whose keywords appear in `text`, else `default`."""
    lowered = " " + (text or "").lower() + " "
    for hobby, keywords in KEYWORD_RULES:
        if allowed is not None and hobby not in allowed:
            continue
        if any(_matches(k, lowered) for k in keywords):
            return hobby
    return default


def classify(item, default_hobby, allowed=None, hobby_to_category=None):
    """Fill in item['hobby'] and item['category'] (unless the parser already set them)."""
    hobby_to_category = hobby_to_category or load_categories()
    if not item.get("hobby"):
        text = " ".join([item.get("title") or ""] + item.get("tags", []))
        item["hobby"] = guess_hobby(text, default_hobby, allowed)
    item["category"] = hobby_to_category.get(item["hobby"], item.get("category"))
    return item


def is_excluded(item, patterns):
    """
    True when an entry's title, summary or tags match one of a source's
    `exclude_patterns` (regular expressions, case ignored). Used to leave out
    kinds of project the site doesn't want, e.g. 3D printing.
    """
    if not patterns:
        return False
    text = " ".join([item.get("title") or "", item.get("description") or "", " ".join(item.get("tags") or [])])
    return any(re.search(p, text, re.IGNORECASE) for p in patterns)
