# Repository Guidelines

## Project Structure & Module Organization

This repository is currently a minimal Python workspace. `.venv/` contains the local virtual environment and `.vscode/` contains editor settings; neither directory is application source. Add production code under `src/` (for example, `src/mark1/`) and place tests under `tests/`, mirroring the package layout. Keep reusable static files in `assets/` and do not commit generated files, virtual environments, or local secrets.

## Build, Test, and Development Commands

Create or refresh the local environment with `python -m venv .venv`, then activate it in PowerShell with `.\.venv\Scripts\Activate.ps1`. Install project dependencies once a dependency manifest is added, for example `python -m pip install -r requirements.txt`.

Run the test suite with `python -m pytest` after pytest is configured. Run modules during development with `python -m mark1` rather than invoking package files directly; this keeps imports consistent. Prefer commands documented in `pyproject.toml` or project scripts when they are introduced.

## Coding Style & Naming Conventions

Use Python with four-space indentation, UTF-8 files, and type hints on public functions. Follow PEP 8 naming: `snake_case` for modules, functions, variables, and test files; `PascalCase` for classes; and `UPPER_SNAKE_CASE` for constants. Keep modules focused and use explicit, descriptive names such as `tests/test_user_service.py`.

When tooling is added, run its formatter and linter before submitting changes (for example, `ruff format .` and `ruff check .`). Do not hand-edit generated lockfiles unless the dependency change requires it.

## Testing Guidelines

Write tests alongside each behavior change in `tests/`. Name files `test_*.py` and individual tests `test_<behavior>`. Tests should be deterministic, isolated from network services, and use fixtures for setup. Cover normal behavior, boundary cases, and regressions; run `python -m pytest` before opening a pull request.

## Commit & Pull Request Guidelines

No Git history is present yet, so use concise imperative commit subjects, such as `Add validation for user input`. Keep commits scoped to one logical change. Pull requests should explain the intent and implementation, link relevant issues, list verification commands, and include screenshots for visible UI changes. Flag configuration, dependency, or security-sensitive changes clearly for reviewers.
