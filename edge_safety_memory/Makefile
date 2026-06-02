.PHONY: test format lint install-dev

test:
	python -m pytest tests/ -v

format:
	ruff format src/ tests/

lint:
	ruff check src/ tests/

install-dev:
	python -m pip install -e ".[dev]"
