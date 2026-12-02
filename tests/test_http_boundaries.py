import io
import json
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

from scripts import canvas_helper as helper
from scripts.http_policy import SafeRedirectHandler, same_origin


class Response(io.BytesIO):
    def __init__(self, payload=None, headers=None, url="https://canvas.example.edu/file"):
        super().__init__(json.dumps(payload).encode() if payload is not None else b"")
        self.headers = headers or {}
        self.url = url

    def geturl(self):
        return self.url


class HttpBoundaryTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict("os.environ", {
            "CANVAS_BASE_URL": "https://canvas.example.edu", "CANVAS_TOKEN": "synthetic-test-token",
        }, clear=True)
        env.start()
        self.addCleanup(env.stop)
        self.client = helper.CanvasClient()

    def test_external_api_url_is_rejected_before_network(self):
        with patch.object(helper, "open_http") as network:
            for url in ["https://other.example/api/v1/courses", "https://canvas.example.edu.evil.invalid/",
                        "https://canvas.example.edu:8443/api/v1/courses"]:
                with self.subTest(url=url), self.assertRaisesRegex(SystemExit, "origin"):
                    self.client.request("GET", url)
            network.assert_not_called()

    def test_explicit_default_port_is_same_origin(self):
        self.assertTrue(same_origin("https://canvas.example.edu", "https://canvas.example.edu:443/files/1"))

    def test_non_http_download_is_rejected_before_network(self):
        with patch.object(helper, "open_http") as network:
            with self.assertRaisesRegex(SystemExit, "HTTP"):
                self.client.download("file:///etc/passwd")
            network.assert_not_called()

    def test_external_download_has_no_canvas_token(self):
        with patch.object(helper, "open_http", return_value=Response()) as network:
            self.client.download("https://files.example/data.csv")
            self.assertIsNone(network.call_args.args[0].get_header("Authorization"))

    def test_upload_body_has_no_canvas_token(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "sample.txt"
            file.write_text("synthetic content")
            with patch.object(helper, "open_http", return_value=Response({"id": 7})) as network:
                self.client.multipart_post("https://uploads.example/", {"key": "sample"}, "file", str(file))
                self.assertIsNone(network.call_args.args[0].get_header("Authorization"))

    def test_same_origin_api_keeps_token_and_timeout(self):
        with patch.object(helper, "open_http", return_value=Response([])) as network:
            self.client.request("GET", "/courses")
            self.assertEqual(network.call_args.args[0].get_header("Authorization"), "Bearer synthetic-test-token")
            self.assertEqual(network.call_args.kwargs["timeout"], 30)

    def test_cross_origin_redirect_strips_token(self):
        request = urllib.request.Request("https://canvas.example.edu/file", headers={"Authorization": "Bearer test"})
        redirected = SafeRedirectHandler().redirect_request(request, None, 302, "Found", {}, "https://cdn.example/file")
        self.assertIsNone(redirected.get_header("Authorization"))
        with self.assertRaises(urllib.error.URLError):
            SafeRedirectHandler().redirect_request(request, None, 302, "Found", {}, "http://canvas.example.edu/file")

    def test_upload_redirect_is_confirmed_via_canvas_api(self):
        location = "https://canvas.example.edu/api/v1/files/7/create_success"
        redirect = urllib.error.HTTPError("https://uploads.example/", 303, "See Other", {"Location": location}, io.BytesIO())
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "sample.txt"
            file.write_text("synthetic content")
            with patch.object(helper, "open_http", side_effect=[redirect, Response({"id": 7})]) as network:
                result = helper.complete_file_upload(self.client, {"upload_url": "https://uploads.example/"}, str(file))
                self.assertEqual(result["id"], 7)
                upload, confirmation = network.call_args_list
                self.assertFalse(upload.kwargs["follow_redirects"])
                self.assertIsNone(upload.args[0].get_header("Authorization"))
                self.assertEqual(confirmation.args[0].full_url, location)
                self.assertEqual(confirmation.args[0].get_method(), "GET")
                self.assertEqual(confirmation.args[0].get_header("Authorization"), "Bearer synthetic-test-token")

    def test_api_failure_is_explicit_and_not_retried(self):
        for status in [401, 403, 429, 500]:
            with self.subTest(status=status):
                error = urllib.error.HTTPError(self.client.api_url("/courses"), status, "failure", {}, io.BytesIO(b"{}"))
                with patch.object(helper, "open_http", side_effect=error) as network:
                    with self.assertRaisesRegex(SystemExit, str(status)):
                        self.client.request("POST", "/courses", data={"example": "value"})
                    self.assertEqual(network.call_count, 1)

    def test_read_failure_can_be_reported_as_unknown(self):
        error = urllib.error.HTTPError(self.client.api_url("/courses"), 403, "Forbidden", {}, io.BytesIO(b"{}"))
        with patch.object(helper, "open_http", side_effect=error):
            payload, _ = self.client.request("GET", "/courses", raise_errors=False)
        self.assertEqual(payload["error"], 403)

    def test_timeout_is_explicit(self):
        with patch.object(helper, "open_http", side_effect=TimeoutError("timed out")) as network:
            with self.assertRaisesRegex(SystemExit, "Could not reach Canvas"):
                self.client.request("GET", "/courses")
            self.assertEqual(network.call_count, 1)

    def test_failed_attachment_download_is_not_reported_as_success(self):
        error = urllib.error.HTTPError("https://files.example/sample.csv", 404, "Not found", {}, io.BytesIO())
        with patch.object(helper, "open_http", side_effect=error):
            with self.assertRaisesRegex(SystemExit, "Download error 404"):
                self.client.download("https://files.example/sample.csv")

    def test_invalid_json_does_not_look_like_an_empty_success(self):
        response = Response()
        response.write(b"<html>login required</html>")
        response.seek(0)
        with patch.object(helper, "open_http", return_value=response):
            with self.assertRaisesRegex(SystemExit, "invalid JSON"):
                self.client.request("GET", "/courses")


if __name__ == "__main__":
    unittest.main()
