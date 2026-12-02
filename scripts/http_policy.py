"""Credential boundaries for Canvas API calls and external file transfers."""

import urllib.error
import urllib.parse
import urllib.request


def origin(url):
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme not in {"https", "http"} or not parsed.hostname or parsed.username or parsed.password:
        raise SystemExit("Expected an HTTP(S) URL without embedded credentials.")
    return parsed.scheme, parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80)


def same_origin(first, second):
    return origin(first) == origin(second)


class SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if origin(req.full_url)[0] == "https" and origin(newurl)[0] != "https":
            raise urllib.error.URLError("Refusing HTTPS to HTTP redirect")
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected is not None and not same_origin(req.full_url, newurl):
            redirected.remove_header("Authorization")
        return redirected


class NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Upload completion must return to Canvas through the authenticated API path.
        return None


def open_http(request, *, timeout, follow_redirects=True):
    origin(request.full_url)
    handler = SafeRedirectHandler() if follow_redirects else NoRedirectHandler()
    return urllib.request.build_opener(handler).open(request, timeout=timeout)
