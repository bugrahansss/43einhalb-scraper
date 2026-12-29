from pathlib import Path

import pytest

from einhalb_scraper import PageError, category_url, parse_category, parse_product, total_items, total_pages

F = Path(__file__).parent / "fixtures"


def read(name):
    return (F / name).read_text(encoding="utf-8")


def test_category_url():
    assert category_url("sneaker/sale/men") == "https://www.43einhalb.com/en/sneaker/sale/men"
    assert category_url("/en/sneaker/", 3) == "https://www.43einhalb.com/en/sneaker/page/3"
    assert category_url("https://www.43einhalb.com/en/sneaker/page/2", 4) == "https://www.43einhalb.com/en/sneaker/page/4"


def test_category():
    page = read("category_page.html")
    rows = parse_category(page)
    assert [r["product_id"] for r in rows] == [101, 102, 103]
    assert rows[0]["brand"] == "Examplewerk" and rows[0]["price"] == 129.95 and not rows[0]["on_sale"]
    assert rows[1]["rrp"] == 109.95 and rows[1]["discount_pct"] == 20.0 and rows[1]["on_sale"]
    assert rows[2]["price_from"] is True
    assert total_items(page) == 75 and total_pages(page) == 3


def test_product():
    p = parse_product(read("product_page.html"), "https://www.43einhalb.com/en/p/examplewerk-court-two-102")
    assert p["product_id"] == 102 and p["brand"] == "Examplewerk" and p["style_code"] == "EX-0002"
    assert p["sizes_total"] == 4 and p["sizes_in_stock"] == 2 and p["in_stock_share"] == 0.5
    assert p["price"] == 88.0 and p["rrp"] == 109.95 and p["discount_pct"] == 20.0
    assert p["sizes"][2]["size"] == "42 2/3"


def test_not_a_page():
    with pytest.raises(PageError):
        parse_category(read("not_a_page.html"))
    with pytest.raises(PageError):
        parse_product(read("not_a_page.html"))
