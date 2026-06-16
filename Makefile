.PHONY: dev test lint format migrate

PYTHON = .venv/Scripts/python

dev:
	docker-compose up --build

test:
	$(PYTHON) -m pytest tests/ -v

lint:
	$(PYTHON) -m ruff check app/

format:
	$(PYTHON) -m ruff format app/

migrate:
	$(PYTHON) -m alembic upgrade head
