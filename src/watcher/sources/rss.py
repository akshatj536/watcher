from datetime import UTC, datetime

import feedparser

from watcher.core.item import Item


class RssSource:
    def __init__(self, name: str, url: str):
        self.name = name
        self.url = url

    def fetch_since(self, cursor: str | None) -> tuple[list[Item], str]:
        feed = feedparser.parse(self.url)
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

        new_cursor = (latest or datetime.now(UTC)).isoformat()
        return items, new_cursor
