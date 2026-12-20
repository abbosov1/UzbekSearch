from fastapi.testclient import TestClient
from app import app
from search import parse
from benchmark import cases
from app import engine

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
    assert client.get("/search", params={"q": "televizor", "mode": "other"}).status_code == 422
    assert client.get("/search", params={"q": "televizor", "k": 10000}).status_code == 422
