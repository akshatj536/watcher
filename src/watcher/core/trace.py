import json
from dataclasses import asdict
from datetime import UTC, datetime


def log_verdict(item, verdict, watch_name: str):
    row = {
        "ts": datetime.now(UTC).isoformat(),
        "watch": watch_name,
        "item_id": item.id,
        "source": item.source,
        "title": item.title,
        # url and body are logged raw, untruncated: Item.render() is a pure
        # function of (title, url, body), so the exact text the judge saw can
        # always be reconstructed from these fields.
        "url": item.url,
        "body": item.body,
        **asdict(verdict),
    }
    path = f"traces/{datetime.now(UTC):%Y-%m-%d}.jsonl"
    with open(path, "a") as f:
        f.write(json.dumps(row) + "\n")
