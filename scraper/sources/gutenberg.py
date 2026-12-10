"""
Project Gutenberg's public-domain book catalog.

Gutenberg asks robots not to browse its website, but publishes a weekly
catalog file (pg_catalog.csv) for exactly this kind of use. We download that
one file and keep the books whose subjects match the configured crafts and
cooking subjects. No book pages or book files are fetched.

Catalog columns: Text#, Type, Issued, Title, Language, Authors, Subjects, LoCC, Bookshelves
"""
import csv
import io
import re

from ..items import make_item
from .base import BaseSource, StopSource, register

BOOK_URL = "https://www.gutenberg.org/ebooks/{}"


def _split(value):
    return [part.strip() for part in (value or "").split(";") if part.strip()]


def _author_name(authors):
    """First author as 'Given Surname', without life dates or roles: 'Beeton, Isabella, 1836-1865' -> 'Isabella Beeton'."""
    first = _split(authors)[0] if _split(authors) else ""
    first = re.sub(r",?\s*\d{3,4}\??\s*-\s*\d{0,4}\??", "", first)        # life dates
    first = re.sub(r"\s*\[[^\]]*\]", "", first).strip(" ,")                # [Editor], [Translator]
    parts = [p.strip() for p in first.split(",") if p.strip()]
    if len(parts) == 2:  # "Surname, Given" -> "Given Surname"
        return f"{parts[1]} {parts[0]}"
    return first or None


@register
class GutenbergCatalog(BaseSource):
    parser_key = "gutenberg_catalog"

    def collect(self):
        try:
            response = self.fetch(self.settings["catalog_url"])
        except StopSource:
            return []
        if not response:  # unchanged since last run, or skipped
            return []
        response.encoding = "utf-8"
        return self.parse(response.text)

    def matches(self, subjects_text):
        """True when a subject starts with an included term (at a word start) and none is excluded."""
        lowered = subjects_text.lower()

        def found(term):
            return re.search(r"\b" + re.escape(term.lower()), lowered) is not None

        include = any(found(t) for t in self.settings.get("include_subjects", []))
        exclude = any(found(t) for t in self.settings.get("exclude_subjects", []))
        return include and not exclude

    def parse(self, csv_text):
        languages = set(self.settings.get("languages") or [])
        items = []
        for row in csv.DictReader(io.StringIO(csv_text)):
            if row.get("Type") != "Text":
                continue
            if languages and not languages & set(_split(row.get("Language"))):
                continue
            subjects = _split(row.get("Subjects"))
            shelves = [s.removeprefix("Category: ") for s in _split(row.get("Bookshelves"))]
            if not self.matches("; ".join(subjects)):
                continue
            number = (row.get("Text#") or "").strip()
            title = re.sub(r"\s*[\r\n]+\s*", ": ", (row.get("Title") or "").strip())
            if not number.isdigit() or not title:
                self.error(None, f"catalog row without number or title: {str(row)[:120]}")
                continue
            items.append(make_item(
                self.config,
                title=title,
                url=BOOK_URL.format(number),
                creator={"name": _author_name(row.get("Authors")), "url": None},
                project_type=self.settings.get("project_type"),
                tags=subjects + shelves,
                published=(row.get("Issued") or None),
            ))
        return items
