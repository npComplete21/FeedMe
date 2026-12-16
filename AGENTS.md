# Working on FeedMe

Start each session with the [roadmap](docs/roadmap.md), the [backlog](docs/backlog.md), and the
[ADRs](docs/adr/). Check the existing decisions before changing architecture or dependencies.

- Use the [README](README.md) for fresh-clone setup, build, and browser smoke commands. Use
  `make check` for lint, formatting, and strict type checking. Format the scoped files with `make format`.
  Expand the format/type scope with related changes instead of reformatting every module at once.
- Use `make test-local` for the ordinary suite. DB tests use Postgres, not SQLite, and share the
  rollback-isolated `db_session` fixture in `tests/conftest.py`. Name files `test_*.py`. Mock
  provider calls in unit tests and mark real external calls `@pytest.mark.integration`.
- Build DB/API/UI features bottom up, verifying each layer before proceeding. Exercise UI changes
  in a real browser, not just in unit tests.
- For non-obvious decisions, add an ADR using Context / Decision / Consequences. Keep work scoped
  to one roadmap subphase per commit; follow the user's authorization for commits or pushes.
- Keep the Streamlit UI an HTTP client. It must not import backend modules. The API owns schema
  migrations; the worker never applies them. The worker handles asynchronous ingestion, so a
  successful enqueue alone doesn't confirm a recipe was saved.
- Keep secrets out of Git and application images. Use synthetic data and credentials for tests.
  Read the [production runbook](docs/runbooks/production.md) for deployment context; don't apply
  manifests or access production without authorization.
