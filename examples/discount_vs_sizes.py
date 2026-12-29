"""Do deeper discounts mean fewer sizes left? Compare discount and size stock on a sale category."""
from einhalb_scraper import EinhalbScraper

scraper = EinhalbScraper()
rows = scraper.products("sneaker/sale/men", pages=1, limit=20)
for p in sorted(rows, key=lambda r: r["discount_pct"] or 0, reverse=True):
    print(f'{(p["discount_pct"] or 0):5.1f}%  {p["sizes_in_stock"]:>2}/{p["sizes_total"]:<2}  {p["brand"]} {p["name"][:40]}')
