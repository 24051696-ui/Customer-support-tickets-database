
-- 1. Verify an article

CREATE OR REPLACE FUNCTION kb.verify_article(
    p_article_id BIGINT,
    p_consultant TEXT
)
RETURNS VOID
LANGUAGE plpgsql
AS $$
BEGIN

    IF NULLIF(TRIM(p_consultant), '') IS NULL THEN
        RAISE EXCEPTION 'Consultant name is required';
    END IF;

    UPDATE kb.knowledge_articles
    SET
        verification_status = 'verified',
        verified_by = p_consultant,
        verified_date = NOW(),
        last_reviewed_date = NOW(),
        status = 'verified',
        updated_at = NOW()
    WHERE article_id = p_article_id
    AND status = 'draft';

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Article not found or not in draft status';
    END IF;

    INSERT INTO kb.lifecycle_history (
        article_id,
        old_status,
        new_status,
        changed_by,
        reason
    )
    VALUES (
        p_article_id,
        'draft',
        'verified',
        p_consultant,
        'Consultant verification completed'
    );

END;
$$;


-- 2. Activate a verified article

CREATE OR REPLACE FUNCTION kb.activate_article(
    p_article_id BIGINT,
    p_approved_by TEXT
)
RETURNS VOID
LANGUAGE plpgsql
AS $$
BEGIN

    IF NULLIF(TRIM(p_approved_by), '') IS NULL THEN
        RAISE EXCEPTION 'Approver name is required';
    END IF;

    UPDATE kb.knowledge_articles
    SET
        status = 'active',
        valid_from = NOW(),
        updated_at = NOW()
    WHERE article_id = p_article_id
    AND status = 'verified'
    AND verification_status = 'verified';

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Only verified articles can be activated';
    END IF;

    INSERT INTO kb.lifecycle_history (
        article_id,
        old_status,
        new_status,
        changed_by,
        reason
    )
    VALUES (
        p_article_id,
        'verified',
        'active',
        p_approved_by,
        'Approved for knowledge retrieval'
    );

END;
$$;


-- 3. Retire an active article

CREATE OR REPLACE FUNCTION kb.retire_article(
    p_article_id BIGINT,
    p_changed_by TEXT,
    p_reason TEXT
)
RETURNS VOID
LANGUAGE plpgsql
AS $$
BEGIN

    IF NULLIF(TRIM(p_reason), '') IS NULL
       OR NULLIF(TRIM(p_changed_by), '') IS NULL THEN
        RAISE EXCEPTION 'Actor and reason are required';
    END IF;

    UPDATE kb.knowledge_articles
    SET
        status = 'inactive',
        updated_at = NOW()
    WHERE article_id = p_article_id
    AND status = 'active';

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Only active articles can be retired';
    END IF;

    INSERT INTO kb.lifecycle_history (
        article_id,
        old_status,
        new_status,
        changed_by,
        reason
    )
    VALUES (
        p_article_id,
        'active',
        'inactive',
        p_changed_by,
        p_reason
    );

END;
$$;


-- 4. Replace an outdated article

CREATE OR REPLACE FUNCTION kb.supersede_article(
    p_old_article BIGINT,
    p_new_article BIGINT,
    p_changed_by TEXT,
    p_reason TEXT
)
RETURNS VOID
LANGUAGE plpgsql
AS $$
BEGIN

    IF NULLIF(TRIM(p_reason), '') IS NULL
       OR NULLIF(TRIM(p_changed_by), '') IS NULL THEN
        RAISE EXCEPTION 'Actor and reason are required';
    END IF;

    IF p_old_article = p_new_article THEN
        RAISE EXCEPTION
            'An article cannot replace itself';
    END IF;

    PERFORM article_id
    FROM kb.knowledge_articles
    WHERE article_id = p_new_article
    AND status = 'active'
    AND verification_status = 'verified'
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Replacement article must be active and verified';
    END IF;

    UPDATE kb.knowledge_articles
    SET
        status = 'superseded',
        superseded_by = p_new_article,
        updated_at = NOW()
    WHERE article_id = p_old_article
    AND status = 'active';

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'Original article must be active';
    END IF;

    INSERT INTO kb.lifecycle_history (
        article_id,
        old_status,
        new_status,
        changed_by,
        reason
    )
    VALUES (
        p_old_article,
        'active',
        'superseded',
        p_changed_by,
        p_reason
    );

END;
$$;
