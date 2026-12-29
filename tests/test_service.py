"""Unit tests of the HTTP API. The database functions are faked, so no Docker is needed."""

from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from service import main

CARD = {"registration_number": "SYN-000002", "company_name": "Seri Food", "industry": "Food", "state": None}
DETAILS = CARD | {"nature_of_business": "Cafe", "struck_off": False}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main.app.state, "pool", None, raising=False)
    return TestClient(main.app, raise_server_exceptions=False)


def fake(monkeypatch, function, result):
    """Replace one of the database functions with a fake that returns the result."""
    mock = AsyncMock(return_value=result)
    monkeypatch.setattr(main, function, mock)
    return mock


def test_similar_companies(client, monkeypatch):
    fake(monkeypatch, "find_similar", [CARD])
    response = client.get("/companies/SYN-000001/similar")
    assert response.status_code == 200
    assert response.json() == [CARD]


def test_company_details(client, monkeypatch):
    fake(monkeypatch, "find_company", DETAILS)
    response = client.get("/companies/SYN-000002")
    assert response.status_code == 200
    assert response.json() == DETAILS


def test_search(client, monkeypatch):
    search = fake(monkeypatch, "search_companies", [CARD])
    assert client.get("/companies?search=seri").json() == [CARD]
    search.assert_awaited_once_with(None, "seri")


def test_empty_search_finds_nothing(client):
    assert client.get("/companies?search=").json() == []


def test_tidies_the_registration_number(client, monkeypatch):
    find_similar = fake(monkeypatch, "find_similar", [])
    client.get("/companies/%20syn-000001%20/similar")
    find_similar.assert_awaited_once_with(None, "SYN-000001")


def test_unknown_company_is_a_404(client, monkeypatch):
    fake(monkeypatch, "find_company", None)
    fake(monkeypatch, "find_similar", None)
    for path in ("/companies/SYN-999999", "/companies/SYN-999999/similar"):
        response = client.get(path)
        assert response.status_code == 404
        assert response.json() == {"detail": "Company not found"}


def test_malformed_registration_number_is_a_500(client):
    assert client.get("/companies/abc").status_code == 500
