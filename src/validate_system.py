
from database import get_connection


def validate_system():

    checks = {
        "Imported historical tickets": """
            SELECT COUNT(*) FROM kb.raw_tickets
        """,

        "Knowledge articles": """
            SELECT COUNT(*) FROM kb.knowledge_articles
        """,

        "Draft articles": """
            SELECT COUNT(*)
            FROM kb.knowledge_articles
            WHERE status = 'draft'
        """,

        "Verified articles": """
            SELECT COUNT(*)
            FROM kb.knowledge_articles
            WHERE verification_status = 'verified'
        """,

        "Active articles": """
            SELECT COUNT(*) FROM kb.active_articles
        """,

        "Source mappings": """
            SELECT COUNT(*) FROM kb.article_sources
        """,

        "Lifecycle audit records": """
            SELECT COUNT(*) FROM kb.lifecycle_history
        """,

        "Feedback records": """
            SELECT COUNT(*) FROM kb.feedback
        """,

        "Active articles with embeddings": """
            SELECT COUNT(*)
            FROM kb.active_articles
            WHERE embedding IS NOT NULL
        """,

        "Articles without source mapping": """
            SELECT COUNT(*)
            FROM kb.knowledge_articles a
            WHERE NOT EXISTS (
                SELECT 1
                FROM kb.article_sources s
                WHERE s.article_id = a.article_id
            )
        """,

        "Active unverified articles": """
            SELECT COUNT(*)
            FROM kb.knowledge_articles
            WHERE status = 'active'
            AND verification_status
                IS DISTINCT FROM 'verified'
        """,

        "Active articles using test tickets": """
            SELECT COUNT(DISTINCT a.article_id)
            FROM kb.knowledge_articles a
            JOIN kb.article_sources s
                ON a.article_id = s.article_id
            JOIN kb.raw_tickets r
                ON s.raw_id = r.raw_id
            WHERE a.status = 'active'
            AND r.is_test_ticket = TRUE
        """
    }

    results = {}

    print("=" * 65)
    print("KNOWLEDGE BASE SYSTEM VALIDATION")
    print("=" * 65)

    with get_connection() as conn:
        with conn.cursor() as cur:

            for name, query in checks.items():

                cur.execute(query)
                result = cur.fetchone()[0]

                results[name] = result

                print(f"{name:<45}: {result}")

    print("=" * 65)
    print("DATA INTEGRITY CHECKS")
    print("=" * 65)

    integrity_checks = [
        "Articles without source mapping",
        "Active unverified articles",
        "Active articles using test tickets"
    ]

    passed = True

    for name in integrity_checks:

        success = results[name] == 0

        if not success:
            passed = False

        status = "PASS" if success else "FAIL"

        print(f"{name:<45}: {status}")

    print("=" * 65)

    if passed:
        print("DATA INTEGRITY CHECKS PASSED")
    else:
        print("DATA INTEGRITY ISSUES DETECTED")

    if results["Imported historical tickets"] == 0:
        print("WARNING: No historical tickets imported.")

    if results["Knowledge articles"] == 0:
        print("WARNING: No knowledge articles created.")

    if results["Active articles"] == 0:
        print("RETRIEVAL NOT READY: No active articles.")

    elif results["Active articles with embeddings"] == 0:
        print("VECTOR RETRIEVAL NOT READY: No embeddings.")

    elif (
        results["Active articles with embeddings"]
        < results["Active articles"]
    ):
        print("VECTOR RETRIEVAL PARTIALLY READY.")

    else:
        print("VECTOR DATA AVAILABLE FOR RETRIEVAL TESTING.")

    print("=" * 65)


if __name__ == "__main__":
    validate_system()
