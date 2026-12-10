"""
The shape of one catalog entry, plus helpers that clean it up.

Every source parser builds entries with `make_item`, so all saved data has
the same fields no matter which website it came from.
"""
import hashlib
import html
import re
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

# Query parameters that only track clicks; they never change which page you get.
TRACKING_PARAMS = re.compile(r"^(utm_.*|fbclid|gclid|mc_cid|mc_eid|ref|ref_src|igshid|_ga)$", re.I)

DESCRIPTION_LIMIT = 400  # characters: a short summary, never the full instructions
LIST_LIMIT = 40          # most materials/tools/tags kept per entry

FIELDS = [
    "id", "title", "description", "url", "source", "source_name", "creator",
    "category", "hobby", "project_type", "difficulty", "estimated_time",
    "servings", "materials", "tools", "techniques", "tags", "published",
    "updated", "image_url", "license", "first_seen", "last_checked",
]


def canonicalize_url(url):
    """Return one standard spelling of a URL so the same page is never stored twice."""
    parts = urlsplit(url.strip())
    scheme = "https" if parts.scheme in ("http", "https", "") else parts.scheme
    host = parts.netloc.lower()
    if host.endswith(":443") or host.endswith(":80"):
        host = host.rsplit(":", 1)[0]
    path = re.sub(r"/{2,}", "/", parts.path or "/")
    if len(path) > 1:
        path = path.rstrip("/")
    query = urlencode(sorted((k, v) for k, v in parse_qsl(parts.query) if not TRACKING_PARAMS.match(k)))
    return urlunsplit((scheme, host, path, query, ""))


def make_id(canonical_url):
    """A short, stable id made from the canonical URL."""
    return hashlib.sha1(canonical_url.encode("utf-8")).hexdigest()[:12]


def clean_text(value, limit=None):
    """Strip tags and extra spaces. Optionally cut to `limit` characters at a word break."""
    if value is None:
        return ""
    text = html.unescape(re.sub(r"<[^>]+>", " ", str(value)))
    text = re.sub(r"\s+", " ", text).strip()
    if limit and len(text) > limit:
        text = text[:limit].rsplit(" ", 1)[0].rstrip(",.;:") + "…"
    return text


def clean_list(values, limit=LIST_LIMIT):
    """Clean a list of short strings, dropping blanks and repeats (case-insensitive)."""
    seen, out = set(), []
    for value in values or []:
        text = clean_text(value, limit=120)
        key = text.lower()
        if text and key not in seen:
            seen.add(key)
            out.append(text)
        if len(out) >= limit:
            break
    return out


def make_item(source, *, title, url, **fields):
    """Build a catalog entry with every field present (unknown values are None or [])."""
    canonical = canonicalize_url(url)
    creator = fields.get("creator") or {}
    item = {
        "id": make_id(canonical),
        "title": clean_text(title, limit=200),
        "description": clean_text(fields.get("description"), limit=DESCRIPTION_LIMIT),
        "url": canonical,
        "source": source["key"],
        "source_name": source["name"],
        "creator": {"name": clean_text(creator.get("name")) or None, "url": creator.get("url") or None},
        "category": fields.get("category"),
        "hobby": fields.get("hobby"),
        "project_type": fields.get("project_type"),
        "difficulty": fields.get("difficulty"),
        "estimated_time": clean_text(fields.get("estimated_time")) or None,
        "servings": clean_text(fields.get("servings")) or None,
        "materials": clean_list(fields.get("materials")),
        "tools": clean_list(fields.get("tools")),
        "techniques": clean_list(fields.get("techniques")),
        "tags": clean_list(fields.get("tags")),
        "published": fields.get("published"),
        "updated": fields.get("updated"),
        "image_url": fields.get("image_url") or None,
        "license": fields.get("license") or source.get("license"),
        "first_seen": None,
        "last_checked": None,
    }
    return item
