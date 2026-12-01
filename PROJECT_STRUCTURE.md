# AQI Monitoring Dashboard: Python Project Structure

This structure uses the requested `app/` package and separates the Streamlit frontend from application services, data processing, visualization, and persistence. It is the extensible target layout; the runnable MVP implements the core modules under `app/` and keeps some future adapters as extension points. The current implemented files and run instructions are listed in [README.md](./README.md). Provider credentials and sample readings are not included.

## 1. Complete Folder Structure

```text
aqi-monitoring-dashboard/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── config/
│   │   ├── __init__.py
│   │   ├── settings.py
│   │   ├── logging_config.py
│   │   └── aqi_standards/
│   │       ├── __init__.py
│   │       └── default_standard.yaml
│   ├── components/
│   │   ├── __init__.py
│   │   ├── sidebar.py
│   │   ├── location_selector.py
│   │   ├── metric_card.py
│   │   ├── filter_controls.py
│   │   ├── data_table.py
│   │   └── status_messages.py
│   ├── pages/
│   │   ├── __init__.py
│   │   ├── current_conditions.py
│   │   ├── historical_analysis.py
│   │   └── data_sources.py
│   ├── services/
│   │   ├── __init__.py
│   │   ├── dashboard_service.py
│   │   ├── observation_service.py
│   │   ├── aqi_service.py
│   │   ├── trend_service.py
│   │   ├── location_service.py
│   │   └── report_service.py
│   ├── data/
│   │   ├── __init__.py
│   │   ├── models.py
│   │   ├── enums.py
│   │   ├── schemas.py
│   │   ├── processing/
│   │   │   ├── __init__.py
│   │   │   ├── normalization.py
│   │   │   ├── validation.py
│   │   │   ├── aggregation.py
│   │   │   └── quality.py
│   │   └── providers/
│   │       ├── __init__.py
│   │       ├── base.py
│   │       ├── public_dataset.py
│   │       ├── air_quality_api.py
│   │       └── iot_sensor.py
│   ├── visualization/
│   │   ├── __init__.py
│   │   ├── charts.py
│   │   ├── maps.py
│   │   ├── themes.py
│   │   └── accessible_tables.py
│   ├── database/
│   │   ├── __init__.py
│   │   ├── connection.py
│   │   ├── schema.py
│   │   ├── migrations/
│   │   │   └── README.md
│   │   └── repositories/
│   │       ├── __init__.py
│   │       ├── base.py
│   │       ├── observation_repository.py
│   │       ├── station_repository.py
│   │       └── source_repository.py
│   ├── utils/
│   │   ├── __init__.py
│   │   ├── datetime_utils.py
│   │   ├── units.py
│   │   ├── errors.py
│   │   └── csv_utils.py
│   └── tests/
│       ├── __init__.py
│       ├── conftest.py
│       ├── unit/
│       │   ├── test_aqi_service.py
│       │   ├── test_normalization.py
│       │   └── test_validation.py
│       ├── integration/
│       │   ├── test_observation_repository.py
│       │   └── test_dashboard_service.py
│       ├── providers/
│       │   ├── test_public_dataset.py
│       │   └── test_air_quality_api.py
│       └── ui/
│           └── test_pages.py
├── scripts/
│   ├── ingest_data.py
│   └── backup_database.py
├── data/
│   └── .gitkeep
├── .streamlit/
│   └── config.toml
├── .env.example
├── .gitignore
├── pyproject.toml
├── README.md
└── requirements.lock
```

`data/` is reserved for local development fixtures or a configured SQLite database; do not commit real observations, production databases, exports, or secrets. Production database files should live in an access-controlled persistent volume outside the application source tree.

## 2. File Names and Purposes

### Application entry point

| File | Purpose |
|---|---|
| `app/main.py` | Streamlit entry point. Sets page configuration, initializes dependencies, and routes to the selected page. Keep orchestration here small. |
| `app/__init__.py` | Marks `app` as a package; should not perform startup work or load secrets. |

### Configuration

| File | Purpose |
|---|---|
| `app/config/settings.py` | Loads and validates runtime settings such as database path, provider enablement, timeouts, freshness thresholds, and environment. Reads secrets from environment/secret injection, not committed files. |
| `app/config/logging_config.py` | Configures structured application logging once at process startup. |
| `app/config/aqi_standards/default_standard.yaml` | Example non-secret, versioned AQI category thresholds and labels. Replace with reviewed jurisdiction-specific configuration before deployment. |

### Frontend and reusable UI components

| File | Purpose |
|---|---|
| `app/pages/current_conditions.py` | Presents the current location's AQI, pollutant summary, freshness, source, and guidance. Calls services; contains no SQL or provider requests. |
| `app/pages/historical_analysis.py` | Presents history, filters, comparisons, and exports by calling services. |
| `app/pages/data_sources.py` | Explains provider coverage, station context, methodology, data freshness, and limitations. |
| `app/components/sidebar.py` | Shared navigation and high-level layout elements. |
| `app/components/location_selector.py` | Reusable location search/selection UI; delegates search and coverage lookup to `location_service`. |
| `app/components/metric_card.py` | Displays a metric value, unit, category, timestamp, and quality/freshness cues. |
| `app/components/filter_controls.py` | Reusable date, pollutant, source, and station filter controls with input validation. |
| `app/components/data_table.py` | Renders accessible tabular observations and their metadata. |
| `app/components/status_messages.py` | Consistent empty, stale, loading, warning, and error states. |

### Services (application/backend layer)

| File | Purpose |
|---|---|
| `app/services/dashboard_service.py` | Orchestrates validated dashboard queries, observations, AQI, freshness, and summary results. |
| `app/services/observation_service.py` | Fetches and filters observations through repositories; applies domain validation and query bounds. |
| `app/services/aqi_service.py` | Selects the configured AQI standard and calculates categories/index values from valid pollutant data. Clearly distinguishes provider-reported and locally calculated AQI. |
| `app/services/trend_service.py` | Computes descriptive trends and data-coverage statistics; abstains when there is insufficient data. |
| `app/services/location_service.py` | Searches supported locations/stations and reports coverage without silently substituting distant measurements. |
| `app/services/report_service.py` | Produces CSV or report data from the same validated filters/results used in the dashboard and includes provenance. |

### Data models, processing, and provider adapters

| File | Purpose |
|---|---|
| `app/data/models.py` | Typed domain models such as `Observation`, `Station`, `DataSource`, and `AQIResult`. Keep independent of Streamlit and SQLite. |
| `app/data/enums.py` | Controlled values for pollutant identifiers, quality status, AQI origin, and ingestion status. |
| `app/data/schemas.py` | Input/output validation schemas at provider, service, and export boundaries. |
| `app/data/processing/normalization.py` | Normalizes provider pollutant names, units, timestamps, and source metadata into the canonical model. |
| `app/data/processing/validation.py` | Validates required fields, numeric values, allowed timestamps, and metric/source-specific constraints. |
| `app/data/processing/aggregation.py` | Computes time-bucketed series and summaries with explicit averaging periods and missing-data behavior. |
| `app/data/processing/quality.py` | Assigns/propagates data-quality and freshness indicators; does not convert invalid or missing values to zero. |
| `app/data/providers/base.py` | Defines a provider protocol/abstract interface and normalized fetch result contract. |
| `app/data/providers/public_dataset.py` | Reads approved public datasets and maps their records into the canonical observation model. |
| `app/data/providers/air_quality_api.py` | Encapsulates API authentication, timeouts, pagination, rate limits, parsing, and provider error translation. |
| `app/data/providers/iot_sensor.py` | Optional adapter for a reviewed/authenticated sensor gateway. Disabled until security and data-quality requirements are met. |

Pollutant codes should include `pm25`, `pm10`, `co`, `no2`, `so2`, and `o3`. Keep the metric catalog extensible so later environmental metrics can be added without assuming they are AQI pollutants.

### Visualization

| File | Purpose |
|---|---|
| `app/visualization/charts.py` | Builds Plotly time-series and comparison figures from service output. Charts show gaps accurately and expose units/time ranges. |
| `app/visualization/maps.py` | Builds location/station maps where configured; receives prepared data rather than querying repositories. |
| `app/visualization/themes.py` | Centralizes colors, category styles, and layout defaults; AQI category is conveyed by text as well as color. |
| `app/visualization/accessible_tables.py` | Provides non-chart/tabular alternatives and accessible labels for visualized data. |

### Database and repositories

| File | Purpose |
|---|---|
| `app/database/connection.py` | Creates/configures SQLite connections, enables foreign keys, sets busy timeout, and applies approved connection pragmas. |
| `app/database/schema.py` | Defines initial schema or schema metadata; migrations remain the deployment mechanism for changes. |
| `app/database/migrations/README.md` | Documents the chosen migration tool and migration/release procedure. Add versioned migration scripts as the schema evolves. |
| `app/database/repositories/base.py` | Defines persistence interfaces/protocols consumed by services. |
| `app/database/repositories/observation_repository.py` | Parameterized observation reads/writes, bounded time-series queries, and idempotent persistence. |
| `app/database/repositories/station_repository.py` | Station lookup and supported-location metadata access. |
| `app/database/repositories/source_repository.py` | Provider metadata and ingestion source state access. |

### Utilities, tests, and repository root

| File | Purpose |
|---|---|
| `app/utils/datetime_utils.py` | UTC parsing/formatting and display timezone conversion helpers. |
| `app/utils/units.py` | Explicit, tested unit conversion helpers; preserve original and normalized units as required. |
| `app/utils/errors.py` | Shared typed exception definitions and stable error codes. |
| `app/utils/csv_utils.py` | Safe CSV serialization, including formula-injection handling for text fields. |
| `app/tests/conftest.py` | Shared Pytest fixtures, such as temporary SQLite databases, sample observations, and fake providers. |
| `app/tests/unit/` | Fast tests for deterministic domain and processing logic. |
| `app/tests/integration/` | Tests service/repository interaction using a temporary database. |
| `app/tests/providers/` | Offline provider contract tests using sanitized fixtures and mocked HTTP. |
| `app/tests/ui/` | Streamlit page/interaction tests for core user flows and states. |
| `scripts/ingest_data.py` | Worker/scheduler entry point for provider ingestion; separate from Streamlit request handling. |
| `scripts/backup_database.py` | Uses a consistent SQLite backup method and reports failures explicitly. |
| `.streamlit/config.toml` | Non-secret Streamlit runtime configuration. |
| `.env.example` | Names and safe example placeholders for local environment variables; never contains valid credentials. |
| `.gitignore` | Excludes virtual environments, caches, secrets, generated reports, local databases, and runtime artifacts. |
| `pyproject.toml` | Project metadata, dependencies, formatter/linter/type-checker/Pytest configuration. |
| `requirements.lock` | Reproducible locked dependency set, generated by the selected dependency tool. |
| `README.md` | Setup, run, test, configuration, data-source, and operational instructions. |

Each importable Python package directory has an `__init__.py`. Keep these files minimal; avoid implicit I/O, configuration loading, or database connections during import.

## 3. Module Responsibilities

| Module | Owns | Must not own |
|---|---|---|
| `config` | Validated settings and static, reviewed AQI configuration | Secrets in source control; runtime database access |
| `components` and `pages` | Streamlit widgets, page composition, user interaction and rendering | AQI formulas, provider calls, SQL, cross-page business rules |
| `services` | Use-case orchestration and application-level validation | Streamlit widget state, provider-specific parsing, raw SQL |
| `data` | Domain models, provider adapters, canonicalization, validation and data processing | User-interface rendering or database connection lifecycle |
| `visualization` | Plotly figures, map/table presentation, shared visual rules | Data retrieval, AQI classification, provider calls |
| `database` | Connection lifecycle, migrations, parameterized SQL, persistence mapping | UI logic, provider HTTP calls, AQI policy |
| `utils` | Small, stateless, broadly reusable helpers and typed errors | A second home for business logic or a generic catch-all module |
| `tests` | Isolated unit, integration, provider-contract, and UI tests | Calls to live APIs as a requirement for normal CI |
| `scripts` | Independently runnable operational/ingestion entry points | UI startup and hidden side effects on import |

## 4. Dependency Relationships

### Dependency direction

```mermaid
flowchart TD
    UI[pages and components] --> APP[services]
    UI --> VIZ[visualization]
    APP --> DOMAIN[data models and processing]
    APP --> PORTS[repository and provider interfaces]
    DB[database repositories] -. implements .-> PORTS
    PROVIDERS[data provider adapters] -. implements .-> PORTS
    DB --> DOMAIN
    PROVIDERS --> DOMAIN
    DOMAIN --> UTILS[small shared utilities]
    CONFIG[validated configuration] --> UI
    CONFIG --> APP
    CONFIG --> DB
    CONFIG --> PROVIDERS
    TESTS[tests] --> UI
    TESTS --> APP
    TESTS --> DOMAIN
    TESTS --> DB
    TESTS --> PROVIDERS
```

### Rules that prevent coupling

1. Dependencies point inward: UI and adapters depend on service/domain contracts; domain models do not import Streamlit, Plotly, Pandas, or SQLite.
2. Pages call services and pass returned view data to components/visualization. Pages never issue SQL or call external providers directly.
3. Services depend on repository/provider interfaces. Concrete SQLite and HTTP implementations are assembled in `app/main.py` or a dedicated composition function.
4. Provider modules return normalized models or validated transport objects, not UI-ready charts or SQLite rows.
5. Visualization accepts prepared data and returns figures/tables; it does not fetch or mutate source data.
6. Only the database adapter owns SQL and SQLite connection details. Use parameterized queries and bounded query methods.
7. Keep shared utilities small and dependency-light. Avoid circular imports and avoid broad `common.py`/`helpers.py` modules.
8. Use explicit interfaces and dependency injection for providers/repositories so tests can substitute fakes.
9. Keep Pandas/NumPy at data-processing and analysis boundaries; convert to typed domain/service results before persistence and presentation.
10. Do not rely on Streamlit global session state for authoritative data, cross-user cache entries, or durable preferences.

## 5. Recommended Python Practices

- Use `pyproject.toml` as the single source for project/tool configuration and a virtual environment for development.
- Add type hints to public functions and service/repository interfaces. Use dataclasses or a validation library consistently for boundary models.
- Keep functions focused and side effects explicit. Do not open databases, contact APIs, or read environment variables at module import time.
- Use a single logging configuration, typed domain exceptions, and explicit error translation at process boundaries.
- Make time, units, AQI standard, and source provenance explicit in models; avoid ambiguous generic fields such as `date` or `value` without context.
- Write deterministic tests with fixed time/data and injected dependencies. Mock network boundaries rather than testing against live public services.
- Configure linting, formatting, and type checking in CI; pin runtime dependencies and document supported Python versions.
- Keep user-facing text, labels, and AQI standard data separate from calculation logic so they can be reviewed and localized.
