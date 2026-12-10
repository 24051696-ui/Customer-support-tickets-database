
CREATE EXTENSION IF NOT EXISTS vector;

CREATE SCHEMA IF NOT EXISTS kb;

-- 1. Real historical tickets
CREATE TABLE IF NOT EXISTS kb.raw_tickets (
    raw_id BIGSERIAL PRIMARY KEY,
    ticket_id TEXT,
    source_file TEXT NOT NULL,
    source_sheet TEXT NOT NULL DEFAULT '',
    source_row INTEGER NOT NULL,
    module TEXT,
    category TEXT,
    sub_category TEXT,
    subject TEXT,
    description TEXT,
    resolution TEXT,
    comments TEXT,
    priority TEXT,
    ams_group TEXT,
    ticket_status TEXT,
    raw_data JSONB NOT NULL,
    is_test_ticket BOOLEAN DEFAULT FALSE,
    imported_at TIMESTAMPTZ DEFAULT NOW(),

    UNIQUE (source_file, source_sheet, source_row)
);

-- 2. Curated knowledge articles
CREATE TABLE IF NOT EXISTS kb.knowledge_articles (
    article_id BIGSERIAL PRIMARY KEY,
    module TEXT,
    category TEXT,
    sub_category TEXT,

    problem_summary TEXT NOT NULL,
    symptoms TEXT,
    root_cause TEXT,
    resolution_steps TEXT NOT NULL,
    preconditions TEXT,
    environment TEXT,
    release_version TEXT,

    source_type TEXT NOT NULL DEFAULT 'ticket',
    author TEXT,

    verification_status TEXT DEFAULT 'unverified'
        CHECK (verification_status IN (
            'unverified', 'verified', 'rejected'
        )),

    verified_by TEXT,
    verified_date TIMESTAMPTZ,

    status TEXT NOT NULL DEFAULT 'draft'
        CHECK (status IN (
            'draft', 'verified', 'active',
            'inactive', 'superseded'
        )),

    superseded_by BIGINT REFERENCES
        kb.knowledge_articles(article_id),

    valid_from TIMESTAMPTZ,
    last_reviewed_date TIMESTAMPTZ,

    keywords TEXT,
    embedding VECTOR(384),

    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),

    CHECK (
        status NOT IN ('verified', 'active')
        OR verification_status = 'verified'
    ),

    CHECK (
        verification_status <> 'verified'
        OR (
            verified_by IS NOT NULL
            AND verified_date IS NOT NULL
        )
    ),

    CHECK (
        status <> 'superseded'
        OR superseded_by IS NOT NULL
    ),

    CHECK (superseded_by <> article_id)
);

-- 3. Source ticket mapping
CREATE TABLE IF NOT EXISTS kb.article_sources (
    article_id BIGINT NOT NULL REFERENCES
        kb.knowledge_articles(article_id),

    raw_id BIGINT NOT NULL REFERENCES
        kb.raw_tickets(raw_id),

    linked_at TIMESTAMPTZ DEFAULT NOW(),

    PRIMARY KEY (article_id, raw_id)
);

-- 4. Consultant feedback
CREATE TABLE IF NOT EXISTS kb.feedback (
    feedback_id BIGSERIAL PRIMARY KEY,

    article_id BIGINT NOT NULL REFERENCES
        kb.knowledge_articles(article_id),

    raw_id BIGINT REFERENCES kb.raw_tickets(raw_id),

    consultant TEXT,

    outcome TEXT NOT NULL CHECK (
        outcome IN (
            'accepted', 'edited',
            'rejected', 'reopened'
        )
    ),

    rating INTEGER CHECK (
        rating BETWEEN 1 AND 5
    ),

    comments TEXT,
    edited_resolution TEXT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

-- 5. Lifecycle audit history
CREATE TABLE IF NOT EXISTS kb.lifecycle_history (
    history_id BIGSERIAL PRIMARY KEY,

    article_id BIGINT NOT NULL REFERENCES
        kb.knowledge_articles(article_id),

    old_status TEXT,
    new_status TEXT NOT NULL,
    changed_by TEXT NOT NULL,
    reason TEXT,
    changed_at TIMESTAMPTZ DEFAULT NOW()
);

-- Metadata indexes
CREATE INDEX IF NOT EXISTS idx_raw_ticket_id
ON kb.raw_tickets(ticket_id);

CREATE INDEX IF NOT EXISTS idx_raw_module
ON kb.raw_tickets(module);

CREATE INDEX IF NOT EXISTS idx_article_status
ON kb.knowledge_articles(status);

CREATE INDEX IF NOT EXISTS idx_article_module
ON kb.knowledge_articles(module);

CREATE INDEX IF NOT EXISTS idx_feedback_article
ON kb.feedback(article_id);

-- Keyword search index
CREATE INDEX IF NOT EXISTS idx_article_keyword
ON kb.knowledge_articles
USING GIN (
    to_tsvector(
        'simple',
        coalesce(problem_summary, '') || ' ' ||
        coalesce(symptoms, '') || ' ' ||
        coalesce(keywords, '')
    )
);

-- Vector similarity index
CREATE INDEX IF NOT EXISTS idx_article_embedding
ON kb.knowledge_articles
USING hnsw (embedding vector_cosine_ops);

-- Active knowledge for retrieval
CREATE OR REPLACE VIEW kb.active_articles AS
SELECT *
FROM kb.knowledge_articles
WHERE status = 'active'
AND verification_status = 'verified';
