# ADR 0032: Lock Python dependencies and share quality checks across local and CI

Status: Accepted

## Context

Local development, GitHub Actions, and three images resolved Python dependencies independently
from loose minimum versions. A newer dependency could change behavior without a FeedMe source
diff. For example, Anthropic SDK 2.x changed the tool runner path that chat tests mock. Existing
coverage was measured once, not enforced, and the browser smoke depended on manually setting up
services and credentials.

## Decision

- Resolve all extras together in `uv.lock`, and use Python 3.13 and pinned uv for local work, CI,
  and images. Each image installs only its existing extra, non-editably, into a root-owned
  virtual environment outside the runtime user's writable source tree. Container entrypoints,
  runtime users, and deployment stay the same. Keep the package's Python 3.11 minimum separate
  from the Python 3.13 environment used to develop and deploy.
- Enforce a seven-day dependency release age when resolving with uv. Prepare Renovate's PEP 621
  manager and lock maintenance with the same policy, no automerge, and no hosted activation.
  Refresh a particular package with `uv lock --upgrade-package <name>` or all eligible packages
  with `uv lock --upgrade`; review the resulting versions and run the checks.
- Share the quality commands through `make`. Lint the repository, check formatting and strict
  typing in an initial scope centered on the pure matching and normalization code, and enforce
  a 70% app-wide branch coverage floor (initial measurement: 70.32%, including the Streamlit UI).
  Block outbound Python socket connections in the
  default suite while allowing loopback and Unix sockets.
- Offer a no-key browser smoke path backed by a disposable local Postgres cluster. It verifies
  registration, ownership, and matching without launching the ingestion worker or calling paid APIs.

## Consequences

- A lock update is explicit and reviewable. Development tools and runtime dependencies share the
  lock, but the API, UI, and worker images still install distinct dependency sets.
- The chat SDK remains on the compatible 0.x major until its tool-runner behavior is migrated and
  verified. The default network restriction catches similar surprises in unit tests; explicitly
  marked live tests can still opt in.
- The first formatter and type gates cover a bounded part of the application without large
  mechanical diffs. Their scope can grow alongside related code changes.
- Local isolated checks require PostgreSQL 16 binaries; CI continues using a PostgreSQL service
  container. The browser smoke does not measure external ingestion or chat behavior.
