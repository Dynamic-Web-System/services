# Microservice template

## Documentation

### API

The API documentation can be found here when the server is running:

<http://localhost:8000/docs>

### Events

After a user is deleted successfully, this service publishes a persistent JSON
message to the durable RabbitMQ queue `user.deleted`:

```json
{
  "event": "user.deleted",
  "user_id": "<Keycloak user ID>"
}
```

## Install dependencies

```bash
uv sync --dev
```

## Run the project

```bash
uv run fastapi dev
```

## Install the pre-commit hook

```bash
uv run prek install
```

## Type check

```bash
uv run ty check
```

## Lint

```bash
uv run ruff check
```

## Format

```bash
uv run ruff format
```
