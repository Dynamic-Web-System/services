# Services

Code of the four booking-platform services, one folder per service:

```
user-service/  resource-service/  booking-service/  notification-service/
.github/workflows/   one workflow per service
prek.toml            shared pre-commit configuration
```

Each service is a FastAPI application (port 8000) with its own `Dockerfile`, `pyproject.toml` and `uv.lock`.
Every service exposes `GET /healthz`, used by the Kubernetes probes.

## CI/CD

A push to `main` that touches `<service>/**` runs that service's workflow:

1. `ci`: type check (`ty`), lint and format check (`ruff`).
2. `deploy` (main only): build the image, push it to `ghcr.io/dynamic-web-system/<service>:<commit SHA>`,
   then commit the new tag into `apps/<service>/values.yaml` of the `gitops` repository.
   Argo CD notices the commit and rolls the service out.