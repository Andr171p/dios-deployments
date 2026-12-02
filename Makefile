PYTHON ?= uv run python
ENV ?= stage
SERVICE ?= media
SECRET ?=
FILE ?=

.PHONY: sync lint typecheck test validate helm-lint helm-template seal promote help

help:
	@echo "Targets: sync lint typecheck test validate helm-lint helm-template seal promote"

sync:
	uv sync --group dev

lint:
	uv run ruff check scripts tests
	uv run ruff format --check scripts tests

typecheck:
	uv run mypy

test:
	uv run pytest -q

helm-lint:
	$(PYTHON) scripts/validate.py --helm-lint

helm-template:
	$(PYTHON) scripts/validate.py --helm-template

validate:
	$(PYTHON) scripts/validate.py

seal:
	@test -n "$(SECRET)" || (echo "SECRET is required" && exit 1)
	@test -n "$(FILE)" || (echo "FILE is required" && exit 1)
	$(PYTHON) scripts/seal.py --environment $(ENV) --service $(SERVICE) --secret $(SECRET) --env-file $(FILE)

promote:
	$(PYTHON) scripts/promote.py
