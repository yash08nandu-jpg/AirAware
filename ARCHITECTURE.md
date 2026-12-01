# Production Architecture: AI-Powered AQI Monitoring Dashboard

## 1. Architecture Goals and Constraints

The architecture supports the AQI dashboard described in [PRD.md](./PRD.md), including PM2.5, PM10, CO, NO2, SO2, and O3 observations, provenance, historical analysis, and future environmental measurements.

### Goals
- Keep provider-specific ingestion separate from AQI calculations and presentation.
- Preserve source, station, units, averaging period, timestamps, quality flags, and calculation versions.
- Remain useful when an upstream source is delayed or unavailable without presenting stale data as live.
- Make the initial system straightforward to operate with the requested Streamlit, Python, SQLite, Pandas, NumPy, Plotly, and Pytest stack.
- Allow components and persistence to evolve without embedding provider logic in the UI.

### Explicit SQLite deployment constraint

SQLite is appropriate for a small, single-host production deployment with modest write throughput. It is not a shared database for multiple application replicas. Use a persistent local block volume, one scheduled ingestion writer, short transactions, WAL mode, and bounded busy timeouts. Do not place the database on a network filesystem or ephemeral container storage. Back up using SQLite's online backup API or an equivalent consistent snapshot method.

Before requiring multiple application hosts, high write concurrency, or high availability across hosts, migrate the repository implementation to PostgreSQL behind the same repository interfaces. SQLite WAL improves reader/writer coexistence but does not permit multiple simultaneous writers.

## 2. High-Level Architecture

```mermaid
flowchart LR
    U[Public, students, researchers, authorities] -->|HTTPS| RP[Reverse proxy / TLS termination]
    RP --> ST[Streamlit web application]
    ST --> UI[Presentation: pages, filters, Plotly charts]
    UI --> APP[Application services]
    APP --> DOM[Domain: observations, AQI, trends, policies]
    APP --> REPO[Repository interfaces]
    REPO --> DB[(SQLite: persistent local volume)]
    ING[Scheduled ingestion worker] --> ADAPT[Source adapters]
    ADAPT --> PUB[Public datasets]
    ADAPT --> API[Air-quality APIs]
    ADAPT -. optional .-> IOT[IoT gateway / sensor adapter]
    ADAPT --> VALID[Validate, normalize, deduplicate]
    VALID --> REPO
    APP --> CACHE[Bounded in-process cache]
    OPS[Logs, metrics, health checks, backups] --- ST
    OPS --- ING
    OPS --- DB
```

### Runtime topology

1. **Web process:** Runs Streamlit behind a TLS-terminating reverse proxy. It handles user interaction and read-oriented service calls. The browser never connects directly to SQLite or provider APIs.
2. **Ingestion worker:** A separately supervised scheduled process polls approved sources, validates and normalizes records, and commits batches to SQLite. There is one active writer in the SQLite deployment.
3. **Storage:** SQLite file and backups reside on persistent, access-controlled local storage. WAL and shared-memory sidecar files must remain on the same host and volume as the database.
4. **Optional sensor ingress:** Add an authenticated gateway/adapter when sensor ingestion is approved. Do not expose the database or accept arbitrary device writes directly.
5. **Operations:** Process supervision, application logs, provider-freshness monitoring, disk monitoring, and tested backup/restore procedures are part of production readiness.

**MVP implementation note:** The delivered Streamlit app fetches Open-Meteo data only after the user submits a location request; it does not run an autonomous scheduler or background worker. This keeps the initial deployment simple and avoids claiming unattended monitoring. Implement the separate worker described above when scheduled refreshes are required.

## 3. Component Diagram

```mermaid
flowchart TB
    subgraph UI[Streamlit presentation]
        PAGES[Dashboard and history pages]
        CONTROLS[Location, date, pollutant, source filters]
        CHARTS[Plotly charts and accessible tables]
        EXPORT[CSV / report download]
    end
    subgraph APP[Application layer]
        QUERY[Dashboard query service]
        EXPORTS[Export service]
        INSIGHTS[Trend / insight service]
        FRESH[Freshness and coverage service]
    end
    subgraph DOMAIN[Domain layer]
        TYPES[Typed domain models]
        NORMALIZE[Unit and timestamp normalization]
        AQI[AQI calculation and category policy]
        QUALITY[Quality and deduplication rules]
    end
    subgraph INGEST[Ingestion process]
        SCHED[Scheduler / job runner]
        ADAPTERS[Provider adapters]
        VALIDATE[Schema and range validation]
        BATCH[Idempotent batch writer]
    end
    subgraph DATA[Persistence]
        REPOS[Observation, station, source, config repositories]
        SQLITE[(SQLite)]
    end
    PAGES --> CONTROLS
    CONTROLS --> QUERY
    QUERY --> FRESH
    QUERY --> INSIGHTS
    QUERY --> REPOS
    EXPORT --> EXPORTS --> REPOS
    QUERY --> CHARTS
    ADAPTERS --> VALIDATE --> NORMALIZE --> QUALITY --> BATCH
    SCHED --> ADAPTERS
    BATCH --> REPOS
    REPOS --> SQLITE
    AQI --> QUERY
    TYPES --> QUERY
```

### Component responsibilities

- **Streamlit presentation:** Owns layout, interaction, and rendering only. It delegates calculations and data access to application services. Do not place provider calls, SQL, AQI formulas, or complex business rules in page modules.
- **Dashboard query service:** Validates query parameters, retrieves observations, applies the requested AQI policy, returns typed view-ready results and coverage metadata.
- **Source adapters:** Encapsulate provider authentication, pagination, rate limits, response parsing, and provider-specific error translation.
- **Normalization and validation:** Converts timestamps to UTC internally, normalizes pollutant identifiers and units, validates schema/ranges, preserves source metadata, and marks questionable records rather than silently correcting them.
- **AQI policy:** Computes AQI only from valid input and an explicit, versioned jurisdictional standard. Provider-reported AQI and locally calculated AQI remain distinguishable.
- **Repository layer:** Owns parameterized SQL, transaction boundaries, schema migrations, and persistence mapping. Domain/application code depends on interfaces, not SQLite-specific queries.
- **Trend/insight service:** Starts with deterministic descriptive statistics (e.g. observed change over a period). An optional future AI narrative adapter may describe only service-provided facts and must abstain when evidence is inadequate.
- **Export service:** Generates output from the same validated query result and filter model used by the dashboard; includes provenance, units, selected standard, and data-quality context.

## 4. Data Flow Diagram

```mermaid
flowchart TD
    A[Scheduler triggers source job] --> B[Adapter requests provider data]
    B --> C{Provider response valid?}
    C -- No --> E[Record failed run and structured error]
    C -- Yes --> D[Parse source payload]
    D --> F[Normalize pollutant, unit, station, time]
    F --> G[Validate ranges, quality flags, required metadata]
    G --> H{Record acceptable?}
    H -- No --> I[Quarantine or reject with reason]
    H -- Yes --> J[Deduplicate / identify revisions]
    J --> K[Commit observations and ingestion-run metadata]
    K --> L[Refresh latest-data / coverage queries]
    M[User selects location and filters] --> N[Streamlit calls dashboard service]
    N --> O[Read repository; evaluate freshness and coverage]
    O --> P[Apply AQI standard and trend calculations]
    P --> Q[Render status, Plotly chart, accessible table]
    P --> R[Export service creates matching report]
```

### Data-flow rules
- Provider observations retain the provider's observation time, ingestion time, source identifier, station, unit, averaging period, and available quality flags.
- Store normalized observations in UTC; preserve the source timezone/offset when supplied. Convert for display using an explicit timezone.
- Reject malformed records with a reason; retain valid neighboring records from the same response when safe. Do not convert invalid or missing values to zero.
- Make ingestion idempotent using a stable provider record ID when available; otherwise use a documented natural key and an explicit correction/revision policy.
- Mark stale data from its observation timestamp and configured source/metric freshness policy. Retrieval time alone must not make an old observation appear fresh.
- If provider data includes aggregate AQI, persist its origin as provider-reported. Do not confuse it with an AQI calculated by this application.
- Keep any retained raw payloads access-controlled, minimized, and subject to provider terms and retention policy; do not store credentials in payload or logs.

## 5. Database Architecture

### Logical schema

| Table | Purpose and important fields |
|---|---|
| `data_source` | Provider registry: `id`, `name`, `kind`, `enabled`, `attribution`, `config_ref`, `created_at`. `config_ref` points to secret/config management, never contains a secret. |
| `station` | Monitoring location: `id`, `source_id`, `external_id`, `name`, `latitude`, `longitude`, `timezone`, `is_active`, `metadata_json`. Unique on `(source_id, external_id)`. |
| `metric` | Extensible catalog: `id` (e.g. `pm25`, `pm10`, `co`, `no2`, `so2`, `o3`, later temperature/humidity), `display_name`, `quantity`, `canonical_unit`, `is_active`. |
| `observation` | Measurement fact: `id`, `source_id`, `station_id`, `metric_id`, `value`, `unit`, `observed_at_utc`, `ingested_at_utc`, `averaging_period_seconds`, `quality_status`, `source_record_id`, `revision`, `raw_ref`. |
| `aqi_standard` | Versioned standard: `id`, `name`, `jurisdiction`, `version`, `effective_from`, `effective_to`, `definition_ref`, `is_active`. |
| `aqi_category` | Standard-specific ranges and labels: `standard_id`, `category_code`, `label`, `lower_bound`, `upper_bound`, `display_order`, `guidance_ref`. |
| `aqi_result` | Calculated or reported index: `id`, `station_id`, `source_id` nullable for derived result, `standard_id` nullable for provider-native scales, `value`, `category_code`, `dominant_metric_id`, `observed_at_utc`, `calculation_version`, `origin`, `quality_status`. |
| `ingestion_run` | Operational record: `id`, `source_id`, `started_at_utc`, `finished_at_utc`, `status`, `records_seen`, `records_inserted`, `records_rejected`, `error_code`, `safe_error_summary`. |
| `schema_migration` | Applied migration identifiers and timestamps, or use a maintained migration tool with equivalent tracking. |

### Data types and integrity

- Store timestamps as ISO-8601 UTC text or integer epoch consistently; use one representation in every table and migration.
- Use `REAL` for normalized numeric measurements only after validating provider precision and range. Retain original unit and, where required by provider terms, source representation.
- Use foreign keys and enable `PRAGMA foreign_keys = ON` for every connection.
- Add `CHECK` constraints for required status/origin enums and non-negative averaging intervals as appropriate. Do not impose global pollutant bounds that reject legitimate exceptional events; use metric/source-specific validation policy.
- Define observation uniqueness to support idempotency, for example `(source_id, station_id, metric_id, observed_at_utc, averaging_period_seconds, unit, source_record_id, revision)`. Confirm the exact key against each provider's revision semantics.
- Keep AQI standard versions immutable once used; create a new version instead of changing historical thresholds in place.
- Treat user-selected filters as query parameters, not persisted measurement data. Do not persist a user's precise location by default.

### Indexes and query patterns

- `observation(station_id, metric_id, observed_at_utc DESC)` for time-series retrieval.
- `observation(source_id, observed_at_utc DESC)` for source freshness and ingestion checks.
- Unique index for the selected idempotency key.
- `aqi_result(station_id, observed_at_utc DESC, standard_id)` for dashboard history.
- `station(source_id, external_id)` unique index and an index for active stations.
- Use bounded time-window queries and pagination/aggregation for larger histories; avoid reading an unbounded table into Pandas.

### SQLite operations

- Enable WAL, a bounded `busy_timeout`, foreign keys, and an appropriate synchronous setting based on durability requirements.
- Use one ingestion writer with short batched transactions. Readers should use read-only connections where possible.
- Run migrations as a controlled deployment step, not opportunistically from each Streamlit session.
- Monitor database size, free disk, WAL growth, backup age, and query duration. Exercise restore procedures.
- If write contention, database size, availability, or multi-instance needs exceed the agreed single-host envelope, move to PostgreSQL and externalize job scheduling/cache; keep repository contracts stable to limit application changes.

## 6. Suggested Folder Structure

```text
airaware/
├── app.py                         # Streamlit entry point
├── pages/
│   ├── 1_Current_Conditions.py
│   ├── 2_Historical_Analysis.py
│   └── 3_About_Data.py
├── src/
│   └── airaware/
│       ├── config.py              # Validated environment/config loading
│       ├── domain/
│       │   ├── models.py
│       │   ├── metrics.py
│       │   ├── aqi.py
│       │   ├── quality.py
│       │   └── errors.py
│       ├── application/
│       │   ├── dashboard_service.py
│       │   ├── ingestion_service.py
│       │   ├── trend_service.py
│       │   └── export_service.py
│       ├── adapters/
│       │   ├── sources/
│       │   │   ├── base.py
│       │   │   ├── public_dataset.py
│       │   │   └── air_quality_api.py
│       │   ├── sensors/           # Optional authenticated IoT ingress
│       │   └── persistence/
│       │       ├── sqlite.py
│       │       ├── repositories.py
│       │       └── migrations/
│       ├── jobs/
│       │   ├── ingest.py
│       │   └── healthcheck.py
│       ├── presentation/
│       │   ├── charts.py
│       │   ├── tables.py
│       │   └── components.py
│       └── observability/
│           ├── logging.py
│           └── metrics.py
├── tests/
│   ├── unit/
│   ├── contract/
│   ├── integration/
│   └── ui/
├── config/
│   ├── aqi_standards/             # Reviewed, versioned non-secret configs
│   └── sources.example.toml
├── scripts/
│   ├── backup_db.py
│   └── restore_check.py
├── pyproject.toml
├── .streamlit/
│   └── config.toml
└── README.md
```

Keep secrets, production database files, raw data exports, and local environment files out of source control. The `config/` directory contains only reviewed non-secret configuration.

## 7. Design Patterns

1. **Ports and adapters (hexagonal architecture):** Application/domain logic depends on source and repository protocols; API, dataset, sensor, and SQLite details live in adapters.
2. **Repository pattern:** Encapsulates SQL and maps database rows to domain models. Supports tests with an in-memory/temp SQLite implementation and a future PostgreSQL adapter.
3. **Adapter pattern:** Converts each provider's schema, timestamps, units, and errors into a shared observation contract.
4. **Strategy/policy pattern:** Selects an explicit AQI standard/calculation strategy and source-specific quality policy. Version each rule set.
5. **Factory/registry:** Builds enabled source adapters from validated configuration without scattering provider selection through jobs.
6. **Idempotent ingestion / upsert:** Safely retries a bounded fetch without duplicating observations; corrections follow an explicit revision policy.
7. **Service layer:** Coordinates query validation, repositories, AQI, trends, freshness, and exports outside Streamlit pages.
8. **Functional transformations:** Keep unit conversion, classification, quality assessment, and trend calculations as deterministic functions where possible; use Pandas/NumPy for bounded analytical transformations rather than as the persistence or validation boundary.
9. **Circuit breaker or cooldown (optional):** Prevent repeated requests to a failing provider. For the initial polling worker, bounded timeouts, backoff, and cooldown may be sufficient.
10. **Optional AI strategy:** Put any generative model behind an insight interface. Send only the minimum aggregated, non-identifying data; validate output against supplied facts and retain deterministic fallback/abstention behavior.

## 8. Security Considerations

- **Transport and hosting:** HTTPS only; terminate TLS at a maintained reverse proxy. Restrict Streamlit to trusted proxy ingress and prevent direct public access to its internal port.
- **Secrets:** Load provider credentials from deployment secrets/environment injection. Never commit secrets, include them in Streamlit source, or log request headers/query strings containing credentials. Rotate credentials and scope them to read-only provider access.
- **SQLite file:** Run as a dedicated least-privilege OS account. Restrict database, WAL, SHM, and backup file permissions; encrypt the host volume and backups where supported. Do not serve the DB file or place it under a public/static directory.
- **Input validation:** Bound date ranges, number of locations, chart point counts, export row counts, search length, and request frequency. Parameterize every SQL statement. Never build SQL from UI-provided strings.
- **CSV import:** In production, set `AQI_ENVIRONMENT=production` and a strong `AQI_UPLOAD_TOKEN`; the shared token gates data writes, while an atomic configurable observation quota bounds persistent growth. This does not authenticate dashboard viewing or replace reverse-proxy rate limiting/access controls for internet-facing deployments.
- **Streamlit session isolation:** Treat session state as untrusted and per-user. Do not store secrets or sensitive location histories there. Avoid mutable global state for user-specific data.
- **Geolocation:** Request only after an explicit user action; do not retain precise coordinates by default. Avoid putting coordinates in analytics or routine logs.
- **Exports:** Generate only from authorized query scope, sanitize spreadsheet-formula-leading cells in CSV text fields, set safe download filenames, and cap export size.
- **IoT (if enabled):** Authenticate devices/gateway, validate payload schema and timestamps, rate-limit, reject replayed/duplicate messages, rotate device credentials, and isolate the ingestion endpoint from the dashboard process.
- **Dependencies and deployment:** Pin and scan dependencies, build reproducible deployments, patch the base image/OS, use a non-root runtime, and restrict outbound network access to approved providers.
- **AI (if enabled):** Minimize sent data, avoid personal information, treat provider text as untrusted input, prevent prompt injection from source metadata, validate structured output, and do not let model output determine AQI values or health guidance.
- **Privacy and retention:** Document data inventory, purpose, retention, access, and deletion. Public station coordinates are not user coordinates, but still follow provider terms.

## 9. Logging and Observability Strategy

### Structured application logs

Emit JSON logs to stdout/stderr for collection by the host/container platform. Include:
- UTC timestamp, severity, service/process, environment, event name, and application version.
- Correlation/request ID where one exists; ingestion run ID and source ID for worker events.
- Outcome, duration, retry count, and stable error code.
- Counts for fetched/accepted/rejected records, without including full measurement payloads by default.

Never log provider secrets, authorization headers, full raw responses, precise user coordinates, or user-entered search text. Sanitize untrusted provider error messages and cap their length. Configure log retention and access control.

### Metrics and alerts

Track separately:
- Web process health, response latency, exception rate, and dashboard query duration.
- Per-provider last successful fetch, observation age, run duration, request failures, throttling, and accepted/rejected counts.
- SQLite file/WAL size, free disk, busy/locked errors, query latency, backup age, and restore-check result.
- Export duration, row count, and failure count.

Alert on sustained data staleness, repeated ingestion failures, disk/backup risk, elevated database lock errors, and application availability. Provider-data freshness is not equivalent to application uptime. Avoid high-cardinality metric labels such as coordinates, arbitrary station names, or raw user inputs.

## 10. Error Handling Strategy

### Error categories

| Category | Handling |
|---|---|
| Invalid user query | Validate at the application boundary; show a concise correction message; do not run the query. |
| No matching coverage/data | Return an explicit empty result with selected location/range and available alternatives when known. |
| Stale observations | Return the last valid observation with its timestamp and a stale marker; never relabel it as fresh. |
| Provider timeout/rate limit/unavailable | Apply bounded timeout and retry with exponential backoff and jitter; respect `Retry-After`; record a safe error code; continue other independent sources. |
| Provider schema/quality failure | Reject or quarantine affected records with reason; alert on repeated contract drift; do not silently coerce. |
| Database busy/locked | Keep transactions short, use bounded busy timeout, retry only safe idempotent operations, and surface operational failures after bounded attempts. |
| Database corruption/disk full | Fail closed for writes, preserve diagnostics, alert operations, and restore from verified backup; do not delete or overwrite the database automatically. |
| AQI configuration/calculation error | Do not show a fabricated index; show pollutant observations and explain AQI is unavailable for that standard. |
| Export failure/limit exceeded | Show actionable failure/limit and allow narrowing filters; do not return a truncated file as complete. |
| Unexpected application error | Log stack trace with safe context and correlation ID; show a generic user-facing error without internals or secrets. |

Use typed domain/application exceptions and translate them at the UI/worker boundary. Catch exceptions only where the application can add context, retry safely, isolate an independent source, or return a deliberate user-facing failure. Do not broadly catch-and-ignore errors.

### Resilience rules
- Bound all network connect/read timeouts, retries, and per-job duration.
- Retry only transient failures and operations known to be idempotent.
- Isolate sources so one failed provider does not discard valid results from others.
- Keep the last successful observation available only with clear provenance and freshness metadata.
- Give each ingestion run an explicit terminal status; incomplete work must not be recorded as success.

## 11. Testing Strategy

### Unit tests (fast, deterministic)
- AQI category boundaries and jurisdiction/version selection.
- Unit conversion and timestamp normalization, including timezone and daylight-saving edges.
- Missing, below-detection-limit, invalid, stale, and quality-flag behavior.
- Deduplication, correction/revision behavior, freshness, and trend abstention thresholds.
- Export metadata and CSV field sanitization.
- Use fixed fixtures; no network or production secrets.

### Provider contract tests
- Replay representative, sanitized provider payload fixtures through each adapter.
- Verify pagination, rate-limit, timeout, malformed response, null fields, changed schema, and provider revision behavior.
- Keep optional scheduled smoke tests separate from the required offline test suite; do not make CI correctness depend on public API availability.

### Integration tests
- Use a temporary on-disk SQLite database to test migrations, foreign keys, indexes, transactions, repository queries, upserts, and rollback behavior.
- Test worker-to-repository persistence and dashboard-service query behavior end-to-end.
- Test concurrent read and single-writer behavior and verify bounded lock handling.
- Verify backup/restore using a representative database fixture.

### UI and system tests
- Use Streamlit's supported app testing utilities where practical to test selection, filters, empty/stale/error states, and export behavior.
- Test core browser flows on supported viewport sizes; verify chart/table equivalence and keyboard access.
- Validate security boundaries: no database path or provider secrets exposed, input bounds applied, and geolocation not invoked without user action.
- Run an end-to-end test against a local fixture-backed deployment, not live upstream sources.

### Quality gates
- Required CI: formatting/lint, type checking where configured, unit tests, provider fixture tests, and SQLite integration tests.
- Track coverage for critical domain and data-integrity paths; prioritize meaningful boundary/failure cases over a global coverage percentage.
- Run dependency/security scanning and accessibility checks before release.
- Test migrations from the previous release and exercise backup restoration before production rollout.

## 12. Deployment and Evolution

### Initial production deployment
- Deploy a single Streamlit web process and one separately supervised ingestion worker on the same host/storage boundary.
- Use a persistent, encrypted disk for SQLite and backups; keep backups separate from the primary volume.
- Put the application behind an HTTPS reverse proxy with request-size and rate limits.
- Run ingestion on a scheduler with a single active writer lock/lease to prevent accidental overlapping jobs.
- Define health endpoints/checks for process liveness, DB readability, and per-provider freshness; a provider outage should affect freshness status, not masquerade as process death.
- Pin dependencies and configuration versions; stage schema migration, deploy, smoke test, and rollback procedures.

### Growth path
1. Increase query efficiency with bounded time-series retrieval and pre-aggregation only where measurements demonstrate a need.
2. Move scheduled jobs to a durable queue/scheduler and add a cache with explicit freshness semantics if read load requires it.
3. Migrate SQLite to PostgreSQL when concurrent writers or multiple app replicas are needed; retain the repository/service contracts.
4. Add object storage for legally permitted raw archival data and large exports; keep metadata and queryable normalized facts in the database.
5. Add a message broker and authenticated ingestion gateway only when sensor throughput or delivery requirements justify them.
6. Add new environmental metrics through the metric catalog and provider adapters. Keep pollutant-specific units, validation, averaging periods, AQI applicability, and presentation policy explicit rather than assuming every environmental measurement maps to AQI.

No component should assume all metrics are air pollutants or that every location has every metric. This extensibility allows future temperature, humidity, pollen, noise, or other environmental data without changing AQI semantics.
