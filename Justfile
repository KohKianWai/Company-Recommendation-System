set shell := ["bash", "-euo", "pipefail", "-c"]
set dotenv-load

default: setup

# Install the dependencies.
setup:
    uv sync --locked

# Start Postgres (with pgvector) and RabbitMQ, and wait until both are healthy.
up:
    docker compose up -d --wait

# Stop everything and delete the volumes.
down:
    docker compose down -v

# Replay the registry feed onto the company-events queue.
publish:
    uv run python -m producer.publish

# Store companies from the queue in Postgres. Runs until you stop it with Ctrl+C.
consume:
    uv run python -m consumer.main

# Serve companies and their similar companies over HTTP on SERVICE_PORT (default 8000). Runs until you stop it with Ctrl+C.
serve:
    uv run python -m service.main

# Install the portal's dependencies. Needs Node; nothing else here does.
setup-web:
    cd frontend && npm ci

# Open the portal on http://127.0.0.1:5173. Needs `just serve`. Runs until you stop it with Ctrl+C.
web:
    cd frontend && npm run dev

# Run the unit tests. No Docker needed. Extra arguments go to pytest.
[positional-arguments]
test *args:
    uv run pytest "$@"

# Check the SQL against a real Postgres. Needs `just up`.
test-db:
    uv run pytest -m db

# Check the portal's types and build it. No Docker or service needed.
test-web:
    cd frontend && npm run typecheck && npm run build

# Check style and formatting.
lint:
    uv run ruff check
    uv run ruff format --check
