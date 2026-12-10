
from database import get_connection
from sentence_transformers import SentenceTransformer

MODEL_NAME = "all-MiniLM-L6-v2"


def keyword_search(query, limit=5):

    with get_connection() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                SELECT
                    article_id,
                    module,
                    problem_summary,
                    resolution_steps,
                    ts_rank(
                        to_tsvector(
                            'simple',
                            COALESCE(problem_summary, '') || ' ' ||
                            COALESCE(symptoms, '') || ' ' ||
                            COALESCE(keywords, '')
                        ),
                        plainto_tsquery('simple', %s)
                    ) AS score

                FROM kb.active_articles

                WHERE to_tsvector(
                    'simple',
                    COALESCE(problem_summary, '') || ' ' ||
                    COALESCE(symptoms, '') || ' ' ||
                    COALESCE(keywords, '')
                ) @@ plainto_tsquery('simple', %s)

                ORDER BY score DESC, article_id
                LIMIT %s;
            """, (query, query, limit))

            return cur.fetchall()


def vector_search(query, limit=5):

    model = SentenceTransformer(MODEL_NAME)

    embedding = model.encode(
        query,
        normalize_embeddings=True
    )

    with get_connection() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                SELECT
                    article_id,
                    module,
                    problem_summary,
                    resolution_steps,
                    1 - (embedding <=> %s) AS score

                FROM kb.active_articles

                WHERE embedding IS NOT NULL

                ORDER BY embedding <=> %s
                LIMIT %s;
            """, (embedding, embedding, limit))

            return cur.fetchall()


def hybrid_search(query, limit=5):

    keyword_results = keyword_search(query, 20)
    vector_results = vector_search(query, 20)

    combined = {}

    # Reciprocal Rank Fusion
    for results in [keyword_results, vector_results]:

        for rank, article in enumerate(results, start=1):

            article_id = article[0]

            if article_id not in combined:

                combined[article_id] = {
                    "article": article[:4],
                    "score": 0.0
                }

            combined[article_id]["score"] += (
                1 / (60 + rank)
            )

    ranked = sorted(
        combined.values(),
        key=lambda item: item["score"],
        reverse=True
    )

    return ranked[:limit]


def check_readiness():

    with get_connection() as conn:
        with conn.cursor() as cur:

            cur.execute("""
                SELECT
                    COUNT(*),
                    COUNT(embedding)
                FROM kb.active_articles;
            """)

            return cur.fetchone()


if __name__ == "__main__":

    active, embedded = check_readiness()

    print("=" * 55)
    print("KNOWLEDGE BASE RETRIEVAL ENGINE")
    print("=" * 55)

    print("Active articles:", active)
    print("Embedded articles:", embedded)

    if active == 0:

        print("No approved articles available.")
        print("Consultant verification required.")

    else:

        query = input("Enter ticket problem: ").strip()

        if not query:

            print("Query cannot be empty.")

        elif embedded == 0:

            print("Vector embeddings unavailable.")
            print("Keyword search results:")

            for result in keyword_search(query):
                print("Article ID:", result[0])
                print("Score:", result[4])

        else:

            results = hybrid_search(query)

            print("\nHYBRID SEARCH RESULTS")

            for result in results:

                article = result["article"]

                print("-" * 55)
                print("Article ID:", article[0])
                print("Module:", article[1])
                print("Problem:", article[2])
                print("Resolution:", article[3])
                print("Score:", result["score"])

    print("=" * 55)
