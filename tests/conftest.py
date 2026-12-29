"""Shared by the database tests."""

import os

import asyncpg
import pytest

from consumer.store import Store

SERVER = f"postgresql://postgres:postgres@127.0.0.1:{os.environ.get('POSTGRES_PORT', '5432')}"
TEST_DATABASE_URL = f"{SERVER}/companies_test"


@pytest.fixture
async def store():
    """A store on an empty test database, separate from the real `companies` database."""
    server = await asyncpg.connect(f"{SERVER}/postgres")
    if not await server.fetchval("SELECT 1 FROM pg_database WHERE datname = 'companies_test'"):
        await server.execute("CREATE DATABASE companies_test")
    await server.close()

    store = await Store.connect(TEST_DATABASE_URL)
    await store.pool.execute("TRUNCATE companies, rejected_messages")
    yield store
    await store.close()
