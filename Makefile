.PHONY: setup check check-python app api ingest eval test lint format docker-build docker-api

setup:
	uv sync

check:
	uv run python -m scripts.check_env

check-python:
	uv run python -m scripts.check_env --skip-ollama

app:
	uv run streamlit run rag_app.py

api:
	uv run uvicorn main_api:app --reload --host 0.0.0.0 --port 8000

ingest:
	uv run python -m scripts.ingest_pdf docs/

eval:
	uv run python -m scripts.evaluate_rag

test:
	uv run pytest

lint:
	uv run ruff check .

format:
	uv run ruff format .

docker-build:
	docker compose build

docker-api:
	docker compose up api
