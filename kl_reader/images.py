"""
kleinanzeigen-reader — images.py

Downloads images from the Kleinanzeigen CDN.
No auth required — only a Referer header needed.
"""

import os
import ssl
import urllib.request
from typing import Optional


_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1"
    ),
    "Referer": "https://www.kleinanzeigen.de/",
}

# Image size rules
RULES = {
    "thumb":  "$_57.AUTO",   # ~200px
    "medium": "$_59.AUTO",   # 720px  (default)
    "full":   "$_2.AUTO",    # full size
}


def download(urls: list, output_dir: str, size: str = "medium") -> list:
    """
    Download a list of image URLs to output_dir.

    Returns list of saved file paths.
    """
    os.makedirs(output_dir, exist_ok=True)
    rule = RULES.get(size, RULES["medium"])
    saved = []

    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    for i, url in enumerate(urls):
        # Replace rule parameter
        base = url.split("?")[0]
        final_url = f"{base}?rule={rule}"
        filename  = os.path.join(output_dir, f"image_{i+1:02d}.jpg")

        try:
            req = urllib.request.Request(final_url, headers=_HEADERS)
            with urllib.request.urlopen(req, context=ctx, timeout=15) as resp:
                with open(filename, "wb") as f:
                    f.write(resp.read())
            saved.append(filename)
        except Exception:
            pass  # Skip failed images silently

    return saved
