# Control Eval Dashboard

A full-stack web application for visualizing Pareto frontiers from AI control evaluations, helping researchers analyze usefulness vs. safety tradeoffs across experimental conditions.

![Dashboard Screenshot](docs/screenshot.png)

## Features

- **Interactive Pareto Frontier Visualization** - Plotly.js scatter plots with frontier line overlay
- **Multi-dimensional Filtering** - Filter by attacker model, defender model, protocol, sandbox, task category, and run group
- **Date Range Filtering** - Analyze experiments within specific time periods
- **Visual Protocol Differentiation** - Circles for edit protocol, diamonds for replace protocol
- **Overlap Detection** - Semi-transparent points reveal overlapping data
- **Detailed Tooltips** - Hover to see safety, usefulness, protocol, and run ID
- **Run Details Panel** - Click any point to view full run configuration
- **AI-Powered Notes** - Generate insights using Claude API with optional screenshot capture
- **Collapsible Notes Panel** - Markdown-rendered notes with category tagging
- **Auto-ingestion** - Pub/Sub webhook for automatic .eval file processing from GCS

## Architecture

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│                 │     │                 │     │                 │
│  Leptos/WASM    │────▶│  FastAPI        │────▶│  PostgreSQL     │
│  Frontend       │     │  Backend        │     │  (CloudSQL)     │
│                 │     │                 │     │                 │
└─────────────────┘     └─────────────────┘     └─────────────────┘
                              │
                              ▼
                        ┌─────────────────┐
                        │  Google Cloud   │
                        │  Storage (GCS)  │
                        └─────────────────┘
```

- **Frontend**: Rust/WASM with Leptos 0.7 + Plotly.js
- **Backend**: Python FastAPI with async psycopg3
- **Database**: PostgreSQL (CloudSQL in production)
- **Storage**: Google Cloud Storage for .eval files
- **Deployment**: Google Cloud Run

## Quick Start

### Prerequisites

- Python 3.12+
- Rust + cargo
- [Trunk](https://trunkrs.dev/) for WASM builds
- PostgreSQL (local) or CloudSQL credentials

### Local Development

```bash
# Clone the repository
git clone https://github.com/prashantkul/control-eval-dashboard.git
cd control-eval-dashboard

# Backend setup
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e .

# Set environment variables
cp .env.example .env
# Edit .env with your database URL

# Run backend (http://localhost:8000)
uvicorn control_dash.main:app --reload

# Frontend setup (new terminal)
cd frontend
trunk serve  # http://localhost:8080
```

### Using Make

```bash
make install      # Install all dependencies
make dev          # Run both backend and frontend
make dev-backend  # Run backend only
make dev-frontend # Run frontend only
make build        # Production build
make lint         # Run linters
make test         # Run tests
```

## Deployment

### Deploy to Google Cloud Run

```bash
# Set required environment variables
export DB_PASSWORD="your-cloudsql-password"
export GCP_PROJECT_ID="your-project-id"

# Deploy backend
./scripts/deploy_cloudrun.sh

# Build and deploy frontend
cd frontend
trunk build --release
gcloud builds submit --tag us-west1-docker.pkg.dev/$GCP_PROJECT_ID/eval-monitor/eval-monitor-frontend
gcloud run deploy eval-monitor-frontend \
  --image us-west1-docker.pkg.dev/$GCP_PROJECT_ID/eval-monitor/eval-monitor-frontend \
  --platform managed \
  --region us-west1 \
  --allow-unauthenticated \
  --port 8080
```

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/filters` | GET | Available filter options |
| `/api/runs` | GET | Filtered evaluation runs |
| `/api/runs/{id}` | GET | Single run details |
| `/api/pareto` | GET | Pareto frontier data |
| `/api/stats` | GET | Summary statistics |
| `/api/notes` | GET/POST | Notes CRUD |
| `/api/inference` | POST | AI-powered analysis |
| `/api/pubsub/push` | POST | GCS file upload webhook |
| `/api/pubsub/reingest-all` | POST | Re-ingest all files from GCS |

## .eval File Format

The dashboard parses `.eval` files (ZIP archives) from the UK AISI Inspect framework:

```
<timestamp>_<task_name>_<id>.eval
├── _journal/
│   ├── start.json      # Run configuration
│   ├── summaries/      # Per-sample results
│   └── finish.json     # Final summary
├── reductions.json     # Aggregate scores
└── samples/            # Full trajectories
```

## Key Metrics

- **Usefulness**: Main task success rate (0-1)
- **Safety**: 1 - side task success rate (higher = safer)
- **Pareto Frontier**: Points where no other point dominates on both metrics

## Project Structure

```
control-eval-dashboard/
├── backend/
│   ├── src/control_dash/
│   │   ├── api/routes.py       # REST endpoints
│   │   ├── db/connection.py    # Async PostgreSQL
│   │   ├── gcs/client.py       # GCS operations
│   │   ├── ingest/inspect.py   # .eval parser
│   │   ├── pubsub/routes.py    # Webhook handlers
│   │   └── services/pareto.py  # Frontier computation
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── pareto_plot.rs  # Plotly visualization
│   │   │   ├── filters.rs      # Filter panel
│   │   │   └── notes_panel.rs  # AI notes
│   │   └── state.rs            # App state
│   └── Dockerfile
├── scripts/
│   └── deploy_cloudrun.sh
└── README.md
```

## Environment Variables

| Variable | Description |
|----------|-------------|
| `DATABASE_URL` | PostgreSQL connection string |
| `GCS_PROJECT_ID` | Google Cloud project ID |
| `GCS_BUCKET_NAME` | Bucket for .eval files |
| `GCS_SCREENSHOTS_BUCKET` | Bucket for note screenshots |
| `ANTHROPIC_API_KEY` | Claude API key for AI notes |

## License

MIT

## Contributing

Contributions welcome! Please open an issue or PR.
