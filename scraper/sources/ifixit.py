"""
iFixit (ifixit.com): repair guides for cars, trucks and motorcycles, for Fixitbook.

iFixit publishes a public API (version 2.0), and its robots.txt explicitly
allows /api/2.0/categories and /api/2.0/guides. iFixit's content is licensed
CC BY-NC-SA 3.0, so showing a guide's title and short summary with credit and
a link is allowed for a non-commercial site like this one.

How a run works:
1. One request for the whole category tree (/api/2.0/categories?display=hierarchy).
2. Every category under the configured roots (e.g. "Car and Truck" > "Honda" >
   "Honda Civic") is listed.
3. One request per category (/api/2.0/categories/<name>) returns that
   category's own guides: title, summary, difficulty, time, author, link and
   image link. The guide steps themselves are never fetched or stored.
"""
from datetime import datetime, timezone
from urllib.parse import quote

from ..items import make_item
from .base import BaseSource, StopSource, register

API = "https://www.ifixit.com/api/2.0"

# iFixit guide types, shown as a tag ("Replacement", "Repair" ...).
TYPE_NAMES = {
    "replacement": "Replacement", "repair": "Repair", "disassembly": "Disassembly",
    "installation": "Installation", "technique": "Technique", "maintenance": "Maintenance",
    "teardown": "Teardown", "how-to": "How-to",
}


def subtree(tree, root):
    """Find `root` anywhere in the hierarchy and return [root, every category below it]."""
    if not isinstance(tree, dict):
        return []
    for name, children in tree.items():
        if name == root:
            names = [name]
            stack = [children]
            while stack:
                node = stack.pop()
                if isinstance(node, dict):
                    for child, grandchildren in node.items():
                        names.append(child)
                        stack.append(grandchildren)
            return names
        found = subtree(children, root)
        if found:
            return found
    return []


def format_minutes(seconds):
    """iFixit gives the longest expected time in seconds; turn it into words."""
    try:
        minutes = round(int(seconds) / 60)
    except (TypeError, ValueError):
        return None
    if minutes <= 0:
        return None
    if minutes < 60:
        return f"Up to {minutes} minutes"
    hours, rest = divmod(minutes, 60)
    text = f"Up to {hours} hour" + ("s" if hours > 1 else "")
    return text + (f" {rest} minutes" if rest else "")


def iso_date(epoch):
    try:
        return datetime.fromtimestamp(int(epoch), tz=timezone.utc).date().isoformat()
    except (TypeError, ValueError, OverflowError, OSError):
        return None


@register
class IFixitCategories(BaseSource):
    parser_key = "ifixit_categories"

    def collect(self):
        roots = self.settings.get("roots", [])  # [{"category": "Car and Truck", "hobby": "car-repair"}, ...]
        url = f"{API}/categories?display=hierarchy"
        try:
            response = self.fetch(url, conditional=False)
        except StopSource:
            return []
        if not response:
            return []
        try:
            tree = response.json()
        except ValueError as exc:
            self.error(url, f"not JSON: {exc}")
            return []

        plan = []  # (category name, hobby, root name)
        for root in roots:
            names = subtree(tree, root["category"])
            if not names:
                self.error(url, f"category '{root['category']}' not found in iFixit's category tree")
            plan.extend((name, root["hobby"], root["category"]) for name in names)
        limit = self.settings.get("max_categories")
        if limit:
            plan = plan[:int(limit)]

        items = {}
        try:
            for name, hobby, root in plan:
                page = f"{API}/categories/{quote(name, safe='')}"
                response = self.fetch(page, conditional=False)
                if not response:
                    continue
                try:
                    data = response.json()
                except ValueError as exc:
                    self.error(page, f"not JSON: {exc}")
                    continue
                for item in self.parse_guides(data.get("guides") or [], hobby, root, data.get("ancestors") or []):
                    items.setdefault(item["id"], item)
        except StopSource:
            pass  # keep what was found before the stop
        return list(items.values())

    def parse_guides(self, guides, hobby, root, ancestors):
        locale = self.settings.get("locale", "en")
        out = []
        for guide in guides:
            if not isinstance(guide, dict) or not guide.get("title") or not guide.get("url"):
                continue
            if guide.get("public") is False or (guide.get("locale") and guide.get("locale") != locale):
                continue
            # The make (e.g. "Honda") is the ancestor just below the root, when there is one.
            chain = [a for a in ancestors if a not in ("Root", "Vehicle")]
            make = None
            if root in chain:
                below_root = chain[:chain.index(root)]
                make = below_root[-1] if below_root else None
            tags = [TYPE_NAMES.get(guide.get("type"), (guide.get("type") or "").capitalize())]
            tags += [make, guide.get("category")]
            image = guide.get("image") or {}
            userid, username = guide.get("userid"), guide.get("username")
            out.append(make_item(
                self.config,
                title=guide["title"],
                url=guide["url"],
                description=guide.get("summary"),
                creator={"name": username,
                         "url": f"https://www.ifixit.com/User/{int(userid)}" if isinstance(userid, int) else None},
                hobby=hobby,
                project_type=self.settings.get("project_type", "guide"),
                difficulty=guide.get("difficulty") or None,
                estimated_time=format_minutes(guide.get("time_required_max")),
                tags=[t for t in tags if t],
                image_url=image.get("standard") or image.get("medium"),
                updated=iso_date(guide.get("modified_date")),
            ))
        return out
