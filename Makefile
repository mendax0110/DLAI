.PHONY: setup setup-all dev server web build test lint clean docs kill

setup:
	uv sync
	cd web && pnpm install

setup-all:
	@command -v uv >/dev/null 2>&1 || (echo "Installing uv..." && curl -LsSf https://astral.sh/uv/install.sh | sh)
	uv sync
	@command -v pnpm >/dev/null 2>&1 || (echo "Installing pnpm..." && npm install -g pnpm)
	cd web && pnpm install
	@command -v pio >/dev/null 2>&1 || (echo "Installing PlatformIO..." && uv tool install --with pip platformio)
	cd esp32 && (command -v pio >/dev/null 2>&1 && pio pkg install || uvx --with pip platformio pkg install)

kill:
	@powershell -Command "Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue | ForEach-Object { Stop-Process -Id $$_.OwningProcess -Force -ErrorAction SilentlyContinue }"

server:
	uv run python -m dlai

web:
	cd web && pnpm dev

build:
	cd web && pnpm build

test:
	uv run pytest

lint:
	uv run ruff check src/ tests/

docs:
	uv run sphinx-build -b html docs docs/_build/html

clean:
	rm -rf __pycache__ .ruff_cache .pytest_cache
	rm -rf web/dist web/node_modules
