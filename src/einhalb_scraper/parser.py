"""Parse 43einhalb.com category and product pages.

43einhalb is a German sneaker store (Fulda). Its pages are server-rendered:

* A **category page** (``/en/sneaker``, ``/en/sneaker/sale/men``,
  ``/en/sneaker/page/2``) carries an ``ItemList`` JSON-LD with the 36 products
  of that page, a product card per product (brand, name, price, and the
  crossed-out RRP when the product is reduced) and an "N items found" count.
* A **product page** (``/en/p/<slug>-<id>``) carries a ``ProductGroup``
  JSON-LD with brand, style code, category and one ``Product`` per size, each
  with its own price and ``InStock``/``OutOfStock`` availability.

Only product data is read. The store's own reviews are not touched.
"""

from __future__ import annotations

import html as _html
import json
import re
from typing import Dict, List, Optional

BASE = "https://www.43einhalb.com"
PER_PAGE = 36

LISTING_FIELDS = ["product_id", "brand", "name", "price", "rrp", "discount_pct", "on_sale", "price_from", "url"]
PRODUCT_FIELDS = ["product_id", "brand", "name", "style_code", "category", "price", "rrp", "discount_pct",
                  "sizes_total", "sizes_in_stock", "in_stock_share", "sizes", "url"]

_CARD_START = re.compile(r'(?=<div id="item-\d+")')
_LD = re.compile(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', re.S)


class PageError(ValueError):
    """Raised when a page is not a 43einhalb page we can read."""


def absolute(url: str) -> str:
    if url.startswith("http"):
        return url
    return BASE + ("" if url.startswith("/") else "/") + url


def category_url(path: str, page: int = 1) -> str:
    """'sneaker/sale/men', 2 -> https://www.43einhalb.com/en/sneaker/sale/men/page/2"""
    path = path.strip()
    if path.startswith("http"):
        path = re.sub(r"^https?://[^/]+", "", path)
    path = re.sub(r"/page/\d+/?$", "", path).strip("/")
    if not path.startswith("en/") and path != "en":
        path = "en/" + path
    url = f"{BASE}/{path}"
    return url if page <= 1 else f"{url}/page/{page}"


def product_id(url: str) -> Optional[int]:
    m = re.search(r"-(\d+)/?(?:[?#].*)?$", url or "")
    return int(m.group(1)) if m else None


def euro(text: Optional[str]) -> Optional[float]:
    """'€1,299.95' -> 1299.95 (the English pages use a dot for cents)."""
    if not text:
        return None
    m = re.search(r"\d[\d,]*(?:\.\d+)?", text)
    return float(m.group().replace(",", "")) if m else None


def _text(fragment: str) -> str:
    return re.sub(r"\s+", " ", _html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def _ld_blocks(page: str) -> List[dict]:
    out = []
    for block in _LD.findall(page):
        try:
            out.append(json.loads(block))
        except ValueError:
            continue
    return out


def _discount(price: Optional[float], rrp: Optional[float]) -> Optional[float]:
    if price is None or not rrp or rrp <= price:
        return None
    return round(100 * (1 - price / rrp), 1)


def _cards(page: str) -> Dict[str, dict]:
    """Every product card on the page, keyed by product path."""
    cards: Dict[str, dict] = {}
    for card in _CARD_START.split(page)[1:]:
        href = re.search(r'href="(/[a-z]{2}/p/[^"]+)"', card)
        price_block = re.search(r'<div class="product-price[^"]*">(.*?)</div>', card, re.S)
        if not href or not price_block:
            continue
        block = price_block.group(1)
        new = re.search(r'product-price--new[^>]*>(.*?)</span>', block, re.S)
        old = re.search(r'product-price--old.*?priceWithCurrency">(.*?)</span>', block, re.S)
        price = euro(_text(new.group(1))) if new else euro(_text(block))
        rrp = euro(_text(old.group(1))) if old else None
        producer = re.search(r'product-title__producer">(.*?)</span>', card, re.S)
        name = re.search(r'product-title__name">(.*?)</span>\s*</a>', card, re.S)
        path = href.group(1).split("?")[0]
        cards.setdefault(path, {
            "product_id": product_id(path),
            "brand": _text(producer.group(1)) if producer else None,
            "name": _text(name.group(1)) if name else None,
            "price": price,
            "rrp": rrp,
            "discount_pct": _discount(price, rrp),
            "on_sale": rrp is not None,
            "price_from": bool(re.search(r"<span>\s*from\s*</span>", block)),
            "url": absolute(path),
        })
    return cards


def total_items(page: str) -> Optional[int]:
    m = re.search(r"([\d,.]+)\s+items? found", page)
    return int(re.sub(r"[,.]", "", m.group(1))) if m else None


def total_pages(page: str) -> Optional[int]:
    n = total_items(page)
    if n is not None:
        return max(1, -(-n // PER_PAGE))
    pages = [int(p) for p in re.findall(r'/page/(\d+)"', page)]
    return max(pages) if pages else None


def parse_category(page: str) -> List[dict]:
    """The products of one category page, in page order."""
    item_list = next((b for b in _ld_blocks(page) if b.get("@type") == "ItemList"), None)
    if item_list is None:
        raise PageError("No ItemList in this page (not a category page?)")
    cards = _cards(page)
    rows = []
    for el in item_list.get("itemListElement", []):
        url = el.get("url") or ""
        path = re.sub(r"^https?://[^/]+", "", url).split("?")[0]
        row = dict(cards.get(path) or {"product_id": product_id(path), "brand": None, "name": None, "price": None,
                                       "rrp": None, "discount_pct": None, "on_sale": False, "price_from": False})
        row["url"] = absolute(path)
        rows.append(row)
    return rows


def is_product_page(page: str) -> bool:
    return any(b.get("@type") == "ProductGroup" for b in _ld_blocks(page))


def parse_product(page: str, url: Optional[str] = None) -> dict:
    """Brand, style code, price, RRP and per-size stock of one product page."""
    group = next((b for b in _ld_blocks(page) if b.get("@type") == "ProductGroup"), None)
    if group is None:
        raise PageError("No ProductGroup in this page (not a product page?)")
    path = re.sub(r"^https?://[^/]+", "", url or group.get("url") or "").split("?")[0]
    sizes = []
    for v in group.get("hasVariant") or []:
        offer = v.get("offers") or {}
        sizes.append({
            "size": str(v.get("size") or "").strip(),
            "sku": v.get("sku"),
            "price": euro(str(offer.get("price"))) if offer.get("price") is not None else None,
            "in_stock": str(offer.get("availability", "")).endswith("InStock"),
        })
    prices = [s["price"] for s in sizes if s["price"] is not None]
    price = min(prices) if prices else None
    style = group.get("mpn")
    for prop in group.get("additionalProperty") or []:
        if prop.get("propertyID") == "style":
            style = prop.get("value") or style
    own = _cards(page).get(path) if path else None
    rrp = own["rrp"] if own else None
    in_stock = sum(s["in_stock"] for s in sizes)
    brand = (group.get("brand") or {}).get("name") if isinstance(group.get("brand"), dict) else group.get("brand")
    return {
        "product_id": product_id(path) if path else None,
        "brand": brand,
        "name": _html.unescape(group.get("name") or ""),
        "style_code": style,
        "category": group.get("category"),
        "price": price,
        "rrp": rrp,
        "discount_pct": _discount(price, rrp),
        "sizes_total": len(sizes),
        "sizes_in_stock": in_stock,
        "in_stock_share": round(in_stock / len(sizes), 3) if sizes else None,
        "sizes": sizes,
        "url": absolute(path) if path else None,
    }
