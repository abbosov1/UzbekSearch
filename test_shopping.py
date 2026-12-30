"""Tests use the frozen benchmark, independently of local price refreshes."""

import pytest
import shopping


@pytest.fixture(autouse=True)
def frozen(monkeypatch, tmp_path):
    monkeypatch.setattr(shopping, "snapshots", lambda: iter(()))
    monkeypatch.setattr(shopping, "DB", tmp_path / "sample.db")
    shopping.catalog.cache_clear()
    yield
    shopping.catalog.cache_clear()


def test_query():
    x = shopping.product_search("mackbook 1000 dollargacha")
    assert x["count"] == 15
    assert all(v["price"] <= x["cap"] for v in x["items"])
    assert not shopping.product_search("macbook pro 1000 usd")["items"]
    assert shopping.product_search("MacBook Air $1000")["minimum"] == 14905000


def test_requirements_and_page():
    d = shopping.product_search(
        "Manga programming uchun 800 dollargacha, kamida 16 GB RAM, batareyasi yaxshi noutbuk topib ber"
    )
    assert d["items"] and d["notes"]
    assert all(v["ram"] >= 16 and v["dollars"] <= 800 for v in d["items"])
    a = shopping.product_search("noutbuk", limit=2)
    b = shopping.product_search("noutbuk", limit=2, offset=2)
    assert len({v["id"] for v in a["items"] + b["items"]}) == 4


def test_matching_and_watch():
    assert shopping.specs("Lenovo 16GB/512GB") == (16, 512)
    assert shopping.specs("MacBook 16 M5 Max 48/2TB") == (48, 2048)
    p = shopping.product_search("macbook")["items"][0]
    assert shopping.watch(p["id"], p["price"])[0]["active"]
    assert shopping.watch(p["id"], 0) == []
    with pytest.raises(ValueError):
        shopping.watch("missing", 500)


def test_monthly_payment_not_cash_price():
    from price_language import UNSUPPORTED_MONTHLY_PAYMENT

    for q in ["noutbuk oyiga 500 ming so‘mgacha","noutbuk 500 ming so‘m/oy","ноутбук до 500 000 сум в месяц","noutbuk 10 mln so‘mgacha, oyiga 500 ming so‘m","ноутбук ойига 500 минг сўм","noutbuk 500 ming so‘m oyiga","noutbuk oyiga 100 dollardan oshmasin","ноутбук в месяц до 500 000 сум","noutbuk $100/oy","noutbuk 500 minggacha / oy","noutbuk 500 ming so‘m / ой","noutbuk 16 GB RAM oyiga 500 ming so‘m","noutbuk oyiga 500 ming"]:
        with pytest.raises(ValueError, match=UNSUPPORTED_MONTHLY_PAYMENT):
            shopping.product_search(q)
    assert shopping.product_search("noutbuk 10 mln so‘mgacha")["cap"] == 10000000
