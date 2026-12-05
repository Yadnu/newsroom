#!/bin/sh
# Inside the container "localhost" is the container itself. URLs written for the host (the
# .env.example defaults) are pointed at host.docker.internal, where compose publishes Postgres and
# Redis. Hosted URLs (Neon, Upstash) pass through unchanged (task 10.3).
set -eu
to_host() { printf '%s' "$1" | sed -E 's#@(localhost|127\.0\.0\.1)([:/]|$)#@host.docker.internal\2#; s#^([a-z+]+://)(localhost|127\.0\.0\.1)([:/]|$)#\1host.docker.internal\3#'; }
[ -n "${NEWSROOM_DATABASE_URL:-}" ] && NEWSROOM_DATABASE_URL=$(to_host "$NEWSROOM_DATABASE_URL") && export NEWSROOM_DATABASE_URL
[ -n "${NEWSROOM_REDIS_URL:-}" ] && NEWSROOM_REDIS_URL=$(to_host "$NEWSROOM_REDIS_URL") && export NEWSROOM_REDIS_URL
exec "$@"
