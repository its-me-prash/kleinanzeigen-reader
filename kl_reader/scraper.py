"""
kleinanzeigen-reader — scraper.py

Fetches a kleinanzeigen.de listing page using a mobile iPhone User-Agent.
No Playwright, no external dependencies — pure Python urllib.
"""

import re
import json
import gzip
import io
import ssl
import urllib.request
import urllib.error
from http.cookiejar import CookieJar


_USER_AGENT = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "Version/17.4 Mobile/15E148 Safari/604.1"
)

_HEADERS = {
    "User-Agent": _USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate",
    "Referer": "https://www.kleinanzeigen.de/",
    "Cache-Control": "no-cache",
}


def _make_opener():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    jar = CookieJar()
    return urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(jar),
        urllib.request.HTTPSHandler(context=ctx),
        urllib.request.HTTPRedirectHandler(),
    )


def fetch(url: str, retries: int = 2) -> dict:
    """
    Fetch a kleinanzeigen.de listing URL and return raw HTML.

    Returns:
        {"success": True, "html": "...", "url": "..."}
        {"success": False, "error": "...", "url": "..."}
    """
    opener = _make_opener()

    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers=_HEADERS)
            resp = opener.open(req, timeout=30)
            data = resp.read()
            if resp.headers.get("Content-Encoding") == "gzip":
                data = gzip.GzipFile(fileobj=io.BytesIO(data)).read()
            html = data.decode("utf-8", errors="replace")

            if "kleinanzeigen.de" not in html and attempt < retries:
                continue

            return {"success": True, "html": html, "url": url}

        except urllib.error.HTTPError as e:
            if attempt == retries:
                return {"success": False, "error": f"HTTP {e.code}: {e.reason}", "url": url}
        except urllib.error.URLError as e:
            if attempt == retries:
                return {"success": False, "error": str(e.reason), "url": url}
        except Exception as e:
            if attempt == retries:
                return {"success": False, "error": str(e), "url": url}

    return {"success": False, "error": "Max retries exceeded", "url": url}
