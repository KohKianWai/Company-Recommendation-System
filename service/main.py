"""The HTTP service the portal calls to fill its "Similar companies" panel."""

import logging
import os
from contextlib import asynccontextmanager

import asyncpg
import uvicorn
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from consumer.events import InvalidEvent, parse_registration_number
from service.search import TIMEOUT_SECONDS, find_similar

POSTGRES_PORT = os.environ.get("POSTGRES_PORT", "5432")
DATABASE_URL = os.environ.get("DATABASE_URL", f"postgresql://postgres:postgres@127.0.0.1:{POSTGRES_PORT}/companies")
DATABASE_ERRORS = (OSError, asyncpg.PostgresError, asyncpg.InterfaceError) 

logger = logging.getLogger("service")


class Company(BaseModel):
    """What the portal needs to draw one card."""
    registration_number: str
    company_name: str
    industry: str | None
    state: str | None


@asynccontextmanager
async def lifespan(app: FastAPI):
    # min_size=0 opens no connection yet, so the service can start before Postgres.
    async with asyncpg.create_pool(
        DATABASE_URL, min_size=0, timeout=TIMEOUT_SECONDS, command_timeout=TIMEOUT_SECONDS
    ) as pool:
        app.state.pool = pool
        yield


app = FastAPI(title="Similar companies", lifespan=lifespan)


@app.get("/companies/{registration_number}/similar")
async def similar_companies(registration_number: str) -> list[Company]:
    """Return up to four similar companies, most similar first."""
    try:
        number = parse_registration_number(registration_number)
        companies = await find_similar(app.state.pool, number)
    except InvalidEvent as error:
        raise HTTPException(400, "Expected SYN- followed by 6 digits") from error
    except DATABASE_ERRORS as error:
        logger.exception("could not query Postgres")
        raise HTTPException(503, "Recommendations are unavailable right now") from error
    if companies is None:
        raise HTTPException(404, "Company not found")
    return [Company(**company) for company in companies]


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    uvicorn.run(app, host="127.0.0.1", port=int(os.environ.get("SERVICE_PORT", "8000")))


if __name__ == "__main__":
    main()
