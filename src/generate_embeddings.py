
from sentence_transformers import SentenceTransformer
from database import get_connection

MODEL_NAME = "all-MiniLM-L6-v2"


def generate_embeddings():

    with get_connection() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                SELECT
                    article_id,
                    module,
                    category,
                    problem_summary,
                    symptoms,
                    resolution_steps
                FROM kb.active_articles
                WHERE embedding IS NULL
                ORDER BY article_id;
            """)

            articles = cur.fetchall()

            if not articles:
                print("No active articles require embeddings.")
                print("Consultant approval may be pending.")
                return

            model = SentenceTransformer(MODEL_NAME)

            updated = 0

            for article in articles:

                article_id = article[0]

                text = " ".join(
                    str(value)
                    for value in article[1:]
                    if value
                )

                embedding = model.encode(
                    text,
                    normalize_embeddings=True
                )

                if len(embedding) != 384:
                    raise ValueError(
                        "Unexpected embedding dimensions"
                    )

                cur.execute("""
                    UPDATE kb.knowledge_articles
                    SET embedding = %s,
                        updated_at = NOW()
                    WHERE article_id = %s
                    AND status = 'active'
                    AND verification_status = 'verified';
                """, (embedding, article_id))

                updated += cur.rowcount

    print("=" * 50)
    print("EMBEDDING GENERATION COMPLETED")
    print("=" * 50)
    print("Model:", MODEL_NAME)
    print("Dimensions: 384")
    print("Articles updated:", updated)
    print("=" * 50)


if __name__ == "__main__":
    generate_embeddings()
