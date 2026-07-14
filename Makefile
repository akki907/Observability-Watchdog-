PYTHON ?= python3
VENV ?= .venv
BIN := $(VENV)/bin
PIP := $(BIN)/pip
PY := $(BIN)/python

export PYTHONPATH := .

.PHONY: help install setup api dashboard test sample-logs clean \
        docker-build docker-up docker-down docker-logs docker-clean health

help: ## Show available commands
	@grep -E '^[a-zA-Z0-9_-]+:.*##' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

install: $(VENV)/bin/activate ## Create venv and install dependencies
	$(PIP) install -r requirements.txt

setup: install ## First-time setup (venv, deps, .env)
	@test -f .env || cp .env.example .env
	@echo "Setup complete. Edit .env and add GOOGLE_API_KEY if using the Gemini agent."

$(VENV)/bin/activate:
	$(PYTHON) -m venv $(VENV)

api: ## Run FastAPI backend (port 8000)
	$(BIN)/uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000

dashboard: ## Run Streamlit dashboard (port 8501)
	$(BIN)/streamlit run streamlit_app/app.py

test: ## Run unit tests
	$(BIN)/pytest tests/ -v

sample-logs: ## Regenerate sample log files
	$(PY) scripts/generate_sample_logs.py

health: ## Check API health endpoint
	@curl -sf http://localhost:8000/api/v1/health | $(PYTHON) -m json.tool

clean: ## Remove local caches and SQLite database
	rm -rf __pycache__ .pytest_cache
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
	rm -f watchdog.db

docker-build: ## Build Docker images
	docker compose build

docker-up: ## Start API and dashboard via Docker Compose
	docker compose up --build

docker-down: ## Stop Docker Compose services
	docker compose down

docker-logs: ## Tail Docker Compose logs
	docker compose logs -f

docker-clean: ## Stop containers and remove Docker volume
	docker compose down -v
