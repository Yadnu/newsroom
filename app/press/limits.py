"""Per-reader caps on telecast questions (task 10.2, decision 0032).

Every question costs an STT stream or a classify call, then an answer loop (sources, Writer, Editor
judge) and a few seconds of TTS. A reader is the WebSocket's client address: there are no accounts,
and keying by socket would let a reader reset the caps by reconnecting. Two sliding windows, both
counted when a question is taken (typed text sent, or the mic opened):

- ``press_questions_per_minute`` per reader across all telecasts (bursts);
- ``press_questions_per_telecast`` per reader per telecast over ``TELECAST_WINDOW_S`` (a long
  session on one story).

State lives in the API process. With several API processes each keeps its own counts, so the
effective cap is per process; one process is the deployed shape (decision 0032).
"""

import math
import time
from collections import deque
from collections.abc import Callable
from functools import lru_cache
from uuid import UUID

from app.config import get_settings

MINUTE_S = 60.0
TELECAST_WINDOW_S = 24 * 3600.0
PRUNE_EVERY = 256  # takes between sweeps of idle readers


class QuestionLimiter:
    def __init__(
        self,
        per_minute: int,
        per_telecast: int,
        *,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.per_minute = per_minute  # 0 = no cap
        self.per_telecast = per_telecast  # 0 = no cap
        self.clock = clock
        self._minute: dict[str, deque[float]] = {}
        self._telecast: dict[tuple[str, UUID], deque[float]] = {}
        self._takes = 0

    def take(self, reader: str, telecast_id: UUID) -> float | None:
        """Record a question and return None, or return the seconds until one is allowed
        (nothing recorded)."""
        now = self.clock()
        self._takes += 1
        if self._takes % PRUNE_EVERY == 0:
            self._prune(now)
        minute = _live(self._minute.setdefault(reader, deque()), now - MINUTE_S)
        session = _live(
            self._telecast.setdefault((reader, telecast_id), deque()), now - TELECAST_WINDOW_S
        )
        waits = []
        if self.per_minute and len(minute) >= self.per_minute:
            waits.append(minute[-self.per_minute] + MINUTE_S - now)
        if self.per_telecast and len(session) >= self.per_telecast:
            waits.append(session[-self.per_telecast] + TELECAST_WINDOW_S - now)
        if waits:
            return max(waits)
        minute.append(now)
        session.append(now)
        return None

    def _prune(self, now: float) -> None:
        for windows, span in ((self._minute, MINUTE_S), (self._telecast, TELECAST_WINDOW_S)):
            for key in [k for k, q in windows.items() if not _live(q, now - span)]:
                del windows[key]  # type: ignore[arg-type]


def _live(q: deque[float], since: float) -> deque[float]:
    """Drop timestamps at or before ``since``; the deque is oldest first."""
    while q and q[0] <= since:
        q.popleft()
    return q


def retry_after_s(wait: float) -> int:
    return max(1, math.ceil(wait))


@lru_cache(maxsize=1)
def question_limiter() -> QuestionLimiter:
    s = get_settings()
    return QuestionLimiter(s.press_questions_per_minute, s.press_questions_per_telecast)
