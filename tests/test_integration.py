import os
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from pymongo import MongoClient

from app.main import create_app


@pytest.fixture
def client():
    uri = os.getenv("MONGO_TEST_URI")
    if not uri:
        pytest.skip("Defina MONGO_TEST_URI para executar contra MongoDB.")
    database = f"store_test_{uuid4().hex}"
    with MongoClient(uri, serverSelectionTimeoutMS=5000) as mongo:
        try:
            with TestClient(create_app(uri, database)) as api:
                yield api, mongo[database].products
        finally:
            mongo.drop_database(database)


def test_crud_persists_and_filters_products(client):
    api, collection = client
    ids = []
    for price in ("5000.00", "6500.50", "8000.00"):
        result = api.post("/products", json={"name": f"Produto {price}", "price": price})
        assert result.status_code == 201, result.text
        ids.append(result.json()["id"])

    filtered = api.get("/products", params={"price_gt": 5000, "price_lt": 8000})
    assert filtered.status_code == 200
    assert [item["id"] for item in filtered.json()] == [ids[1]]
    assert api.get("/products", params={"price_gt": 8, "price_lt": 5}).status_code == 422

    path = f"/products/{ids[1]}"
    original = api.get(path).json()
    assert original["price"] == "6500.50"
    assert collection.find_one({"_id": ids[1]})["price"].to_decimal().is_finite()
    update = api.patch(path, json={"price": "6999.99", "updated_at": "2026-01-01T00:00:00Z"})
    assert update.status_code == 200, update.text
    assert update.json()["updated_at"] == "2026-01-01T00:00:00Z"
    assert api.get(path).json()["price"] == "6999.99"
    assert api.delete(path).status_code == 204
    assert collection.find_one({"_id": ids[1]}) is None
    assert api.get(path).status_code == 404
    assert api.patch(path, json={"price": "1.90"}).status_code == 404
    assert api.delete(path).status_code == 404


def test_rejects_invalid_payloads_and_ids(client):
    api, _ = client
    assert api.post("/products", json={"name": " ", "price": "1.00"}).status_code == 422
    assert api.get("/products/id-invalido").status_code == 422
