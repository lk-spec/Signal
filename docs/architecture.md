# Architecture decisions

## Boundaries

A statically exported Next.js application and a Python API share an origin. FastAPI serves the built client and the OpenAPI schema. The development launcher listens on loopback. The model runs inside the Python process. There is no external inference dependency for search or clustering.

- **server/api.py** validates requests, checks session and workspace ownership and coordinates storage.
- **server/db.py** creates accounts, sessions, spaces, reports, decisions and immutable decision versions. SQLite uses a local file. PostgreSQL uses a 384-dimensional vector column. The schema is initialized on startup. Existing v0.5 databases require a separate export.
- **server/ingest.py** normalizes source records before writing a batch. A fingerprint of normalized text, source, segment and day makes identical reimports idempotent. Unspecified dates default to the server date. Use explicit dates for repeatable imports.
- **server/search.py** handles tokenization, inference and ranking. **server/discovery.py** chooses semantic clusters. **server/insights.py** produces dashboard topics and sentiment.
- **product.py** defines draft structure and topic-specific hypotheses. **server/generation.py** validates optional local model output.

## Retrieval

MiniLM encodes batches of up to 16 texts. The tokenizer truncates at 256 tokens. The encoder mean-pools final hidden states using the attention mask and normalizes each vector. The complete report remains visible even if only its beginning contributes to the embedding. The model dependency and integrity hash live in models/package-lock.json. The npm asset distribution identifies sentence-transformers/all-MiniLM-L6-v2, revision c9745ed1d9f207416be6d2e6f8de32d1f16199bf, Apache-2.0. The weights are installed separately.

The SQLite path computes cosine similarity with normalized vectors in memory. PostgreSQL computes cosine distance with pgvector. Both paths currently read all workspace rows for comparison and lexical scoring. A larger deployment would require candidate retrieval in the database and a reusable text index. The exact search provides a reference for evaluating approximate indexes.

Keyword results use word and bigram TF-IDF. Neural scores below 0.32 are suppressed. Hybrid scoring gives lexical overlap 35% and semantic similarity 65%. Among the best 40 candidates a greedy reranker subtracts 0.24 times the similarity above 0.55 to the nearest already selected match. The UI reports original cosine scores. Search groups equal texts, retains the last imported example and shows its count. The dashboard counts each stored record.

## Two views of the corpus

The stable taxonomy assigns the first matching topic or Other. Sentiment rules flag negative terms first and positive terms second. They can miss negation and context. Priority combines the topic’s share of reports (45%) with its negative rate (55%). A small topic can rank highly. Review raw counts before making a commitment.

Discovery separately deduplicates comments, evaluates 2 through 8 K-means clusters where possible and selects the best cosine silhouette. Top words label each group. Small or uniform datasets may have no clusters. This exploratory view does not overwrite roadmap decisions.

## Decisions and integrity

Accounts use Argon2 password hashes and 12-hour HTTP-only, SameSite cookies. Every workspace route checks ownership. Each draft stores the selected source IDs from that workspace. Saving an edit requires the current revision number and transactionally inserts a version. A stale save returns HTTP 409. Selecting a prior version and saving creates a new revision. Unsaved text can be lost on navigation. An exported draft contains verbatim reports.

Optional generation checks that each claim has an existing ID and a verbatim source quote. Any failure discards the proposed model response. A real quote can still be attached to an unsupported conclusion. Review generated text before using it. This is a local application without public-hosting hardening, rate limits, account recovery or organizational access management.
