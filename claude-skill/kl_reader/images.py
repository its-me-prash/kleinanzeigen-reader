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

# Image size rules — empirically verified 2026-08-01 (see references/mobile-api.md §5).
# `$_57` is the LARGEST rule (1600x1096), not a thumbnail. `.JPG` forces JPEG
# (readable everywhere); `.AUTO` serves AVIF (smaller, needs an AVIF viewer).
RULES = {
    "thumb":  "$_59.JPG",    # 960 x 658
    "medium": "$_45.JPG",    # 1200 x 822
    "large":  "$_57.JPG",    # 1600 x 1096  (default — best readable)
    "full":   "$_2.JPG",     # original / full size
}
DEFAULT_SIZE = "large"


def download(urls: list, output_dir: str, size: str = DEFAULT_SIZE) -> list:
    """
    Download a list of image URLs to output_dir at the requested size.

    Returns list of saved file paths.
    """
    os.makedirs(output_dir, exist_ok=True)
    rule = RULES.get(size, RULES[DEFAULT_SIZE])
    ext  = "jpg" if ".JPG" in rule else "avif"
    saved = []

    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    for i, url in enumerate(urls):
        # Swap in the requested rule regardless of what the URL already carried.
        base = url.split("?")[0]
        final_url = f"{base}?rule={rule}"
        filename  = os.path.join(output_dir, f"image_{i+1:02d}.{ext}")

        try:
            req = urllib.request.Request(final_url, headers=_HEADERS)
            with urllib.request.urlopen(req, context=ctx, timeout=15) as resp:
                data = resp.read()
            if len(data) > 1500:  # skip 1x1 pixels / error placeholders
                with open(filename, "wb") as f:
                    f.write(data)
                saved.append(filename)
        except Exception:
            pass  # Skip failed images silently

    return saved
