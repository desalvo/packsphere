"""Common URL checks for PackSphere's outbound HTTP requests."""

from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request


def http_request(url: str, *, allow_http: bool = False, **kwargs) -> Request:
    """Check the final URL before attaching headers or sending data."""
    if any(ord(ch) < 33 or ord(ch) == 127 for ch in url) or "\\" in url:
        raise ValueError("Unsafe HTTP URL")
    parsed = urlsplit(url)
    if (
        parsed.scheme not in ({"https", "http"} if allow_http else {"https"})
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.fragment
    ):
        raise ValueError("Expected HTTP(S) URL without credentials or fragment")
    return Request(url, **kwargs)  # noqa: S310 - only the HTTP(S) schemes allowed above


class NoRedirect(HTTPRedirectHandler):
    """Stop urllib forwarding a token or request body to a redirected endpoint."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None
