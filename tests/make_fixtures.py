"""Build the fictional fixtures used by the tests (no real products)."""
import json
from pathlib import Path

HERE = Path(__file__).parent / "fixtures"


def card(pid, brand, name, price, rrp=None, prefix=""):
    if rrp:
        block = (f'<span class="product-price--new text-danger">€{price}</span> <span class="product-price--old '
                 f'text-decoration-line-through"><span class="priceWithCurrency">€{rrp}</span>'
                 '<span class="reductionShort"> RRP ²</span></span>')
    else:
        block = f"{prefix}€{price}"
    path = f"/en/p/{brand.lower()}-{name.lower().replace(' ', '-')}-{pid}"
    return f'''<div id="item-{pid}" class="col-4 item"><div class="item-wrapper">
<a href="{path}" class="text-decoration-none"><div class="product-image"></div></a>
<div class="pInfo"><a class="product-title" href="{path}">
<span class="product-title__producer">{brand}</span>
<span class="product-title__name">{name} <span class="d-none">(black)</span></span>
</a><div class="product-price">{block}</div></div></div></div>''', path


def category():
    c1, p1 = card(101, "Examplewerk", "Runner One", "129.95")
    c2, p2 = card(102, "Examplewerk", "Court Two", "88.00", rrp="109.95")
    c3, p3 = card(103, "Example Shop", "Voucher", "25.00", prefix="<span>from</span> ")
    ld = {"@context": "https://schema.org", "@type": "ItemList", "numberOfItems": 3,
          "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": "https://www.43einhalb.com" + p}
                              for i, p in enumerate([p1, p2, p3])]}
    return f'''<html><head><script type="application/ld+json">{json.dumps(ld)}</script></head><body>
<p class="text-muted">75 items found</p>{c1}{c2}{c3}<a href="/en/sneaker/page/2">2</a></body></html>'''


def product():
    variants = [{"@type": "Product", "name": "Court Two (black)", "sku": 2000 + i, "size": s,
                 "offers": {"@type": "Offer", "priceCurrency": "EUR", "price": "88.00",
                            "availability": "https://schema.org/" + ("InStock" if ok else "OutOfStock")}}
                for i, (s, ok) in enumerate([("40", True), ("41", False), ("42 2/3", True), ("44", False)])]
    ld = {"@context": "https://schema.org/", "@type": "ProductGroup", "name": "Court Two (black)",
          "url": "/en/p/examplewerk-court-two-102", "brand": {"@type": "Brand", "name": "Examplewerk"},
          "mpn": "EX-0002", "category": "Sneaker", "variesBy": "https://schema.org/size",
          "additionalProperty": [{"@type": "PropertyValue", "propertyID": "style", "value": "EX-0002"}],
          "hasVariant": variants}
    own, _ = card(102, "Examplewerk", "Court Two", "88.00", rrp="109.95")
    return f'''<html><head><script type="application/ld+json">{json.dumps(ld)}</script></head>
<body>{own}</body></html>'''


if __name__ == "__main__":
    HERE.mkdir(exist_ok=True)
    (HERE / "category_page.html").write_text(category(), encoding="utf-8")
    (HERE / "product_page.html").write_text(product(), encoding="utf-8")
    (HERE / "not_a_page.html").write_text("<html><body><h1>404</h1></body></html>", encoding="utf-8")
