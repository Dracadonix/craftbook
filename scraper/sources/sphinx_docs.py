"""
Pattern collections published as Sphinx documentation sites (for example
Elena Grandi's CC BY-SA "Valhalla" fiber and sewing patterns).

Every Sphinx site publishes `searchindex.js`, one small file listing each
page's title and path. One request gives us the whole table of contents, so
we never need to open the pattern pages themselves. We store the title,
section names, link and licence only; never the pattern directions.

A page counts as a pattern when it is not a top-level section and has no
pages below it (section pages like "Shoulders" only list patterns). Pages under a folder named in `guide_paths`
(such as "techniques") are saved as guides instead.
"""
import json
import re

from ..items import make_item
from .base import BaseSource, StopSource, register

INDEX_CALL = re.compile(r"Search\.setIndex\((.*)\)\s*;?\s*$", re.S)


def parse_searchindex(text):
    """Return the JSON object inside `Search.setIndex(...)`."""
    match = INDEX_CALL.search(text.strip())
    if not match:
        raise ValueError("not a Sphinx searchindex.js file")
    return json.loads(match.group(1))


def _folder(docname):
    return docname[: -len("/index")] if docname.endswith("/index") else docname


def _docs_with_term(terms, stem):
    found = terms.get(stem, [])
    return {found} if isinstance(found, int) else set(found)


@register
class SphinxSearchIndex(BaseSource):
    parser_key = "sphinx_searchindex"

    def collect(self):
        url = self.settings["base_url"].rstrip("/") + "/" + self.settings.get("index_path", "searchindex.js")
        try:
            response = self.fetch(url)
        except StopSource:
            return []
        if not response:  # False = skipped (logged), None = unchanged since last run
            return []
        try:
            index = parse_searchindex(response.text)
        except ValueError as exc:
            self.error(url, exc)
            return []
        return self.parse(index)

    def parse(self, index):
        base = self.settings["base_url"].rstrip("/") + "/"
        docnames, titles = index.get("docnames", []), index.get("titles", [])
        terms = index.get("terms", {})
        folders = [_folder(d) for d in docnames]
        title_of = {folders[i]: titles[i] for i in range(min(len(folders), len(titles)))}
        skip = set(self.settings.get("skip_docs", []))
        guide_paths = set(self.settings.get("guide_paths", []))
        hobby_terms = self.settings.get("hobby_terms", [])
        items = []
        for i, doc in enumerate(docnames):
            folder = folders[i]
            if doc == "index" or doc in skip or i >= len(titles):
                continue
            parts = folder.split("/")
            if len(parts) == 1 or any(other.startswith(folder + "/") for other in folders):
                continue  # a top-level section ("Head") or a page that only lists other pages
            is_guide = bool(guide_paths & set(parts[:-1]))
            sections = [title_of.get("/".join(parts[:n])) for n in range(1, len(parts))]
            sections = [s for s in sections if s]
            hobby = self.settings.get("default_hobby")
            for rule_hobby, stems in hobby_terms:
                if any(i in _docs_with_term(terms, stem) for stem in stems):
                    hobby = rule_hobby
                    break
            kind = "guide" if is_guide else "pattern"
            where = " › ".join(sections)
            description = f"A {kind} from {self.config['name']}" + (f", in “{where}”." if where else ".")
            items.append(make_item(
                self.config,
                title=titles[i],
                url=base + doc + ".html",
                description=description,
                creator=self.settings.get("creator"),
                hobby=hobby,
                project_type=kind,
                tags=sections,
            ))
        return items
