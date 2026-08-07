# Task app

A team task tracker where work nests. A task can contain other tasks, and a task
can wait on other tasks. Progress rolls up from children to parents, and the
database refuses to let a parent close while anything inside it is still open.

Django and Postgres behind a Next.js frontend, with live updates over a
WebSocket held open by Django itself.

## Running it

You need Docker and [just](https://github.com/casey/just).

```
just up
```

| | |
|---|---|
| App | http://localhost:3000 |
| API reference | http://localhost:8000/api/docs |

The first page confirms Postgres, Redis, the HTTP API and the socket are all
reachable. Nothing else is built yet.

```
just logs api     tail one service
just test         backend suite
just lint         ruff, eslint, tsc
just psql         a shell on the database
just reset        stop everything and drop the data
```

`just` on its own lists the rest.

## Layout

```
server/
  core/        settings, urls, the ASGI entry point
  kernel/      base model, id generation, the error types the API maps to status codes
  domains/     one package per area of the model
    identity/  users, and later organisations and membership
  api/         Ninja routers
  realtime/    Channels consumers
web/
  app/         routes
  components/  UI
  lib/         helpers
```

## How the pieces connect

HTTP goes through a Next rewrite, so the browser only ever talks to one origin
and the session cookie travels without any CORS setup. The WebSocket connects
straight to Django on port 8000; cookies ignore the port, so the same session
cookie is sent on the handshake.

There is no background worker and no mail server. The app does not send email,
so neither is needed.

## Decisions worth knowing

| | |
|---|---|
| Ninja rather than DRF | Pydantic schemas, and the OpenAPI document is generated from the same types the handlers use |
| Channels rather than a hosted realtime service | one ASGI process serves both HTTP and sockets |
| UUIDv7 primary keys | time ordered, so rows written together sit together in the index and keyset pagination works by sorting on the id |
| Session cookies rather than JWT | the socket handshake reuses the same session, so there is one auth path instead of two |
| No `django.contrib.admin` | the app is the interface, and roles live on membership rather than on the user |
