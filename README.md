# AI-Powered Air Quality Index (AQI) Monitoring Dashboard

A beginner-friendly academic project for exploring air-quality observations,
pollutant concentrations, and historical trends. The application uses Streamlit for
the interface, Plotly for charts, Pandas and NumPy for processing, and SQLite for
local persistence.

> **Important:** Despite the project name, the current MVP does not use machine
> learning or generative AI. It calculates India CPCB AQI using deterministic
> pollutant breakpoints when the necessary measurements are available. Open-Meteo
> values are atmospheric model estimates, not readings from a local monitoring
> station. Requests are user-triggered; the app does not continuously poll for data.

## 1. Project Overview

The dashboard helps users inspect air-quality data for a selected location. Users can
import historical records from CSV or search for a place and retrieve the latest
available data from the Open-Meteo Air Quality API. Observations are stored in a local
SQLite database and shown with their source, units, and timestamps.

The project is suitable for learning about Python application structure, data
validation, AQI calculations, API integration, database persistence, and interactive
visualization.

## 2. Problem Statement

Air-quality information is often distributed across datasets and provider websites.
It can be difficult to compare pollutant levels, understand changes over time, and
recognize whether a value is a station measurement, a model estimate, or an AQI
calculation. This project brings available observations into one interface while
keeping their units, timestamps, sources, and limitations visible.

## 3. Project Objectives

- Present pollutant observations and supported AQI information in one dashboard.
- Let users explore stored observations by location and time interval.
- Validate uploaded data before saving it.
- Keep provider data distinct from uploaded data and clearly label model estimates.
- Avoid inventing readings or calculating an AQI when required data is incomplete.
- Provide a modular codebase that can be extended for additional providers and
  environmental measurements.

## 4. Features

- **Current conditions:** View the latest stored AQI or pollutant observations for a
  selected location.
- **Location search:** Search Open-Meteo's public geocoder and explicitly request
  model-estimated air-quality data.
- **Pollutants:** PM2.5, PM10, carbon monoxide (CO), nitrogen dioxide (NO2), sulphur
  dioxide (SO2), and ozone (O3).
- **Historical analysis:** Explore hourly, daily, weekly, or monthly trends with
  interactive Plotly line and bar charts.
- **AQI classification:** Apply India CPCB categories where configured and enough
  valid pollutant history is available.
- **Health guidance:** Show general category-based recommendations. These are not
  medical advice or emergency alerts.
- **CSV import:** Validate and normalize supported CSV data before importing it.
- **SQLite history:** Retain imported and provider observations between application
  runs.
- **Source context:** Display provenance, source type, units, and observation time to
  help users interpret results.

The MVP does **not** include scheduled polling, IoT ingestion, user accounts, report
downloads, or AI-generated insights. See [Future Enhancements](#15-future-enhancements).

## 5. Technology Stack

| Area | Technology |
|---|---|
| Language | Python 3.10 or later |
| Web interface | Streamlit |
| Data handling | Pandas and NumPy |
| Interactive charts | Plotly |
| Persistence | SQLite via Python's standard library |
| External data | Open-Meteo Geocoding and Air Quality APIs |
| Tests and lint | Pytest and Ruff |

### Required Python libraries

Installing the project installs its runtime dependencies:

- `streamlit`
- `pandas`
- `numpy`
- `plotly`

The development extra also installs `pytest` and `ruff`. SQLite support and HTTP
requests use Python's standard library; no separate SQLite driver or API client package
is required.

## 6. System Architecture

```mermaid
flowchart LR
    User[User] --> UI[Streamlit pages and components]
    UI --> Service[Dashboard service]
    UI --> AQI[AQI calculation service]
    Service --> Repo[Observation repository]
    Repo --> DB[(SQLite database)]
    Service --> Provider[Open-Meteo adapter]
    Provider --> Geo[Geocoding API]
    Provider --> Air[Air Quality API]
    UI --> Charts[Plotly chart builders]
    CSV[CSV upload] --> Parser[CSV validation and normalization]
    Parser --> Service
    AQI --> Data[Pandas and NumPy processing]
```

The Streamlit pages handle user interaction and presentation. Services coordinate
provider and repository operations. The provider adapter parses Open-Meteo responses
into normalized observations; the CSV importer validates uploaded data. The repository
owns SQLite reads and writes. AQI calculations and Plotly chart builders are kept in
separate modules.

For diagrams, design decisions, and deployment constraints, see
[ARCHITECTURE.md](./ARCHITECTURE.md). The extensible module map is in
[PROJECT_STRUCTURE.md](./PROJECT_STRUCTURE.md).

## 7. Project Folder Structure

This tree lists the main implemented files:

```text
AirAware/
├── app/
│   ├── main.py
│   ├── components/
│   │   └── layout.py
│   ├── config/
│   │   ├── logging_config.py
│   │   └── settings.py
│   ├── data/
│   │   ├── models.py
│   │   └── providers/
│   │       └── open_meteo.py
│   ├── database/
│   │   └── repository.py
│   ├── pages/
│   │   ├── current_conditions.py
│   │   ├── data_sources.py
│   │   ├── historical_analysis.py
│   │   └── import_data.py
│   ├── services/
│   │   ├── aqi_service.py
│   │   ├── csv_import.py
│   │   └── dashboard_service.py
│   ├── tests/
│   │   ├── conftest.py
│   │   ├── integration/
│   │   ├── ui/
│   │   └── unit/
│   ├── utils/
│   │   └── datetime_utils.py
│   └── visualization/
│       └── charts.py
├── data/
│   └── README.md
├── .streamlit/
│   └── config.toml
├── .env.example
├── ARCHITECTURE.md
├── PRD.md
├── PROJECT_STRUCTURE.md
├── TESTING_STRATEGY.md
└── pyproject.toml
```

`data/` is the default location for the local SQLite database. Runtime databases and
uploaded data are intentionally excluded from source control.

## 8. Installation Instructions

### Prerequisites

- Python 3.10 or later.
- Internet access only if you choose to use Open-Meteo location search and retrieval.
- PowerShell on Windows, or a terminal on macOS/Linux.

Open a terminal in the project root and create a virtual environment:

```powershell
python -m venv .venv
```

Activate it in PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell prevents script activation, continue by invoking the environment's Python
directly:

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

With the environment activated, the equivalent install command is:

```powershell
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
```

For macOS/Linux, activate with `source .venv/bin/activate`, then run:

```shell
python -m pip install -e ".[dev]"
```

## 9. Environment Setup

The application reads configuration from environment variables at startup. The
[`.env.example`](./.env.example) file documents the available names, but the
application does **not** automatically load a `.env` file.

| Variable | Default | Description |
|---|---|---|
| `AQI_DATABASE_PATH` | `data/air_quality.sqlite3` | SQLite database file path. Relative paths are resolved from the directory where the app is launched. |
| `AQI_API_TIMEOUT_SECONDS` | `15` | Open-Meteo request timeout; valid range is 1–120 seconds. |
| `AQI_MAX_STORED_OBSERVATIONS` | `1000000` | Maximum number of stored observations; valid range is 1,000–50,000,000. |
| `AQI_ENVIRONMENT` | `development` | Must be `development`, `test`, or `production`. |
| `AQI_UPLOAD_TOKEN` | Unset | Optional shared token for CSV import. Required when the environment is `production`. |

Set variables for the current PowerShell session, for example:

```powershell
$env:AQI_DATABASE_PATH = "data\air_quality.sqlite3"
$env:AQI_API_TIMEOUT_SECONDS = "15"
$env:AQI_ENVIRONMENT = "development"
```

To enable token-gated CSV import in a production configuration, generate a strong token
and set both variables before launching:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(32))"
$env:AQI_ENVIRONMENT = "production"
$env:AQI_UPLOAD_TOKEN = "paste-the-generated-token-here"
```

Do not commit a real token or place it in source code. The shared token gates CSV
imports only; it is not user authentication or a substitute for deployment access
controls. For an internet-facing deployment, configure TLS, authentication, and
appropriate rate limits at the hosting or reverse-proxy layer.

## 10. API Configuration

The optional location feature uses the public
[Open-Meteo Geocoding API](https://geocoding-api.open-meteo.com/) and
[Air Quality API](https://open-meteo.com/en/docs/air-quality-api). No API key is
configured or required by this application.

1. Open the dashboard and expand **Add a location from Open-Meteo**.
2. Search for a city or place.
3. Select a geocoded result and choose **Fetch and save model estimates**.

The request is made only after the user submits it. The app requests current and recent
hourly pollutant data and stores valid observations. Values are labeled as
**Open-Meteo / CAMS model estimates**, not local station measurements. Provider
availability, geographic resolution, and returned timestamps depend on Open-Meteo.
Consult the provider's current documentation and terms before deployment.

Internet access is not needed to run tests or use data already stored locally. Without
internet access, location search and provider retrieval will be unavailable, but CSV
import and local history remain usable.

## 11. Database Configuration

The application uses SQLite, which is included with Python. On first startup, the
repository creates the database and required schema. By default, the database is stored
at `data/air_quality.sqlite3`; set `AQI_DATABASE_PATH` to use another location.

- The default persistent observation limit is 1,000,000 rows. Configure it with
  `AQI_MAX_STORED_OBSERVATIONS`.
- Store the database on persistent local storage. Do not commit the database, expose it
  publicly, or place it on a network filesystem.
- Keep the database and SQLite sidecar files protected and back them up using a
  consistent SQLite backup method.
- SQLite is intended for this MVP's single-host, modest-write deployment. Use a
  server database such as PostgreSQL before moving to multiple app instances or
  substantially higher write concurrency.

The database contains only observations explicitly imported or fetched by a user; a
fresh installation does not include real or sample readings.

## 12. Running the Application

From the project root, with the virtual environment activated:

```powershell
python -m streamlit run app/main.py
```

Or, without activating the environment:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app/main.py
```

Open the local URL printed by Streamlit in your browser. Use the sidebar to navigate
between **Overview**, **Live AQI Monitoring**, **Pollutant Analysis**, **Historical
Trends**, **Health Recommendations**, **Import Data**, and **About Project**.

### Sample dataset information

No sample readings are bundled. The following **synthetic example** illustrates the
CSV format only; it is not a real measurement and must not be used or described as
observed environmental data:

```csv
location,observed_at,source,pm25_ug_m3,co_ug_m3
Example City,2025-01-01T00:00:00Z,synthetic_example_not_observed,25,1200
```

This example demonstrates PM2.5 in µg/m³ and CO in µg/m³; the importer converts CO to
mg/m³. If you choose to import it for a classroom demonstration, keep the source label
and explain that it is synthetic.

CSV requirements and limits:

- Required: `location`, a timestamp column (`observed_at`, `timestamp`, `datetime`, or
  `time`), and at least one supported pollutant or an explicitly standardized AQI.
- Supported pollutant headers include `pm25_ug_m3`, `pm10_ug_m3`, `co_mg_m3`,
  `co_ug_m3`, `no2_ug_m3`, `so2_ug_m3`, and `o3_ug_m3`. Several common aliases are
  accepted.
- CO headers must declare units. Unitless `co` or `carbon_monoxide` is rejected to
  prevent scale ambiguity. `co_ug_m3` is converted to mg/m³.
- Optional columns include `country_code`, `latitude`, `longitude`, `source`,
  `station`, `averaging_period_minutes`, `aqi`, and `aqi_standard`.
- Naive timestamps are treated as UTC. Empty pollutant cells remain missing; they are
  not interpreted as zero.
- Upload limits are 25 MB, 250,000 input rows, and 250,000 normalized measurements.

India CPCB AQI is calculated only when the location is configured for India or an
uploaded AQI explicitly declares `India CPCB`. The historical calculation needs
adequate rolling coverage: at least 16 hourly observations within 24-hour windows for
PM2.5, PM10, NO2, and SO2, and at least 8 hourly observations within 8-hour windows
for CO and O3. It also requires at least three valid pollutant sub-indices, including
PM2.5 or PM10. When coverage is insufficient, the dashboard leaves AQI unavailable
rather than guessing.

Recommendations are general information, not medical advice. Follow official local
health and emergency guidance.

## Screenshots

Screenshots are not included in the repository yet. To add them, run the application,
capture the Dashboard, Historical Analysis, and Import Data pages, save the images in
`docs/screenshots/`, and embed them here. Do not include real personal data or imply
that a synthetic example is an actual air-quality measurement.

## 13. Testing Instructions

The test suite uses fixed sample data, temporary SQLite databases, and mocked API
responses. It does not need internet connectivity, API keys, or a production database.

Run all tests from the project root:

```powershell
python -m pytest
```

Check lint and formatting:

```powershell
python -m ruff check app
python -m ruff format --check app
```

The tests cover AQI categories and recommendations, CSV parsing and validation,
provider failures, chart construction, database behavior, the CSV-to-database workflow,
and Streamlit navigation/import authorization. See
[TESTING_STRATEGY.md](./TESTING_STRATEGY.md) for the test matrix and isolation rules.

## 14. Troubleshooting

| Problem | Possible cause | What to try |
|---|---|---|
| `python` is not recognized | Python is not installed or is not on `PATH`. | Install Python 3.10+ and reopen the terminal. On Windows, try the `py` launcher if configured. |
| `No module named streamlit` or another dependency | The virtual environment is not active or dependencies were not installed there. | Activate `.venv` and run `python -m pip install -e ".[dev]"`. |
| Streamlit cannot start | Command was run outside the project root or the environment is not active. | Change to the project root and run `python -m streamlit run app/main.py` using the project environment. |
| Dashboard says there are no observations | The database is new or no records were imported/fetched. | Import a reviewed CSV dataset or explicitly search and fetch a location. |
| Location search or provider fetch fails | Internet is unavailable, the provider is unavailable, or the timeout is too short. | Check connectivity, try again later, and confirm `AQI_API_TIMEOUT_SECONDS` is between 1 and 120. |
| No AQI is shown | No compatible reported AQI exists, or pollutant coverage/averaging windows are incomplete. | Review source, country code, AQI standard, timestamps, and averaging-period metadata. The app intentionally does not infer a missing AQI. |
| CSV is rejected | Required columns are absent, timestamps/values are invalid, CO units are ambiguous, or the file exceeds a limit. | Check the upload guidance and header template on the Import page; correct the source file and upload again. |
| Production startup reports missing `AQI_UPLOAD_TOKEN` | Production mode requires a configured import token. | Set a strong `AQI_UPLOAD_TOKEN` before starting the application. Do not commit it. |
| Database cannot be opened or written | The configured path is invalid, storage is read-only/full, or the database file is unavailable. | Check `AQI_DATABASE_PATH`, directory permissions, free disk space, and application logs. |
| Port is already in use | Another process is using Streamlit's default port. | Stop the other app or start Streamlit with an available port, for example `python -m streamlit run app/main.py --server.port 8502`. |

## 15. Future Enhancements

- Add reviewed public dataset adapters and authenticated IoT sensor ingestion.
- Add scheduled background updates with source-freshness monitoring.
- Support more regional AQI standards with versioned, independently reviewed rules.
- Add maps, station comparisons, and explicit data-quality/coverage indicators.
- Add downloadable CSV/PDF reports with units, provenance, and calculation metadata.
- Add user accounts, role-based access, and deployment-level authentication.
- Add an optional AI-assisted narrative that cites source data, describes uncertainty,
  and abstains when observations are insufficient.
- Migrate from SQLite to PostgreSQL when multi-instance or higher-concurrency
  deployment is required.

For academic submissions, cite the upstream dataset/API and explain the AQI standard,
unit conversions, averaging assumptions, and limitations used in your analysis.
