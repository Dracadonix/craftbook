import json
import unittest

from scraper.run import run_sources
from scraper.sources.suggestions import GitHubSuggestions, parse_issue_form
from scraper.store import DataStore
from tests.helpers import source_config, temp_data_dir

BODY = """### Link

https://example.com/patterns/cozy-hat?utm_source=x

### Project name

Cozy Ribbed Hat

### Designer or author

Jane Example

### Hobby

Knitting

### Short description

A quick hat in worsted yarn.

### Before you send

- [X] The page is free to view, and I only shared a link, not the pattern or recipe itself."""


def issue(number, labels, body=BODY, state_reason=None):
    return {"number": number, "html_url": f"https://github.com/o/r/issues/{number}", "body": body,
            "labels": [{"name": l} for l in labels], "state_reason": state_reason}


class SuggestionTests(unittest.TestCase):
    def test_parse_issue_form(self):
        fields = parse_issue_form(BODY.replace("Jane Example", "_No response_"))
        self.assertEqual(fields["project name"], "Cozy Ribbed Hat")
        self.assertEqual(fields["designer or author"], "")

    def test_only_approved_suggestions_become_entries(self):
        source = GitHubSuggestions(source_config("community-suggestions"), fetcher=None)
        items = source.parse([
            issue(1, ["suggestion", "approved"]),
            issue(2, ["suggestion"]),                                   # not reviewed yet
            issue(3, ["suggestion", "approved"], state_reason="not_planned"),
            issue(4, ["suggestion", "approved"], body=BODY.replace("https://example.com", "javascript:alert(1)//")),
        ])
        self.assertEqual(len(items), 1)
        item = items[0]
        self.assertEqual(item["title"], "Cozy Ribbed Hat")
        self.assertEqual(item["url"], "https://example.com/patterns/cozy-hat")  # tracking removed
        self.assertEqual(item["creator"]["name"], "Jane Example")
        self.assertEqual(item["hobby"], "knitting")
        self.assertEqual(item["suggested_in"], "https://github.com/o/r/issues/1")
        self.assertEqual(len(source.errors), 1)  # the bad link is reported

    def test_run_reads_inbox_file_and_sets_category(self):
        config = source_config("community-suggestions")
        data_dir = temp_data_dir([config])
        inbox = data_dir / "inbox.json"
        inbox.write_text(json.dumps([issue(1, ["suggestion", "approved"])]))
        config["settings"]["inbox_path"] = str(inbox)
        (data_dir / "sources.json").write_text(json.dumps({"user_agent": "Test", "sources": [config]}))
        store = DataStore(data_dir)
        run_sources(store, session=None, sleep=lambda s: None, log=lambda m: None)
        saved = list(store.load_items("community-suggestions").values())
        self.assertEqual([(i["title"], i["category"]) for i in saved], [("Cozy Ribbed Hat", "fiber-arts")])


if __name__ == "__main__":
    unittest.main()
