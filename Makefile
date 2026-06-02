.PHONY: test lint format

test:
	./scripts/test.sh

lint:
	python -m ruff check spotcollector tests

format:
	python -m ruff format spotcollector tests

