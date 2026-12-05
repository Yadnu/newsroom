---
id: "0033"
title: Worker survives dropped Redis connections
status: accepted
date: 2026-12-04
nodes: [reporter]
---

# 0033: Worker survives dropped Redis connections

## Context
Upstash closes idle connections. ARQ's poll loop then got `redis.exceptions.ConnectionError` ("The specified
network name is no longer available") and the worker process exited, stopping ingest, rechecks and telecast
jobs until someone restarted it (seen live on 2026-12-04). ARQ's `RedisSettings` passes redis-py's `retry`,
`retry_on_error` and `retry_on_timeout` through, but not `health_check_interval` or keepalive options.

## Decision
Two layers. The worker's client (`app/worker.py` `worker_redis_settings`) retries a failed command after
reconnecting: redis-py `Retry(ExponentialBackoff(cap=8, base=0.25), 5)` on `ConnectionError`/`TimeoutError`
(waits 0.5 to 8 s, about 15 s in all), and at startup waits up to about a minute for Redis (`conn_retries` 30,
2 s apart). Outages longer than that end the process, and a supervisor restarts it: the compose `worker` service
(`profiles: [worker]`, `restart: unless-stopped`, same `.env` as the API, host `var/` mounted). The API's pool
(`app/press/queue.py`) keeps no retries, so a dead Redis still falls back to in-process telecasts at once.

## Alternatives considered
- `health_check_interval` (PING before reusing an idle connection): ARQ 0.28 does not pass it to redis-py, and
  the retry covers the same drop after the fact.
- Retrying forever in-process: hides a long outage; a restart with a fresh pool is simpler to reason about and
  shows in `docker ps` as a restart count.
- A shell restart loop around `uv run arq`: works on one machine only, not in the repo.

## Consequences
A command repeated after a reconnect can run twice; the worker's Redis commands are polls, health keys and
ARQ's job bookkeeping, which tolerate that. Running the worker on the host (`uv run arq ...`) gets the retry
but no supervisor. Inside the container `localhost` URLs are rewritten to `host.docker.internal`
(`docker/worker-entrypoint.sh`); hosted URLs pass through.
