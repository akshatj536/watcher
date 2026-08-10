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
        **asdict(verdict),
    }
    path = f"traces/{datetime.now(UTC):%Y-%m-%d}.jsonl"
    with open(path, "a") as f:
        f.write(json.dumps(row) + "\n")
