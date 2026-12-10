# AI Ticket Triage — Knowledge Base Layer

## Project Overview

The Knowledge Base Layer is designed to convert historical support tickets into structured, source-linked knowledge articles that can support AI-assisted ticket triage and resolution recommendations.

**Developer:** Prathamesh  
**Organization:** INK Business Solutions  
**Duration:** Week 1

## Objectives

- Store historical support tickets separately from curated knowledge.
- Extract usable resolutions from historical tickets.
- Maintain traceability between articles and source tickets.
- Implement consultant verification and article lifecycle management.
- Track feedback, acceptance rates and knowledge quality.
- Support keyword, vector and hybrid retrieval.
- Restrict retrieval to verified and active knowledge articles.

## Technology Stack

- Python 3.12
- PostgreSQL
- pgvector
- pgAdmin
- VS Code
- Pandas
- NumPy
- Psycopg
- Sentence Transformers
- python-dotenv

## Database Design

| Table | Purpose |
|---|---|
| raw_tickets | Historical ticket storage |
| knowledge_articles | Structured knowledge articles |
| article_sources | Source ticket traceability |
| feedback | Consultant feedback |
| lifecycle_history | Article lifecycle audit trail |

## Knowledge Article Lifecycle

Draft → Verified → Active → Inactive / Superseded

Articles require appropriate verification before activation. Only eligible active articles are exposed through the retrieval view.

## Retrieval Architecture

- Keyword search using PostgreSQL full-text search.
- Semantic search using pgvector cosine similarity.
- Embedding model: all-MiniLM-L6-v2.
- Embedding dimensions: 384.
- Hybrid ranking using Reciprocal Rank Fusion.

## Security and Data Privacy

- Database credentials are stored in environment variables.
- Historical datasets are excluded from Git.
- Role-based database permissions are defined.
- Unverified articles are excluded from the active retrieval view.
- Historical ticket data must remain within the authorized environment.

## Execution

1. Install dependencies from requirements.txt.
2. Configure the local PostgreSQL database and .env file.
3. Execute the database schema and supporting SQL scripts.
4. Inspect and import authorized historical datasets.
5. Generate draft knowledge articles.
6. Obtain consultant verification.
7. Generate embeddings for approved active articles.
8. Run system validation and retrieval tests.

## Current Limitations

- Genuine consultant approval is required for article activation.
- Retrieval accuracy must be evaluated using a held-out test dataset.
- Integration with the team's retrieval engine requires validation.
- Production authentication and security require further development.
- Actual test results must be recorded after local execution.

## Future Improvements

- Automated embedding refresh.
- Metadata-based retrieval filtering.
- Unsupported-query rejection.
- Knowledge quality monitoring.
- Consultant review interface.
- Production deployment.