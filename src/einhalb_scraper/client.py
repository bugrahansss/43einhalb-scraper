"""Fetch 43einhalb.com pages through the Scrape.do API.

43einhalb sits behind Cloudflare. A plain Scrape.do request (1 credit) often
works, but the datacenter pool can fail with a 502 ``ROTATION_FAILED``. Then
``super=true`` (residential/mobile proxies, 10 credits) gets the page. By
default the client tries plain first and, after the first rotation failure,
switches to ``super=true`` for the rest of the session. robots.txt
allows category and product pages and disallows search, cart and /files/;
this client only requests category and product pages and waits 2 seconds
between requests by default.
"""

from __future__ import annotations

import os
import time
from typing import Iterator, List, Optional

import requests

from .parser import PageError, absolute, category_url, parse_category, parse_product, total_items, total_pages

API_URL = "https://api.scrape.do/"
TOKEN_ENV = "SCRAPEDO_TOKEN"


class ScrapeError(RuntimeError):
    """Raised when a page cannot be fetched."""

    def __init__(self, message: str, status_code: Optional[int] = None):
        super().__init__(message)
        self.status_code = status_code


class EinhalbScraper:
    """Read 43einhalb.com categories and products.

    >>> scraper = EinhalbScraper(token="YOUR_SCRAPEDO_TOKEN")
    >>> scraper.category("sneaker/sale/men", pages=2)[:3]
    >>> scraper.product("/en/p/salomon-xt-4-og-black-desert-tan-1536656")["sizes_in_stock"]
    """

    def __init__(self, token: Optional[str] = None, delay: float = 2.0, timeout: float = 120.0,
                 retries: int = 2, session: Optional[requests.Session] = None, super_proxy: Optional[bool] = None):
        self.token = token or os.environ.get(TOKEN_ENV, "")
        if not self.token:
            raise ValueError(f"A Scrape.do API token is required. Pass token=... or set {TOKEN_ENV}.")
        self.delay = max(1.0, delay)
        self.timeout = timeout
        self.retries = max(0, retries)
        self.session = session or requests.Session()
        self._last = 0.0
        self.last_page_info: dict = {}
        # None = auto: plain first, switch to super=true after a rotation failure
        self.super_proxy = super_proxy
        self._auto = super_proxy is None
        self.credits_used = 0

    def fetch(self, url: str) -> str:
        """Raw HTML of ``url``. Anything but a 200 is an error."""
        last_error: Optional[ScrapeError] = None
        for attempt in range(self.retries + 1):
            params = {"token": self.token, "url": url}
            if self.super_proxy:
                params["super"] = "true"
            wait = self._last + self.delay - time.monotonic()
            if wait > 0:
                time.sleep(wait)
            try:
                response = self.session.get(API_URL, params=params, timeout=self.timeout)
            except requests.RequestException as exc:
                last_error = ScrapeError(f"Request failed: {exc}")
            else:
                self._last = time.monotonic()
                if response.status_code == 200 and response.text:
                    self.credits_used += int(response.headers.get("scrape.do-request-cost", 0) or 0)
                    return response.text
                if (response.status_code == 502 and self._auto and not self.super_proxy
                        and "ROTATION_FAILED" in response.text):
                    self.super_proxy = True  # residential from now on
                    last_error = ScrapeError("Datacenter rotation failed; switching to super=true", 502)
                    continue
                last_error = ScrapeError(f"Request failed with status {response.status_code}",
                                         status_code=response.status_code)
                if 400 <= response.status_code < 500 and response.status_code != 429:
                    break
            self._last = time.monotonic()
            if attempt < self.retries:
                time.sleep(2 * (attempt + 1))
        assert last_error is not None
        raise last_error

    def category_page(self, path: str, page: int = 1) -> List[dict]:
        """The 36 (or fewer) products of one category page."""
        html = self.fetch(category_url(path, page))
        self.last_page_info = {"total_items": total_items(html), "total_pages": total_pages(html)}
        return parse_category(html)

    def iter_category(self, path: str, pages: int = 1) -> Iterator[dict]:
        seen = set()
        for page in range(1, max(1, pages) + 1):
            try:
                rows = self.category_page(path, page)
            except PageError:
                return
            for row in rows:
                if row["product_id"] in seen:
                    continue
                seen.add(row["product_id"])
                row["page"] = page
                yield row
            total = self.last_page_info.get("total_pages")
            if not rows or (total and page >= total):
                return

    def category(self, path: str, pages: int = 1) -> List[dict]:
        return list(self.iter_category(path, pages))

    def product(self, url: str) -> dict:
        """Price, RRP, style code and per-size stock of one product."""
        url = absolute(url)
        return parse_product(self.fetch(url), url)

    def products(self, path: str, pages: int = 1, limit: Optional[int] = None) -> List[dict]:
        """Open every product of a category (up to ``limit``) and read its sizes."""
        out = []
        for row in self.iter_category(path, pages):
            if limit is not None and len(out) >= limit:
                break
            detail = self.product(row["url"])
            if detail["rrp"] is None and row.get("rrp"):
                detail["rrp"] = row["rrp"]
                detail["discount_pct"] = row["discount_pct"]
            out.append(detail)
        return out
