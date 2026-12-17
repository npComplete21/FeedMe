UV ?= uv
RUN = $(UV) run --no-sync
FORMAT_PATHS = app/ingredients/normalization.py app/matching app/ui/vocabulary.py scripts tests/matching
PYTEST_FLAGS = -q --durations=10 --cov --cov-report=term-missing

.PHONY: setup check format test test-local smoke

setup:
	$(UV) sync --locked --all-extras

check:
	$(RUN) ruff check
	$(RUN) ruff format --check $(FORMAT_PATHS)
	$(RUN) mypy

format:
	$(RUN) ruff format $(FORMAT_PATHS)

test:
	$(RUN) pytest $(PYTEST_FLAGS)

test-local:
	$(RUN) python scripts/local.py test $(PYTEST_FLAGS)

smoke:
	$(RUN) python scripts/local.py smoke
