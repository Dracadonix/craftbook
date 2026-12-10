"""Test helpers: a fake internet made of saved files. Tests never touch live sites."""
import json
import shutil
import tempfile
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures"
REPO_DATA = Path(__file__).resolve().parent.parent / "data"


def fixture(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


class FakeResponse:
    def __init__(self, status=200, body="", headers=None):
        self.status_code = status
        self.text = body if isinstance(body, str) else body.decode("utf-8", "replace")
        self.content = body.encode("utf-8") if isinstance(body, str) else body
        self.headers = headers or {}

    def json(self):
        return json.loads(self.text)

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests
            raise requests.HTTPError(f"HTTP {self.status_code}")


class FakeSession:
    """Answers GET requests from a dict of url -> FakeResponse (or a list, used in order)."""

    def __init__(self, routes, robots="User-agent: *\nAllow: /\n"):
        self.routes = dict(routes)
        self.robots = robots
        self.headers = {}
        self.calls = []

    def get(self, url, headers=None, timeout=None):
        self.calls.append((url, dict(headers or {})))
        if url.endswith("/robots.txt") and url not in self.routes:
            return FakeResponse(200, self.robots)
        answer = self.routes.get(url)
        if isinstance(answer, list):
            answer = answer.pop(0) if len(answer) > 1 else answer[0]
        return answer or FakeResponse(404, "not found")

    def page_calls(self):
        return [u for u, _ in self.calls if not u.endswith("/robots.txt")]


def temp_data_dir(sources=None):
    """A throwaway copy of data/ with only the given sources configured."""
    tmp = Path(tempfile.mkdtemp())
    (tmp / "projects").mkdir()
    shutil.copy(REPO_DATA / "categories.json", tmp / "categories.json")
    (tmp / "rejected.json").write_text(json.dumps({"rejected": {}}))
    config = json.loads((REPO_DATA / "sources.json").read_text())
    if sources is not None:
        config["sources"] = sources
    (tmp / "sources.json").write_text(json.dumps(config))
    return tmp


def source_config(key):
    config = json.loads((REPO_DATA / "sources.json").read_text())
    return json.loads(json.dumps(next(s for s in config["sources"] if s["key"] == key)))
