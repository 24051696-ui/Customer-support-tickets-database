
from database import get_connection


def create_articles():
    created = 0

    with get_connection() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                SELECT
                    raw_id,
                    module,
                    category,
                    sub_category,
                    subject,
                    description,
                    resolution
                FROM kb.resolution_candidates
                WHERE resolution_quality = 'candidate'
                AND NOT EXISTS (
                    SELECT 1
                    FROM kb.article_sources s
                    WHERE s.raw_id =
                        resolution_candidates.raw_id
                )
                ORDER BY raw_id;
            """)

            candidates = cur.fetchall()

            for ticket in candidates:

                (
                    raw_id,
                    module,
                    category,
                    sub_category,
                    subject,
                    description,
                    resolution
                ) = ticket

                problem = subject or description

                if not problem or not problem.strip():
                    continue

                cur.execute("""
                    INSERT INTO kb.knowledge_articles (
                        module,
                        category,
                        sub_category,
                        problem_summary,
                        symptoms,
                        resolution_steps,
                        source_type,
                        author,
                        verification_status,
                        status
                    )
                    VALUES (
                        %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s
                    )
                    RETURNING article_id;
                """, (
                    module,
                    category,
                    sub_category,
                    problem,
                    description,
                    resolution,
                    "ticket",
                    "real_ticket_import",
                    "unverified",
                    "draft"
                ))

                article_id = cur.fetchone()[0]

                cur.execute("""
                    INSERT INTO kb.article_sources (
                        article_id,
                        raw_id
                    )
                    VALUES (%s, %s);
                """, (article_id, raw_id))

                cur.execute("""
                    INSERT INTO kb.lifecycle_history (
                        article_id,
                        old_status,
                        new_status,
                        changed_by,
                        reason
                    )
                    VALUES (
                        %s,
                        NULL,
                        'draft',
                        'real_ticket_import',
                        'Created from historical resolution evidence'
                    );
                """, (article_id,))

                created += 1

            cur.execute("""
                SELECT COUNT(*)
                FROM kb.knowledge_articles;
            """)

            total = cur.fetchone()[0]

    print("=" * 55)
    print("KNOWLEDGE ARTICLE GENERATION COMPLETED")
    print("=" * 55)
    print("New drafts created:", created)
    print("Total knowledge articles:", total)
    print("Initial status: Draft")
    print("Consultant verification required")
    print("=" * 55)


if __name__ == "__main__":
    create_articles()
