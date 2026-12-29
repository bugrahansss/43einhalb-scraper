"""Command line: 43einhalb-scraper category|product|products ..."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from typing import List

from .client import EinhalbScraper, ScrapeError
from .parser import LISTING_FIELDS, PRODUCT_FIELDS, PageError


def _write(rows: List[dict], fields: List[str], fmt: str, out) -> None:
    if fmt == "json":
        json.dump(rows, out, ensure_ascii=False, indent=2)
        out.write("\n")
        return
    extra = [k for r in rows for k in r if k not in fields]
    cols = fields + [k for i, k in enumerate(extra) if k not in extra[:i]]
    w = csv.DictWriter(out, fieldnames=cols, extrasaction="ignore")
    w.writeheader()
    for r in rows:
        w.writerow({k: (" | ".join(f"{s['size']}:{'in' if s['in_stock'] else 'out'}" for s in v)
                        if k == "sizes" else v) for k, v in r.items()})


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="43einhalb-scraper", description="Read 43einhalb.com through Scrape.do.")
    ap.add_argument("--token", help="Scrape.do token (default: $SCRAPEDO_TOKEN)")
    ap.add_argument("--delay", type=float, default=2.0, help="seconds between requests (default 2)")
    ap.add_argument("--super", dest="super_proxy", action="store_true", default=None,
                    help="always use super=true (residential proxies, 10 credits/page); default: auto")
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("category", help="products listed in a category, e.g. sneaker/sale/men")
    c.add_argument("path")
    c.add_argument("--pages", type=int, default=1)
    p = sub.add_parser("product", help="sizes and stock of one product URL")
    p.add_argument("url")
    ps = sub.add_parser("products", help="open the products of a category and read their sizes")
    ps.add_argument("path")
    ps.add_argument("--pages", type=int, default=1)
    ps.add_argument("--max", type=int, default=None)
    for s in (c, p, ps):
        s.add_argument("-f", "--format", choices=["csv", "json"], default="json")
        s.add_argument("-o", "--output")
    a = ap.parse_args(argv)
    try:
        scraper = EinhalbScraper(token=a.token, delay=a.delay, super_proxy=a.super_proxy)
        if a.cmd == "category":
            rows, fields = scraper.category(a.path, a.pages), LISTING_FIELDS + ["page"]
        elif a.cmd == "product":
            rows, fields = [scraper.product(a.url)], PRODUCT_FIELDS
        else:
            rows, fields = scraper.products(a.path, a.pages, a.max), PRODUCT_FIELDS
    except (ScrapeError, PageError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    out = open(a.output, "w", newline="", encoding="utf-8") if a.output else sys.stdout
    try:
        _write(rows, fields, a.format, out)
    finally:
        if a.output:
            out.close()
    print(f"{len(rows)} rows, {scraper.credits_used} credits", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
