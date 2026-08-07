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
| Mail | http://localhost:8025 |
| Dependency check | http://localhost:3000/status |

Create an account and you get an organisation. Invite people from the
organisation page, either by email or with a code you read out. Invite emails
land in mailpit.

To skip ahead to a populated one:

```
just seed
```

That loads Riverbank Studio with five people and two workspaces. Everybody
signs in with `riverbank-demo-42`.

| | |
|---|---|
| `nadia@riverbank.test` | owner |
| `felix@riverbank.test` | admin |
| `ines@riverbank.test` | member |
| `kwame@riverbank.test` | member |
| `sofia@riverbank.test` | guest |

Sign in as two of them in different browsers to see the roles differ. `just
seed --reset` rebuilds it.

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
    identity/  users, organisations, membership, invites
      models      tables and their invariants
      ops         everything that writes, each one transactional
      queries     everything that reads
      emails      what gets sent, queued for after the commit
  api/         Ninja routers and schemas
  realtime/    Channels consumers
web/
  app/         routes, and the server actions next to them
  components/
    ui/        shadcn primitives
    form/      composites built from them
  lib/         session, server side fetching, shared types
```

Views never touch the ORM. A route validates its input, calls one function in
`ops` or `queries`, and serialises what comes back.

## How the pieces connect

HTTP goes through a Next rewrite, so the browser only ever talks to one origin
and the session cookie travels without any CORS setup. The WebSocket connects
straight to Django on port 8000; cookies ignore the port, so the same session
cookie is sent on the handshake.

Email goes out over plain SMTP in every environment. Locally that points at
mailpit; in production at a provider such as Resend, whose SMTP endpoint takes
the API key as the password. No code branches on which one it is.

Sends are queued with `transaction.on_commit`, so a message is never sent for a
row that later rolls back. There is no worker process; at this volume the send
happens in the request thread once the transaction closes. A busier deployment
would move it onto a queue.

## Decisions worth knowing

| | |
|---|---|
| Ninja rather than DRF | Pydantic schemas, and the OpenAPI document is generated from the same types the handlers use |
| Channels rather than a hosted realtime service | one ASGI process serves both HTTP and sockets |
| UUIDv7 primary keys | time ordered, so rows written together sit together in the index and keyset pagination works by sorting on the id |
| Session cookies rather than JWT | the socket handshake reuses the same session, so there is one auth path instead of two |
| No `django.contrib.admin` | the app is the interface, and roles live on membership rather than on the user |
| Tasks point at `OrgMember`, not `User` | removing somebody from an organisation leaves their history intact, and one person can hold different roles in different organisations |
| One kind of invite | a code is a code whether you read it out or email it. Giving an address only changes the delivery and narrows it to a single use |
| Invite codes stored in the clear | the point is that you can say one out loud. What limits the damage is expiry, a use count and revocation, not secrecy |
| A non member gets 404, not 403 | 403 would confirm that an organisation exists to somebody outside it |
| An invite with an address is for that address | a code read out to a room stays open to whoever hears it, but one sent to a person belongs to them |
| Legal moves between states are rows | which moves a workflow allows is data a team edits, not conditions in the code. Backlog to Done is missing on purpose |
| An archived workspace keeps its key | `ENG-142` has to keep meaning one task forever, which it would not if `ENG` could be handed to a new workspace |
| A typed key clashes, a derived key shifts | getting your own key wrong is worth an error. Two workspaces both called Engineering is not |
