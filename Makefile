.PHONY: install dev worker beat migrate downgrade makemigration test lint format infra-up infra-down frontend-install frontend-dev frontend-build

# ── Setup ──────────────────────────────────────────────────────────────────────
install:
	pip install -r backend/requirements-dev.txt
	pre-commit install

# ── Dev servers ────────────────────────────────────────────────────────────────
dev:
	cd backend && uvicorn app.main:app --reload --port 8000

worker:
	cd backend && celery -A app.core.celery_app worker -Q pipeline,email,celery --loglevel=info --pool=solo

beat:
	cd backend && celery -A app.core.celery_app beat --loglevel=info

# ── Database ───────────────────────────────────────────────────────────────────
migrate:
	cd backend && alembic upgrade head

downgrade:
	cd backend && alembic downgrade -1

makemigration:
	cd backend && alembic revision --autogenerate -m "$(msg)"

# ── Tests ──────────────────────────────────────────────────────────────────────
test:
	cd backend && pytest tests/ -v --cov=app --cov-report=term-missing --cov-fail-under=70

test-fast:
	cd backend && pytest tests/ -x -q

# ── Code quality ───────────────────────────────────────────────────────────────
lint:
	ruff check backend/app backend/tests
	black --check backend/app backend/tests
	isort --check backend/app backend/tests

format:
	black backend/app backend/tests
	isort backend/app backend/tests
	ruff check --fix backend/app backend/tests

# ── Infrastructure ─────────────────────────────────────────────────────────────
infra-up:
	docker-compose up -d
	@echo "PostgreSQL:  localhost:5432  (postgres/postgres)"
	@echo "Redis:       localhost:6379"
	@echo "pgAdmin:     http://localhost:5050  (admin@admin.com / admin)"

infra-down:
	docker-compose down

infra-reset:
	docker-compose down -v
	docker-compose up -d

# ── Frontend ───────────────────────────────────────────────────────────────────
frontend-install:
	cd frontend && npm install

frontend-dev:
	cd frontend && npm run dev

frontend-build:
	cd frontend && npm run build

frontend-lint:
	cd frontend && npm run lint

# ── Azure (Lift & Shift — Path A) ──────────────────────────────────────────────
# Requires: az CLI installed, az login done, .env.azure populated.

# Provision Azure PostgreSQL + Redis + ACR (run once)
azure-provision:
	bash infrastructure/azure/provision.sh

# Build and push backend image to ACR
# Usage: make azure-push ACR_NAME=meetingplatformacr
azure-push:
	az acr login --name $(ACR_NAME)
	docker build -t $(ACR_NAME).azurecr.io/meeting-backend:latest ./backend
	docker push $(ACR_NAME).azurecr.io/meeting-backend:latest

# Deploy all Container Apps (backend, worker, beat)
azure-deploy:
	bash infrastructure/azure/container-apps.sh

# Run with Azure services locally using docker-compose.azure.yml
# Reads from .env.azure (copy from .env.azure.example and fill in values)
azure-up:
	docker-compose -f docker-compose.azure.yml --env-file .env.azure up -d

azure-down:
	docker-compose -f docker-compose.azure.yml --env-file .env.azure down

azure-logs:
	docker-compose -f docker-compose.azure.yml --env-file .env.azure logs -f

# Run Alembic migrations against Azure PostgreSQL (local machine → Azure)
azure-migrate:
	@echo "Running migrations against Azure PostgreSQL..."
	cd backend && DATABASE_URL=$$(grep DATABASE_URL ../.env.azure | cut -d= -f2-) alembic upgrade head
