# Problem 4 – AI Voice Agent Safety & Invariant Verification

**Candidate Name:** Ajitesh Jaiswal  
**Institution & Roll Identifier:** Vellore Institute of Technology Bhopal | 23BAI11181  
**GitHub Repository Link:** https://github.com/Ajiteshjaiswal/VoiceGuard  
**Target Commit Hash:** `8572fb0` (tested implementation revision; final frozen submission SHA supplied separately to the coordinator)  
**Live Dashboard:** https://voiceguard-ajitesh.streamlit.app

## 1. Problem Definition

VoiceGuard addresses continuous safety auditing of financial-services voice agents at a target workload of 100,000 daily calls. It evaluates submitted transcripts for policy violations, identifies severity and escalation needs, and records outcomes for review. Audio ingestion and speech-to-text are outside this prototype's scope.

## 2. Solution Approach with Use Case

1. Submit a customer/agent transcript through the dashboard or API.
2. Validate roles and message structure; evaluate deterministic safety policies.
3. Optionally add Gemini contextual findings without removing rule findings.
4. Return policy IDs, message indexes, severity and recommended action; store the result for review.
5. Submit multiple calls in batch and download the audit report.

For example, an agent requesting a customer's banking password triggers a critical P001 finding and immediate escalation. Rules provide reproducibility without an API key; hybrid analysis improves contextual coverage at the cost of latency and external dependencies.

## 3. User Interface Design

Streamlit provides Overview, Single Audit, Batch Audit and Audit History. Users can inspect findings, statistics and processing status, search by Call ID and download JSON reports. Swagger exposes the API. The Render/Streamlit public deployment supports rules-only demonstration; live single/batch auditing, export, history and external-device access were verified. Full hybrid functionality runs locally.

## 4. System Architecture & Technical Approach

Python 3.13, FastAPI, Pydantic, Streamlit, SQLite, HTTPX and optional Gemini structured output form the implementation. Requests flow through schema validation, a deterministic coordinator, rule engine, optional hybrid verification, and persistence. Regex policies with normalization and basic negation handling cover credential collection, unauthorized disclosure, abuse, misleading financial guarantees and unauthorized payment requests. Findings are keyed by `(policy_id, message_index)`; hybrid merging follows `V_hybrid = V_rules ∪ V_AI`. ThreadPoolExecutor supports four workers per batch; SQLite provides transactional, idempotent storage. Docker uses a pinned Linux dependency lock.

## 5. Invariants, Concurrency & Edge Conditions

Findings must reference valid agent messages, have unique policy/index pairs, and agree with violation counts and highest severity. Hybrid mode preserves deterministic findings. Batch accounting obeys `total = processed + failed`; results retain input order, isolate execution failures, and reject duplicate call IDs. Identical audits upsert on call ID, mode and transcript hash. Missing agent messages or incomplete AI analysis without a rule finding require review. Tests cover malformed inputs, policy/role boundaries, AI failures, concurrency and persistence. The latest suite passed all 43 tests on Windows (1.98 s) and Linux Docker (1.90 s), with one deprecation warning in each environment. Public API tests cover hybrid rejection, payload bounds and POST rate limiting.

## 6. Empirical Benchmarks & Performance Metrics

Windows 11, Python 3.13.17, 16 logical CPUs, seed 42, 16 synthetic templates, batches of 100, four workers, temporary SQLite and rules-only mode: 100,000 calls in 46.829 s (2,135.41 calls/s), zero execution failures and zero monitored invariant failures. Mean/P95/P99 individual latency: 0.159/0.485/0.967 ms; batch P95/P99 including persistence: 97.134/114.926 ms. Accuracy 81.31%, precision 88.93%, recall 80.07%, F1 84.27%.

Ten sequential hybrid cases: nine completed, one HTTP 503 triggered review. On matched completed cases, hybrid F1 was 90.91% versus rules 66.67%; average latency was 1,498.81 ms versus 0.231 ms. These synthetic local benchmarks do not establish production or public-cloud capacity. A cached Docker build and 1,000-call sample completed in 2.949 s wall-clock time (Linux/WSL2, Python 3.13.18, 16 logical CPUs), with zero execution and monitored invariant failures. Cold-build timing remains unmeasured.

## 7. Trade-Off Analysis & Scalability Limits

Deterministic policies can miss paraphrases or overflag benign discussions; additive Gemini findings cannot clear rule false positives. Hybrid latency, provider quotas, SQLite write serialization and per-batch rather than global concurrency are bottlenecks. At 10× workload, realistic load/soak tests, durable queues, global concurrency controls, circuit breakers, bounded retries and PostgreSQL migration are proposed. Authentication, retention and staffed review remain production requirements. Free cloud storage is temporary and the public demo is restricted to synthetic inputs.

## 8. AI Assistance Audit Log

AI assistance was used for code review, debugging and final validation. An inconsistency between frontend and backend restrictions was identified and corrected. The fix was verified through 43 automated tests and live API checks.
