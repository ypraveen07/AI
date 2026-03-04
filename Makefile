.PHONY: help backend-dev backend-fmt backend-lint backend-type backend-test backend-check infra-up infra-down

help:
	@echo "Targets:"
	@echo "  infra-up         Start local infra (Postgres+pgvector)"
	@echo "  infra-down       Stop local infra"
	@echo "  backend-dev      Run FastAPI dev server"
	@echo "  backend-fmt      Auto-format backend (ruff)"
	@echo "  backend-lint     Lint backend (ruff)"
	@echo "  backend-type     Type-check backend (mypy)"
	@echo "  backend-test     Run backend tests (pytest)"
	@echo "  backend-check    Run fmt-check + lint + type + tests"

infra-up:
	docker compose up -d

infra-down:
	docker compose down

backend-dev:
	cd backend && python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

backend-fmt:
	cd backend && python -m ruff format .

backend-lint:
	cd backend && python -m ruff check .

backend-type:
	cd backend && python -m mypy .

backend-test:
	cd backend && python -m pytest -q

backend-check:
	cd backend && python -m ruff format --check . && python -m ruff check . && python -m mypy . && python -m pytest -q

