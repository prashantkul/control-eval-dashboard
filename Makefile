UV := $(HOME)/.local/bin/uv
TRUNK := $(HOME)/.cargo/bin/trunk
CARGO := $(HOME)/.cargo/bin/cargo

.PHONY: help install-backend install-frontend install dev-backend dev-frontend dev build-backend build-frontend build clean ingest lint test

help:
	@echo "Control Eval Dashboard - Development Commands"
	@echo ""
	@echo "Setup:"
	@echo "  make install           Install all dependencies"
	@echo "  make install-backend   Install backend dependencies"
	@echo "  make install-frontend  Install frontend dependencies"
	@echo ""
	@echo "Development:"
	@echo "  make dev               Run both backend and frontend in dev mode"
	@echo "  make dev-backend       Run backend server in dev mode"
	@echo "  make dev-frontend      Run frontend with trunk in dev mode"
	@echo ""
	@echo "Build:"
	@echo "  make build             Build both backend and frontend"
	@echo "  make build-backend     Build backend package"
	@echo "  make build-frontend    Build frontend WASM bundle"
	@echo ""
	@echo "Tools:"
	@echo "  make ingest PATH=...   Ingest .eval files from PATH"
	@echo "  make lint              Run linters"
	@echo "  make test              Run tests"
	@echo "  make clean             Clean build artifacts"

# Installation
install: install-backend install-frontend

install-backend:
	cd backend && $(UV) sync

install-frontend:
	cd frontend && $(CARGO) build

# Development
dev-backend:
	cd backend && $(UV) run uvicorn control_dash.main:app --reload --host 0.0.0.0 --port 8000

dev-frontend:
	cd frontend && $(TRUNK) serve --open --port 8080

dev:
	@echo "Starting backend and frontend servers..."
	@echo "Backend will run on http://localhost:8000"
	@echo "Frontend will run on http://localhost:8080"
	@make -j2 dev-backend dev-frontend

# Build
build: build-backend build-frontend

build-backend:
	cd backend && $(UV) build

build-frontend:
	cd frontend && $(TRUNK) build --release

# Tools
ingest:
ifndef PATH
	$(error PATH is required. Usage: make ingest PATH=/path/to/eval/files)
endif
	cd backend && $(UV) run python -m control_dash.cli ingest $(PATH) -r

lint:
	cd backend && $(UV) run ruff check src tests
	cd frontend && $(CARGO) clippy

test:
	cd backend && $(UV) run pytest
	cd frontend && $(CARGO) test

clean:
	rm -rf backend/.venv
	rm -rf backend/dist
	rm -rf frontend/target
	rm -rf frontend/dist
	rm -f *.duckdb
