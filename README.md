# Intelligent Observability & Event Watchdog

MVP service that ingests logs, detects statistical anomalies, investigates incidents with a **LangGraph + Gemini agent**, triggers simulated alerts, and visualizes system health via Streamlit.

## Architecture

Full diagrams and design notes: [doc/architecture.md](doc/architecture.md) · [HTML version](doc/architecture.html)

```
backend/app/          FastAPI API, services, repositories, models, schemas
backend/ingestion/    Log parser (generic + K8s/CloudWatch/Azure) + synthetic generator
backend/detectors/    Z-score error-rate + EWMA latency detectors
backend/alerts/       Alert engine + simulated webhook
backend/ai/agent/     LangGraph + Gemini incident investigation agent
streamlit_app/        Multi-page dashboard (Plotly charts)
tests/                Unit tests for parser, detectors, alerts, agent
```

**Data flow:** Logs → Parser → SQLite → Statistical Detectors → Anomalies → **LangGraph Agent** (tools + Gemini) → Incident Report → Alert Engine → Streamlit dashboard via REST API.

## Requirements

- Python 3.12+
- Google Gemini API key (for agent-powered incidents)
- See `requirements.txt`

## Setup

```bash
make setup
# Add your key to .env:
# GOOGLE_API_KEY=your-gemini-api-key
```

Or manually:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

If upgrading from a previous version, delete `watchdog.db` so new incident columns are created.

## Run

```bash
make api        # Terminal 1 — FastAPI on http://localhost:8000
make dashboard  # Terminal 2 — Streamlit on http://localhost:8501
```

Or manually:

**Terminal 1 — API:**
```bash
PYTHONPATH=. uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
```

**Terminal 2 — Dashboard:**
```bash
PYTHONPATH=. streamlit run streamlit_app/app.py
```

Open http://localhost:8501 and click **Generate & Ingest Sample Logs** on the Dashboard.

## Docker

```bash
make docker-up
```

Or manually:

```bash
cp .env.example .env
# Set GOOGLE_API_KEY in .env for Gemini agent support

docker compose up --build
```

| Service | URL |
|---------|-----|
| API | http://localhost:8000 |
| Dashboard | http://localhost:8501 |
| API docs | http://localhost:8000/docs |

SQLite data is persisted in the `watchdog-data` Docker volume. Stop with `docker compose down`; add `-v` to remove the volume.

## Incident Agent (LangGraph + Gemini)

When `GOOGLE_API_KEY` is set and `AGENT_ENABLED=true`, the system runs a multi-step LangGraph agent after each anomaly is detected. The agent:

1. Receives anomaly context and sample related logs
2. Calls tools: `search_logs`, `summarize_errors`, `get_anomaly_context`
3. Produces a structured incident report (summary, root cause, severity, confidence, recommendations)

If the API key is missing or the agent fails, the system falls back to rule-based incident templates.

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/v1/health` | Health overview |
| POST | `/api/v1/logs/ingest` | Batch ingest raw log lines |
| POST | `/api/v1/logs/generate?count=200` | Generate & ingest synthetic logs |
| GET | `/api/v1/logs` | Search/filter logs (supports `source_format` filter) |
| GET | `/api/v1/anomalies` | List anomalies |
| GET | `/api/v1/alerts` | List alerts |
| PATCH | `/api/v1/alerts/{id}/ack` | Acknowledge alert |
| GET | `/api/v1/incidents` | List incident reports (includes `analysis_source`, `agent_trace`) |
| POST | `/api/v1/webhook/mock` | Mock alert webhook receiver |

## Configuration

Environment variables (see `.env.example`):

- `GOOGLE_API_KEY` — Gemini API key (or `GEMINI_API_KEY`)
- `GEMINI_MODEL` — default `gemini-flash-latest`
- `AGENT_ENABLED` — enable/disable LangGraph agent (default `true`)
- `AGENT_MAX_ITERATIONS` — max tool-calling loops (default `5`)
- `ANOMALY_ZSCORE_THRESHOLD` — z-score sensitivity (default 2.5)
- `ANOMALY_WINDOW_SECONDS` — rolling window size (default 300)
- `ALERT_ERROR_RATE_PCT` — error rate alert threshold (default 10%)
- `ALERT_LATENCY_MS` — latency alert threshold (default 2000ms)

## Platform Log Formats

The parser auto-detects and tags logs with `source_format`:

| Format | `source_format` | Example file |
|--------|-----------------|--------------|
| Generic structured / JSON | `generic` | `sample_logs/app.log` |
| Kubernetes CRI / Docker JSON | `k8s` | `sample_logs/k8s.log` |
| AWS CloudWatch (tab + JSON) | `cloudwatch` | `sample_logs/cloudwatch.log` |
| Azure Monitor diagnostics | `azure` | `sample_logs/azure.log` |

Ingest platform samples:

```bash
curl -s -X POST http://localhost:8000/api/v1/logs/ingest \
  -H "Content-Type: application/json" \
  -d "{\"lines\": $(jq -Rs 'split("\n") | map(select(length>0))' sample_logs/k8s.log)}"
```

Filter in Log Explorer or via API: `GET /api/v1/logs?source_format=k8s`

## Tests

```bash
make test
```

Or:

```bash
PYTHONPATH=. pytest tests/ -v
```

## MVP Shortcuts

- Sync SQLAlchemy (no async driver)
- SQLite single-file DB, no Alembic migrations (delete `watchdog.db` after schema changes)
- Anomaly detection runs inline on ingest (no background worker)
- Agent runs synchronously per anomaly (no Celery)
- Rule-based fallback when Gemini is unavailable
- Alerts simulated via logged webhook payloads
- Platform parsing supports common K8s/CloudWatch/Azure shapes (not full cloud SDK ingestion)

## Sample Logs

Pre-generated samples:

- `sample_logs/app.log` — generic synthetic logs
- `sample_logs/k8s.log` — Kubernetes CRI / Docker JSON
- `sample_logs/cloudwatch.log` — AWS CloudWatch tab + JSON
- `sample_logs/azure.log` — Azure Monitor diagnostics

Regenerate all:

```bash
make sample-logs
```
