# Design

```
company-events queue → parse and clean → embed → Postgres (companies) ← service ← portal
                              └─ unusable → Postgres (rejected_messages)
```

## Decisions

**Consumer**

- **The latest event wins, by `updatedAt`.** A write only applies if it is newer than what is stored, so late and
  repeated messages are harmless.
- **Details and struck-off status have separate timestamps.** A strike-off carries no details, so an older update that
  arrives after it can still fill them in without making the company active again.
- **Messages are acknowledged only after the database commit.** If the consumer stops halfway, RabbitMQ sends the
  message again.
- **Unusable messages go to a table**, with the original bytes and the reason. The registry team owns the queue, so we
  can't add a dead-letter exchange to it.
- **Outages are retried every 5 seconds.** Any other unexpected error stops the consumer and leaves the message on the
  queue, so bugs aren't hidden.

**Similarity**

- **The model is `paraphrase-multilingual-MiniLM-L12-v2`** (384 dimensions, on CPU through fastembed). The feed
  describes the same businesses in English and Malay, and the suggested `bge-small-en-v1.5` is English-only.
- **Ranking uses cosine distance (`<=>`).** The vectors are not normalised, and their length says nothing about what a
  company does.
- **There is no vector index.** At 2,000 rows an exact search is fast and never misses a match.
- **Ties are ordered by registration number.** This is stable but has a cost: see "What's left".

**Service and portal**

- **The service only reads Postgres**, using the stored embeddings, so it never loads the model.
- **Company details and name search have their own endpoints**, because the page in the mock needs them. Both include
  struck-off companies.
- **The React portal is an extra.** It loads the company and its recommendations separately, so if one fails the other
  is still shown.

**What the portal gets back when something goes wrong**

| Situation | Response | What the portal shows |
|---|---|---|
| Unknown company | 404, `{"detail": "Company not found"}` | "Company not found" |
| Postgres is down or slow, or the registration number is malformed | 500 | "Unavailable right now", and asks the user to refresh |
| Only a strike-off received, so there is nothing to compare | 200 with an empty list | "No similar companies to show yet" |

Connecting and querying each time out after 2 seconds, so an outage can't hold up the page for long. 

## Assumptions

| Unclear in the brief | What I assumed |
|---|---|
| Struck-off companies | Keep their page, but don't recommend them. A later update makes them active again. |
| No description (39 companies) | Embed industry and name instead, so they can still be recommended. |
| `updatedAt` with no time zone | Malaysia time, which lines up with neighbouring events. |
| Registration numbers sent as integers (3) | Reject. They contain junk that would overwrite real companies. |
| Events with no `updatedAt` (7) | Reject. They can't be ordered and carry no real details. |
| Partial or complete updates | Complete: an empty field in a newer event clears the stored one. |

37 of the 2,518 messages are rejected. Every company they mention also has a valid event, so none is lost.

## Testing and results

- `just test` covers parsing and rejecting messages, and the API's responses and errors with the database faked. It needs
  no Docker.
- `just test-db` runs the consumer's handler and the service's queries against a real Postgres, because the main rules
  are in SQL. It covers out-of-order events, ranking, struck-off companies and name search.
- Not automated: the embedding model, reconnecting after an outage, and the portal beyond its type check and build.


## At 10x the volume

- **Embedding** is the slowest step, at about 5 ms per new text. I would embed and write in batches, and run several
  consumers, which the timestamp checks already make safe.
- **Similarity search** is probably still fine at 20,000 rows. I would measure it and add an HNSW index if needed, taking
  care with struck-off companies, because an approximate index filters after searching.

## What's left

- **Some companies are never recommended.** Many share a description, and ordering ties by registration number favours low numbers.
- **Monitoring:** alerts on rejected messages and queue length, and a command to replay rejected messages.
- **Deployment:** the portal only runs on its development server.

## AI tools

I used Claude Code to analyse the feed, plan the consumer, and write the code, tests and this
document. I made the decisions on the embedding model, struck-off companies and missing descriptions, and on giving the
portal real endpoints rather than mock data.
