"""Database tests of the service's SQL. Run `just up` first, then `just test-db`."""

from datetime import UTC, datetime, timedelta

import numpy as np
import pytest

from consumer.events import CompanyStruckOff, CompanyUpserted
from service.search import find_company, find_similar, search_companies

pytestmark = pytest.mark.db

NOW = datetime(2026, 8, 14, tzinfo=UTC)
TARGET = "SYN-000001"


async def save(store, number, x=1, y=0, name="Seri Food"):
    """Save a company whose vector points in the direction (x, y)."""
    vector = np.zeros(384)
    vector[:2] = x, y
    await store.save_upsert(CompanyUpserted(number, NOW, name, "Cafe", "Johor", "Food"), vector, "description")


def numbers(companies):
    return [company["registration_number"] for company in companies]


async def test_top_four_by_direction_not_length(store):
    # The lengths are chosen so that Euclidean distance and inner product give other orders.
    await save(store, TARGET, 1, 0)
    await save(store, "SYN-000002", 1, 5)
    await save(store, "SYN-000003", 1, 0.5)
    await save(store, "SYN-000004", 9, 0.9)
    await save(store, "SYN-000005", 5, 5)
    await save(store, "SYN-000006", 0.2, 0)
    similar = await find_similar(store.pool, TARGET)
    assert numbers(similar) == ["SYN-000006", "SYN-000004", "SYN-000003", "SYN-000005"]


async def test_ties_are_ordered_by_registration_number(store):
    for number in ("SYN-000003", "SYN-000002", TARGET):
        await save(store, number)
    assert numbers(await find_similar(store.pool, TARGET)) == ["SYN-000002", "SYN-000003"]


async def test_struck_off_company_is_not_recommended(store):
    await save(store, TARGET)
    await save(store, "SYN-000002")
    await store.save_struck_off(CompanyStruckOff("SYN-000002", NOW + timedelta(days=1)))
    assert await find_similar(store.pool, TARGET) == []
    assert numbers(await find_similar(store.pool, "SYN-000002")) == [TARGET]


async def test_company_with_only_a_strike_off(store):
    await store.save_struck_off(CompanyStruckOff(TARGET, NOW))
    await save(store, "SYN-000002")
    assert (await find_company(store.pool, TARGET))["struck_off"]
    assert await find_similar(store.pool, TARGET) == []
    assert await find_similar(store.pool, "SYN-000002") == []


async def test_unknown_company(store):
    assert await find_company(store.pool, TARGET) is None
    assert await find_similar(store.pool, TARGET) is None


async def test_search_by_name(store):
    await save(store, "SYN-000001", name="Sinar 100% Halal")
    await save(store, "SYN-000002", name="Alam Sinar Trading")
    await save(store, "SYN-000003", name="Everbright Food")
    assert numbers(await search_companies(store.pool, " sINAR ")) == ["SYN-000002", "SYN-000001"]  # in order of name
    assert numbers(await search_companies(store.pool, "%")) == ["SYN-000001"]  # not a wildcard


async def test_search_returns_at_most_eight(store):
    for number in range(1, 11):
        await save(store, f"SYN-{number:06}")
    assert len(await search_companies(store.pool, "seri")) == 8
