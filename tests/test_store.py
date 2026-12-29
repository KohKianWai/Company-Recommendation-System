"""Database tests: check the SQL against a real Postgres. Run `just up` first, then `just test-db`."""

from pathlib import Path

import numpy as np
import pytest

from consumer.main import handle_message
from tests.messages import make_data, make_message

pytestmark = pytest.mark.db

NINE_AM = "2026-08-14T09:00:00+08:00"
TEN_AM = "2026-08-14T10:00:00+08:00"


class FakeEmbedder:
    def embed(self, text):
        return np.ones(384)


async def receive(store, *messages):
    for message in messages:
        await handle_message(message, "message-1", store, FakeEmbedder())


async def test_older_event_arriving_late_is_ignored(store):
    new = make_message(updatedAt=TEN_AM, data=make_data(companyName="New name"))
    old = make_message(updatedAt=NINE_AM, data=make_data(companyName="Old name"))
    await receive(store, new, old)
    assert await store.pool.fetchval("SELECT company_name FROM companies") == "New name"


async def test_strike_off_arriving_before_the_details(store):
    strike_off = make_message(type="company-struck-off", updatedAt=TEN_AM, data=None)
    details = make_message(updatedAt=NINE_AM)
    await receive(store, strike_off, details)
    company = await store.pool.fetchrow("SELECT struck_off, company_name FROM companies")
    assert company["struck_off"]
    assert company["company_name"] == "Maju Kirana Resort Trading"


def read_feed():
    return Path("data/feed.jsonl").read_bytes().splitlines()
