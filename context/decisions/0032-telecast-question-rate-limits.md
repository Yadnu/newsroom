---
id: "0032"
title: Telecast questions are capped per reader by client address, in the API process
status: accepted
date: 2026-12-03
nodes: [press, web]
---

# 0032: Telecast questions are capped per reader by client address, in the API process

## Context

Task 10.2. Each telecast question costs an STT stream or a classify call, an answer loop (sources, Writer,
Editor judge) and a few seconds of TTS. Decision 0031 only allowed one question at a time per socket, so a
reader could ask back to back forever, or open more sockets. There are no reader accounts.

## Decision

- `app/press/limits.py` `QuestionLimiter`: two sliding windows, counted when a question is taken (typed text
  sent, or the mic opened). `press_questions_per_minute` (4) per reader across telecasts, and
  `press_questions_per_telecast` (12) per reader per telecast within 24 h. 0 turns either off.
- A reader is the WebSocket's client address (`ws.client.host`), not the socket, so reconnecting does not reset
  the caps. Behind a reverse proxy, run uvicorn with `--proxy-headers` from that proxy only; `X-Forwarded-For` is
  never read directly (a reader could forge it).
- Over a cap, the server sends `caller_error{code: "rate_limited", retry_after_s, message}` and the question is not
  heard (no STT, no classify). Questions `CallIn` refuses anyway (busy, empty text) are not counted. The browser
  shows the message and closes its mic.
- Counts live in memory in the API process; idle readers are swept every 256 takes.

## Alternatives considered

- Redis counters: shared across API processes and restarts, but one more network hop per question and a new
  failure path (what to do when Redis is down); the API runs as one process today.
- Per-socket caps: reset by reconnecting.
- A per-IP cap only on answers (after classify): the STT and classify calls would still be unbounded.

## Consequences

Readers behind one NAT share a budget. With several API processes each keeps its own counts, so the effective cap
multiplies; move the counters to Redis if the API is scaled out. A restart clears all counts.
