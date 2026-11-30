PYTHON = python3
MAIN = main.py
MAP ?= maps/easy/01_linear_path.txt
VISUAL ?=
VISUAL_FLAG = $(if $(filter 1 true yes --visual,$(VISUAL)),--visual,)

install:
	$(PYTHON) -m pip install rich matplotlib flake8 mypy

run:
	$(PYTHON) $(MAIN) $(MAP) $(VISUAL_FLAG)

debug:
	$(PYTHON) -m pdb $(MAIN) $(MAP) $(VISUAL_FLAG)

clean:
	find . -type d -name "__pycache__" -exec rm -rf {} +
	rm -rf .mypy_cache .pytest_cache

lint:
	flake8 .
	mypy --warn-return-any --warn-unused-ignores --ignore-missing-imports --disallow-untyped-defs --check-untyped-defs .

lint-strict:
	flake8 .
	mypy --strict .

.PHONY: install run debug clean lint lint-strict