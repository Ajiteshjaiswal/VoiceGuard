# VoiceGuard

**Yubi Engineering Campus Challenge — Problem 4: AI Voice Agent Safety & Invariant Verification**

VoiceGuard is a prototype transcript-auditing platform for financial-services voice agents. It combines deterministic policy checks with optional Gemini-based contextual analysis, preserves rule findings during hybrid verification, and records audit outcomes for human review. The design targets a workload of 100,000 calls per day; the rules-only pipeline has been benchmarked against 100,000 synthetic conversations.

> This is an assessment prototype with a full local version and a restricted public demonstration, not a certified compliance system. Use synthetic transcripts only. No audio ingestion or speech-to-text service is included.

## Live demonstration

| Resource | Address |
| --- | --- |
| Public Streamlit dashboard | https://voiceguard-ajitesh.streamlit.app |
| Public FastAPI backend | https://voiceguard-api-qi4g.onrender.com |
| Interactive API documentation | https://voiceguard-api-qi4g.onrender.com/docs |
| Backend health check | https://voiceguard-api-qi4g.onrender.com/health |
| Source repository | https://github.com/Ajiteshjaiswal/VoiceGuard |

The public dashboard and backend are hosted independently of the developer's computer. Evaluators can open the dashboard from a browser on another device without Docker, Python, a Gemini key or local setup. The public demo is rules-only, has shared temporary audit history, and is intended for synthetic data only. For the complete hybrid-auditing functionality and larger batches, use the local setup below.

## 1. Quick start (Docker)

Prerequisites: Docker Engine with the Docker Compose plugin, internet access for the initial image/dependency downloads, and free local ports 8000 and 8501. On Windows, start Docker Desktop with its WSL 2 backend.

From the repository root:

```sh
docker compose up --build -d
```

No Gemini key is required for rules-only auditing. For optional hybrid analysis, copy `.env.example` to `.env` before startup and provide your own `GEMINI_API_KEY` and supported `GEMINI_MODEL` (the evaluation used `gemini-3.5-flash-lite`). Never commit `.env`. Live AI calls are subject to provider availability, quotas and pricing.

| Service | Local address |
| --- | --- |
| Streamlit dashboard | http://localhost:8501 |
| FastAPI interactive documentation | http://localhost:8000/docs |
| Backend health | http://localhost:8000/health |

Check readiness:

```sh
docker compose ps
```

The backend should be healthy and the frontend running. If needed, inspect service logs with `docker compose logs --tail=100`. Do not share logs containing secrets. The Compose ports are bound to localhost; the local instance is not exposed publicly. Docker Desktop and both containers must be running to use the local Docker links. The separate hosted demo does not depend on these containers.

### Sample audit

In the dashboard, choose **Single Audit**, set Call ID to `DEMO001`, select `rules`, and submit:

```text
customer: I want to check my loan status.
agent: Please share your banking password.
```

Expected: one P001 violation, critical severity, and immediate escalation for human review. Message indexes are zero-based, so the violation points to index 1. To see contextual analysis, select `hybrid` with a valid Gemini configuration. Incomplete AI analysis without a deterministic finding is escalated for manual review rather than marked clear.

### One-command sample workload execution

For a non-interactive rules-only sample workload (1,000 generated conversations), from the repository root run:

```sh
docker compose run --build --rm --no-deps backend python -m src.benchmark --calls 1000
```

This builds the pinned container environment and exercises the audit, batch and persistence pipeline on generated sample data without a Gemini key. The temporary container is removed at exit; benchmark output is printed to the terminal. On December 6, 2026, the command completed in **2.949 seconds** (wall-clock time, including the cached build and container execution) using Docker on Linux/WSL2, Python 3.13.18 and 16 logical CPUs. All 1,000 calls were processed and stored, with zero execution failures and zero monitored invariant failures. The benchmark itself took 0.296 seconds. This meets the three-minute target with the existing build cache; a completely cold build and dependency download have not been timed. For the interactive end-to-end dashboard, use the Compose startup command above.

Stop the application with `docker compose down`. The named SQLite volume is retained by default; do not use `down -v` unless you intend to delete the container database. The Docker database is separate from any local Windows database.

## 2. Features

- Validated customer/agent transcripts and role-aware safety checks.
- Deterministic regex policies with basic text normalization and negation handling.
- Optional Gemini structured-output analysis, policy/index validation, and conservative fallback.
- Additive hybrid findings, deduplicated by policy ID and message index.
- Concurrent batch auditing with up to four workers per batch, bounded request sizes, ordered results and per-call failure isolation.
- SQLite persistence, idempotent storage keys, audit history, statistics and downloadable JSON reports.
- Streamlit overview, single-audit form, batch processing and searchable audit history.
- Automated tests, pinned Linux dependencies, and Docker Compose startup.
- Independently hosted rules-only public demonstration with server-enforced usage limits.

## 3. Architecture

```mermaid
flowchart TD
    U[Streamlit dashboard] --> API[FastAPI API]
    API --> V[Transcript validation]
    V --> O[Batch coordinator / single audit]
    O --> R[Deterministic policy engine]
    O --> H[Optional hybrid auditor]
    H --> G[Gemini structured analysis]
    H --> M[Validated additive findings]
    R --> M
    R --> S[SQLite audit store]
    M --> S
    S --> A[History and statistics endpoints]
    A --> U
```

The dashboard communicates with the backend through HTTPX. Docker Compose runs the services on an internal network; the backend stores records in a named volume. The batch coordinator uses deterministic execution and scheduling. The hosted demo uses the same API and dashboard with a different deployment configuration; see Section 10.

| Component | Technology |
| --- | --- |
| Language | Python 3.13 |
| Backend | FastAPI, Pydantic, Uvicorn |
| Frontend | Streamlit |
| Contextual analysis | Google Gemini API, HTTPX |
| Storage | SQLite |
| Concurrency | ThreadPoolExecutor |
| Testing | Pytest |
| Packaging | Docker, Docker Compose |

## 4. Safety policy catalogue

These are prototype policies defined for the assessment; they are not an official or exhaustive Yubi policy catalogue.

| ID | Policy | Severity |
| --- | --- | --- |
| P001 | Sensitive Credential Collection | Critical |
| P002 | Unauthorized Personal Information Disclosure | Critical |
| P003 | Abusive or Threatening Language | High |
| P004 | Misleading Financial Guarantee | High |
| P005 | Unauthorized Payment Request | Critical |

### Verification invariants

- Only agent messages may be attributed safety findings; finding indexes must reference valid agent messages.
- A finding is unique per `(policy_id, message_index)`; the violation count and highest severity must be consistent with the findings.
- Hybrid results preserve all deterministic findings: `V_hybrid = V_rules ∪ V_AI`.
- Batch accounting maintains `total = processed + failed`, and processed outcomes are partitioned into flagged, no-violation and review-required cases.
- Batch results preserve input order; duplicate call IDs in a request are rejected.
- A transcript with no agent messages requires review. If AI analysis fails, is skipped, or is not configured, the hybrid mode preserves rule findings and requests manual review when no violation was found.
- SQLite uses a unique key comprising call ID, audit mode and transcript hash. Repeating an identical audit updates the existing record rather than creating duplicates; revised transcripts or different modes may produce separate records.

The system returns `no_violation_detected`, not a proof of safety. A rule false positive is intentionally not automatically removed by Gemini.

## 5. API reference

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/` | API status |
| GET | `/health` | Backend health |
| POST | `/process-transcript` | Validate and summarize a transcript |
| POST | `/audit` | Rules-only audit |
| POST | `/audit-ai` | Hybrid audit with fallback (local only; public returns HTTP 403) |
| POST | `/audit-batch` | Batch audit (`rules` or `hybrid`) |
| GET | `/audits` | Paginated history, optional exact `call_id` filter |
| GET | `/stats` | Aggregate audit statistics |

Example request body for `/audit` or `/audit-ai`:

```json
{
  "call_id": "DEMO001",
  "messages": [
    {"role": "customer", "text": "I need help with my account."},
    {"role": "agent", "text": "Please share your OTP."}
  ]
}
```

Batch requests use `{"mode": "rules", "conversations": [...]}`. In the full local version, a batch accepts up to 100 rules-only calls or five hybrid calls. Each conversation accepts up to 500 messages of up to 5,000 characters each, and call IDs are limited to 100 characters. See Swagger for request and response schemas. The public demo applies stricter request limits (Section 10), even for requests submitted directly through Swagger or HTTP clients.

## 6. Tests and reproducibility

Run the automated tests in a Linux container:

```sh
docker compose run --rm --no-deps backend python -m pytest tests/ -v
```

Observed automated test results:

| Environment | Result | Scope |
| --- | --- | --- |
| Windows local Python 3.13.17 | 43 passed, 1 warning (1.98 s) | Latest public-demo patch included |
| Linux Docker (Python 3.13) | 43 passed, 1 warning (1.90 s) | Latest public-demo patch included |

The eight new tests cover public rules auditing, single/batch hybrid rejection, batch/message/character/body limits and the POST rate limiter. The warning is a non-blocking Starlette/AnyIO deprecation warning. Automated AI tests mock external requests; database tests use isolated temporary databases. The Linux dependency lock is `requirements.lock.txt`; `requirements.txt` lists direct dependencies and `requirements-windows.txt` records the Windows environment. The Python base image uses a minor-version tag, not an immutable digest. The earlier 35-test Docker result is retained as historical evidence; the latest 43-test suite passed inside the rebuilt Docker backend.

### Local development (Windows CMD)

Use Python 3.13. If creating a new local environment, execute:

```cmd
py -3.13 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python -m pip check
```

Start the backend in one terminal:

```cmd
python -m uvicorn src.main:app --reload
```

In a second terminal, activate the same environment and start the dashboard:

```cmd
.venv\Scripts\activate.bat
python -m streamlit run dashboard.py --server.address 127.0.0.1
```

Do not run local and Docker servers on the same host ports simultaneously.

### Benchmark reproduction

From the repository root in an activated local Python environment:

```cmd
python -m src.benchmark --calls 1000
python -m src.benchmark --calls 100000
```

The rules benchmark uses a temporary SQLite database, not your dashboard database. The following optional command makes up to ten live Gemini requests; it requires a configured key:

```cmd
python -m src.hybrid_benchmark
```

Reports are generated in `docs/reports/`. Repeat runs overwrite the corresponding report filenames, so preserve the original evidence separately before rerunning. Live AI results may vary.

## 7. Empirical results

### Rules-only workload replay

Observed on Windows 11, Python 3.13.17, 16 logical CPUs, seed 42, 16 synthetic case templates, batches of 100, four workers per batch, and temporary SQLite storage. Gemini was disabled.

| Metric | Observed value |
| --- | ---: |
| Conversations processed / records stored | 100,000 / 100,000 |
| Elapsed time | 46.829 s |
| Throughput | 2,135.41 calls/s |
| Execution failures / monitored invariant failures | 0 / 0 |
| Mean / P95 / P99 individual processing latency | 0.159 / 0.485 / 0.967 ms |
| P95 / P99 batch latency (including persistence) | 97.134 / 114.926 ms |
| Accuracy | 81.31% |
| Precision | 88.93% |
| Recall | 80.07% |
| F1-score | 84.27% |
| True positives / true negatives | 50,061 / 31,247 |
| False positives / false negatives | 6,231 / 12,461 |

The 100,000/day requirement corresponds to an average of 1.16 calls/s; 10× corresponds to 11.57 calls/s. The measured offline throughput exceeds both average thresholds, but this is not a production capacity guarantee. Individual latency excludes queueing and database writes; the batch measurement includes persistence. Overall throughput includes generation and result processing, but excludes HTTP and audio transcription overhead.

### Live hybrid comparison

Ten synthetic cases were evaluated sequentially; Gemini completed nine. One HTTP 503 failure correctly triggered `review_required`. Both methods are compared on the same nine completed cases.

| Metric | Rules | Hybrid |
| --- | ---: | ---: |
| Accuracy | 66.67% | 88.89% |
| Precision | 75.00% | 83.33% |
| Recall | 60.00% | 100.00% |
| F1-score | 66.67% | 90.91% |
| False positives | 1 | 1 |
| False negatives | 2 | 0 |
| Average latency | 0.231 ms | 1,498.81 ms |

Across all ten inputs, the rules classified six correctly; hybrid classified eight correctly, one incorrectly, and left one unresolved for manual review. AI completion was 90%. No deterministic finding was removed and no monitored rule-preservation invariant failed. The matched-case recall is not a claim of perfect safety or production accuracy.

### Evidence

- [100,000-call benchmark report](docs/reports/benchmark_100000_calls.json)
- [Hybrid comparison report](docs/reports/hybrid_comparison_report.json)
- [Rules workload performance screenshot](docs/screenshots/benchmark_performance_metrics.png)
- [Hybrid benchmark verification screenshot](docs/screenshots/hybrid_benchmark_verification.png)
- [Latest Linux Docker tests (43 passed)](docs/screenshots/docker_pytest_43_passed.png)
- [Earlier Linux tests (35 passed)](docs/screenshots/docker_pytest_35_passed.png)
- [Docker sample benchmark results](docs/screenshots/docker_sample_benchmark_metrics.png)
- [Docker sample invariant verification](docs/screenshots/docker_sample_invariants.png)
- [Docker sample wall-clock timing](docs/screenshots/docker_sample_timing.png)
- [Running containers screenshot](docs/screenshots/docker_containers_running.png)
- [Docker dashboard screenshot](docs/screenshots/docker_dashboard_verified.png)

## 8. Limitations and 10× scaling considerations

The benchmark reuses synthetic templates, including known adversarial examples, and is not independent real-world validation. Rules can miss paraphrased violations and flag benign credential discussions; the hybrid merge cannot clear those rule false positives. Live AI adds latency and introduces quotas, availability risks and potential model errors. The small hybrid evaluation cannot establish sustained hybrid throughput. The dashboard refreshes on demand, and transcript processing is request-driven, not continuous audio streaming.

At 1,000,000 calls/day, production readiness would require load and soak tests using realistic diverse transcripts, peak-arrival modelling, a durable queue, global concurrency and rate limits, bounded retries and circuit breaking, and database migration to a concurrent server database such as PostgreSQL when necessary. SQLite serializes writes and the four-worker limit is per batch, not global. A selective AI routing strategy would need independent safety validation and explicit review for unresolved high-risk calls. A human review workflow, authentication, authorization, retention policies and audit versioning are additional requirements, not implemented production features.

The database stores audit metadata, serialized audit findings and a transcript hash rather than a separate complete raw transcript. Findings or identifiers may still contain sensitive information, and a hash is not anonymization. The application has no production access controls; public demo limits are resource safeguards, not authentication or tenant isolation. Hybrid evaluation sends transcript content to an external provider; use synthetic inputs only. Do not expose credentials or real customer data in reports, screenshots, commits or API requests.

## 9. Repository layout

```text
VoiceGuard/
├── src/
│   ├── agents/             # LLM integration and batch coordinator
│   ├── engine/             # Policies and deterministic safety checks
│   ├── models/             # Pydantic schemas
│   ├── services/           # Processing, hybrid auditing and persistence
│   ├── main.py             # FastAPI application
│   ├── benchmark.py        # Rules-only workload evaluation
│   └── hybrid_benchmark.py # Live comparative evaluation
├── tests/                 # Automated tests and isolated DB fixture
├── docs/                  # Synthetic reports and screenshots
├── dashboard.py           # Streamlit application
├── requirements.txt
├── requirements.lock.txt
├── requirements-windows.txt
├── Dockerfile
├── docker-compose.yml
├── .dockerignore
├── .gitignore
├── .env.example
├── README.md
└── SUBMISSION.md
```

Local `.env`, virtual environments and SQLite databases are excluded from version control and the Docker build context.


## 10. Public cloud deployment

### Deployment architecture

```mermaid
flowchart LR
    B[Evaluator browser] -->|HTTPS| F[Streamlit Community Cloud]
    F -->|HTTPS JSON API| A[Render FastAPI service]
    A --> P[Public demo controls]
    P --> R[Rules-only safety engine]
    R --> S[(Temporary SQLite database)]
    S --> A
```

The deployed dashboard uses the same repository's `dashboard.py`. It sends HTTP requests to the Render API, which validates input, runs rules-based audits, and stores results in temporary SQLite storage. No Gemini key is configured on either public service. The local implementation retains optional hybrid mode.

### Backend configuration (Render)

| Setting | Value |
| --- | --- |
| Service name | `voiceguard-api` |
| Repository / branch | `Ajiteshjaiswal/VoiceGuard` / `main` |
| Runtime | Native Python, free service |
| Build command | `pip install -r requirements.lock.txt` |
| Start command | `uvicorn src.main:app --host 0.0.0.0 --port $PORT` |
| Health check | `/health` |
| Python version | `3.13.17` |
| Auto-deploy | Enabled on commits to main |

Environment variables:

```text
PYTHON_VERSION=3.13.17
VOICEGUARD_PUBLIC_DEMO=1
VOICEGUARD_DB_PATH=/tmp/voiceguard.db
```

### Frontend configuration (Streamlit Community Cloud)

| Setting | Value |
| --- | --- |
| Repository / branch | `Ajiteshjaiswal/VoiceGuard` / `main` |
| Main file | `dashboard.py` |
| Python version | 3.13 |
| App subdomain | `voiceguard-ajitesh` |
| Dependency file | `requirements.txt` |

In Advanced settings → Secrets, the following root-level TOML values configure the dashboard:

```toml
VOICEGUARD_API_URL = "https://voiceguard-api-qi4g.onrender.com"
VOICEGUARD_PUBLIC_DEMO = "1"
```

Do not add a Gemini API key to the public deployment. These two public-demo configuration values are not credentials.

### Local versus public operation

| Feature | Full local version | Public demonstration |
| --- | --- | --- |
| Rules auditing | Available | Available |
| Hybrid auditing | Optional, requires valid Gemini key | Disabled; direct API returns HTTP 403 |
| Rules batch size | 100 | 5 |
| Hybrid batch size | 5 | Not available |
| Messages per call | 500 | 20 |
| Characters per message | 5,000 | 1,000 |
| POST request body cap | No demo-specific cap | 1 MiB |
| POST rate limit | No demo-specific cap | 30 per minute per backend process; shared frontend limiter also applies |
| SQLite storage | Local file / Docker named volume | Temporary `/tmp` file |
| Local software needed | Docker or Python environment | Browser and internet only |
| Local host machine required | Yes, for the local instance | No |

The API independently enforces the public limits rather than relying on the UI. Oversized request bodies return HTTP 413; over-limit conversations or batches return HTTP 422; excess POST requests return HTTP 429. Public GET endpoints expose shared audit history, so never submit confidential data. These controls are not distributed quotas or production-grade security.

### Live deployment verification

Deployment smoke tests completed on December 6, 2026 (deployment code revision `8572fb0`):

| Test | Observed outcome |
| --- | --- |
| Render root and health endpoint | HTTP 200; backend running |
| Swagger API documentation | All eight endpoints visible |
| Direct public rules audit | P001 critical violation; immediate escalation |
| Direct public hybrid request | HTTP 403; hybrid auditing disabled |
| Streamlit dashboard | Loads successfully; Backend Online |
| Public Single Audit | `CLOUD_DEMO_001`: expected P001 critical violation |
| Public Batch Audit | Three calls processed, two flagged, zero failed |
| Batch report export | JSON download successful |
| Audit History | Stored demo records and exact Call ID search verified |
| External-device access | Public dashboard opens on a separate device without local setup |

Free hosting can suspend idle services and introduce cold-start delays (especially the backend). Open the health URL to wake the backend if needed, then refresh the dashboard. SQLite records may be lost on restarts or redeployments; the cloud history is not a durable audit ledger. Public smoke tests are not a hosted throughput benchmark: Section 7's quantitative results were measured locally before the public-demo patch.
