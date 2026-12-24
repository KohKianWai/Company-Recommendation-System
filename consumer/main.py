"""Reads the `company-events` queue and stores each company, with an embedding, in Postgres."""

import asyncio
import logging
import os

import aio_pika
import asyncpg
from aio_pika.exceptions import AMQPError, ChannelInvalidStateError

from consumer.embedding import Embedder, embedding_text
from consumer.events import CompanyStruckOff, InvalidEvent, parse_event
from consumer.store import Store

QUEUE = "company-events"
RETRY_SECONDS = 5

# Postgres or RabbitMQ is down or restarting, so trying again later can work.
UNAVAILABLE = (
    OSError,
    AMQPError,
    ChannelInvalidStateError,
    asyncpg.PostgresConnectionError,
    asyncpg.InterfaceError,
    asyncpg.OperatorInterventionError,  # Postgres is starting up or shutting down
    asyncpg.TooManyConnectionsError,
)

logger = logging.getLogger("consumer")


async def handle_message(body: bytes, message_id: str | None, store: Store, embedder: Embedder) -> None:
    """Store one message, either as a company or as a rejected message."""
    try:
        event = parse_event(body)
        if isinstance(event, CompanyStruckOff):
            await store.save_struck_off(event)
        else:
            text, source = embedding_text(event)
            # In a thread, so a slow embedding can't block RabbitMQ heartbeats.
            embedding = await asyncio.to_thread(embedder.embed, text)
            await store.save_upsert(event, embedding, source)
    except (InvalidEvent, asyncpg.DataError) as error:
        # DataError means Postgres refused a value that parsing let through.
        logger.warning("rejected message %s: %s", message_id, error)
        await store.reject(body, message_id, str(error))


async def consume(database_url: str, rabbitmq_url: str, embedder: Embedder) -> None:
    """Connect to both services and handle messages until a connection is lost."""
    store = await Store.connect(database_url)
    try:
        async with await aio_pika.connect(rabbitmq_url) as connection:
            channel = await connection.channel()
            await channel.set_qos(prefetch_count=50)
            # Must match the registry team's declaration exactly: durable, no extra arguments.
            queue = await channel.declare_queue(QUEUE, durable=True)
            logger.info("waiting for messages on %s", QUEUE)
            async for message in queue:
                await handle_message(message.body, message.message_id, store, embedder)
                # Only after saving. If we stop before this line, RabbitMQ sends the message again.
                await message.ack()
        # The loop above only ends by itself when RabbitMQ goes away.
        raise ConnectionError("RabbitMQ closed the connection")
    finally:
        await store.close()


async def run(database_url: str, rabbitmq_url: str) -> None:
    """Keep consuming, reconnecting whenever Postgres or RabbitMQ goes away."""
    embedder = Embedder()
    while True:
        try:
            await consume(database_url, rabbitmq_url, embedder)
        except UNAVAILABLE as error:
            logger.warning("Postgres or RabbitMQ unavailable, retrying in %ds: %r", RETRY_SECONDS, error)
            await asyncio.sleep(RETRY_SECONDS)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    postgres_port = os.environ.get("POSTGRES_PORT", "5432")
    rabbitmq_port = os.environ.get("RABBITMQ_PORT", "5672")
    database_url = os.environ.get("DATABASE_URL", f"postgresql://postgres:postgres@localhost:{postgres_port}/companies")
    rabbitmq_url = os.environ.get("RABBITMQ_URL", f"amqp://guest:guest@localhost:{rabbitmq_port}/")
    try:
        asyncio.run(run(database_url, rabbitmq_url))
    except KeyboardInterrupt:
        logger.info("stopped")


if __name__ == "__main__":
    main()
