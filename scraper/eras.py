"""
Era labels for the site: the decade an entry was published in, plus themes
such as "Great Depression (1929-1939)", using data/eras.json.

Only real publication years are used for decades and year-based themes
(sources with settings.dated_by_publication). Entries without a trustworthy
year only get a theme when their title or subjects name it, so nothing is
guessed.
"""
import json
import re
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_eras(data_dir=DATA_DIR):
    path = Path(data_dir) / "eras.json"
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)["themes"]


MODERN = "Modern (2000s to today)"


def decade_label(year):
    """1932 -> '1930s'. Before 1800, whole centuries: 1765 -> '1700s'. 1800-1809 -> '1800–1809'
    (so it isn't mistaken for the whole 19th century)."""
    if year < 1800:
        return f"{year // 100 * 100}s"
    if year < 1810:
        return "1800–1809"
    return f"{year // 10 * 10}s"


def _words(words):
    words = sorted(words or [], key=len, reverse=True)
    return re.compile(r"(?<![\w])(?:" + "|".join(re.escape(w.lower()) for w in words) + r")(?![\w])") if words else None


class EraMatcher:
    def __init__(self, themes=None):
        self.themes = load_eras() if themes is None else themes
        self.rules = []
        for theme in self.themes:
            self.rules.append((theme, _words(theme.get("keywords")), _words(theme.get("year_keywords"))))

    def match(self, item, dated, modern_since=None):
        year = None
        if dated:
            text_year = str(item.get("published") or "")[:4]
            if text_year.isdigit():
                year = int(text_year)
        text = " ".join([item.get("title") or ""] + list(item.get("tags") or [])).lower()
        themes = []
        for theme, pattern, year_pattern in self.rules:
            span = theme.get("years")
            if year is not None and span and span[0] <= year <= span[1]:
                themes.append(theme["key"])
                continue
            window = theme.get("keyword_years") or span
            in_window = year is not None and window and window[0] <= year <= window[1]
            if pattern and pattern.search(text) and (year is None or not window or in_window):
                themes.append(theme["key"])
            elif year_pattern and in_window and year_pattern.search(text):
                themes.append(theme["key"])
        decade = decade_label(year) if year else (MODERN if modern_since else None)
        if decade is None and not themes:
            return None
        return {"year": year, "decade": decade, "themes": themes}
