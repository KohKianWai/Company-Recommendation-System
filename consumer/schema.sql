-- The consumer applies this file every time it starts, so every statement must be safe to repeat.

CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS companies (
    registration_number text PRIMARY KEY CHECK (registration_number ~ '^SYN-[0-9]{6}$'),

    -- Details from the newest company-upserted event. All null when the only event
    -- received so far is a company-struck-off, which carries no details.
    company_name        text,
    nature_of_business  text,
    state               text,
    industry            text,
    embedding           vector(384),
    embedding_source    text CHECK (embedding_source IN ('description', 'fallback')),
    details_updated_at  timestamptz,

    -- Status from the newest event of either type. It has its own timestamp so that details
    -- and status each end up with their latest value, whatever order events arrive in.
    struck_off          boolean NOT NULL,
    status_updated_at   timestamptz NOT NULL
);

-- Messages we could not use. The registry team owns the queue, so we can't attach a
-- dead-letter exchange to it. We keep the original bytes here instead.
CREATE TABLE IF NOT EXISTS rejected_messages (
    body_sha256 text PRIMARY KEY,
    message_id  text,
    body        bytea NOT NULL,
    reason      text NOT NULL,
    rejected_at timestamptz NOT NULL DEFAULT now()
);
