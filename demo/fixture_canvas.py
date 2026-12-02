"""In-memory Canvas transport; unknown requests fail instead of reaching a network."""

import copy
import json
import re
import urllib.parse
from pathlib import Path

from scripts.canvas_helper import CanvasClient


class FixtureCanvas(CanvasClient):
    def __init__(self):
        # Deliberately do not call the real constructor or read environment/config.
        self.base_url = "https://canvas.example.invalid"
        self.data = json.loads(Path(__file__).with_name("fixtures.json").read_text(encoding="utf-8"))
        self.trace = []

    def request(self, method, path_or_url, params=None, data=None, raise_errors=True):
        self.trace.append({"method": method, "target": path_or_url, "params": params})
        if method != "GET":
            raise AssertionError("Offline fixture forbids all write requests")
        parsed = urllib.parse.urlsplit(path_or_url)
        path = parsed.path.removeprefix("/api/v1")
        query = urllib.parse.parse_qs(parsed.query) if parsed.query else (params or {})
        if path == "/courses":
            page = int((query.get("page") or ["1"])[0])
            if page == 1:
                return copy.deepcopy(self.data["courses"][:1]), {
                    "link": f'<{self.api_url("/courses", {"page": 2})}>; rel="next"',
                }
            if page == 2:
                return copy.deepcopy(self.data["courses"][1:]), {}
        match = re.fullmatch(r"/courses/(\d+)/assignments(?:/(\d+)(/submissions/self)?)?", path)
        if match:
            course, assignment_id, submission = match.groups()
            assignments = [a for a in self.data["assignments"] if a["course_id"] == int(course)]
            if assignment_id is None:
                return copy.deepcopy(assignments), {}
            assignment = next(a for a in assignments if a["id"] == int(assignment_id))
            return copy.deepcopy(assignment["submission"] if submission else assignment), {}
        match = re.fullmatch(r"/courses/(\d+)/students/submissions", path)
        if match:
            assignment_id = int(query["assignment_ids[]"][0])
            assignment = next(a for a in self.data["assignments"]
                              if a["id"] == assignment_id and a["course_id"] == int(match[1]))
            return [copy.deepcopy(assignment["submission"])], {}
        raise AssertionError(f"Unexpected fixture request: {method} {path}")

    def download(self, url):
        parsed = urllib.parse.urlsplit(url)
        if parsed.netloc != "canvas.example.invalid" or parsed.path != "/files/301/download":
            raise AssertionError("Unexpected fixture download")
        self.trace.append({"method": "GET", "target": url, "kind": "attachment"})
        return self.data["attachment"].encode(), {
            "Content-Type": "text/csv", "Content-Disposition": 'attachment; filename="sample.csv"',
        }, url

    def multipart_post(self, *args, **kwargs):
        raise AssertionError("Offline fixture forbids uploads")
