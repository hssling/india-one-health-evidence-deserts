"""OpenAlex API keys of the author, read from a local file and never printed, logged or committed.

The file may hold several keys (one per account). They are used in order: the first until OpenAlex refuses it for
budget (HTTP 429), then the next. Keys go in the Authorization header, never in URLs, so they cannot appear in logs
or in cached file names. Without the file, requests are keyless (small shared daily budget, no cursor paging).
"""
import os
import re

KEY_FILE = r"D:/API keys/Open Alex.txt"


class KeyRing:
    def __init__(self, path=KEY_FILE):
        self.keys = re.findall(r"[A-Za-z0-9_\-]{20,}", open(path, encoding="utf-8-sig").read()) if os.path.exists(path) else []
        self.i = 0

    def header(self):
        """Authorization header for the current key ({} when keyless or all keys are spent)."""
        return {"Authorization": "Bearer " + self.keys[self.i]} if self.i < len(self.keys) else {}

    def rotate(self):
        """Move to the next key after a budget refusal; False when none is left."""
        self.i += 1
        return self.i < len(self.keys)

    def status(self):
        return f"OpenAlex key {min(self.i + 1, len(self.keys))} of {len(self.keys)}" if self.keys else "OpenAlex keyless"


def open_url(url, headers, keys=None, timeout=90):
    """Open a URL; the OpenAlex key is attached only when the host is api.openalex.org, and as an unredirected header
    so that it is not forwarded if the response redirects elsewhere."""
    import urllib.parse
    import urllib.request
    req = urllib.request.Request(url, headers={k: v for k, v in headers.items() if k.lower() != "authorization"})
    if keys is not None and urllib.parse.urlparse(url).hostname == "api.openalex.org":
        for k, v in keys.header().items():
            req.add_unredirected_header(k, v)
    return urllib.request.urlopen(req, timeout=timeout).read()

