
BEGIN;

-- 1. Create database roles

DO $$
BEGIN

    IF NOT EXISTS (
        SELECT 1 FROM pg_roles
        WHERE rolname = 'kb_admin'
    ) THEN
        CREATE ROLE kb_admin NOLOGIN;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_roles
        WHERE rolname = 'kb_consultant'
    ) THEN
        CREATE ROLE kb_consultant NOLOGIN;
    END IF;

    IF NOT EXISTS (
        SELECT 1 FROM pg_roles
        WHERE rolname = 'kb_retrieval'
    ) THEN
        CREATE ROLE kb_retrieval NOLOGIN;
    END IF;

END;
$$;


-- 2. Remove default public access

REVOKE ALL ON SCHEMA kb FROM PUBLIC;

REVOKE ALL ON ALL TABLES
IN SCHEMA kb FROM PUBLIC;

REVOKE ALL ON ALL FUNCTIONS
IN SCHEMA kb FROM PUBLIC;

REVOKE ALL ON ALL SEQUENCES
IN SCHEMA kb FROM PUBLIC;


-- 3. Allow schema access

GRANT USAGE ON SCHEMA kb
TO kb_admin, kb_consultant, kb_retrieval;


-- 4. Administrator permissions

GRANT SELECT, INSERT, UPDATE
ON ALL TABLES IN SCHEMA kb
TO kb_admin;

GRANT USAGE, SELECT
ON ALL SEQUENCES IN SCHEMA kb
TO kb_admin;

GRANT EXECUTE ON ALL FUNCTIONS
IN SCHEMA kb TO kb_admin;


-- 5. Consultant read permissions

GRANT SELECT ON
    kb.knowledge_articles,
    kb.article_metrics,
    kb.promotion_candidates,
    kb.retirement_candidates,
    kb.active_articles
TO kb_consultant;


-- 6. Controlled consultant functions

ALTER FUNCTION kb.verify_article(BIGINT, TEXT)
SECURITY DEFINER;

ALTER FUNCTION kb.activate_article(BIGINT, TEXT)
SECURITY DEFINER;

ALTER FUNCTION kb.retire_article(BIGINT, TEXT, TEXT)
SECURITY DEFINER;

ALTER FUNCTION kb.supersede_article(
    BIGINT, BIGINT, TEXT, TEXT
)
SECURITY DEFINER;

ALTER FUNCTION kb.record_feedback(
    BIGINT, BIGINT, TEXT, TEXT, INTEGER, TEXT
)
SECURITY DEFINER;

ALTER FUNCTION kb.promote_article(BIGINT, TEXT)
SECURITY DEFINER;

ALTER FUNCTION kb.retire_flagged_article(BIGINT, TEXT)
SECURITY DEFINER;


-- 7. Secure function search paths

ALTER FUNCTION kb.verify_article(BIGINT, TEXT)
SET search_path = pg_catalog, kb, pg_temp;

ALTER FUNCTION kb.activate_article(BIGINT, TEXT)
SET search_path = pg_catalog, kb, pg_temp;

ALTER FUNCTION kb.retire_article(BIGINT, TEXT, TEXT)
SET search_path = pg_catalog, kb, pg_temp;

ALTER FUNCTION kb.supersede_article(
    BIGINT, BIGINT, TEXT, TEXT
)
SET search_path = pg_catalog, kb, pg_temp;

ALTER FUNCTION kb.record_feedback(
    BIGINT, BIGINT, TEXT, TEXT, INTEGER, TEXT
)
SET search_path = pg_catalog, kb, pg_temp;

ALTER FUNCTION kb.promote_article(BIGINT, TEXT)
SET search_path = pg_catalog, kb, pg_temp;

ALTER FUNCTION kb.retire_flagged_article(BIGINT, TEXT)
SET search_path = pg_catalog, kb, pg_temp;


-- 8. Grant consultant function access

GRANT EXECUTE ON FUNCTION
kb.verify_article(BIGINT, TEXT)
TO kb_consultant;

GRANT EXECUTE ON FUNCTION
kb.activate_article(BIGINT, TEXT)
TO kb_consultant;

GRANT EXECUTE ON FUNCTION
kb.retire_article(BIGINT, TEXT, TEXT)
TO kb_consultant;

GRANT EXECUTE ON FUNCTION
kb.supersede_article(BIGINT, BIGINT, TEXT, TEXT)
TO kb_consultant;

GRANT EXECUTE ON FUNCTION
kb.record_feedback(
    BIGINT, BIGINT, TEXT, TEXT, INTEGER, TEXT
)
TO kb_consultant;

GRANT EXECUTE ON FUNCTION
kb.promote_article(BIGINT, TEXT)
TO kb_consultant;

GRANT EXECUTE ON FUNCTION
kb.retire_flagged_article(BIGINT, TEXT)
TO kb_consultant;


-- 9. Retrieval-only permissions

GRANT SELECT ON kb.active_articles
TO kb_retrieval;


-- 10. Protect future database objects

ALTER DEFAULT PRIVILEGES IN SCHEMA kb
REVOKE ALL ON TABLES FROM PUBLIC;

ALTER DEFAULT PRIVILEGES IN SCHEMA kb
REVOKE ALL ON SEQUENCES FROM PUBLIC;

ALTER DEFAULT PRIVILEGES
REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;

COMMIT;
