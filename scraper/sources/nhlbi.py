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


def parse_listing(html_text, base_url, recipe_path, page_url=None):
    """Return (recipe_urls, next_page_urls) from a listing page.

    Links are resolved against the listing page's own address, because the
    live site writes its page links as "?page=1" (relative to the page).
    """
    soup = BeautifulSoup(html_text, "lxml")
    recipes, pages = [], []
    page_url = page_url or urljoin(base_url, recipe_path)
    for link in soup.find_all("a", href=True):
        url = urljoin(page_url, link["href"]).split("#", 1)[0]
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
    for tag in soup(["script", "style", "nav", "footer"]):
        tag.decompose()
    # Remove the site's own header, but not a <header> that holds the recipe
    # name, times and servings (the live pages put those inside one).
    for tag in soup.find_all("header"):
        if not tag.find("h1") or tag.get("role") == "banner":
            tag.decompose()
    # The live pages have two <h1>s: "Healthy Eating Recipes" (the section)
    # and then the recipe's name. Use the last one that isn't the section name.
    names = [h.get_text(" ", strip=True) for h in soup.find_all("h1")]
    names = [n for n in names if n and n.lower() != "healthy eating recipes"]
    h1_text = names[-1] if names else None
    h1 = soup.find(lambda t: t.name == "h1" and t.get_text(" ", strip=True) == h1_text) if h1_text else None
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
    start = re.search(r"nutrition(?:al)? facts", text, re.IGNORECASE) or re.search(r"nutrition", text, re.IGNORECASE)
    if start:
        facts = text[start.start():]
    for key, pattern in NUTRIENTS.items():
        value = _number(pattern, facts)
        if value is not None:
            nutrition[key] = int(value) if value.is_integer() else value

    servings = (re.search(r"\b(?:servings?|serves|yields?)\b\s*:?\s*(\d+)", text, re.IGNORECASE)
                or re.search(r"\b(\d+)\s+servings\b", text, re.IGNORECASE))
    prep = re.search(r"prep(?:aration)? time\s*:?\s*(\d+\s*(?:minutes?|hours?))", text, re.IGNORECASE)
    cook = re.search(r"cook(?:ing)? time\s*:?\s*(\d+\s*(?:minutes?|hours?))", text, re.IGNORECASE)
    times = [f"Prep {prep.group(1)}" if prep else None, f"cook {cook.group(1)}" if cook else None]
    credit = re.search(r"\b(?i:source)\s*:?\s*([A-Z][\w' ,&-]{3,60}?)(?:\s{2,}|$|\.|\bshare\b)", text)
    description = meta.get("content") if meta else None
    if not description and h1:
        # The live pages have no meta description; the one-line summary is
        # the first paragraph after the recipe name.
        para, first_h2 = h1.find_next("p"), h1.find_next(["h2", "h3"])
        if para and (first_h2 is None or para in first_h2.find_all_previous("p")):
            description = para.get_text(" ", strip=True)[:400] or None
    return {
        "title": h1_text,
        "description": description,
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
                recipes, pages = parse_listing(response.text, base, path, page_url=url)
                recipe_urls.extend(u for u in recipes if u not in recipe_urls)
                queue.extend(p for p in pages if p not in seen_pages)
            items = []
            by_url = {i.get("url"): i for i in self.existing.values()}
            for url in recipe_urls[: int(self.settings.get("max_detail_pages", 100))]:
                old = by_url.get(url)
                # Entries saved by the first version of this parser got the
                # section heading as their title; read those pages again in full.
                stale = bool(old) and (old.get("title") or "").lower() == "healthy eating recipes"
                response = self.fetch(url, conditional=not stale)
                if response is False:
                    continue
                if response is None:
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
