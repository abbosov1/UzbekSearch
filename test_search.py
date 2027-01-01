from fastapi.testclient import TestClient

from app import app, engine
from benchmark import cases
from search import parse

client = TestClient(app)


def test_affordable_headphones():
    for q in [
        "до 300000 беспроводные наушники",
        "300 minggacha simsiz quloqchin",
        "симсиз қулоқчин 300000 гача",
    ]:
        r = client.get("/search", params={"q": q}).json()
        assert r["cap"] == 300000
        assert all(item["price"] <= 300000 for item in r["results"])
        assert "quloqchin" in r["results"][0]["title"].lower()


def test_price_is_not_a_model_number():
    assert parse("JBL 760NC")[1] is None
    assert parse("noutbuk 4,5 mln gacha")[1] == 4500000
    assert client.get("/search", params={"q": "300 minggacha"}).status_code == 422
    assert client.get("/search", params={"q": "1 gacha dazmol"}).json()["results"] == []


def test_query_set_and_modes():
    assert all(labels for _, _, labels in cases(engine))
    assert (
        client.get("/search", params={"q": "televizor", "mode": "other"}).status_code
        == 422
    )
    assert (
        client.get("/search", params={"q": "televizor", "k": 10000}).status_code == 422
    )


def test_budget_regression_macbook():
    for q in [
        "mackbook 1000 dollargacha",
        "макбук 1000 долларгача",
        "mac book 1,000 USD",
        "макбук до 1000 долларов",
        "macbook $1,000",
        "makbuk 1k$ gacha",
        "macbook 1000$gacha",
    ]:
        r = client.get("/search", params={"q": q, "k": 50}).json()
        assert r["cap"] == 12_118_670 and r["currency"] == "USD"
        assert len(r["results"]) == 15
        assert r["results"][0]["price"] == 9_309_000
        assert [x["price"] for x in r["results"]] == sorted(
            x["price"] for x in r["results"]
        )
        for item in r["results"]:
            assert "macbook neo" in item["title"].casefold()
            assert item["price"] <= r["cap"]
            assert item["url"].startswith(
                ("https://asaxiy.uz/product/", "https://olcha.uz/oz/product/view/")
            )


def test_macbook_family_and_no_match():
    for q in ("macbook pro $1000", "mackbook 5 dollar", "macbook air $1000"):
        assert engine.rank(q)["results"] == []
    assert engine.rank("macbook air $1000")["minimum_price_uzs"] == 14_905_000
    results = engine.rank("macbook pro")["results"]
    assert results and all("macbook pro" in r["title"].lower() for r in results)
    assert not engine.rank("zzzzqwwer 1000 dollargacha")["results"]


def test_model_numbers_and_currency():
    assert parse("iPhone 15 500 USD") == ("iPhone 15", 6_059_335)
    assert parse("MacBook Pro M3") == ("MacBook Pro M3", None)
    assert parse("macbook 12 000 000 so‘mgacha") == ("macbook", 12_000_000)
    assert parse("ноутбук 10 миллион сўмгача") == ("ноутбук", 10_000_000)
    assert parse("macbook 1000 dollar 9 mln gacha") == ("macbook", 9_000_000)
    assert parse("macbook 1.5k USD") == ("macbook", 18_178_005)
    assert client.get("/search", params={"q": "$1000"}).status_code == 422


def test_catalog_integrity():
    assert len(engine.items) == 6061
    assert len({r["id"] for r in engine.items}) == len(engine.items)
    assert all(r["price"] > 0 for r in engine.items)
    assert engine.vectors.shape == (len(engine.items), 384)

def test_native_uzbek_upper_budget_phrases():
    for q, control, cap in [
        ("macbook 1000 dollardan oshmasin", "macbook 1000 dollargacha", 12118670),
        ("macbook 10 mln so‘mdan qimmat bo‘lmasin", "macbook 10 mln so‘mgacha", 10000000),
        ("макбук 1000 доллардан ошмасин", "макбук 1000 долларгача", 12118670),
    ]:
        expected = engine.rank(control, limit=50)
        actual = engine.rank(q, limit=50)
        assert expected["results"]
        assert actual["cap"] == cap
        assert actual["currency"] == expected["currency"]
        assert [p["id"] for p in actual["results"]] == [p["id"] for p in expected["results"]]
        assert all(p["price"] <= cap for p in actual["results"])


def test_cyrillic_keyword_fallback_real_catalog():
    # Known current pinned catalog has 15 eligible offers at USD 1000,
    # and three at UZS 10 million. Check the public API, not just the parser.
    for cyrillic, latin, cap, count in [
        ("макбук 1000 доллардан ошмасин", "macbook 1000 dollardan oshmasin", 12118670, 15),
        ("макбук 10 миллион сўмдан қиммат бўлмасин", "macbook 10 mln so‘mdan qimmat bo‘lmasin", 10000000, 3),
    ]:
        a = client.get("/search", params={"q": cyrillic, "mode": "keyword", "k": 50})
        b = client.get("/search", params={"q": latin, "mode": "keyword", "k": 50})
        assert a.status_code == b.status_code == 200
        actual, control = a.json(), b.json()
        assert actual["mode"] == "keyword"
        assert actual["normalized"] == control["normalized"] == "macbook"
        assert actual["cap"] == control["cap"] == cap
        assert actual["currency"] == control["currency"]
        assert len(actual["results"]) == count
        assert actual["results"] == control["results"]
        assert all(p["price"] <= cap for p in actual["results"])
    empty = client.get("/search", params={"q": "макбук 1 доллардан ошмасин", "mode": "keyword"})
    assert empty.status_code == 200 and empty.json()["results"] == []


def test_revised_latin_budget_api():
    # Exercise the pinned real catalog through the FastAPI entry point, with
    # legacy and revised/mixed forms. Keep this a functional guard check.
    control = client.get("/search", params={
        "q": "simsiz quloqchin 200 ming so‘mgacha", "mode": "keyword", "k": 50
    })
    assert control.status_code == 200
    expected = control.json()
    assert expected["cap"] == 200000 and expected["results"]
    for query in [
        "simsiz quloqçin 200 ming sömdan qimmat bölmasin",
        "simsiz quloqchin 200 ming sömgacha",
        "simsiz quloqc\u0327in 200 ming so\u0308mgac\u0327a",
    ]:
        response = client.get("/search", params={"q": query, "mode": "keyword", "k": 50})
        assert response.status_code == 200
        result = response.json()
        assert result["cap"] == 200000
        assert result["normalized"] == expected["normalized"] == "simsiz quloqchin"
        assert result["results"] == expected["results"]
        assert all(p["price"] <= 200000 for p in result["results"])
    cyrillic = client.get("/search", params={
        "q": "симсиз қулоқчин 200 минг сўмдан қиммат бўлмасин", "mode": "keyword", "k": 50
    })
    assert cyrillic.status_code == 200 and cyrillic.json()["cap"] == 200000
    assert all(p["price"] <= 200000 for p in cyrillic.json()["results"])
    assert parse("Şahin 8 Pro") == ("Şahin 8 Pro", None)


def test_explicit_galaxy_model_and_negated_cover_real_api():
    from search import expand, ACCESSORIES

    for q, model, cap in [
        ("Samsung Galaxy A36 6 mln so‘mgacha", "a36", 6_000_000),
        ("Самсунг Galaxy А26 5 млн сўмгача", "a26", 5_000_000),
    ]:
        r = client.get("/search", params={"q": q, "mode": "keyword", "k": 50})
        assert r.status_code == 200
        assert r.json()["cap"] == cap
        for item in r.json()["results"]:
            assert item["price"] <= cap
            assert model in expand(item["title"]).split()

    r = client.get("/search", params={
        "q": "айфон 15 g‘ilof emas 9 mln so‘mgacha", "mode": "keyword", "k": 50
    })
    assert r.status_code == 200 and r.json()["cap"] == 9_000_000
    assert "gilof" not in expand(r.json()["normalized"]).split()
    for item in r.json()["results"]:
        assert item["price"] <= 9_000_000
        assert not (set(expand(item["title"]).split()) & ACCESSORIES)


def test_monthly_payment_not_total_price():
    import pytest
    from price_language import UNSUPPORTED_MONTHLY_PAYMENT

    for q in [
  "noutbuk oyiga 500 ming so‘mgacha",
  "noutbuk 500 ming so‘m/oy",
  "ноутбук до 500 000 сум в месяц",
  "noutbuk 10 mln so‘mgacha, oyiga 500 ming so‘m",
  "ноутбук ойига 500 минг сўм",
  "noutbuk 500 ming so‘m oyiga",
  "noutbuk oyiga 100 dollardan oshmasin",
  "ноутбук в месяц до 500 000 сум",
  "noutbuk $100/oy",
  "noutbuk 500 minggacha / oy",
  "noutbuk 500 ming so‘m / ой",
  "noutbuk 16 GB RAM oyiga 500 ming so‘m",
  "noutbuk oyiga 500 ming"
]:
        with pytest.raises(ValueError, match=UNSUPPORTED_MONTHLY_PAYMENT):
            parse(q)
        response = client.get("/search", params={"q": q})
        assert response.status_code == 422
        assert response.json()["detail"] == UNSUPPORTED_MONTHLY_PAYMENT

    for q, cap in [["noutbuk 500 ming so‘mgacha",500000],["noutbuk 10 mln so‘mgacha",10000000],["noutbuk 12 oyga",None],["noutbuk muddatli to‘lov",None],["noutbuk 512 GB 16 GB",None],["MacBook Pro M3",None],["noutbuk oyiga 12 GB",None]]:
        assert parse(q)[1] == cap

def test_generic_wireless_title_evidence_real_api():
    from search import clean, wireless_headphone_title
    for q in ("simsiz quloqchin 300 minggacha","симсиз қулоқчин 300 минггача","до 300000 беспроводные наушники"):
        for mode in ("keyword","semantic","hybrid","rerank"):
            response = client.get("/search", params={"q":q,"mode":mode,"k":50})
            assert response.status_code == 200
            result = response.json()
            assert result["cap"] == 300000 and result["catalog_size"] == 6061
            assert result["results"] and all(p["price"] <= 300000 for p in result["results"])
            assert all(wireless_headphone_title(clean(p["title"])) for p in result["results"])
