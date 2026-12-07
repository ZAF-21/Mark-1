# Repository Guidelines

## Project Structure & Module Organization

Application code lives in the `mark1` package under `src/mark1/`: the API (`api.py`), readers (`cbc.py`, `pdf_extraction.py`, `indian_cbc/`), the shared schema and validation rules, and the interpretation engine. The demo page's HTML, CSS and JavaScript are in `src/mark1/static/`. Tests are in `tests/`, with the synthetic accuracy benchmark in `tests/benchmark/` and its generator and runner in `scripts/`. Documentation is in `docs/`. `.venv/` (local virtual environment) and `.vscode/` (editor settings) are not application source. Do not commit generated files, virtual environments, local secrets, or any real patient document.

## Build, Test, and Development Commands

Create or refresh the local environment with `python -m venv .venv`, then activate it in PowerShell with `.\.venv\Scripts\Activate.ps1`. Install the package and its development tools with `python -m pip install -e ".[dev]"`; dependencies are declared in `pyproject.toml` (runtime under `dependencies`, test and lint tools under the `dev` extra).

Run the test suite with `python -m pytest` and the linter with `ruff check .`. Start the local API and demo page with `python -m uvicorn mark1.api:app --reload`. Report benchmark accuracy with `python scripts/run_benchmark.py`. GitHub Actions (`.github/workflows/ci.yml`) runs ruff and pytest on every push and pull request.

## Coding Style & Naming Conventions

Use Python with four-space indentation, UTF-8 files, and type hints on public functions. Follow PEP 8 naming: `snake_case` for modules, functions, variables, and test files; `PascalCase` for classes; and `UPPER_SNAKE_CASE` for constants. Keep modules focused and use explicit, descriptive names such as `tests/test_user_service.py`.

Run `ruff check .` before submitting changes; its configuration is in `pyproject.toml`. Do not hand-edit generated lockfiles unless the dependency change requires it.

## Testing Guidelines

Write tests alongside each behavior change in `tests/`. Name files `test_*.py` and individual tests `test_<behavior>`. Tests should be deterministic, isolated from network services, and use fixtures for setup. Tests generate the files they need (for example, PDFs built with PyMuPDF in `tmp_path`); do not rely on files left in the repository root. Use synthetic data only. Cover normal behavior, boundary cases, and regressions; run `python -m pytest` before opening a pull request.

## Commit & Pull Request Guidelines

Use concise imperative commit subjects that match the existing history, such as `Add validation for user input`. Keep commits scoped to one logical change. Pull requests should explain the intent and implementation, link relevant issues, list verification commands, and include screenshots for visible UI changes. Flag configuration, dependency, or security-sensitive changes clearly for reviewers.
