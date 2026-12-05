.PHONY: run test build

run:
	python scripts/run_e2e.py

test:
	pytest

build:
	npm --prefix frontend run build
