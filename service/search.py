"""Reads companies from Postgres: the most similar ones, one by number, or by a search on the name."""

import re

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

COMPANY_DETAILS = """
    SELECT registration_number, company_name, nature_of_business, industry, state, struck_off
    FROM companies
    WHERE registration_number = $1
"""

# upper() on both sides makes the search ignore case.
MATCHING_NAME = """
    SELECT registration_number, company_name, industry, state
    FROM companies
    WHERE upper(company_name) LIKE '%' || upper($1) || '%'
    ORDER BY company_name, registration_number
    LIMIT 8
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


async def find_company(pool: asyncpg.Pool, registration_number: str) -> asyncpg.Record | None:
    """Return what the company's own page shows, or None if the company is unknown."""
    async with pool.acquire(timeout=TIMEOUT_SECONDS) as connection:
        return await connection.fetchrow(COMPANY_DETAILS, registration_number)


async def search_companies(pool: asyncpg.Pool, text: str) -> list[asyncpg.Record]:
    """Return up to eight companies whose name contains the text."""
    text = text.strip()
    if not text or "\x00" in text:
        return []
    # Put a backslash before \, % and _, so LIKE looks for them as typed and not as wildcards.
    text = re.sub(r"([\\%_])", r"\\\1", text)
    async with pool.acquire(timeout=TIMEOUT_SECONDS) as connection:
        return await connection.fetch(MATCHING_NAME, text)
