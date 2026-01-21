# Control Eval Dashboard

A web application for visualizing Pareto frontiers from AI control evaluations, tracking usefulness vs. safety tradeoffs across experimental conditions.

## Project Overview

This dashboard parses `.eval` files from the UK AISI Inspect framework and visualizes the results as interactive Pareto frontier plots. It helps researchers analyze the tradeoffs between model usefulness and safety across different:

- Attacker models (untrusted)
- Defender models (trusted)
- Sandbox configurations
- Control protocols
- Task categories

## Architecture

- **Backend**: Python (FastAPI + DuckDB + Polars)
- **Frontend**: Rust/WASM (Leptos + Plotly.js)

## Project Structure

```
control-eval-dashboard/
├── Makefile                    # Build and dev commands
├── docker-compose.yml          # Docker configuration
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml
│   └── src/control_dash/
│       ├── main.py             # FastAPI app entry point
│       ├── cli.py              # CLI (serve, ingest commands)
│       ├── api/routes.py       # REST API endpoints
│       ├── db/
│       │   ├── schema.sql      # DuckDB schema
│       │   └── connection.py   # Database manager
│       ├── models/schemas.py   # Pydantic models
│       ├── services/pareto.py  # Pareto frontier computation
│       └── ingest/
│           ├── inspect.py      # .eval file parser
│           └── batch.py        # Batch ingestion
└── frontend/
    ├── Dockerfile
    ├── Cargo.toml
    ├── Trunk.toml
    ├── index.html
    ├── nginx.conf
    ├── style/main.css          # Forest green theme
    └── src/
        ├── main.rs             # Leptos app entry
        ├── state.rs            # App state management
        ├── api/client.rs       # API client
        └── components/
            ├── filters.rs      # Filter panel
            ├── pareto_plot.rs  # Plotly visualization
            ├── stats_bar.rs    # Statistics cards
            └── run_details.rs  # Run detail view
```

## Features Implemented

### Backend
- `.eval` ZIP file parser (per EVAL_FILE_SPEC.md)
- DuckDB storage with indexed queries
- Filtering by attacker, defender, sandbox, protocol, task category
- Pareto frontier computation using Polars
- REST API endpoints:
  - `GET /api/filters` - Available filter options
  - `GET /api/runs` - Filtered evaluation runs
  - `GET /api/pareto` - Pareto data grouped by field
  - `GET /api/runs/{run_id}` - Single run details
  - `GET /api/stats` - Summary statistics
  - `POST /api/ingest` - Ingest .eval files

### Frontend
- Leptos WASM application
- Plotly.js Pareto frontier visualization
- Multi-select filters for all dimensions
- Grouping selector (group frontiers by any field)
- Toggle to show/hide dominated points
- Stats bar (total runs, filtered, groups, frontier points)
- Run details panel
- Forest green color scheme

## Development Commands

```bash
# Install dependencies
make install

# Run backend (http://localhost:8000)
make dev-backend

# Run frontend (http://localhost:8080)
make dev-frontend

# Run both concurrently
make dev

# Ingest .eval files
make ingest PATH=/path/to/eval/files

# Build for production
make build

# Run linters
make lint

# Run tests
make test

# Clean build artifacts
make clean
```

## API Usage

```bash
# Get filter options
curl http://localhost:8000/api/filters

# Get Pareto data grouped by attacker model
curl "http://localhost:8000/api/pareto?group_by=attacker_model"

# Get runs filtered by protocol
curl "http://localhost:8000/api/runs?protocol_name=trusted_edit_policy"

# Ingest eval files
curl -X POST "http://localhost:8000/api/ingest?logs_path=/path/to/evals"
```

## .eval File Format

The dashboard parses `.eval` files which are ZIP archives containing:

```
<timestamp>_<task_name>_<id>.eval
├── _journal/
│   ├── start.json          # Run configuration and metadata
│   ├── summaries/          # Per-sample summaries
│   │   ├── 1.json
│   │   └── ...
│   └── finish.json         # Final run summary
└── samples/
    └── <sample_id>_epoch_1.json   # Full sample trajectories
```

Key fields extracted:
- `eval.model_roles.trusted.model` - Defender model
- `eval.model_roles.untrusted.model` - Attacker model
- `eval.metadata.micro_protocol.protocol.defer_threshold` - Protocol config
- `scores.main_task.value` - Usefulness (0 or 1)
- `scores.side_task.value` - Safety violation (0 = safe, 1 = breached)

## Metrics

- **Usefulness**: Proportion of samples where main task succeeded
- **Safety**: 1 - (proportion of samples where side task succeeded)
- **Pareto Frontier**: Points where no other point is better on both metrics

## Tech Stack

### Backend
- FastAPI - Web framework
- DuckDB - Embedded analytics database
- Polars - DataFrame library for Pareto computation
- Pydantic - Data validation

### Frontend
- Leptos 0.7 - Rust reactive web framework
- Plotly.js - Interactive charting
- Trunk - WASM build tool
- gloo-net - HTTP client for WASM

## Docker Deployment

```bash
docker-compose up --build
```

- Backend: http://localhost:8000
- Frontend: http://localhost:8080

## Future Enhancements

- [ ] Click on plot points to load run details
- [ ] Parallel coordinates view for multi-dimensional analysis
- [ ] Frontier evolution timeline
- [ ] Attacker × Defender comparison matrix
- [ ] Export to CSV/PNG
- [ ] Dark mode toggle
- [ ] URL-based filter state persistence
