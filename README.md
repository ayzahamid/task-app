# Task app

A team task tracker where work nests. A task can contain other tasks, progress
rolls up from children to parents, and the database refuses to let a parent
close while anything inside it is still open.

Django and Postgres behind a Next.js frontend, with live updates over a
WebSocket held open by Django itself.

## Scope

The brief asked for a simple task tracker. I read it as an invitation to show
how I build, so this is the foundation version: multi tenant, with real
permissions, and the completion rule enforced by the database rather than by
whichever code path happens to write.

What I left out on purpose, and would want before this carried real load:

- **Pagination.** Every list endpoint returns everything. Fine at these sizes,
  wrong past a few thousand tasks.
- **Optimistic locking.** Tasks carry a `version` that nothing checks yet. Two
  people editing one task, last write wins.
- **Task dependencies.** Work nests, but nothing waits on anything.
- **A job queue.** Email sends in the request thread after the commit.

Each of those is marked with a TODO where it would go.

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

Create an account and you get an organisation. Invite people from the People
page, either by email or with a code you read out. Invite emails land in
mailpit.

To skip ahead to a populated one:

```
just seed
```

That loads Acme with five people and two workspaces. Everybody signs in with
`acme-demo-2026`.

| | |
|---|---|
| `ben@acme.test` | owner |
| `kate@acme.test` | admin |
| `sam@acme.test` | member |
| `anna@acme.test` | member |
| `joe@acme.test` | guest |

Sign in as `sam` and `joe` in two browsers to see the roles differ: both see the
same board, only one can change it. Leave both open and change something in one,
and the other moves without a reload.

`just seed --reset` rebuilds the demo data.

```
just logs api     tail one service
just psql         a shell on the database
just reset        stop everything and drop the data
```

`just` on its own lists the rest.

## Who can do what

Roles live on membership rather than on the user, so the same person can be an
admin in one organisation and a guest in another.

| | guest | member | admin | owner |
|---|---|---|---|---|
| Read tasks, comment, be mentioned | yes | yes | yes | yes |
| Create, edit, assign, move, delete tasks | | yes | yes | yes |
| Workspaces, workflow, invites, roles | | | yes | yes |
| Appoint or remove an owner | | | | yes |

A member marked restricted sees only the workspaces granted to them, and gets
404 rather than 403 for the rest, so the list of what else exists stays private.
They also cannot be assigned work there, or mentioned in it.

## Testing

```
just test        355 backend tests
just test-web    23 frontend tests
just lint        ruff, eslint, tsc
```

CI runs both suites against real Postgres and Redis, and checks that the
migrations still match the models.

The parts worth pointing at:

- `domains/tasks/test_concurrency.py` runs two real threads through one
  transaction each. Two people finishing two subtasks at the same instant used
  to leave the parent's counter one too high, which then failed its own check
  constraint forever after, with no way back through the app. The test is that
  bug.
- `api/test_tasks.py` asserts a guest gets 403 on every write and 200 on every
  read.
- `lib/submit-on-change.test.tsx` covers the hook behind a save as you go
  field. Both bugs it describes were real: one sent the previous value, the
  other answered somebody else's live update by writing it back out.

## Layout

```
server/
  core/        settings, urls, the ASGI entry point
  shared/      base model, id generation, errors, throttling
  domains/     one package per area of the model
    identity/  users, organisations, membership, invites
      models      tables and their invariants
      operations  everything that writes, each one transactional
      queries     everything that reads
      emails      what gets sent, queued for after the commit
    workspaces/  workspaces, workflow states, legal moves between them
    tasks/       the tree, its rollups and its completion rule
    comments/    comments and who they mention
  api/         Ninja routers and schemas
  realtime/    Channels consumers
web/
  app/         routes, and the server actions next to them
  components/
    ui/        shadcn primitives
  lib/         session, server side fetching, shared types
```

Views never touch the ORM. A route validates its input, calls one function in
`operations` or `queries`, and serialises what comes back. Permission checks sit
in `operations` rather than at the route, so a new caller cannot reach a write
without handing over somebody to check.

## How the pieces connect

HTTP goes through a Next rewrite, so the browser only ever talks to one origin
and the session cookie travels without any CORS setup. The WebSocket connects
straight to Django, because a rewrite cannot proxy an upgrade; cookies ignore
the port, so the same session cookie is sent on the handshake. Behind one domain
in production, `NEXT_PUBLIC_WS_URL` goes empty and the browser uses `/ws` on its
own origin.

Because every API request leaves from the Next server, Django sees one address
for everybody. Anything counted per caller has to read a forwarded address
instead, and only believe it from a proxy named in `TRUSTED_PROXIES`.

The socket only ever says *something changed*, never what it changed to.
Everybody watching then re-reads through the same code that drew the page, so
there is one description of a task rather than two that can drift apart.

Email goes out over plain SMTP everywhere: mailpit locally, a provider such as
Resend in production, whose SMTP endpoint takes the API key as the password.
Nothing in the code branches on which one it is. Sends are queued with
`transaction.on_commit`, so nothing is announced for a row that later rolls back.

## Decisions worth knowing

| | |
|---|---|
| Ninja rather than DRF | Pydantic schemas, and the OpenAPI document comes from the same types the handlers use |
| Session cookies rather than JWT | the socket handshake reuses the session, so there is one auth path instead of two |
| UUIDv7 primary keys | time ordered, so rows written together sit together in the index |
| Tasks point at `OrgMember`, not `User` | removing somebody from an organisation leaves their history intact |
| Legal moves between states are rows | which moves a workspace allows is data a team edits. Backlog to Done is missing on purpose |
| Mentions are resolved from the comment text | an id list sent alongside would drift from the words after an edit, and then the two disagree about who was named |
| An archived workspace keeps its key | `ENG-142` has to mean one task forever |
