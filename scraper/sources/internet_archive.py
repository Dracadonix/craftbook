"""
Internet Archive (archive.org): old craft and cookery books.

Uses the Archive's public search API (advancedsearch.php), which returns
catalog metadata as JSON. Only items that are free of copyright are kept:
- published in or before `max_year` (US public domain: works published
  95+ years ago), or
- marked by the uploader with a public-domain licence URL (Public Domain
  Mark or CC0).
Lending-library items are excluded. Only metadata and the link are stored.
"""
from urllib.parse import urlencode

from ..classify import guess_hobby
from ..items import make_item
from .base import BaseSource, StopSource, register

API = "https://archive.org/advancedsearch.php"
FIELDS = ["identifier", "title", "creator", "date", "year", "subject", "description", "language", "licenseurl"]
ENGLISH = {"eng", "english", "en"}


def _list(value):
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def build_query(terms, max_year):
    topic = " OR ".join(f'subject:"{t}" OR title:"{t}"' for t in terms)
    free = f"year:[1500 TO {int(max_year)}] OR licenseurl:*publicdomain*"
    return (f"mediatype:texts AND ({topic}) AND ({free}) "
            "AND -collection:inlibrary AND -collection:printdisabled AND -collection:lendinglibrary")


def is_public_domain(doc, max_year):
    licence = " ".join(_list(doc.get("licenseurl"))).lower()
    if "publicdomain" in licence:
        return True
    year = str(_list(doc.get("year"))[0] if doc.get("year") else (doc.get("date") or ""))[:4]
    return year.isdigit() and int(year) <= int(max_year)


@register
class InternetArchive(BaseSource):
    parser_key = "internet_archive_search"

    def collect(self):
        max_year = self.settings.get("max_year", 1930)
        rows = int(self.settings.get("rows", 500))
        items = {}
        try:
            for query in self.settings.get("queries", []):
                for page in range(1, int(self.settings.get("max_pages_per_query", 10)) + 1):
                    params = [("q", build_query(query["terms"], max_year))] + [("fl[]", f) for f in FIELDS] + \
                             [("sort[]", "identifier asc"), ("rows", rows), ("page", page), ("output", "json")]
                    url = API + "?" + urlencode(params)
                    response = self.fetch(url, conditional=False)
                    if not response:
                        break
                    try:
                        docs = response.json()["response"]["docs"]
                    except (ValueError, KeyError) as exc:
                        self.error(url, f"unexpected answer: {exc}")
                        break
                    for item in self.parse(docs, query.get("hobby"), max_year):
                        items.setdefault(item["id"], item)
                    if len(docs) < rows:
                        break
        except StopSource:
            pass
        return list(items.values())

    def parse(self, docs, hobby, max_year):
        out = []
        for doc in docs:
            identifier, title = doc.get("identifier"), doc.get("title")
            if not identifier or not title:
                continue
            if not is_public_domain(doc, max_year):
                continue  # never keep anything that may still be under copyright
            languages = {str(l).lower() for l in _list(doc.get("language"))}
            if languages and not languages & ENGLISH:
                continue
            year = str(_list(doc.get("year"))[0]) if doc.get("year") else (doc.get("date") or "")[:4] or None
            item = make_item(
                self.config,
                title=_list(title)[0],
                url=f"https://archive.org/details/{identifier}",
                description=" ".join(str(d) for d in _list(doc.get("description"))),
                creator={"name": (_list(doc.get("creator")) or [None])[0], "url": None},
                project_type=self.settings.get("project_type"),
                tags=[str(s) for s in _list(doc.get("subject"))],
                published=year,
                image_url=f"https://archive.org/services/img/{identifier}",
                license="Public domain",
            )
            # The query's hobby is the fallback; the title and subjects can be more specific.
            item["hobby"] = guess_hobby(" ".join([item["title"]] + item["tags"]), hobby)
            out.append(item)
        return out
