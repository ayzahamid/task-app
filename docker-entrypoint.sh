#!/usr/bin/env bash
#
# Three processes, one container, and no supervisor worth the weight of one.
# The rule that matters is that the container dies when any of them does: a half
# running app that still answers on its port is worse than a restart, because
# nothing notices it.

set -uo pipefail

declare -A name

# Caddy first, before anything slow. The host watches for something listening on
# $PORT and calls the deploy failed if it waits too long, and migrations on a
# cold database take longer than you would think.
caddy run --config /etc/caddy/Caddyfile --adapter caddyfile &
name[$!]=caddy
caddy_pid=$!

stop() {
	trap - TERM INT
	kill -TERM "${!name[@]}" 2>/dev/null || true
}
trap stop TERM INT

if ! python manage.py migrate --noinput; then
	echo "migrations failed, nothing else is worth starting"
	stop
	exit 1
fi

# Loopback only. Caddy is the sole way in, which is what makes it safe for
# Django to believe the forwarded headers Caddy writes.
uvicorn core.asgi:application --host 127.0.0.1 --port 8000 --workers 1 &
name[$!]=api
api_pid=$!

HOSTNAME=127.0.0.1 PORT=3000 node /app/web/server.js &
name[$!]=web
web_pid=$!

# Behind the servers rather than in front of them, and with email turned off for
# the duration. Seeding invites five people, and a host that blocks outbound
# SMTP does not refuse the connection, it drops it: five sends, ten seconds each
# of nothing happening, while the port everybody is waiting on stays shut.
if [ "${SEED_DEMO:-false}" = "true" ]; then
	(
		EMAIL_BACKEND=django.core.mail.backends.dummy.EmailBackend \
			python manage.py seed_demo || echo "seed skipped"
	) &
fi

# Only the three that matter. Without naming them this would also return when
# the seed finishes, and a successful seed would take the container down.
wait -n -p dead "$caddy_pid" "$api_pid" "$web_pid"
code=$?

echo "${name[${dead:-0}]:-a process} exited with ${code}, stopping the rest"
stop
wait
exit "${code}"
