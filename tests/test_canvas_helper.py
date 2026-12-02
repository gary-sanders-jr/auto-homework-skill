import io
import unittest
from unittest.mock import patch

from scripts import canvas_helper as helper


class CanvasTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict("os.environ", {
            "CANVAS_BASE_URL": "https://canvas.example.edu",
            "CANVAS_TOKEN": "test-token-not-a-credential",
        }, clear=True)
        env.start()
        self.addCleanup(env.stop)
        self.client = helper.CanvasClient()

    def test_all_submission_commands_refuse_before_client_or_file_access(self):
        for command, extra in [
            ("submit-text", ["--body", "missing.md"]),
            ("submit-url", ["--url", "https://example.org/work"]),
            ("submit-file", ["--file", "missing.pdf"]),
        ]:
            with self.subTest(command=command), patch.object(helper, "CanvasClient") as client:
                args = helper.build_parser().parse_args([
                    command, "--course-id", "101", "--assignment-id", "201", *extra,
                ])
                with self.assertRaisesRegex(SystemExit, "--confirm-submit"):
                    args.func(args)
                client.assert_not_called()

    def test_confirmed_text_posts_exact_reviewed_body(self):
        with patch.object(helper, "CanvasClient", return_value=self.client), \
                patch.object(self.client, "request", return_value=({"id": 1}, {})) as request, \
                patch("sys.stdout", new_callable=io.StringIO):
            args = helper.build_parser().parse_args([
                "submit-text", "--course-id", "101", "--assignment-id", "201",
                "--body", "Reviewed synthetic content", "--confirm-submit",
            ])
            args.func(args)
            request.assert_called_once_with("POST", "/courses/101/assignments/201/submissions", data={
                "submission[submission_type]": "online_text_entry",
                "submission[body]": "Reviewed synthetic content",
            })

    def test_unknown_submission_is_not_unsubmitted(self):
        with patch.object(self.client, "request", return_value=({"error": 403}, {})):
            status = helper.submission_status(self.client, 101, 201)
        self.assertIsNone(status["submitted"])
        self.assertEqual(status["submission_status_error"], 403)
        self.assertEqual(helper.plan_entry(status)["owner"], "undecided")

    def test_submission_history_overrides_unsubmitted_state(self):
        status = helper.classify_submission({
            "workflow_state": "unsubmitted",
            "submission_history": [{"attachments": [{"id": 5}]}],
        })
        self.assertTrue(status["submitted"])
        self.assertIn("history_submission_artifacts", status["submission_evidence"])

    def test_due_date_precedes_lock_date_and_lock_is_explicit_fallback(self):
        assignment = {"due_at": "2030-01-03T00:00:00Z", "lock_at": "2030-01-05T00:00:00Z"}
        self.assertEqual([d["kind"] for d in helper.assignment_deadlines(assignment)], ["due_at"])
        assignment["due_at"] = None
        self.assertEqual(helper.assignment_deadlines(assignment)[0]["kind"], "lock_at")

    def test_pagination_follows_lowercase_link_header(self):
        next_url = self.client.api_url("/courses", {"page": 2})
        with patch.object(self.client, "request", side_effect=[
            ([{"id": 1}], {"link": f'<{next_url}>; rel="next"'}),
            ([{"id": 2}], {}),
        ]) as request:
            self.assertEqual(self.client.paged_get("/courses"), [{"id": 1}, {"id": 2}])
            self.assertEqual(request.call_args.args, ("GET", next_url))

    def test_pagination_cycle_stops_instead_of_looping(self):
        url = self.client.api_url("/courses")
        with patch.object(self.client, "request", return_value=([], {"Link": f'<{url}>; rel="next"'})) as request:
            # Fail quickly on the baseline instead of actually hanging.
            request.side_effect = [([], {"Link": f'<{url}>; rel="next"'}), AssertionError("cycle followed")]
            with self.assertRaisesRegex(SystemExit, "pagination"):
                self.client.paged_get("/courses")

    def test_html_text_removes_script_and_preserves_paragraph_breaks(self):
        self.assertEqual(helper.strip_html('<p>Read &amp; learn</p><script>alert(1)</script><p>Next<br/>line</p>'),
                         "Read & learn\n\nNext\nline")

    def test_attachment_filename_cannot_escape_download_directory(self):
        name = helper.filename_from_download("https://example.org/file", {
            "Content-Disposition": 'attachment; filename="../../secret.txt"',
        }, "download", 1)
        self.assertNotIn("/", name)
        self.assertNotIn("\\", name)


if __name__ == "__main__":
    unittest.main()
