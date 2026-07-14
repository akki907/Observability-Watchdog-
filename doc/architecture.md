# Observability Watchdog — Architecture

This document describes the system architecture for the **Intelligent Observability & Event Watchdog** MVP.

Supported log formats: **generic** (structured text + JSON), **Kubernetes** (CRI/containerd + Docker JSON), **AWS CloudWatch** (tab-delimited Lambda + JSON export), **Azure Monitor** (App Service diagnostic JSON). Each ingested entry is tagged with `source_format`.

## 1. System Context

High-level view of actors, external systems, and the main application boundary.

```mermaid
flowchart TB
    subgraph users [Users]
        SRE[SRE / Operator]
    end

    subgraph app [Observability Watchdog]
        API[FastAPI Backend]
        UI[Streamlit Dashboard]
        DB[(SQLite)]
    end

    subgraph external [External]
        Gemini[Google Gemini API]
        MockWebhook[Mock Webhook Endpoint]
    end

    subgraph sources [Log Sources]
        SyntheticGen[Synthetic Log Generator]
        BatchUpload[Batch Log Upload]
    end

    SRE --> UI
    SRE --> API
    UI -->|REST HTTP| API
    SyntheticGen --> API
    BatchUpload --> API
    API --> DB
    API --> Gemini
    API --> MockWebhook
```

## 2. Layered Architecture

The backend follows **Clean Architecture** with Repository Pattern and a thin API layer.

```mermaid
flowchart TB
    subgraph presentation [Presentation Layer]
        Streamlit[streamlit_app/]
        FastAPIRoutes[backend/app/api/]
    end

    subgraph application [Application Layer]
        LogService[LogService]
        AnomalyService[AnomalyService]
        AlertService[AlertService]
        IncidentService[IncidentService]
        HealthService[HealthService]
    end

    subgraph domain [Domain / Intelligence Layer]
        Parser[ingestion/parser]
        Generator[ingestion/generator]
        ErrorRateDetector[detectors/error_rate]
        LatencyDetector[detectors/latency]
        AlertEngine[alerts/engine]
        IncidentAnalyzer[ai/analyzer]
        LangGraphAgent[ai/agent/graph]
    end

    subgraph infrastructure [Infrastructure Layer]
        Repositories[repositories/]
        SQLAlchemy[SQLAlchemy ORM]
        SQLite[(watchdog.db)]
        WebhookClient[alerts/webhook]
    end

    Streamlit --> FastAPIRoutes
    FastAPIRoutes --> LogService
    FastAPIRoutes --> AnomalyService
    FastAPIRoutes --> AlertService
    FastAPIRoutes --> IncidentService
    FastAPIRoutes --> HealthService

    LogService --> Parser
    LogService --> ErrorRateDetector
    LogService --> LatencyDetector
    LogService --> AlertEngine
    LogService --> IncidentAnalyzer
    IncidentAnalyzer --> LangGraphAgent

    LogService --> Repositories
    AnomalyService --> Repositories
    AlertService --> Repositories
    IncidentService --> Repositories
    AlertEngine --> WebhookClient
    LangGraphAgent --> Repositories

    Repositories --> SQLAlchemy
    SQLAlchemy --> SQLite
```

## 3. Log Ingestion & Anomaly Pipeline

End-to-end flow from raw logs to alerts and incidents.

```mermaid
sequenceDiagram
    participant Client as Client / Streamlit
    participant API as FastAPI /logs
    participant Parser as Log Parser
    participant LogSvc as LogService
    participant DB as SQLite
    participant Detect as Statistical Detectors
    participant Agent as LangGraph Agent
    participant Alert as Alert Engine
    participant Webhook as Mock Webhook

    Client->>API: POST /logs/ingest or /logs/generate
    API->>LogSvc: ingest_lines(lines)
    LogSvc->>Parser: parse_log_line per line
    Parser-->>LogSvc: ParsedLogEntry
    LogSvc->>DB: persist log_entries

    LogSvc->>Detect: ErrorRateDetector + LatencyDetector
    Detect-->>LogSvc: DetectionResult

    alt anomaly detected
        LogSvc->>DB: persist anomaly
        LogSvc->>Agent: investigate anomaly
        Agent->>DB: tool calls search_logs / summarize_errors
        Agent-->>LogSvc: IncidentAnalysis
        LogSvc->>DB: persist incident

        alt threshold breached
            LogSvc->>Alert: evaluate + create alert
            Alert->>Webhook: POST simulated payload
            Alert->>DB: persist alert + webhook_log
        end
    end

    LogSvc-->>API: LogIngestResponse
    API-->>Client: counts + anomalies + alerts
```

## 4. LangGraph Incident Agent

Multi-step agent loop powered by **Google Gemini** (`gemini-flash-latest`). Runs **after** statistical detection; falls back to rule-based templates if the API key is missing or the agent fails.

```mermaid
stateDiagram-v2
    [*] --> PrepareContext: anomaly + related logs
    PrepareContext --> AgentNode: system prompt + context
    AgentNode --> ToolsNode: tool_calls present
    AgentNode --> Finalize: no tool_calls OR max iterations
    ToolsNode --> AgentNode: tool results
    Finalize --> [*]: IncidentAnalysisOutput

    note right of AgentNode
        Gemini decides:
        search_logs
        summarize_errors
        get_anomaly_context
    end note

    note right of Finalize
        Structured output:
        summary, root_cause,
        severity, confidence,
        recommendations
    end note
```

### Agent tools

| Tool | Purpose |
|------|---------|
| `search_logs` | Filter logs by service, level, keyword, time window |
| `summarize_errors` | Top error messages and affected services |
| `get_anomaly_context` | Detector metrics, z-score, observation window |

## 5. Data Model

Five primary tables in SQLite.

```mermaid
erDiagram
    log_entries {
        int id PK
        datetime timestamp
        string level
        string service
        text message
        float latency_ms
        int status_code
        string trace_id
        string source_format
        text raw_line
        datetime ingested_at
    }

    anomalies {
        int id PK
        string detector_type
        string metric_name
        float value
        float threshold
        float z_score
        datetime window_start
        datetime window_end
        datetime detected_at
        text log_entry_ids
    }

    incidents {
        int id PK
        int anomaly_id FK
        text summary
        text root_cause
        string severity
        float confidence
        text recommendations
        string analysis_source
        text agent_trace
        datetime created_at
    }

    alerts {
        int id PK
        int anomaly_id FK
        string severity
        text message
        string channel
        text payload
        bool acknowledged
        datetime acknowledged_at
        datetime created_at
    }

    webhook_log {
        int id PK
        int alert_id FK
        string url
        text payload
        int response_status
        datetime sent_at
    }

    anomalies ||--o{ incidents : generates
    anomalies ||--o{ alerts : triggers
    alerts ||--o{ webhook_log : delivers
```

## 6. Streamlit Dashboard

Multi-page demo UI consuming the FastAPI REST API. The Dashboard overlays **red dashed vertical spike markers** on error-rate and latency trend charts at each detected anomaly timestamp (capped at 10 per chart). Log Explorer supports filtering by `source_format`.

```mermaid
flowchart LR
    subgraph pages [Streamlit Pages]
        Home[app.py Home]
        Dashboard[1 Dashboard]
        LogExplorer[2 Log Explorer]
        Anomalies[3 Anomalies]
        Alerts[4 Alerts]
        Incidents[5 Incidents]
    end

    subgraph charts [Plotly Charts]
        ErrorRate[Error Rate Over Time]
        Latency[Latency Trend]
        Volume[Log Volume]
        AnomalyScatter[Anomaly Scatter]
    end

    APIClient[api_client.py]

    Dashboard --> APIClient
    LogExplorer --> APIClient
    Anomalies --> APIClient
    Alerts --> APIClient
    Incidents --> APIClient

    Dashboard --> ErrorRate
    Dashboard --> Latency
    Dashboard --> Volume
    Anomalies --> AnomalyScatter

    APIClient -->|GET POST PATCH| FastAPI[FastAPI :8000]
```

## 7. Project Structure

```
observable_agent/
├── backend/
│   ├── app/                 # FastAPI, services, repositories, models, schemas
│   ├── ingestion/           # Parser + synthetic log generator
│   ├── detectors/           # Z-score error-rate, EWMA latency
│   ├── alerts/              # Alert engine + simulated webhook
│   └── ai/
│       ├── analyzer.py      # Facade: agent primary, rule fallback
│       └── agent/           # LangGraph + Gemini workflow
├── streamlit_app/           # Demo dashboard (5 pages)
├── tests/                   # Unit tests
├── sample_logs/             # Pre-generated sample data (generic, k8s, cloudwatch, azure)
└── doc/                     # Architecture documentation
```

## 8. Design Decisions & Trade-offs

| Decision | Choice | Rationale |
|----------|--------|-----------|
| Anomaly detection | Z-score + EWMA (statistical) | Explainable, no black-box ML for MVP |
| Incident analysis | LangGraph + Gemini agent | Real multi-step investigation with tools |
| Fallback | Rule-based templates | Demo works without API key |
| Database | SQLite + sync SQLAlchemy | Zero-infra, simple MVP |
| Detection timing | Inline on ingest | No Celery/Redis required |
| Alerts | Simulated webhook (logged) | PagerDuty/Slack out of scope |
| Auth | None | JWT stretch goal |

## 9. Configuration

Key environment variables (see `.env.example`):

| Variable | Default | Purpose |
|----------|---------|---------|
| `GOOGLE_API_KEY` | — | Gemini API key |
| `GEMINI_MODEL` | `gemini-flash-latest` | LLM model |
| `AGENT_ENABLED` | `true` | Enable LangGraph agent |
| `AGENT_MAX_ITERATIONS` | `5` | Max tool-calling loops |
| `ANOMALY_ZSCORE_THRESHOLD` | `2.5` | Spike sensitivity |
| `ALERT_ERROR_RATE_PCT` | `10.0` | Error-rate alert threshold |
| `ALERT_LATENCY_MS` | `2000` | Latency alert threshold |
