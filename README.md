# Services

Code of the four booking-platform services, one folder per service:

```
user-service/  resource-service/  booking-service/  notification-service/
.github/workflows/   one workflow per service
prek.toml            shared pre-commit configuration
```

Each service is a FastAPI application (port 8000) with its own `Dockerfile`, `pyproject.toml` and `uv.lock`.
Every service exposes `GET /healthz`, used by the Kubernetes probes.

## Input handling and injection protection

### SQL injection

Database queries use Psycopg 3 with PostgreSQL parameters. Values supplied by
requests or messages are passed separately from the SQL text using `%s`
placeholders (for example, `WHERE id = %s` with the value supplied as the
second argument to `execute`). This keeps input data from being interpreted as
SQL syntax. Query structure is written as fixed SQL in the services; do not
build SQL by interpolating user-controlled values. If a future query needs a
dynamic table or column name, validate it against an allowlist and use Psycopg's
identifier-composition APIs rather than a value placeholder.

This protection depends on correct use of Psycopg and PostgreSQL. Keep those
dependencies maintained and review any new query construction for unsafe
interpolation.

### Cross-site scripting (XSS)

The APIs return data as JSON and do not render user-provided values
into HTML. In the Vue frontend, render user-provided text through normal Vue
interpolation or text bindings, which escape HTML by default. Do not pass
untrusted content to `v-html` (or otherwise insert it as raw HTML) unless it
has first been sanitized for the intended HTML context.

## CI/CD

A push to `main` that touches `<service>/**` runs that service's workflow:

1. `ci`: type check (`ty`), lint and format check (`ruff`).
2. `deploy` (main only): build the image, push it to `ghcr.io/dynamic-web-system/<service>:<commit SHA>`,
   then commit the new tag into `apps/<service>/values.yaml` of the `gitops` repository.
   Argo CD notices the commit and rolls the service out.
