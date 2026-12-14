# Fly-in: drone routing simulator

VENV   = .venv
PYTHON = $(shell [ -x $(VENV)/bin/python3 ] && echo $(VENV)/bin/python3 || echo python3)
MAP    = maps/easy/01_linear_path.txt

.PHONY: install run debug clean lint lint-strict

install:
	python3 -m venv $(VENV)
	$(VENV)/bin/python3 -m pip install -r requirements.txt

run:
	@$(PYTHON) main.py $(MAP) $(ARGS)

debug:
	$(PYTHON) -m pdb main.py $(MAP) $(ARGS)

clean:
	rm -rf __pycache__ flyin/__pycache__ .mypy_cache .pytest_cache

lint:
	$(PYTHON) -m flake8 .
	$(PYTHON) -m mypy . --warn-return-any --warn-unused-ignores \
		--ignore-missing-imports --disallow-untyped-defs --check-untyped-defs

lint-strict:
	$(PYTHON) -m flake8 .
	$(PYTHON) -m mypy . --strict
