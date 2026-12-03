# Decision log

One entry per phase: what was built, the key choice, the alternative rejected, and why.

## Phase 1: Repo foundation
- **Built:** `.gitignore`, `.env.example`, pre-commit (gitleaks, ruff, sqlfluff), PR template, `CHANGELOG.md`, `pyproject.toml`, minimal `ci.yml`.
- **Choice:** a single `pyproject.toml` with a `dev` extra, and ruff for both linting and formatting.
- **Rejected:** `requirements.txt` + flake8/black/isort.
- **Why:** one file and one fast tool are easier to keep up to date. Secret scanning runs both locally (pre-commit) and in CI, so a leaked token is caught even if someone skips the hooks.
