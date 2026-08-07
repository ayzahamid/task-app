# One image holding the whole app, because the browser has to reach the pages
# and the socket on the same origin or the session cookie does not travel to
# both. Caddy fronts them, Next serves the pages, Django serves /api and /ws.

# The two binaries the runtime borrows, taken as named stages rather than with a
# bare `COPY --from=someimage`. A FROM resolves to the platform being built for;
# the inline form resolves against the machine doing the building, which is the
# same thing right up until it is not. Copy an arm binary into an amd image and
# it still copies, the image still builds, and the container exits 126 on boot.
FROM node:22-slim AS nodebin
FROM caddy:2 AS caddybin

# ---------------------------------------------------------------- web build --
FROM node:22-slim AS web

WORKDIR /web

# Dependencies resolve from the lockfile alone, so this layer only rebuilds
# when the lockfile changes rather than on every source edit.
COPY web/package.json web/package-lock.json ./
RUN npm ci

COPY web/ ./
ENV NEXT_TELEMETRY_DISABLED=1
RUN npm run build

# ------------------------------------------------------------------ runtime --
FROM python:3.13-slim AS runtime

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    NEXT_TELEMETRY_DISABLED=1 \
    NODE_ENV=production

# The standalone build runs on the node binary alone: no npm, no package
# manager, nothing to resolve at boot. Node links against the same glibc this
# image already has, so the one file is the whole runtime.
COPY --from=nodebin /usr/local/bin/node /usr/local/bin/node
COPY --from=caddybin /usr/bin/caddy /tmp/caddy

# The published caddy binary carries cap_net_bind_service so it can take port 80
# without being root. A host that starts containers with no-new-privileges will
# not exec a file carrying capabilities at all: it fails with "Operation not
# permitted" and the shell reports 126. Nothing here wants the capability, since
# Caddy binds whatever high port the platform hands it. Reading the bytes into a
# new file is what leaves the attribute behind; cp and install would carry it.
RUN cat /tmp/caddy > /usr/local/bin/caddy \
    && chmod 0755 /usr/local/bin/caddy \
    && rm /tmp/caddy

# Both of these check something the deploy would otherwise discover for us.
# Running them proves the binaries suit this architecture; the attribute check
# proves the strip above worked, which running them here cannot show, because a
# build has privileges the deployed container does not.
RUN node --version \
    && caddy version \
    && python -c "import os, sys; left = os.listxattr('/usr/local/bin/caddy'); \
sys.exit(f'caddy still carries {left}') if left else print('caddy: no xattrs')"

WORKDIR /app

# Wheels for everything here, so no compiler has to survive into the image.
COPY server/pyproject.toml ./
RUN pip install --no-cache-dir "."

COPY server/ ./

# .next/standalone carries its own server.js and the modules it reached.
# static and public are the two things it deliberately leaves behind.
COPY --from=web /web/.next/standalone ./web/
COPY --from=web /web/.next/static ./web/.next/static

COPY Caddyfile /etc/caddy/Caddyfile
COPY docker-entrypoint.sh /usr/local/bin/entrypoint
RUN chmod +x /usr/local/bin/entrypoint

# Render publishes one port and tells us which through PORT. Caddy is the only
# thing bound to it; Next and Django listen on loopback where nothing else can
# reach them, which is what makes trusting Caddy's forwarded headers safe.
ENV PORT=10000
EXPOSE 10000

CMD ["entrypoint"]
