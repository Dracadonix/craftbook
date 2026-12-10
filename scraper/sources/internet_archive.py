"""
Internet Archive (archive.org): old craft and cookery books.

Uses the Archive's public search API (advancedsearch.php), which returns
catalog metadata as JSON. Only items that are free of copyright are kept:
- published in or before `max_year` (US public domain: works published
  95+ years ago), or
- marked by the uploader with a public-domain licence URL (Public Domain
  Mark or CC0) AND published in or before `licence_max_year` (default 1963).
  Uploaders sometimes mark recent, clearly copyrighted books as public domain,
  so the mark alone isn't trusted. (US books from 1931-1963 are public domain
  unless their copyright was renewed, which most craft booklets never were.)
Each item must also name a craft or cooking topic in its title or subjects
(or, for a query with a "require" list, match one of those patterns: used by
Fixitbook's repair-manual queries, whose hobby comes from the query),
and a source's `exclude_patterns` drop sheet music, patents, government
papers and the like. Lending-library items are excluded. Only metadata and the
link are stored.
"""
import re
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


def is_public_domain(doc, max_year, licence_max_year=1963):
    year = str(_list(doc.get("year"))[0] if doc.get("year") else (doc.get("date") or ""))[:4]
    if not year.isdigit():
        return False
    if int(year) <= int(max_year):
        return True
    licence = " ".join(_list(doc.get("licenseurl"))).lower()
    return "publicdomain" in licence and int(year) <= int(licence_max_year)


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
                    for item in self.parse(docs, query.get("hobby"), max_year, query.get("require")):
                        items.setdefault(item["id"], item)
                    if len(docs) < rows:
                        break
        except StopSource:
            pass
        return list(items.values())

    def parse(self, docs, hobby, max_year, require=None):
        out = []
        for doc in docs:
            identifier, title = doc.get("identifier"), doc.get("title")
            if not identifier or not title:
                continue
            if not is_public_domain(doc, max_year, self.settings.get("licence_max_year", 1963)):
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
            text = " ".join([item["title"]] + item["tags"])
            if require:
                # Repair-manual queries: the title or subjects must match one of the query's
                # patterns (e.g. "repair", "troubles"), and the query names the hobby.
                if hobby and any(re.search(p, text, re.IGNORECASE) for p in require):
                    item["hobby"] = hobby
                    out.append(item)
                continue
            # The title or subjects must name a craft or cooking topic; that also picks the hobby.
            topic = guess_hobby(text, None)
            if topic is None:
                continue
            item["hobby"] = topic
            out.append(item)
        return out
