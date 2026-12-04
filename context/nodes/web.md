---
id: web
type: app
status: in-progress
phase: 4
code: web/
depends_on: [anchor, archive, press]
feeds: []
decisions: [0026, 0027, 0028, 0030, 0031, 0032]
---

# web

Next.js app: the Press feed, the Player, and the Archive dashboard.

## Contract

- Player (task 4.3): `/briefings/[id]/listen[?line=<line_id>]`. Play opens the Anchor WebSocket
  `/anchor/briefings/{id}/live` from the browser (decision 0017), schedules the PCM16 chunks with Web Audio,
  highlights the sentence being heard (audio-clock mapping in `lib/player.ts`), pauses/resumes over the socket,
  greys lines that never aired (held back by the Standards Desk), and a click opens that line's claim trace.
  Linked from the briefing page and from cleared/aired briefings in the list.
- Push-to-talk (task 5.1): "Hold to ask" pauses the Anchor, captures the mic (AudioWorklet
  `public/mic-worklet.js`, `lib/mic.ts` downsamples to 16 kHz PCM16), sends `mic_start` / chunks / `mic_end`, and
  shows live interim words and the classified question (intent badge, story). Resume continues the briefing.
  A question the Standards Desk blocked shows "not taken: <category>" with the reason (task 5.2).
  Answers (task 5.3): the card shows "Checking sources...", then the answer lines, highlighted while spoken;
  playback resumes by itself. The briefing page labels answer lines "Answer to: <question>".
- `NEWSROOM_PUBLIC_API_URL`: the API as the browser reaches it (WebSocket base); defaults to `NEWSROOM_API_URL`.
- Press feed (task 8.2): `/` full-screen vertical pager of `/press/stories` (wheel, arrow/PageUp/PageDown/j/k/space
  keys, touch swipe, prev/next buttons; next page prefetched 3 cards before the end). Card: feed thumbnail credited
  to its outlet or a stable gradient, outlets + time ago, headline, crawler summary labelled "not yet fact-checked",
  up to 3 source links, "Watch broadcast" (links to the telecast; "Fact-checked broadcast ready" when one is). Loading skeleton, offline state with retry, empty
  state. Category bar (task 9.5, decision 0030): `CategoryBar` chips (All + name and count) under the header when
  `barCategories()` finds 2+ categories with stories; the choice is `?category=` (`activeCategory()`, `categoryHref()`
  in `features/feed/categories.ts`; unknown names read as All), part of the feed's query key, and resets the pager to
  the first story; cards show their category tag. Code in `src/` (`api/client.ts` typed fetch via `/api`, `api/press.ts` TanStack infinite query,
  `features/feed/`). Route groups: `app/(press)` (no header, `data-press` reset) and `app/(archive)`.
- Telecast player (task 8.3): `/watch/[storyId]` starts or reuses the story's telecast (`useTelecast`: one
  deduplicated POST query, then polls every 2 s), shows the real steps ("Going to air"), then plays it. `src/broadcast/script.ts`
  `buildBroadcastScript()` is the single timeline (bumper 2.5 s, intro, body = audio, b-roll on a caption boundary
  near 40%, outro 5 s; captions, lower thirds, BREAKING if newest source < 3 h and 3+ outlets);
  `src/broadcast/clock.ts` `ShowClock` is the only clock (audio element is master during speech, wall clock
  otherwise and for captions-only; media time is offset by `audio_lead_ms` for MP3, task 9.4). Controls: play/pause, replay, seek bar, prev/next story, mute, captions (on by
  default), speed 0.75-1.5, exit; keys space/k, m, c, r, arrows, n/p, Esc.
  Studio (task 8.4, decision 0028): `StudioScene` (skyline, light sweep, desk) and `Anchor` (original layered SVG).
  `poseAt()` (blinks, breathing, tilts, papers, nod, brows) and `mouthAt()` (letter visemes from word timings;
  `useAmplitude` scales them only for estimated words) are pure functions of show time; captions highlight the
  current word. Reduced motion: still pose, mouth and captions only. No GSAP.
  Graphics (task 8.5, `Graphics.tsx`, `src/broadcast/graphics.ts`, all functions of show time, sized in `cqw` of the
  `@container` stage): bumper (swooshes, logo, TOP STORY / BREAKING banner wipe), lower thirds sliding in and out
  (headline at most 45% of the body, then the fact-check bar "x of y claims approved", never overlapping),
  over-the-shoulder box, B-roll Ken Burns with image credit, LIVE bug with pulsing dot and clock, ticker of the other
  feed headlines (frozen on pause), outro "Next story in N" with Play now / Cancel and auto-advance; next story's
  audio and image preloaded when its telecast is ready. Reduced motion: fades, still ticker.
  Hardening (task 8.6): portrait phones get the stage picture plus `PortraitPanel` (banner, headline, fact-check
  line, large captions, outro card, ticker; Tailwind `portrait:`/`landscape:`); compact one-row controls; story
  images fall back to the gradient on load errors; API failures read as sentences (`describeError`); audio that
  fails mid-show switches to captions-only on the wall clock; a refused autoplay shows a Play button.
  Failed telecast: reason, retry, link to the briefing in the Archive.
  Questions (task 9.6, decision 0031): `AskBar` under the stage: type and Ask, or hold the mic button (pointer or
  Space/Enter). `useTelecastQuestions` opens `/press/telecasts/{id}/questions` on the first question (base from
  `publicWsUrl()`, passed by the watch page), streams the mic like the Player, and plays the answer's audio (or holds
  unvoiced captions for reading time); `src/broadcast/questions.ts` `askReducer` is the state. The show pauses while
  a question is busy and resumes if it was playing; no auto-advance meanwhile. Answer labelled fact-checked or
  "Not confirmed", current line highlighted, "Skip answer and resume". Over the per-reader caps (task 10.2) the
  server's `caller_error` `rate_limited` message is shown and the mic closes when the state drops to idle.
- Archive dashboard (task 3.3): `/archive` briefing list (verdict counts, wall time, tokens, cost);
  `/briefings/[id]?line=<line_id>` script with per-line verdict dots, the selected line's claim trace (verdicts,
  cited source links, evidence passages, earlier verdicts), stage table, and the briefing's rejections;
  `/rejections[?only=rejected]` global rejection log linking to each sentence.
- Config: `NEWSROOM_API_URL` (default `http://localhost:8000`), read server-side only; see `web/.env.example`.

## Invariants

- Talks only to the FastAPI backend: Archive pages read through server components (`lib/api.ts` is `server-only`);
  the browser calls the API only through the same-origin `/api/*` and `/media/*` rewrites (`next.config.ts`, to
  `NEWSROOM_API_URL`) and opens the Anchor and telecast-question WebSockets.
- API types generated from OpenAPI: `scripts/export_openapi.py` writes `web/openapi.json`, `npm run gen:api`
  writes `lib/api-types.ts`. CI fails if either is stale.
- Links built from feed data go through `safeHref()` (http/https only).

## Current state

Next.js 16.4 (App Router, Cache Components, React 19.3) in `web/`. Archive: plain CSS (`app/archive.css`, imported
into Tailwind's `base` layer, no preflight). Press: Tailwind v4 utilities, Framer Motion (`MotionConfig
reducedMotion="user"`), TanStack Query, Oswald/Inter via `next/font`. Tests are Vitest (`npm test`).
Every API read awaits `connection()` inside a `<Suspense>` boundary, so pages prerender a shell and stream data at
request time; the build never calls the API. Commands: `npm run dev|build|lint|typecheck|test`
(`typecheck` runs `next typegen` first). CI job `web` runs them all.
Verified live (2026-11-19) against the dev DB: one click on a sentence of briefing `3873a08c` shows its
TechCrunch source link. Older rejections have no `line_id`, so the log shows them unlinked.
Player (task 4.3): `components/Player.tsx` (client) + pure `lib/player.ts` (PCM decode, `AudioClock`, `activeLine`,
`applyEvent`; `node --test`). Live check 2026-11-19 against Cartesia on `3873a08c` with a Node client running the
same logic: 5 lines highlighted in order, pause at 4 s and resume, 31.8 s of audio. In-browser listening was not
automated (no browser in the agent environment).

## Open questions

- (none)

## Changelog

- 2026-11-16: node created from the design doc.
- 2026-11-19..21: Archive dashboard, live Player, push-to-talk, answer card, corrections, conflicts (tasks 3.3-6.3).
- 2026-11-23: Press feed at `/` (Tailwind, Framer Motion, TanStack Query); Archive moved to `/archive`; Vitest (task 8.2).
- 2026-11-23: telecast player skeleton at `/watch/[storyId]`: timeline, ShowClock, controls, captions (task 8.3).
- 2026-11-23: studio scene, animated anchor, word-timed lip sync and captions (task 8.4).
- 2026-11-23: broadcast graphics: bumper, lower thirds, B-roll Ken Burns, LIVE bug, ticker, outro with auto-advance (task 8.5).
- 2026-11-23: phone portrait layout, error states, reduced-motion pass, hook tests, README run guide (task 8.6).
- 2026-11-23: telecast start is a deduplicated query, not a mutation (no double POST in dev; task 9.3).
- 2026-11-23: MP3 telecasts: the clock skips the encoder delay (`audioLead`) (task 9.4).
- 2026-11-26: category bar, `?category=` filter, category tag on cards (task 9.5).
- 2026-11-27: ask bar on the telecast player: typed and push-to-talk questions, voiced answers (task 9.6).
- 2026-12-03: rate-limited questions show the server's retry message; the mic closes on any drop to idle (task 10.2).
