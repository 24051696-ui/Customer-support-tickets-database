BEGIN;

CREATE SCHEMA IF NOT EXISTS kb_v2;

-- TABLE 1: KNOWLEDGE ARTICLES

CREATE TABLE kb_v2.knowledge_articles (
    article_id BIGSERIAL PRIMARY KEY,
    article_code TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    module TEXT NOT NULL,
    category TEXT,
    sub_category TEXT,

    current_version_id BIGINT,

    status TEXT NOT NULL DEFAULT 'draft'
        CHECK (status IN (
            'draft', 'verified', 'active',
            'inactive', 'superseded'
        )),

    owner TEXT,
    superseded_by BIGINT REFERENCES
        kb_v2.knowledge_articles(article_id),

    created_by TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    last_reviewed_at TIMESTAMPTZ,

    CHECK (superseded_by <> article_id),
    CHECK (
        status <> 'active'
        OR current_version_id IS NOT NULL
    )
);


-- TABLE 2: ARTICLE VERSIONS AND SOURCES

CREATE TABLE kb_v2.article_versions_sources (
    version_id BIGSERIAL PRIMARY KEY,

    article_id BIGINT NOT NULL REFERENCES
        kb_v2.knowledge_articles(article_id),

    version_number INTEGER NOT NULL
        CHECK (version_number > 0),

    problem_summary TEXT NOT NULL,
    symptoms TEXT,
    root_cause TEXT,
    resolution_steps TEXT NOT NULL,
    preconditions TEXT,
    environment TEXT,
    release_version TEXT,

    source_type TEXT NOT NULL,
    source_references JSONB NOT NULL
        DEFAULT '[]'::JSONB,

    verification_status TEXT NOT NULL
        DEFAULT 'unverified'
        CHECK (verification_status IN (
            'unverified', 'verified', 'rejected'
        )),

    verified_by TEXT,
    verified_at TIMESTAMPTZ,

    version_status TEXT NOT NULL DEFAULT 'draft'
        CHECK (version_status IN (
            'draft', 'verified', 'active', 'retired'
        )),

    change_summary TEXT,
    keywords TEXT,
    embedding VECTOR(384),

    valid_from TIMESTAMPTZ,
    valid_until TIMESTAMPTZ,

    created_by TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),

    UNIQUE (article_id, version_number),
    UNIQUE (article_id, version_id),

    CHECK (
        jsonb_typeof(source_references) = 'array'
    ),

    CHECK (
        valid_until IS NULL
        OR valid_from IS NULL
        OR valid_until > valid_from
    ),

    CHECK (
        verification_status <> 'verified'
        OR (
            verified_by IS NOT NULL
            AND verified_at IS NOT NULL
        )
    ),

    CHECK (
        version_status NOT IN ('verified', 'active')
        OR verification_status = 'verified'
    ),

    CHECK (
        version_status <> 'active'
        OR (
            jsonb_array_length(source_references) > 0
            AND valid_from IS NOT NULL
        )
    )
);


-- LINK CURRENT VERSION TO ITS OWN ARTICLE

ALTER TABLE kb_v2.knowledge_articles
ADD CONSTRAINT fk_current_version
FOREIGN KEY (article_id, current_version_id)
REFERENCES kb_v2.article_versions_sources
    (article_id, version_id);


-- ONLY ONE ACTIVE VERSION PER ARTICLE

CREATE UNIQUE INDEX idx_one_active_version
ON kb_v2.article_versions_sources(article_id)
WHERE version_status = 'active';


-- TABLE 3: USAGE, FEEDBACK AND LIFECYCLE EVENTS

CREATE TABLE kb_v2.usage_feedback_lifecycle_events (
    event_id BIGSERIAL PRIMARY KEY,

    version_id BIGINT NOT NULL REFERENCES
        kb_v2.article_versions_sources(version_id),

    event_type TEXT NOT NULL
        CHECK (event_type IN (
            'created',
            'retrieved',
            'used',
            'feedback',
            'verified',
            'promoted',
            'reviewed',
            'retired',
            'superseded'
        )),

    ticket_id TEXT,
    performed_by TEXT NOT NULL,

    outcome TEXT
        CHECK (outcome IN (
            'accepted', 'edited',
            'rejected', 'reopened'
        )),

    rating INTEGER CHECK (rating BETWEEN 1 AND 5),

    comments TEXT,
    edited_resolution TEXT,

    old_status TEXT,
    new_status TEXT,
    reason TEXT,

    event_metadata JSONB DEFAULT '{}'::JSONB,
    created_at TIMESTAMPTZ DEFAULT NOW(),

    CHECK (
        event_type <> 'feedback'
        OR outcome IS NOT NULL
    ),

    CHECK (
        outcome IS DISTINCT FROM 'edited'
        OR edited_resolution IS NOT NULL
    ),

    CHECK (
        event_type NOT IN (
            'verified', 'promoted',
            'retired', 'superseded'
        )
        OR (
            old_status IS NOT NULL
            AND new_status IS NOT NULL
            AND reason IS NOT NULL
        )
    )
);


-- INDEXES

CREATE INDEX idx_articles_module
ON kb_v2.knowledge_articles(module);

CREATE INDEX idx_articles_status
ON kb_v2.knowledge_articles(status);

CREATE INDEX idx_version_sources
ON kb_v2.article_versions_sources
USING GIN(source_references);

CREATE INDEX idx_events_version
ON kb_v2.usage_feedback_lifecycle_events(version_id);

CREATE INDEX idx_events_type
ON kb_v2.usage_feedback_lifecycle_events(event_type);

CREATE INDEX idx_version_embedding
ON kb_v2.article_versions_sources
USING hnsw (embedding vector_cosine_ops);

COMMIT;