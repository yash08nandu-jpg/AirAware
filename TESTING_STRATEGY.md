# AQI Monitoring Dashboard Testing Strategy

## Objectives

Verify AQI calculations, observation normalization, historical queries, provider
handling, charts, recommendations, and CSV import without relying on internet access,
credentials, generated measurements, or a wall-clock-dependent dataset.

The test pyramid is:

1. **Unit tests** for deterministic calculations, parsing, provider response handling,
   validation, and chart construction.
2. **Integration tests** for repository queries and the CSV-to-service-to-SQLite flow.
3. **Functional tests** for Streamlit page navigation and protected import access.

## Test matrix

| Test type | Component | Coverage | Test file |
|---|---|---|---|
| Unit | AQI calculation | CPCB category boundaries, pollutant eligibility, invalid concentrations, minimum rolling coverage | `app/tests/unit/test_aqi_service.py` |
| Unit | Health recommendations | Category-to-guidance mapping at representative values | `app/tests/unit/test_aqi_service.py` |
| Unit | CSV/data processing | Canonical pollutant units, CO conversion, missing/invalid values, required columns, timestamps, optional numeric fields, upload size | `app/tests/unit/test_csv_import.py` |
| Unit | API adapter | Mocked HTTP success/failures, malformed responses, geocoding normalization, coordinate validation, empty measurements | `app/tests/unit/test_api_adapter.py` |
| Unit | API adapter | Provider model-estimate labels, units, and short-query validation | `app/tests/unit/test_open_meteo.py` |
| Unit | Visualization | Empty input, source-separated series, gaps, line/bar modes, units, CPCB-relative values | `app/tests/unit/test_visualization.py` |
| Integration | Database | Persistence, idempotent upsert, date/metric filters, schema migration, quotas, connection failures | `app/tests/integration/test_repository.py` |
| Integration | CSV + database | Parse a fixed sample CSV, save through the service, and verify historical/latest queries | `app/tests/integration/test_data_workflow.py` |
| Functional | Streamlit UI | Empty-state startup, navigation, and import-token gating | `app/tests/ui/test_app.py` |

## Negative and boundary cases

- Missing required CSV columns, empty input, invalid UTF-8, duplicate/ambiguous inputs,
  malformed timestamps, malformed optional numeric fields, and oversized uploads.
- Blank pollutant readings remain missing; invalid values are skipped with warnings.
- AQI is not produced from invalid concentrations, sparse data, or insufficient
  pollutant coverage.
- Out-of-range coordinates are rejected before making a provider request.
- Provider timeouts, connectivity failures, HTTP errors, invalid JSON, rejected queries,
  and responses without valid measurements produce explicit errors.
- SQLite connection errors propagate to the caller; quota and date-range checks are
  exercised against temporary databases.
- Charts remain empty for empty input and keep source identity and missing time buckets
  visible for populated data.

## Determinism and isolation

- Use fixed timestamps and sample observations. Repository tests freeze the repository
  clock where relative date filtering is part of the assertion.
- Use pytest's `tmp_path` for isolated SQLite databases; never use a developer's
  persistent database.
- Mock `open_meteo.urlopen` or `_request_json` for every provider test. Tests must not
  call external services or require API keys.
- Use in-memory sample records/CSV bytes; do not generate or label fabricated readings
  as actual measurements.
- Patch environment variables with `monkeypatch` in UI/settings tests and avoid shared
  mutable fixture state.

## Running the suite

From the project root:

```powershell
python -m pytest
```

Formatting and lint checks:

```powershell
python -m ruff format --check app
python -m ruff check app
```

The test suite should pass offline on supported Python versions. Any test that introduces
a real provider request, real credential, persistent database path, or wall-clock
assumption is a regression in test isolation.
