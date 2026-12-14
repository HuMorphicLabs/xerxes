.PHONY: help install dev-backend dev-studio test lint typecheck format build clean

help:
	@echo "Xerxes Development Targets:"
	@echo "  make install      - Sync Python (uv) and JS (pnpm) dependencies"
	@echo "  make dev-backend  - Start mock backend runtime on 127.0.0.1:8000"
	@echo "  make dev-studio   - Start Xerxes Studio Vite dev server"
	@echo "  make test         - Run Python and Studio test suites"
	@echo "  make lint         - Run Ruff and ESLint"
	@echo "  make typecheck    - Run mypy and TypeScript typechecking"
	@echo "  make build        - Build production Xerxes Studio bundle"
	@echo "  make clean        - Remove local build and cache artifacts"

install:
	uv sync
	pnpm install

dev-backend:
	uv run xerxes start --profile mock

dev-studio:
	pnpm --filter xerxes-studio dev

test:
	uv run pytest
	pnpm --filter xerxes-studio test

lint:
	uv run ruff check .
	pnpm --filter xerxes-studio lint

typecheck:
	uv run mypy
	pnpm --filter xerxes-studio typecheck

format:
	uv run ruff format .
	pnpm format

build:
	pnpm --filter xerxes-studio build

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache htmlcov coverage.xml apps/studio/dist
