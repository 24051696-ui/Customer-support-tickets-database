
-- 1. Prevent invalid lifecycle transitions

CREATE OR REPLACE FUNCTION kb.enforce_lifecycle()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN

    IF TG_OP = 'INSERT' THEN

        IF NEW.status <> 'draft' THEN
            RAISE EXCEPTION
                'New articles must start as draft';
        END IF;

        RETURN NEW;

    END IF;

    IF OLD.status = NEW.status THEN
        RETURN NEW;
    END IF;

    IF NOT (
        (OLD.status = 'draft'
            AND NEW.status = 'verified')

        OR

        (OLD.status = 'verified'
            AND NEW.status = 'active')

        OR

        (OLD.status = 'active'
            AND NEW.status IN (
                'inactive', 'superseded'
            ))
    ) THEN

        RAISE EXCEPTION
            'Invalid lifecycle transition: % to %',
            OLD.status,
            NEW.status;

    END IF;

    IF NEW.status IN ('verified', 'active')
       AND NEW.verification_status
           IS DISTINCT FROM 'verified' THEN

        RAISE EXCEPTION
            'Consultant verification required';

    END IF;

    IF NEW.status = 'active' THEN

        IF NOT EXISTS (
            SELECT 1
            FROM kb.article_sources
            WHERE article_id = NEW.article_id
        ) THEN

            RAISE EXCEPTION
                'Article has no source ticket evidence';

        END IF;

        IF EXISTS (
            SELECT 1
            FROM kb.article_sources s
            JOIN kb.raw_tickets t
                ON s.raw_id = t.raw_id
            WHERE s.article_id = NEW.article_id
            AND t.is_test_ticket IS TRUE
        ) THEN

            RAISE EXCEPTION
                'Golden test ticket cannot be used';

        END IF;

    END IF;

    RETURN NEW;

END;
$$;


-- 2. Attach the enforcement trigger

DROP TRIGGER IF EXISTS trg_enforce_lifecycle
ON kb.knowledge_articles;

CREATE TRIGGER trg_enforce_lifecycle

BEFORE INSERT OR UPDATE
ON kb.knowledge_articles

FOR EACH ROW

EXECUTE FUNCTION kb.enforce_lifecycle();


-- 3. Feedback-based promotion

CREATE OR REPLACE FUNCTION kb.promote_article(
    p_article_id BIGINT,
    p_consultant TEXT
)
RETURNS VOID
LANGUAGE plpgsql
AS $$
BEGIN

    PERFORM article_id
    FROM kb.knowledge_articles
    WHERE article_id = p_article_id
    FOR UPDATE;

    IF NOT EXISTS (
        SELECT 1
        FROM kb.promotion_candidates
        WHERE article_id = p_article_id
        AND status = 'verified'
    ) THEN

        RAISE EXCEPTION
            'Article does not meet promotion criteria';

    END IF;

    PERFORM kb.activate_article(
        p_article_id,
        p_consultant
    );

END;
$$;


-- 4. Feedback-based retirement

CREATE OR REPLACE FUNCTION kb.retire_flagged_article(
    p_article_id BIGINT,
    p_consultant TEXT
)
RETURNS VOID
LANGUAGE plpgsql
AS $$
DECLARE
    v_reason TEXT;
BEGIN

    PERFORM article_id
    FROM kb.knowledge_articles
    WHERE article_id = p_article_id
    FOR UPDATE;

    SELECT retirement_reason
    INTO v_reason
    FROM kb.retirement_candidates
    WHERE article_id = p_article_id;

    IF v_reason IS NULL THEN

        RAISE EXCEPTION
            'Article does not meet retirement criteria';

    END IF;

    PERFORM kb.retire_article(
        p_article_id,
        p_consultant,
        v_reason
    );

END;
$$;


-- 5. Strengthen active retrieval view

CREATE OR REPLACE VIEW kb.active_articles AS
SELECT a.*
FROM kb.knowledge_articles a

WHERE a.status = 'active'

AND a.verification_status = 'verified'

AND a.valid_from <= NOW()

AND EXISTS (
    SELECT 1
    FROM kb.article_sources s
    WHERE s.article_id = a.article_id
)

AND NOT EXISTS (
    SELECT 1
    FROM kb.article_sources s
    JOIN kb.raw_tickets t
        ON s.raw_id = t.raw_id
    WHERE s.article_id = a.article_id
    AND t.is_test_ticket IS TRUE
);
