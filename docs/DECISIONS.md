# Decision log

One entry per phase: what was built, the key choice, the alternative rejected, and why.

## Phase 1: Repo foundation
- **Built:** `.gitignore`, `.env.example`, pre-commit (gitleaks, ruff, sqlfluff), PR template, `CHANGELOG.md`, `pyproject.toml`, minimal `ci.yml`.
- **Choice:** a single `pyproject.toml` with a `dev` extra, and ruff for both linting and formatting.
- **Rejected:** `requirements.txt` + flake8/black/isort.
- **Why:** one file and one fast tool are easier to keep up to date. Secret scanning runs both locally (pre-commit) and in CI, so a leaked token is caught even if someone skips the hooks.

## Phase 2: Connection smoke tests
- **Built:** `scripts/setup_databricks.sql` (catalog, bronze/silver/gold schemas, raw-files volume) with a small `run_sql.py` runner; an API check that fetches 5 rows; a dbt project whose `profiles.yml` reads only env vars; a manual `smoke.yml` workflow.
- **Choice:** run setup SQL through `databricks-sql-connector` against the same serverless SQL warehouse dbt uses.
- **Rejected:** the Databricks CLI / Terraform for setup.
- **Why:** one connection method (host + HTTP path + token) for everything keeps the secrets list to three values. The SQL file is idempotent, so the whole workspace can be rebuilt if the Free Edition account is reset.
- **Data finding:** a sample of `:updated_at` values showed the same timestamp for every row (the dataset appears to be republished in bulk). Phase 3 must check whether `:updated_at` is a useful watermark before relying on it.
- **Plan correction:** the plan's `$select=:id,:updated_at,*` is rejected by Socrata ("Star selections must come at the start of the select-list"). The working form is `$select=*,:id,:updated_at`.
- **Data finding:** `:created_at` is also the same recent timestamp for every row, which suggests the dataset is rebuilt daily and `:id` may not be stable across rebuilds. Phase 3 will verify this and, if so, build a natural row key instead of relying on `:id`.
