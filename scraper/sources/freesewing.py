"""
FreeSewing: open-source (MIT licensed), made-to-measure sewing patterns.

FreeSewing keeps the details of every design in one JSON file in its source
code (config/software/designs.json): who designed it, a one-line
description, difficulty from 1 to 5, tags and sewing techniques. One request
for that file gives us the whole catalogue; we link each design to its page
on the FreeSewing website. Internal test designs (no designer listed) are
skipped.
"""
import re

from ..items import make_item
from .base import BaseSource, StopSource, register

LEADING = re.compile(r"^A FreeSewing pattern for (?:an? )?", re.I)


def _names(value):
    if isinstance(value, list):
        return ", ".join(str(v) for v in value if v)
    return value or None


def _words(value):
    return str(value).replace("-", " ").replace("onePiece", "one piece")


@register
class FreeSewingDesigns(BaseSource):
    parser_key = "freesewing_designs"

    def collect(self):
        url = self.settings["designs_url"]
        try:
            response = self.fetch(url)
        except StopSource:
            return []
        if not response:  # False = skipped (logged), None = unchanged since last run
            return []
        try:
            payload = response.json()
        except ValueError as exc:
            self.error(url, f"not JSON: {exc}")
            return []
        return self.parse(payload)

    def parse(self, payload):
        page = self.settings["design_page"]  # e.g. https://freesewing.eu/designs/{key}/
        items = []
        for key, design in sorted(payload.items()):
            if not isinstance(design, dict) or not design.get("design"):
                continue  # documentation and test designs have no designer
            description = (design.get("description") or "").strip()
            what = LEADING.sub("", description).strip()
            name = key.capitalize()
            title = f"{name}: {what[:1].upper() + what[1:]}" if what and what != description else name
            difficulty = design.get("difficulty")
            items.append(make_item(
                self.config,
                title=title,
                url=page.format(key=key),
                description=description,
                creator={"name": _names(design.get("design")), "url": None},
                hobby=self.settings.get("default_hobby"),
                project_type=self.settings.get("project_type"),
                difficulty=f"{difficulty}/5" if isinstance(difficulty, int) else None,
                techniques=[_words(t) for t in design.get("techniques") or []],
                tags=[_words(t) for t in design.get("tags") or []],
            ))
        return items
