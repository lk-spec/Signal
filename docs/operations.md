# Setup and operations

## Local setup

The Mac and Linux launcher is `bash start.sh`. If the build fails, check `python3 --version`, `node --version` and `npm --version`. Use Python 3.12 and Node 22 or 24. A fresh install downloads packages from PyPI and npm. For a manual build, run the following from the repository root.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm --prefix models ci --ignore-scripts
npm --prefix web ci
npm --prefix web run build
python -m uvicorn server.api:app --host 127.0.0.1 --port 8000
```

On Windows use Python 3.12 and activate with .venv\Scripts\Activate.ps1. Restart the API after the first UI build. Use `SIGNAL_FILE` to set a separate local SQLite path. Keep a backup before changing versions. No account recovery flow is provided.

## Storage alternatives

- `docker compose up --build` builds a local container and a named SQLite volume.
- For PostgreSQL, export SIGNAL_PG_PASSWORD with a private URL-safe value and run `docker compose -f compose.yaml -f compose.postgres.yaml up --build`. This starts a fresh database. The two modes do not share accounts or data.
- To connect directly, set DATABASE_URL to a PostgreSQL connection URI. The database must have pgvector available and allow extension creation or have the extension enabled. Use a separate disposable database for tests with TEST_POSTGRES=1.
- The SQLite flow was tested with the Python server. The PostgreSQL adapter was tested against PGlite with the vector extension. Docker, native PostgreSQL and GitHub Actions are separate verification targets.

## Imports

Choose **Sources** and select the correct format. Up to 500 records, 3,000 characters per comment and 2 million characters per raw import are supported, subject to a 3 MB request limit. Invalid records reject the batch. Demo records use relative dates and repeat scenario text to show trends. Import the demo once per workspace.

```csv
text,source,segment,day
"I cannot find the invoice",Support,Growth,2026-05-15
"Please add report filters",Interview,Enterprise,2026-05-16
```

Generic JSON uses an array of objects with the same keys. The CSV in data/sample.csv is a separate v0.5 fixture. To bring over your own v0.5 reports, run `python export_v05.py /path/to/signal.db /path/to/new-folder` and import the resulting JSON batches. Dates and segments were unavailable in v0.5. This utility reads feedback only. Keep older decision history in the old database.

## Optional connectors

Export mode needs no credentials. Slack accepts an array of messages or a messages object with text and ts. Jira expects an issues array with fields.summary and fields.created. Zendesk expects tickets with created_at and description or subject.

Live reads are optional, limited to the first page and initiated by clicking **Fetch first page** in Sources. They have not been exercised on real accounts. No writes or background sync are implemented. Register the intended account locally before setting SIGNAL_CONNECTOR_OWNER to the exact lowercase username. Set only the required environment variables in the server process. Never put tokens in Git or browser fields.

| Source | Additional variables |
|---|---|
| Slack | SLACK_TOKEN, SLACK_CHANNEL |
| Jira Cloud | JIRA_TENANT, JIRA_EMAIL, JIRA_TOKEN, JIRA_JQL |
| Zendesk | ZENDESK_TENANT, ZENDESK_EMAIL, ZENDESK_TOKEN |

Tenant is the subdomain label alone. Only use data you have permission to process. API permissions and vendor responses vary. Prefer the included synthetic demo for interviews.

## Optional model suggestions

The default application uses MiniLM for retrieval and a deterministic PRD structure. For generated suggestions, run Ollama locally on port 11434 with qwen2.5:3b or set SIGNAL_MODEL to an installed local model identifier. Enable the checkbox in Evidence or the opportunity panel. At most eight reports, truncated to 600 characters each, go to the local service. On failure the app shows raw evidence or a template. Container loopback points to the container itself. Use the direct Python launch for host Ollama.

## Repository upload

Unzip the package first. Upload its contents including .github, .gitignore and .dockerignore at repository root. On macOS press Command + Shift + Period to show hidden files. Prefer a private repository initially. Do not upload local installation directories, databases, exports or credentials. The workflow is manual to avoid automatic use of CI minutes.
