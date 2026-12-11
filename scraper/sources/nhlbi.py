"""
NHLBI (US National Heart, Lung, and Blood Institute) heart-healthy recipes.

US federal government work (public domain, 17 U.S.C. 105). Each recipe page
prints nutrition facts per serving, so these recipes can power the
High protein / Under 400 calories filters with real numbers.

We walk the recipe listing (and its ?page=N pages), then read each recipe
page for: title, one-line description, servings, prep/cook time,
ingredient names, nutrition per serving, picture link. Cooking steps are
never stored. The page layout is read from its visible text, so small
markup changes don't break it.
"""
import re
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from ..items import make_item
from .base import BaseSource, StopSource, register

NUTRIENTS = {
    "calories": r"calories",
    "protein_g": r"protein",
    "total_fat_g": r"total fat",
    "saturated_fat_g": r"saturated fat",
    "carbohydrates_g": r"(?:total )?carbohydrates?",
    "fiber_g": r"(?:total )?fiber",
    "sodium_mg": r"sodium",
    "cholesterol_mg": r"cholesterol",
}


def _number(pattern, text):
    match = re.search(r"\b" + pattern + r"\b\s*:?\s*(\d+(?:\.\d+)?)", text, re.IGNORECASE)
    return float(match.group(1)) if match else None


def parse_listing(html_text, base_url, recipe_path):
    """Return (recipe_urls, next_page_urls) from a listing page."""
    soup = BeautifulSoup(html_text, "lxml")
    recipes, pages = [], []
    for link in soup.find_all("a", href=True):
        url = urljoin(base_url, link["href"]).split("#", 1)[0]
        parts = urlsplit(url)
        if parts.netloc and parts.netloc != urlsplit(base_url).netloc:
            continue
        path = parts.path.rstrip("/")
        if path.startswith(recipe_path.rstrip("/") + "/") and not parts.query:
            recipes.append(url)
        elif path == recipe_path.rstrip("/") and re.fullmatch(r"page=\d+", parts.query or ""):
            pages.append(url)
    return list(dict.fromkeys(recipes)), list(dict.fromkeys(pages))


def parse_recipe(html_text):
    soup = BeautifulSoup(html_text, "lxml")
    for tag in soup(["script", "style", "nav", "header", "footer"]):
        tag.decompose()
    h1 = soup.find("h1")
    meta = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", attrs={"property": "og:description"})
    image = soup.find("meta", attrs={"property": "og:image"})
    text = soup.get_text(" ", strip=True)

    ingredients = []
    heading = soup.find(lambda t: t.name in ("h2", "h3", "h4") and t.get_text(strip=True).lower().startswith("ingredients"))
    if heading:
        for sibling in heading.find_all_next():
            if sibling.name in ("h2", "h3", "h4") and sibling is not heading:
                break
            if sibling.name == "li":
                ingredients.append(sibling.get_text(" ", strip=True))

    nutrition = {}
    facts = text
    start = re.search(r"nutrition", text, re.IGNORECASE)
    if start:
        facts = text[start.start():]
    for key, pattern in NUTRIENTS.items():
        value = _number(pattern, facts)
        if value is not None:
            nutrition[key] = int(value) if value.is_integer() else value

    servings = re.search(r"\b(?:servings?|serves|yield)\b\s*:?\s*(\d+)", text, re.IGNORECASE)
    prep = re.search(r"prep(?:aration)? time\s*:?\s*(\d+\s*(?:minutes?|hours?))", text, re.IGNORECASE)
    cook = re.search(r"cook(?:ing)? time\s*:?\s*(\d+\s*(?:minutes?|hours?))", text, re.IGNORECASE)
    times = [f"Prep {prep.group(1)}" if prep else None, f"cook {cook.group(1)}" if cook else None]
    credit = re.search(r"\b(?i:source)\s*:?\s*([A-Z][\w' ,&-]{3,60}?)(?:\s{2,}|$|\.|\bshare\b)", text)
    return {
        "title": h1.get_text(" ", strip=True) if h1 else None,
        "description": meta.get("content") if meta else None,
        "image_url": image.get("content") if image else None,
        "materials": ingredients,
        "servings": servings.group(1) if servings else None,
        "estimated_time": ", ".join(t for t in times if t) or None,
        "nutrition": nutrition or None,
        "credit": credit.group(1).strip() if credit else None,
    }


@register
class NhlbiRecipes(BaseSource):
    parser_key = "nhlbi_recipes"

    def collect(self):
        base = self.settings["base_url"]
        path = self.settings["recipe_path"]
        max_pages = int(self.settings.get("max_listing_pages", 10))
        queue, seen_pages, recipe_urls = [urljoin(base, path)], set(), []
        try:
            while queue and len(seen_pages) < max_pages:
                url = queue.pop(0)
                if url in seen_pages:
                    continue
                seen_pages.add(url)
                response = self.fetch(url, conditional=False)
                if not response:
                    continue
                recipes, pages = parse_listing(response.text, base, path)
                recipe_urls.extend(u for u in recipes if u not in recipe_urls)
                queue.extend(p for p in pages if p not in seen_pages)
            items = []
            for url in recipe_urls[: int(self.settings.get("max_detail_pages", 100))]:
                response = self.fetch(url)
                if response is False:
                    continue
                if response is None:
                    old = next((i for i in self.existing.values() if i.get("url") == url), None)
                    if old:
                        items.append(dict(old))
                    continue
                try:
                    data = parse_recipe(response.text)
                except Exception as exc:  # unexpected layout: log it, keep going
                    self.error(url, f"could not read page: {exc}")
                    continue
                if not data["title"]:
                    self.error(url, "no title found")
                    continue
                item = make_item(
                    self.config, title=data["title"], url=url, description=data["description"],
                    creator={"name": "National Heart, Lung, and Blood Institute", "url": "https://www.nhlbi.nih.gov/"},
                    project_type="recipe", servings=data["servings"], estimated_time=data["estimated_time"],
                    materials=data["materials"], image_url=data["image_url"],
                    tags=["Heart-healthy"] + ([data["credit"]] if data["credit"] else []),
                )
                item["nutrition"] = data["nutrition"]
                if not data["nutrition"]:
                    self.error(url, "no nutrition facts found")
                items.append(item)
        except StopSource:
            return []
        return items
