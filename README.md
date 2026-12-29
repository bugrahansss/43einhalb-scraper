# 43einhalb-scraper

Read [43einhalb](https://www.43einhalb.com/en) (German sneaker store, Fulda) with Python: category listings with price, crossed-out RRP and discount, and product pages with style code and **stock per size**.

Requests go through [Scrape.do](https://scrape.do/?utm_source=github&utm_medium=readme&utm_campaign=43einhalb-scraper). 43einhalb sits behind Cloudflare; the client tries a plain request first (1 credit) and switches to `super=true` (residential proxies, 10 credits) after the first datacenter rotation failure.

```bash
pip install 43einhalb-scraper
export SCRAPEDO_TOKEN=your_token

43einhalb-scraper category sneaker/sale/men --pages 2 -f csv -o sale_men.csv
43einhalb-scraper product /en/p/asics-sportstyle-gt-2160-white-cream-1504136
43einhalb-scraper products sneaker/sale/women --max 20 -f csv -o sizes.csv
```

```python
from einhalb_scraper import EinhalbScraper

scraper = EinhalbScraper()          # reads SCRAPEDO_TOKEN
for row in scraper.category("sneaker/sale/men")[:10]:
    p = scraper.product(row["url"])
    in_stock = [s["size"] for s in p["sizes"] if s["in_stock"]]
    print(p["brand"], p["name"], p["price"], row["rrp"], f'{p["sizes_in_stock"]}/{p["sizes_total"]}', in_stock)
```

## Where the data is

| Page | What it holds |
|---|---|
| Category `/en/sneaker`, `/en/sneaker/sale/men`, `/en/sneaker/page/2` | JSON-LD `ItemList` with the 36 product URLs of the page, a product card per product (brand, name, price, crossed-out RRP), and "N items found" |
| Product `/en/p/<slug>-<id>` | JSON-LD `ProductGroup`: brand, style code (`mpn`), category, and one `Product` per size with its own price and `InStock`/`OutOfStock` |

### Listing fields

`product_id, brand, name, price, rrp, discount_pct, on_sale, price_from, url, page`

### Product fields

`product_id, brand, name, style_code, category, price, rrp, discount_pct, sizes_total, sizes_in_stock, in_stock_share, url`, plus `sizes` (list of `size, sku, price, in_stock`).

## Things that will trip you up

- **Plain requests can stop working mid-day.** In our test, plain Scrape.do requests worked at first, then failed with 502 `ROTATION_FAILED` after ~57 seconds each. `super=true` returned the same pages in about 7 seconds. The client switches automatically; pass `super_proxy=True` (CLI `--super`) to start there, or `super_proxy=False` to never pay for residential.
- **The RRP is only on the product card.** The product JSON-LD has the current price, not the recommended retail price. `products()` fills `rrp` from the listing card; `product()` looks for the product's own card on the page.
- **Size labels are not one format.** adidas uses thirds (`40 2/3`), ASICS and New Balance use comma halves (`37,5`), Autry whole numbers. Normalise before comparing sizes across brands.
- **`sizes_total` is the store's size run, not a standard grid.** An Autry Medalist lists 8 sizes, an adidas ZX 8000 lists 21. Compare `in_stock_share`, not raw counts.
- **Colour names can be German on the English store** (`weiß / schwarz`).

## Responsible use

robots.txt allows category and product pages and disallows search, cart and `/files/`; the client requests only category and product pages, 2 seconds apart by default. It reads product data only, not the store's reviews. Read 43einhalb's terms before commercial or large-scale use. This is not legal advice.

## Development

```bash
pip install -e . pytest
pytest            # offline, fictional fixtures
```

MIT licence.
