"""The HTTP service the portal calls for a company's page, its "Similar companies" panel and search."""

import logging
import os
from contextlib import asynccontextmanager

import asyncpg
import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from consumer.events import parse_registration_number
from service.search import TIMEOUT_SECONDS, find_company, find_similar, search_companies

POSTGRES_PORT = os.environ.get("POSTGRES_PORT", "5432")
DATABASE_URL = os.environ.get("DATABASE_URL", f"postgresql://postgres:postgres@127.0.0.1:{POSTGRES_PORT}/companies")


class Company(BaseModel):
    """What the portal needs to draw one card or search result."""
    registration_number: str
    company_name: str
    industry: str | None
    state: str | None


class CompanyDetails(BaseModel):
    """What the portal needs to draw the top of a company's page.

    The name is null if all we have received is a strike-off.
    """
    registration_number: str
    company_name: str | None
    nature_of_business: str | None
    industry: str | None
    state: str | None
    struck_off: bool


@asynccontextmanager
async def lifespan(app: FastAPI):
    # min_size=0 opens no connection yet, so the service can start before Postgres.
    async with asyncpg.create_pool(
        DATABASE_URL, min_size=0, timeout=TIMEOUT_SECONDS, command_timeout=TIMEOUT_SECONDS
    ) as pool:
        app.state.pool = pool
        yield


app = FastAPI(title="OneCredit companies", lifespan=lifespan)


@app.get("/companies")
async def search(search: str = "") -> list[Company]:
    """Return up to eight companies whose name contains the text."""
    return [Company(**company) for company in await search_companies(app.state.pool, search)]


@app.get("/companies/{registration_number}")
async def company_details(registration_number: str) -> CompanyDetails:
    """Return one company, including struck-off ones."""
    company = await find_company(app.state.pool, parse_registration_number(registration_number))
    if company is None:
        raise HTTPException(404, "Company not found")
    return CompanyDetails(**company)


@app.get("/companies/{registration_number}/similar")
async def similar_companies(registration_number: str) -> list[Company]:
    """Return up to four similar companies, most similar first."""
    companies = await find_similar(app.state.pool, parse_registration_number(registration_number))
    if companies is None:
        raise HTTPException(404, "Company not found")
    return [Company(**company) for company in companies]


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("SERVICE_PORT", "8000")))


if __name__ == "__main__":
    main()
