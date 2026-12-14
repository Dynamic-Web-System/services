# Notification service

## Documentation

### Overview

Sends an e-mail to the borrower and to the owner when a booking is created,
and deletes the stored notifications of a user when the user is deleted.

Each e-mail gives the e-mail address of the other person (also as `Reply-To`),
so the borrower and the owner can arrange the hand-over. Only the e-mail is
shared, and only between the two people of a booking.

The service has no public API. It only listens to RabbitMQ and exposes
`/healthz` for Kubernetes.

### Events

The service consumes two durable RabbitMQ queues. Producers publish persistent
JSON messages to the default exchange, with the queue name as routing key.

`booking.created`, published by booking-service:

```json
{
  "event": "booking.created",
  "booking_id": 42,
  "resource_id": 7,
  "resource_name": "TI-83 calculator",
  "start": "2026-12-15T09:00:00Z",
  "end": "2026-12-20T18:00:00Z",
  "borrower_id": "<Keycloak user ID>",
  "owner_id": "<Keycloak user ID>"
}
```

The e-mail addresses are read from Keycloak, so the event only carries user
IDs.

`user.deleted`, published by user-service:

```json
{
  "event": "user.deleted",
  "user_id": "<Keycloak user ID>"
}
```

The full contract of all the services' events is in
[`../asyncapi.yaml`](../asyncapi.yaml) (AsyncAPI 3.1). It can be viewed in
<https://studio.asyncapi.com>.

If a message is invalid, it is dropped. If the database or Keycloak is down,
it is put back in the queue. If the mail server is down, the notification is
saved as `failed`.

### Configuration

| Variable | Description |
|---|---|
| `DATABASE_URL` | PostgreSQL connection (Secret) |
| `DB_SCHEMA` | Schema of the service, `notifications` |
| `RABBITMQ_URL` | RabbitMQ connection (Secret) |
| `KEYCLOAK_URL`, `KEYCLOAK_REALM` | Keycloak server and realm |
| `KEYCLOAK_ADMIN_CLIENT_ID`, `KEYCLOAK_ADMIN_CLIENT_SECRET` | Client with the `view-users` role (Secret) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM` | Mail server and sender |

## Install dependencies

```bash
uv sync --dev
```

## Run the project

```bash
uv run fastapi dev
```

## Run the tests

```bash
uv run pytest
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
