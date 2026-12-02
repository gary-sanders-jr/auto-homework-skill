import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from demo.fixture_canvas import FixtureCanvas
from demo.run import run_demo
from scripts import canvas_helper as helper


class DemoTests(unittest.TestCase):
    def test_offline_scan_collect_and_submission_guard(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ", {}, clear=True):
            out = Path(tmp) / "demo"
            result = run_demo(out)
            self.assertEqual((result["assignment_count"], result["submitted"], result["unsubmitted"], result["unknown"]),
                             (3, 1, 1, 1))
            self.assertEqual(result["collected"], 1)
            self.assertEqual(result["write_requests"], 0)
            self.assertIn("--confirm-submit", result["submission_refused"])
            folders = list((out / "work").iterdir())
            self.assertEqual(len(folders), 1)
            for name in ["assignment.json", "description.html", "description.txt", "links.json", "draft_prompt.md", "draft_answer.md", "downloads/sample.csv"]:
                self.assertTrue((folders[0] / name).is_file(), name)
            self.assertIn("missing_confirmation,refuse", (folders[0] / "downloads/sample.csv").read_text())
            scan = json.loads((out / "scan.json").read_text())
            self.assertEqual(scan["assignments"][2]["deadline_kind"], "lock_at")
            self.assertIsNone(scan["assignments"][2]["submitted"])
            with self.assertRaises(FileExistsError):
                run_demo(out)

    def test_collect_selected_skips_unknown_done_and_unselected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            plan = {"assignments": [
                {"owner": "skill", "submitted": None, "assignment_id": 203},
                {"owner": "skill", "submitted": True, "assignment_id": 202},
                {"owner": "self", "submitted": False, "assignment_id": 201},
            ]}
            (root / "plan.json").write_text(json.dumps(plan))
            args = helper.build_parser().parse_args([
                "collect-selected", "--plan", str(root / "plan.json"), "--out-dir", str(root / "work"),
            ])
            with patch.object(helper, "CanvasClient", return_value=FixtureCanvas()), \
                    patch.object(helper, "collect_assignment") as collect, contextlib.redirect_stdout(io.StringIO()):
                args.func(args)
                collect.assert_not_called()

    def test_fixture_writes_fail_closed(self):
        with self.assertRaisesRegex(AssertionError, "forbids"):
            FixtureCanvas().request("POST", "/courses/101/assignments/201/submissions")

    def test_demo_ignores_real_environment_credentials(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ", {
            "CANVAS_BASE_URL": "https://not-used.invalid", "CANVAS_TOKEN": "do-not-read-this-sentinel",
        }):
            out = Path(tmp) / "demo"
            run_demo(out)
            for file in out.rglob("*"):
                if file.is_file():
                    self.assertNotIn("do-not-read-this-sentinel", file.read_text())
                    self.assertNotIn("not-used.invalid", file.read_text())
