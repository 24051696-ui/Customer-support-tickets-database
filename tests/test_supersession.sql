
BEGIN;

DO $$
DECLARE
    v_old_id BIGINT;
    v_new_id BIGINT;

BEGIN

    -- Select two existing real article drafts

    SELECT article_id
    INTO v_old_id
    FROM kb.knowledge_articles
    WHERE status = 'draft'
    ORDER BY article_id
    LIMIT 1;

    SELECT article_id
    INTO v_new_id
    FROM kb.knowledge_articles
    WHERE status = 'draft'
    AND article_id <> v_old_id
    ORDER BY article_id
    LIMIT 1;

    IF v_old_id IS NULL OR v_new_id IS NULL THEN
        RAISE EXCEPTION
            'At least two draft articles are required';
    END IF;

    -- Temporarily verify both articles

    PERFORM kb.verify_article(
        v_old_id, 'ROLLBACK_TEST'
    );

    PERFORM kb.verify_article(
        v_new_id, 'ROLLBACK_TEST'
    );

    RAISE NOTICE 'Article verification: PASSED';

    -- Temporarily activate both articles

    PERFORM kb.activate_article(
        v_old_id, 'ROLLBACK_TEST'
    );

    PERFORM kb.activate_article(
        v_new_id, 'ROLLBACK_TEST'
    );

    RAISE NOTICE 'Article activation: PASSED';

    -- Test replacement

    PERFORM kb.supersede_article(
        v_old_id,
        v_new_id,
        'ROLLBACK_TEST',
        'Temporary supersession test'
    );

    -- Check old article status

    IF NOT EXISTS (
        SELECT 1
        FROM kb.knowledge_articles
        WHERE article_id = v_old_id
        AND status = 'superseded'
        AND superseded_by = v_new_id
    ) THEN
        RAISE EXCEPTION
            'Supersession test failed';
    END IF;

    RAISE NOTICE 'Article supersession: PASSED';

    -- Old article must not be retrievable

    IF EXISTS (
        SELECT 1
        FROM kb.active_articles
        WHERE article_id = v_old_id
    ) THEN
        RAISE EXCEPTION
            'Old article still retrievable';
    END IF;

    RAISE NOTICE 'Old article exclusion: PASSED';

    -- New article must be retrievable

    IF NOT EXISTS (
        SELECT 1
        FROM kb.active_articles
        WHERE article_id = v_new_id
    ) THEN
        RAISE EXCEPTION
            'Replacement article unavailable';
    END IF;

    RAISE NOTICE 'Replacement retrieval: PASSED';

    -- Check audit history

    IF NOT EXISTS (
        SELECT 1
        FROM kb.lifecycle_history
        WHERE article_id = v_old_id
        AND new_status = 'superseded'
    ) THEN
        RAISE EXCEPTION 'Audit history missing';
    END IF;

    RAISE NOTICE 'Audit history: PASSED';

    RAISE NOTICE
        'ALL SUPERSESSION TESTS PASSED';

END;
$$;

ROLLBACK;
