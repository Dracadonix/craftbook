"""
Read Schema.org data that many websites embed for search engines
(<script type="application/ld+json">). This is the first thing we try on any
page, because it is structured, meant for machines, and needs no guessing.
"""
import json
import re

from bs4 import BeautifulSoup

PROJECT_TYPES = {"Recipe": "recipe", "HowTo": "how-to", "CreativeWork": "project",
                 "Article": "article", "BlogPosting": "article", "TechArticle": "guide"}


def _as_list(value):
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _types(obj):
    return [t.split("/")[-1] for t in _as_list(obj.get("@type")) if isinstance(t, str)]


def find_objects(html_text):
    """Every JSON-LD object on the page, with @graph lists flattened."""
    soup = BeautifulSoup(html_text, "lxml")
    found = []
    for tag in soup.find_all("script", type=re.compile(r"application/ld\+json", re.I)):
        try:
            data = json.loads(tag.string or tag.get_text() or "")
        except (json.JSONDecodeError, TypeError):
            continue
        stack = _as_list(data)
        while stack:
            obj = stack.pop(0)
            if isinstance(obj, dict):
                found.append(obj)
                stack.extend(_as_list(obj.get("@graph")))
            elif isinstance(obj, list):
                stack.extend(obj)
    return found


def best_project(objects):
    """Pick the object that describes the project itself (Recipe/HowTo first)."""
    for wanted in PROJECT_TYPES:
        for obj in objects:
            if wanted in _types(obj):
                return obj
    return None


def iso_duration_to_text(value):
    """'PT1H30M' -> '1 h 30 min'. Returns the input unchanged if it isn't ISO 8601."""
    if not isinstance(value, str):
        return None
    match = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:\d+S)?)?", value.strip())
    if not match or not any(match.groups()):
        return value.strip() or None
    days, hours, minutes = (int(g) if g else 0 for g in match.groups())
    hours += days * 24
    parts = ([f"{hours} h"] if hours else []) + ([f"{minutes} min"] if minutes else [])
    return " ".join(parts) or None


def _names(values):
    out = []
    for value in _as_list(values):
        if isinstance(value, dict):
            value = value.get("name") or value.get("text")
        if isinstance(value, str):
            out.append(value)
    return out


def _image(value):
    for entry in _as_list(value):
        if isinstance(entry, str):
            return entry
        if isinstance(entry, dict) and entry.get("url"):
            return entry["url"]
    return None


def _keywords(value):
    out = []
    for entry in _as_list(value):
        if isinstance(entry, str):
            out.extend(part.strip() for part in entry.split(","))
    return [k for k in out if k]


def fields_from_object(obj):
    """Turn a Schema.org object into keyword arguments for items.make_item."""
    authors = _as_list(obj.get("author")) or _as_list(obj.get("publisher"))
    creator = {}
    if authors:
        first = authors[0]
        creator = {"name": first, "url": None} if isinstance(first, str) else \
                  {"name": first.get("name"), "url": first.get("url")}
    types = _types(obj)
    project_type = next((PROJECT_TYPES[t] for t in PROJECT_TYPES if t in types), None)
    time_value = obj.get("totalTime") or obj.get("cookTime") or obj.get("prepTime")
    page = obj.get("mainEntityOfPage")
    url = obj.get("url") or (page.get("@id") if isinstance(page, dict) else page if isinstance(page, str) else None)
    return {
        "title": obj.get("name") or obj.get("headline"),
        "url": url,
        "description": obj.get("description"),
        "creator": creator,
        "project_type": project_type,
        "estimated_time": iso_duration_to_text(time_value),
        "servings": ", ".join(_names(obj.get("recipeYield"))) or None,
        "materials": _names(obj.get("recipeIngredient")) + _names(obj.get("supply")),
        "tools": _names(obj.get("tool")),
        "tags": _keywords(obj.get("keywords")) + _names(obj.get("recipeCategory"))
                + _names(obj.get("recipeCuisine")),
        "difficulty": obj.get("educationalLevel") if isinstance(obj.get("educationalLevel"), str) else None,
        "published": obj.get("datePublished"),
        "updated": obj.get("dateModified"),
        "image_url": _image(obj.get("image")),
    }
