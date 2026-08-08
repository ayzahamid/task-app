# Task app

A task tracker for a team, where a task can hold other tasks inside it.

Finish the small things and the big thing they belong to fills up on its own.
Try to tick off the big thing while something inside it is still open and the
database itself says no.

Django and Postgres on one side, Next.js on the other, and an open socket
between them so everybody's screen keeps up without anyone pressing refresh.

---

## Have a look in two minutes

You need Docker and [just](https://github.com/casey/just).

```
just up
just seed
```

Open http://localhost:3000 and sign in as **ben@acme.test** with the password
**password_123**.

You land on Acme, a made up company with three workspaces and fifty tasks
already in them, nested three levels deep.

Four things worth doing while you are in there:

1. **Click any task.** A panel slides in. Everything in it saves as you type,
   there is no save button, and the description is markdown.
2. **Open a second browser** and sign in as `sam@acme.test`. Change something in
   one window and watch the other one move.
3. **Write a comment and type `@`.** Pick a name. They get an email, which lands
   in http://localhost:8025.
4. **Try to finish "Move billing onto the new provider"** while the work inside
   it is unfinished. It will tell you exactly what is in the way.

Everyone in the demo shares that password:

| | |
|---|---|
| `ben@acme.test` | owner, can do everything |
| `kate@acme.test` | admin, runs the workspaces |
| `sam@acme.test` | member, does the work |
| `anna@acme.test` | member |
| `joe@acme.test` | guest, can read and comment but not change anything |

`just seed --reset` puts it all back. `just` on its own lists every other
command.

---

## The one idea everything else hangs off

A task can contain other tasks. That single decision is where most of this app
comes from.

```
Move billing onto the new provider        in progress
├── Work out what the old provider stores       done
├── Write the migration script                  in progress
│   ├── Handle part paid invoices                     done
│   └── Handle refunds before the switch              in progress
└── Switch the live keys over                   blocked
```

Once work nests, one rule matters more than any other:

> **A parent cannot be finished while anything inside it is still open.**

For the database to be able to check it, a parent has to know how much unfinished
work is under it without going and counting every time. So each task keeps two
running totals how many things are inside it, and how many are still open.

That sounds simple and has one sharp edge. If two people finish two subtasks at
the exact same moment, both can count before either has saved, both see one
sibling left, and both write "1". The parent is then stuck: nothing is open, but
its counter says one is, so it can never be closed again. The fix is to lock the
parent row before counting it. There is a test that runs that exact race with
two real threads, and it fails without the lock.

---

## What happens when you change something

Most changes follow the same path:

1. The browser sends the change through a Next.js server action.
2. The API authenticates the user and checks organisation/workspace access.
3. The domain layer validates the operation and performs the update in a transaction.
4. PostgreSQL enforces the final data constraints.
5. A small realtime event tells other connected clients that something changed.
6. Other browsers refresh the affected data.

The realtime event contains only the fact that something changed, not the full task. This keeps the database as the single source of truth and ensures every client reads data through the same path.

---

## Keeping every screen in step

Each workspace has a realtime connection.

When something changes, the server broadcasts a small event such as:

```json
{ "type": "changed", "scope": "tasks", "task": "ENG-5", "actor": "..." }
```

Clients receiving the event refresh their data from the server rather than receiving a second copy of the task.

This keeps the UI consistent with the database and also means permission checks are applied again when the data is refreshed.

The client also avoids unnecessary updates:

* Your own changes are not sent back to you.
* Multiple quick changes are grouped into one refresh.
* Dropped connections retry and catch up automatically.

---

## Comments and mentions

Comments are attached directly to tasks and do not support nested replies.

Mentions are detected from the comment text when it is saved. A user's handle is the part before their email `@`, so a user such as `kate@acme.test` can be mentioned with `@kate`.

Only users who can access the workspace appear in the mention picker.

If a username is ambiguous, it does not resolve to anyone rather than guessing the recipient.

Mentioned users receive an email containing a link directly to the task.

---

## Who can do what

There are four organisation roles:

|                                          | Guest | Member | Admin | Owner |
| ---------------------------------------- | ----- | ------ | ----- | ----- |
| Read tasks, comment, get mentioned       | Yes   | Yes    | Yes   | Yes   |
| Create, edit, assign, move, delete tasks |       | Yes    | Yes   | Yes   |
| Manage workspaces, workflow and invites  |       |        | Yes   | Yes   |
| Rename organisation and appoint owner    |       |        |       | Yes   |

Roles belong to the organisation membership, not the user. This means the same person can have different roles in different organisations.

Users can also be restricted to specific workspaces. They cannot access, modify, or be mentioned in workspaces they do not have access to.

---

## Columns and workflow

Each workspace defines its own workflow columns and allowed transitions.

For example:

```text
Backlog ──▶ In progress ──▶ Done
               ▲   │
               │   ▼
             Blocked
```

Allowed transitions are stored as data rather than hard-coded logic.

If a transition does not exist, the move is rejected.

The column name and its meaning are separate, so a team can rename `Done` to `Shipped` without changing the underlying behavior.

---

## Pages and filtering

Task lists are paginated by top-level task.

A page contains complete task branches, including all of their children. This keeps nested tasks together instead of splitting a branch across pages.

Search and filtering happen on the server because the browser only holds one page at a time.

Filters are stored in the URL, making filtered views shareable and allowing the server to reproduce the same result.

Comments are loaded newest first.

---

## The data

The application currently uses twelve main tables:

```text
users
organizations
org_members
invite_codes
password_reset_tokens

workspaces
workflow_states
workflow_transitions
workspace_access

tasks
comments
mentions
```

`org_members` connects users to organisations and stores their role. Other records reference the membership rather than directly referencing the user.

The database also enforces important rules such as:

* A completed task cannot contain unfinished work.
* Completion status and completion time must agree.
* Due dates cannot be before start dates.
* A user can only have one membership per organisation.
* Task keys and tree positions are unique within a workspace.
* A task cannot be its own parent.
* Nesting is limited to five levels.

IDs use UUIDv7 so newly created records remain naturally ordered by time.

---

## How the code is laid out

```text
server/
  core/       settings, urls, ASGI entry point
  shared/     base model, IDs, errors, rate limiting
  domains/    business logic
    identity/     users, organisations, invites, password reset
    workspaces/   workspaces, columns, transitions, access
    tasks/        task tree, counters, completion rules
    comments/     comments and mentions
  api/        HTTP routes
  realtime/   WebSocket handling

web/
  app/        pages and server actions
  components/
  lib/        sessions, API fetching, realtime, shared types
```

Each domain follows the same structure:

* **models** — database models and constraints
* **operations** — write operations and transactions
* **queries** — read operations
* **emails** — email generation and delivery

API routes do not access the database directly. They validate input, call the relevant domain operation, and return the result.

---

## What the tests cover

Current test coverage:

* **394 backend tests**
* **32 frontend tests**

Run them with:

```text
just test
just test-web
just lint
```

Tests run against real PostgreSQL and Redis in CI.

Important scenarios include:

* Concurrent completion of sibling tasks.
* Guest access to read and write endpoints.
* Save-as-you-go task updates.
* Realtime update handling.
* Pagination of nested task branches.
* Server-side search across all tasks, not just the current page.

There is also a CI check to ensure model changes include migrations.

---

## Putting it live

The application runs as a single service on Render.

The service contains:

```text
Render
  │
Caddy
  ├── /ws/*  → Django
  ├── /api/* → Django
  └── /*     → Next.js
```

Django and Next.js run internally on the same container, while Caddy is the only publicly exposed process.

Keeping them together allows the browser to use the same session cookie for both normal requests and WebSocket connections.

Deployment happens automatically when changes are pushed to `main`.

`/api/health` is used as the health check.

---
