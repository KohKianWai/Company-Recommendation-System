# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A take-home assessment (OneCredit MLE, version in `ASSESSMENT_VERSION`). `README.md` is the brief and the source of truth for requirements. The repo currently holds only the scaffold: a producer that replays a feed onto RabbitMQ, plus Compose infrastructure. The consumer, similarity service, tests and `DESIGN.md` do not exist yet. Update this file as they are added.

## Commands

Requires Docker, uv and just. Recipes run in bash. Python is pinned to 3.14 (uv installs it).

```bash
just setup      # uv sync --locked
just up         # docker compose up -d --wait (Postgres + pgvector, RabbitMQ)
just publish    # uv run python -m producer.publish; sends the whole feed again on every run
just down       # docker compose down -v; DELETES the database and queue volumes
```

- Publish a different file: `uv run python -m producer.publish --file path/to.jsonl` (also `--url`, or `RABBITMQ_URL`).
- Add libraries with `uv add`; `just setup` fails if `uv.lock` is out of date.
- No test runner, linter or type checker is configured yet.
- Postgres: `postgresql://postgres:postgres@localhost:5432/companies`. RabbitMQ UI: http://localhost:15672 (guest/guest). Host ports can be overridden with `POSTGRES_PORT`, `RABBITMQ_PORT` and `RABBITMQ_UI_PORT`, so new code should respect the first two as well.

## Architecture

`data/feed.jsonl` → `producer/publish.py` → RabbitMQ queue `company-events` → consumer (embeds `natureOfBusiness`) → Postgres + pgvector ← similarity service ← portal

Constraints from the brief:

- The queue belongs to the registry team: durable, no extra arguments. Redeclaring it with arguments (e.g. a dead-letter exchange) fails with `PRECONDITION_FAILED`, so failed-message handling must live elsewhere.
- Delivery is at-least-once and the message format can't change. `message_id` is the SHA-256 of the body, so republishing the feed reuses the same IDs.
- Recommendations must reflect the latest information by source time (`updatedAt`), not arrival order.
- No lost companies: every company in the feed must be viewable and must be able to appear in other companies' recommendations.
- The similarity search runs in Postgres with pgvector. Embeddings come from an open-source model on a laptop CPU, no paid APIs. The README suggests `BAAI/bge-small-en-v1.5` (384 dimensions).
- The service returns what each card needs: registration number, company name, industry, state. It must also define what the portal gets when something goes wrong.

Deliverables: consumer, service, `DESIGN.md` at the top level (decisions, assumptions, 10x volume, what's left, which AI tools were used and for what), and README instructions for starting the consumer and service. The author will be asked to walk through the code, so keep it readable and record judgement calls in `DESIGN.md`. The submitted repo is public.

## Feed data quirks

The feed is deliberately unvalidated. Observed in the 2,518 messages of `data/feed.jsonl`:

- **Not usable as events:** 5 truncated JSON lines, 6 literal `null` bodies, 7 without `registrationNumber`, 7 without `updatedAt` (name `"Unknown"`, no other fields), 4 where `data` is a string, 5 upserts with no `data`. Every affected company that can be identified also has at least one valid event.
- **Registration numbers:** the canonical form is `SYN-` plus 6 digits, but some are lowercase, padded with spaces, or bare integers (`119` → `SYN-000119`). Raw values give 2,052 distinct IDs; normalised, exactly 2,000.
- **Timestamps:** `updatedAt` is mostly ISO 8601 with `+08:00`, but also UTC `Z`, epoch milliseconds, and ISO with no offset. The no-offset values line up with neighbouring events when read as Malaysia time (+08:00), not UTC.
- **Ordering:** 68 lines are exact duplicates, and about 68 companies have events that arrive out of order.
- **Event types:** `company-upserted`, and 8 `company-struck-off` events that have no `data`. The brief doesn't say how struck-off companies should be treated.
- **Descriptions:** in English and Malay, so an English-only embedding model may not match equivalents across the two. 39 companies have a null or empty description in their latest event, so there is nothing to embed, but they still must not be lost. A few descriptions are one phrase repeated up to about 3,300 characters, and some are just `Trading`.
- **Other fields:** `state` casing varies (`KUALA LUMPUR`, `selangor`), and `state` and `industry` can be null. Some events carry an extra `source` or `ingestedBy` key.
