# Signal Studio

**Find customer problems, inspect the evidence and write a product decision you can revisit.**

Signal is a local research workspace for product teams. Import feedback, compare keyword and neural retrieval, discover themes, and turn a set of customer reports into a versioned product requirements document (PRD). A local model can suggest cited claims for review.

![Signal Studio dashboard with synthetic reports](docs/overview.png)

## Run on a Mac or Linux

Use Python 3.12, Node.js 22 or 24, npm and Bash. From the extracted repository root run

```bash
bash start.sh
```

The first launch needs internet access to install dependencies and the pinned MiniLM model, then compiles the Next.js client. The model download is about 90 MB. The full installation is larger. The script creates a private Python environment in this directory. Subsequent launches reuse it. No API key is required.

Open [localhost:8000](http://127.0.0.1:8000), create a local username and a new password of at least 10 characters, then choose **Load demo data**. Use Ctrl+C to stop the app. Sign in again with the same account. SQLite stores the workspace in studio.db. Keep the app on loopback and use synthetic or non-sensitive feedback.

## Demo in three minutes

1. On **Overview**, filter the two trend charts by customer segment. Rankings always use the entire workspace. Select **Discover clusters** to compare learned themes with rule-based topics.
2. On **Evidence**, try “Why are receipts unavailable?” Switch between MiniLM, keyword and hybrid modes and repeat the search. Identical reports are grouped. Expand the original opportunity to see the individual records.
3. Open billing on **Overview** and inspect the sources. Choose **Draft PRD**, revise the proposal, change its status and save a new version. On **Roadmap**, inspect v1, reopen v2 and export a text copy.
4. On **Evaluation**, expand the neural results and find “Performance on big datasets”. The retriever missed both expected reports. Compare the three engines before choosing a search method.
5. Create a separate workspace before importing your own CSV or JSON from **Sources**. See the [import and connector guide](docs/operations.md).

## Why MiniLM is the default

In a second synthetic set focused on paraphrases, MiniLM and hybrid search tied on coverage. MiniLM put the right report first more often. Hybrid search remains useful for comparing literal terms with semantic retrieval.

| Paraphrase challenge | Recall@3 | Top-1 hit rate | Correct abstention |
|---|---:|---:|---:|
| TF-IDF | 7.7% | 7.7% | 75% |
| MiniLM | 92.3% | 92.3% | 100% |
| Hybrid with diversity reranking | 92.3% | 80.8% | 75% |

These are synthetic engineering checks with 26 answerable and eight unrelated questions. They are not estimates of production accuracy. The [evaluation notes](docs/evaluation.md) explain the labels, limitations and failure cases.

## System design

```mermaid
flowchart TD
    Web[Next.js and TypeScript] --> API[FastAPI]
    API --> Ingest[Import adapters]
    Ingest --> Model[MiniLM via ONNX]
    Model --> DB[(SQLite or PostgreSQL with pgvector)]
    API --> Search[Retrieval and clustering]
    DB --> Search
    Search --> PRD[Draft and review]
    PRD --> DB
    PRD --> LLM[Optional local Ollama]
```

- [Architecture and data model](docs/architecture.md) covers embeddings, decision history and workspace boundaries.
- [Setup, Docker and integrations](docs/operations.md) covers local development, PostgreSQL and optional tools.
- [Roadmap](docs/roadmap.md) lists the next engineering experiments.
- [Interactive API docs](http://127.0.0.1:8000/docs) are available while the server runs.

## Reproduce the checks

After the first setup, use a second terminal at the repository root.

```bash
source .venv/bin/activate
python -m pytest -q
python evaluate_studio.py
npm --prefix web run check
python -m pip install playwright
python -m playwright install chromium
python browser_test.py
```

The browser test creates a temporary account and database. The benchmark command updates the checked-in results. Use CHROME_BIN to select an existing Chromium executable. GitHub Actions can be triggered manually. A workflow run can consume account minutes.

## Scope

This AI-assisted project is a local prototype. It includes a working neural retrieval pipeline. Sentiment and opportunity naming use rules. Generated suggestions require a separate local model. The default PRD is a template populated with evidence and a measurement plan. No employer code, real customer records or commercial performance claims are included.
