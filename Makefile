.PHONY: help build run clean test lint format install

# Project name
PROJECT_NAME := sugarbush
VENV_NAME := venv_$(PROJECT_NAME)
VENV_BIN := $(VENV_NAME)/bin
PYTHON := $(VENV_BIN)/python
PIP := $(VENV_BIN)/pip
UV := uv

# Default target
help:
	@echo "Available targets:"
	@echo "  make install    - Install dependencies using UV"
	@echo "  make build      - Build the project"
	@echo "  make run        - Run the CLI tool"
	@echo "  make test       - Run tests"
	@echo "  make lint       - Run linting checks"
	@echo "  make format     - Format code with ruff"
	@echo "  make clean      - Clean build artifacts and cache"

# Install dependencies
install: $(VENV_NAME)
	$(UV) pip install -e .

# Build virtual environment
$(VENV_NAME):
	$(UV) venv $(VENV_NAME)

# Build the project
build: install
	@echo "Project built successfully"

# Run the CLI tool
run: build
	$(PYTHON) -m sugarbush.cli

# Run tests
test: build
	$(VENV_BIN)/pytest tests/ -v

# Run linting
lint: build
	$(VENV_BIN)/ruff check sugarbush/ tests/
	$(VENV_BIN)/mypy sugarbush/

# Format code
format: build
	$(VENV_BIN)/ruff format sugarbush/ tests/
	$(VENV_BIN)/ruff check --fix sugarbush/ tests/

# Clean build artifacts
clean:
	rm -rf $(VENV_NAME)
	rm -rf build/
	rm -rf dist/
	rm -rf *.egg-info
	rm -rf .pytest_cache/
	rm -rf .mypy_cache/
	rm -rf .ruff_cache/
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	find . -type f -name "*.pyo" -delete
