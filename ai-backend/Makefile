.PHONY: dev test lint typecheck eval eval-gate models up down
UV ?= uv
MODEL_ARGS ?=
EVAL_ARGS ?= --gold eval/datasets/gold_cpu_fiktif.json --cpu-fixture --report .local/eval-fixture

dev:
	$(UV) run --locked python -m app

test:
	$(UV) run --locked python -m pytest

lint:
	$(UV) run --locked ruff check .
	$(UV) run --locked ruff format --check .

typecheck:
	$(UV) run --locked mypy

eval:
	$(UV) run --locked python -m eval.run_eval $(EVAL_ARGS)

eval-gate:
	$(UV) run --locked python -m eval.run_eval $(EVAL_ARGS) --thresholds eval/thresholds.yaml

models:
	$(UV) run --locked --extra stt python -m app.models $(MODEL_ARGS)

up:
	docker compose up -d --build --wait

down:
	docker compose down
