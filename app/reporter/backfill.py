"""Backfill ``sources.category`` for rows stored before task 9.5 (task 10.4).

Ingest only sets a category on sources still in a feed. Older rows keep NULL, so their stories
show under All only. An outlet whose configured feeds all name one category tells us that
category for every one of its sources. Outlets with feeds in two categories (Ars Technica: Tech
and AI) are left alone, because the row no longer says which feed it came from.
"""

from collections.abc import Sequence

from sqlalchemy import bindparam, text
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.types import Text

from app.archive import span
from app.config import FeedConfig, get_settings
from app.db.session import get_engine
from app.log import get_logger

log = get_logger(__name__)

_BACKFILL = text(
    "UPDATE sources AS s SET category = m.category"
    " FROM unnest(:outlets, :categories) AS m(outlet, category)"
    " WHERE s.outlet = m.outlet AND s.category IS NULL"
    " RETURNING s.id"
).bindparams(
    bindparam("outlets", type_=ARRAY(Text)),
    bindparam("categories", type_=ARRAY(Text)),
)


def single_category_outlets(feeds: Sequence[FeedConfig]) -> dict[str, str]:
    """Outlet -> category, for outlets whose feeds all name the same category."""
    seen: dict[str, set[str]] = {}
    for f in feeds:
        seen.setdefault(f.outlet, set()).add(f.category)
    return {outlet: cats.pop() for outlet, cats in seen.items() if len(cats) == 1}


async def backfill_categories(feeds: Sequence[FeedConfig] | None = None) -> int:
    """Set NULL categories from the outlet's single feed category. Idempotent; returns rows set."""
    feeds = list(get_settings().reporter_feeds if feeds is None else feeds)
    mapping = single_category_outlets(feeds)
    with span("reporter", "backfill_categories", outlets=len(mapping)) as s:
        updated = 0
        if mapping:
            async with get_engine().begin() as conn:
                result = await conn.execute(
                    _BACKFILL,
                    {"outlets": list(mapping), "categories": list(mapping.values())},
                )
                updated = len(result.all())
        s.set(updated=updated)
    if updated:
        log.info("reporter.categories_backfilled", updated=updated)
    return updated
