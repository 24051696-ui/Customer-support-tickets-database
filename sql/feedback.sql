
-- 1. Record consultant feedback

CREATE OR REPLACE FUNCTION kb.record_feedback(
    p_article_id BIGINT,
    p_raw_id BIGINT,
    p_consultant TEXT,
    p_outcome TEXT,
    p_rating INTEGER,
    p_comments TEXT DEFAULT NULL
)
RETURNS VOID
LANGUAGE plpgsql
AS $$
BEGIN

    IF NULLIF(TRIM(p_consultant), '') IS NULL THEN
        RAISE EXCEPTION 'Consultant name is required';
    END IF;

    IF p_outcome IS NULL OR p_outcome NOT IN (
        'accepted', 'edited', 'rejected', 'reopened'
    ) THEN
        RAISE EXCEPTION 'Invalid feedback outcome';
    END IF;

    IF p_rating IS NULL OR p_rating NOT BETWEEN 1 AND 5 THEN
        RAISE EXCEPTION 'Rating must be between 1 and 5';
    END IF;

    IF p_raw_id IS NULL THEN
        RAISE EXCEPTION 'Ticket reference is required';
    END IF;

    PERFORM article_id
    FROM kb.knowledge_articles
    WHERE article_id = p_article_id
    AND status IN ('draft', 'verified', 'active')
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Article unavailable for feedback';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM kb.feedback
        WHERE article_id = p_article_id
        AND raw_id = p_raw_id
    ) THEN
        RAISE EXCEPTION 'Feedback already exists for this ticket';
    END IF;

    INSERT INTO kb.feedback (
        article_id,
        raw_id,
        consultant,
        outcome,
        rating,
        comments
    )
    VALUES (
        p_article_id,
        p_raw_id,
        p_consultant,
        p_outcome,
        p_rating,
        p_comments
    );

END;
$$;


-- 2. Article quality metrics

CREATE OR REPLACE VIEW kb.article_metrics AS
SELECT
    a.article_id,
    a.module,
    a.status,
    a.verification_status,

    COUNT(f.feedback_id) AS usage_count,

    COUNT(f.feedback_id) FILTER (
        WHERE f.outcome = 'accepted'
    ) AS accepted_count,

    COUNT(f.feedback_id) FILTER (
        WHERE f.outcome = 'edited'
    ) AS edited_count,

    COUNT(f.feedback_id) FILTER (
        WHERE f.outcome = 'rejected'
    ) AS rejected_count,

    COUNT(f.feedback_id) FILTER (
        WHERE f.outcome = 'reopened'
    ) AS reopened_count,

    COALESCE(
        ROUND(AVG(f.rating), 2),
        0
    ) AS average_rating,

    COALESCE(
        ROUND(
            100.0 * COUNT(f.feedback_id) FILTER (
                WHERE f.outcome = 'accepted'
            )
            / NULLIF(COUNT(f.feedback_id), 0),
            2
        ),
        0
    ) AS acceptance_rate

FROM kb.knowledge_articles a

LEFT JOIN kb.feedback f
    ON a.article_id = f.article_id

GROUP BY
    a.article_id,
    a.module,
    a.status,
    a.verification_status;


-- 3. Promotion eligibility

CREATE OR REPLACE VIEW kb.promotion_candidates AS
SELECT *
FROM kb.article_metrics
WHERE status IN ('draft', 'verified')
AND verification_status <> 'rejected'
AND accepted_count >= 3
AND acceptance_rate >= 80;


-- 4. Retirement eligibility

CREATE OR REPLACE VIEW kb.retirement_candidates AS
SELECT
    m.*,

    CASE
        WHEN m.reopened_count >= 2
            THEN 'Repeated ticket reopening'

        WHEN m.usage_count >= 3
             AND m.acceptance_rate < 50
            THEN 'Low acceptance rate'

        WHEN m.usage_count >= 3
             AND m.average_rating < 3
            THEN 'Low consultant rating'

        WHEN COALESCE(
            a.last_reviewed_date,
            a.valid_from,
            a.created_at
        ) < NOW() - INTERVAL '90 days'
            THEN 'Article review overdue'

    END AS retirement_reason

FROM kb.article_metrics m

JOIN kb.knowledge_articles a
    ON m.article_id = a.article_id

WHERE m.status = 'active'

AND (
    m.reopened_count >= 2

    OR (
        m.usage_count >= 3
        AND m.acceptance_rate < 50
    )

    OR (
        m.usage_count >= 3
        AND m.average_rating < 3
    )

    OR COALESCE(
        a.last_reviewed_date,
        a.valid_from,
        a.created_at
    ) < NOW() - INTERVAL '90 days'
);
