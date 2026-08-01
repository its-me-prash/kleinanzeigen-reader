"""kleinanzeigen-reader — read and analyze kleinanzeigen.de listings."""

__version__ = "2.2.0"
__author__  = "its-me-prash"
__license__ = "MIT"

from kl_reader.scraper   import fetch
from kl_reader.extractor import extract
from kl_reader.analyzer  import get_flags, get_rating
from kl_reader.comparator import compare
from kl_reader.images    import download
from kl_reader.signals   import (
    view_counter, seller_portfolio, seller_other_ads,
    detect_status, price_reduction, PriceTracker, ad_id,
)
from kl_reader.auth      import Session, AuthError

__all__ = [
    "fetch", "extract", "get_flags", "get_rating", "compare", "download",
    "view_counter", "seller_portfolio", "seller_other_ads",
    "detect_status", "price_reduction", "PriceTracker", "ad_id",
    "Session", "AuthError",
]
