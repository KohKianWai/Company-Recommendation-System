"""Finds the companies most similar to a given one, in Postgres."""

import asyncpg

TIMEOUT_SECONDS = 2

COMPANY_EXISTS = "SELECT EXISTS (SELECT 1 FROM companies WHERE registration_number = $1)"

MOST_SIMILAR = """
    SELECT c.registration_number, c.company_name, c.industry, c.state
    FROM companies AS c
    JOIN companies AS target ON target.registration_number = $1
    WHERE c.registration_number <> target.registration_number
      AND NOT c.struck_off
      AND c.embedding IS NOT NULL
      AND target.embedding IS NOT NULL
    ORDER BY c.embedding <=> target.embedding, c.registration_number
    LIMIT 4
"""


async def find_similar(pool: asyncpg.Pool, registration_number: str) -> list[asyncpg.Record] | None:
    """Return up to four companies, most similar first, or None if the company is unknown.

    The list is empty if all we know about the company is that it was struck off, because then
    there is no description to compare.
    """
    async with pool.acquire(timeout=TIMEOUT_SECONDS) as connection:
        if not await connection.fetchval(COMPANY_EXISTS, registration_number):
            return None
        return await connection.fetch(MOST_SIMILAR, registration_number)
