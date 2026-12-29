# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A take-home assessment (OneCredit MLE, version in `ASSESSMENT_VERSION`). `README.md` is the brief and the source of truth for requirements. `producer/` and the Compose file came with the assessment; `consumer/` and `service/` are the solution. `frontend/` is an optional React portal that follows the mock in the README; nothing else depends on it. `DESIGN.md` records decisions and assumptions; keep it in step with the code.

## Commands

Requires Docker, uv and just (and Node 24 for the portal). Recipes run in bash. Python is pinned to 3.14 (uv installs it).

```bash
just setup      # uv sync --locked
just up         # docker compose up -d --wait (Postgres + pgvector, RabbitMQ)
just publish    # uv run python -m producer.publish; sends the whole feed again on every run
just consume    # uv run python -m consumer.main; runs until Ctrl+C
just serve      # uv run python -m service.main; http://127.0.0.1:8000 (SERVICE_PORT)
just setup-web  # npm ci in frontend/
just web        # Vite dev server, http://127.0.0.1:5173; needs `just serve`
just down       # docker compose down -v; DELETES the database and queue volumes
just lint       # ruff check + ruff format --check
just test       # unit tests only; no Docker, no model download
just test-db    # tests marked `db`; needs `just up`
just test-web   # portal: type check and build (it has no automated tests); no Docker or service
just test tests/test_events.py -k state    # a single file or test
```

- Publish a different file: `uv run python -m producer.publish --file path/to.jsonl` (also `--url`, or `RABBITMQ_URL`).
- Add libraries with `uv add`; `just setup` fails if `uv.lock` is out of date.
- Plain `pytest` skips `db` tests (`addopts` in `pyproject.toml`); add `-m db` to run a single database test. Database tests use a separate `companies_test` database. The "newer event wins" rule is in SQL, so only the `db` tests cover it. They are also the only tests of `handle_message`.
- Postgres: `postgresql://postgres:postgres@localhost:5432/companies`. RabbitMQ UI: http://localhost:15672 (guest/guest). Host ports can be overridden with `POSTGRES_PORT`, `RABBITMQ_PORT` and `RABBITMQ_UI_PORT`, so new code should respect the first two as well.

## Architecture

`data/feed.jsonl` → `producer/publish.py` → RabbitMQ queue `company-events` → consumer (embeds `natureOfBusiness`) → Postgres + pgvector ← similarity service ← portal

How the consumer works:

- `events.py` (pure parsing) → `embedding.py` (picks the text, runs the model) → `store.py` (SQL). `main.py` holds `handle_message`, which needs no broker, and one loop (`run`) that reconnects to both services if either goes away.
- Writes only apply if `updatedAt` is newer than the stored value (the `WHERE` clauses in `store.py`). Out-of-order delivery, redelivery and running several consumers all rely on this.
- Details and struck-off status have separate timestamps. A row can have `struck_off` set and all details null if the strike-off arrived first, so readers must allow for that.
- Raise `InvalidEvent` for a bad message: it is saved to `rejected_messages` and acked. Exceptions in `UNAVAILABLE` cause a reconnect and redelivery, forever, so an error caused by the message itself must never be one of those, or it blocks the queue. Anything else stops the process without acking.
- `schema.sql` is applied at every start with `IF NOT EXISTS`, so editing a table there does not change an existing database. There are no migrations; use `just down` to start over.

How the service works:

- `GET /companies/{registration_number}/similar` returns a list of up to four companies. `GET /companies/{registration_number}` (page details, `company_name` can be null) and `GET /companies?search=` (up to eight matches, by name only) serve the portal and include struck-off companies. `main.py` holds the API and `search.py` the SQL. It reads only what the consumer stored and never loads the model.
- Use `<=>` (cosine). The stored vectors are not normalised, so `<->` and `<#>` rank differently.
- Only an unknown company has its own error (404). Database errors and malformed registration numbers are a plain 500, by choice, so check the log for the traceback.
- Its default database host is `127.0.0.1`, not `localhost`. On Windows, `localhost` tries IPv6 first, which uses up the 2-second timeout and gives a 500 while Postgres is running.

How the portal works:

- Vite proxies `/api/*` to the service, so the service has no CORS settings. The types in `frontend/src/interfaces/` are written by hand to match the models in `service/main.py`; change both together.
- `service.ts` holds the calls to the service. Each component that loads data uses plain `useState` and `useEffect`, and is given a `key` (the registration number or search text) so React starts it afresh and ignores late answers to the previous request. Keep the `key` when changing these components. The company and its similar companies load separately on purpose, so one failing leaves the other on screen.

Constraints from the brief:

- The queue belongs to the registry team: durable, no extra arguments. Redeclaring it with arguments (e.g. a dead-letter exchange) fails with `PRECONDITION_FAILED`, so failed-message handling must live elsewhere.
- Delivery is at-least-once and the message format can't change. `message_id` is the SHA-256 of the body, so republishing the feed reuses the same IDs.
- Recommendations must reflect the latest information by source time (`updatedAt`), not arrival order.
- No lost companies: every company in the feed must be viewable and must be able to appear in other companies' recommendations.
- The similarity search runs in Postgres with pgvector. Embeddings come from an open-source model on a laptop CPU, no paid APIs.
- The service returns what each card needs: registration number, company name, industry, state. It must also define what the portal gets when something goes wrong.

Deliverables: consumer, service, `DESIGN.md` at the top level (decisions, assumptions, 10x volume, what's left, which AI tools were used and for what), and README instructions for starting the consumer and service. The author will be asked to walk through the code, so keep it readable and record judgement calls in `DESIGN.md`. The submitted repo is public.

## Feed data quirks

The feed is deliberately unvalidated. Observed in the 2,518 messages of `data/feed.jsonl`:

- **Not usable as events:** 5 truncated JSON lines, 6 literal `null` bodies, 7 without `registrationNumber`, 7 without `updatedAt` (name `"Unknown"`, no other fields), 4 where `data` is a string, 5 upserts with no `data`. Every affected company that can be identified also has at least one valid event.
- **Registration numbers:** the canonical form is `SYN-` plus 6 digits, but some are lowercase or padded with spaces. Normalised, there are exactly 2,000 companies. 3 events have a bare integer (119, 1756, 64): these are junk (name `X`, description `Trading`), and padding them to `SYN-` form would overwrite real companies, so they are rejected.
- **Timestamps:** `updatedAt` is mostly ISO 8601 with `+08:00`, but also UTC `Z`, epoch milliseconds, and ISO with no offset. The no-offset values line up with neighbouring events when read as Malaysia time (+08:00), not UTC.
- **Ordering:** 68 lines are exact duplicates, and about 68 companies have events that arrive out of order.
- **Event types:** `company-upserted`, and 8 `company-struck-off` events that have no `data`. The brief doesn't say how struck-off companies should be treated; the decision is in `DESIGN.md`.
- **Descriptions:** in English and Malay, so an English-only embedding model may not match equivalents across the two. 39 companies have a null or empty description in their latest event, so industry and name are embedded instead. A few descriptions are one phrase repeated up to about 3,300 characters. Many companies share an identical description, so they tie on similarity.
- **Other fields:** `state` casing varies (`KUALA LUMPUR`, `selangor`), and `state` and `industry` can be null. Some events carry an extra `source` or `ingestedBy` key.
