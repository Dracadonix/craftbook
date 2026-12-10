"""
Community suggestions: projects that visitors suggest with the
"Suggest a project" issue form on GitHub.

Review flow:
1. A visitor fills in the form. The issue gets the label "suggestion".
2. A reviewer checks the link and adds the label "approved" (or closes it).
3. The collection workflow saves the approved issues to a file (`inbox_path`)
   with the GitHub API, and this parser turns them into entries.
4. They arrive in the usual data pull request; merging it publishes them.

Only what the visitor typed (link, name, designer, hobby, short description)
is stored. The suggested page itself is never fetched here.
"""
import json
import re
from pathlib import Path

from ..items import DESCRIPTION_LIMIT, clean_text, make_item
from .base import BaseSource, register

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
NO_RESPONSE = {"", "_no response_", "none", "n/a"}


def parse_issue_form(body):
    """Issue forms render as '### Label' followed by the answer. Returns {label: answer}."""
    fields, label, lines = {}, None, []
    for line in (body or "").splitlines():
        heading = re.match(r"^###\s+(.+?)\s*$", line)
        if heading:
            if label:
                fields[label] = "\n".join(lines).strip()
            label, lines = heading.group(1).strip().lower(), []
        elif label:
            lines.append(line)
    if label:
        fields[label] = "\n".join(lines).strip()
    return {k: ("" if v.strip().lower() in NO_RESPONSE else v) for k, v in fields.items()}


def hobby_slug(name):
    return re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-") or None


@register
class GitHubSuggestions(BaseSource):
    parser_key = "github_issue_suggestions"

    def collect(self):
        path = Path(self.settings.get("inbox_path", "build/suggestions.json"))
        if not path.is_absolute():
            path = REPO_ROOT / path
        if not path.exists():
            return []  # nothing downloaded (e.g. a run on a person's computer)
        try:
            issues = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as exc:
            self.error(str(path), f"not JSON: {exc}")
            return []
        return self.parse(issues)

    def parse(self, issues):
        items = []
        for issue in issues:
            labels = {(l.get("name") if isinstance(l, dict) else str(l)).lower() for l in issue.get("labels", [])}
            if not {"suggestion", "approved"} <= labels:
                continue
            if issue.get("state_reason") == "not_planned":
                continue
            fields = parse_issue_form(issue.get("body"))
            link = fields.get("link", "").strip()
            title = fields.get("project name", "").strip()
            where = issue.get("html_url")
            if not re.match(r"^https?://\S+$", link):
                self.error(where, "no valid http(s) link")
                continue
            if not title:
                self.error(where, "no project name")
                continue
            item = make_item(
                self.config, title=title, url=link,
                description=clean_text(fields.get("short description", ""), limit=DESCRIPTION_LIMIT),
                creator={"name": fields.get("designer or author") or None, "url": None},
                hobby=hobby_slug(fields.get("hobby")),
                project_type=self.settings.get("project_type"),
                tags=["Community suggestion"],
            )
            item["suggested_in"] = where
            items.append(item)
        return items
