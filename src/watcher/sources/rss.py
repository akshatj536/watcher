from datetime import UTC, datetime

import feedparser

from watcher.core.item import Item


class FeedError(RuntimeError):
    """A feed could not be fetched or parsed.

    Raised rather than returning an empty list so the caller can tell "this
    feed genuinely has nothing new" apart from "this fetch failed." The
    difference matters: advancing a cursor on a failed fetch moves the
    watermark past items that were never seen, skipping them permanently.
    """


class RssSource:
    def __init__(self, name: str, url: str):
        self.name = name
        self.url = url

    def fetch_since(self, cursor: str | None) -> tuple[list[Item], str]:
        feed = feedparser.parse(self.url)

        status = getattr(feed, "status", None)
        if status is not None and status >= 400:
            raise FeedError(f"HTTP {status}")
        if not feed.entries and feed.bozo:
            raise FeedError(f"unparseable feed: {feed.bozo_exception}")

        cutoff = datetime.fromisoformat(cursor) if cursor else None
        items, latest = [], cutoff

        for e in feed.entries:
            ts_struct = e.get("published_parsed") or e.get("updated_parsed")
            if ts_struct is None:
                continue
            ts = datetime(*ts_struct[:6], tzinfo=UTC)
            if cutoff and ts <= cutoff:
                continue
            items.append(Item(
                id=e.get("id", e.link),
                source=self.name,
                title=e.title,
                body=e.get("summary", ""),
                url=e.link,
                created_at=ts,
                meta={},
            ))
            latest = max(latest, ts) if latest else ts

        # Oldest first, so a run that stops early (see run.py's per-run cap)
        # leaves a clean watermark behind it instead of a hole.
        items.sort(key=lambda i: i.created_at)

        new_cursor = (latest or cutoff or datetime.now(UTC)).isoformat()
        return items, new_cursor
