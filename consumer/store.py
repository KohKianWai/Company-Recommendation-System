"""Writes companies and rejected messages to Postgres."""

import hashlib
from pathlib import Path

import asyncpg
import numpy as np
from pgvector.asyncpg import register_vector

from consumer.events import CompanyStruckOff, CompanyUpserted

SCHEMA = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")

# In the first two statements, the last WHERE makes the latest event win and makes redelivery harmless.
SAVE_STATUS = """
    INSERT INTO companies (registration_number, struck_off, status_updated_at)
    VALUES ($1, $2, $3)
    ON CONFLICT (registration_number) DO UPDATE
    SET struck_off = EXCLUDED.struck_off, status_updated_at = EXCLUDED.status_updated_at
    WHERE companies.status_updated_at < EXCLUDED.status_updated_at
"""
SAVE_DETAILS = """
    UPDATE companies
    SET company_name = $2, nature_of_business = $3, state = $4, industry = $5,
        embedding = $6, embedding_source = $7, details_updated_at = $8
    WHERE registration_number = $1 AND (details_updated_at IS NULL OR details_updated_at < $8)
"""
SAVE_REJECTED = """
    INSERT INTO rejected_messages (body_sha256, message_id, body, reason)
    VALUES ($1, $2, $3, $4)
    ON CONFLICT (body_sha256) DO NOTHING
"""


class Store:
    def __init__(self, pool: asyncpg.Pool) -> None:
        self.pool = pool

    @classmethod
    async def connect(cls, url: str) -> Store:
        """Create the tables if needed and open a connection pool."""
        # This comes first because the pool needs the vector type to exist already.
        connection = await asyncpg.connect(url)
        async with connection.transaction():
            # If two consumers start together, the second waits here. The number is arbitrary.
            await connection.execute("SELECT pg_advisory_xact_lock(7201001)")
            await connection.execute(SCHEMA)
        await connection.close()
        return cls(await asyncpg.create_pool(url, min_size=1, max_size=4, init=register_vector))

    async def close(self) -> None:
        await self.pool.close()

    async def save_upsert(self, event: CompanyUpserted, embedding: np.ndarray, source: str) -> None:
        # One transaction, so the status and the details are saved together or not at all.
        async with self.pool.acquire() as connection, connection.transaction():
            await connection.execute(SAVE_STATUS, event.registration_number, False, event.updated_at)
            await connection.execute(
                SAVE_DETAILS,
                event.registration_number,
                event.company_name,
                event.nature_of_business,
                event.state,
                event.industry,
                embedding,
                source,
                event.updated_at,
            )

    async def save_struck_off(self, event: CompanyStruckOff) -> None:
        await self.pool.execute(SAVE_STATUS, event.registration_number, True, event.updated_at)

    async def reject(self, body: bytes, message_id: str | None, reason: str) -> None:
        """Keep a message we can't use. Rejecting the same body again changes nothing."""
        body_sha256 = hashlib.sha256(body).hexdigest()
        await self.pool.execute(SAVE_REJECTED, body_sha256, message_id, body, reason)
