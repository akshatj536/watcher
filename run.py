from pathlib import Path

import yaml
from dotenv import load_dotenv

load_dotenv()

from watcher.core.judge import judge
from watcher.core.store import Store
from watcher.core.trace import log_verdict
from watcher.sources.rss import RssSource


def main():
    with open("config/sources.yaml") as f:
        config = yaml.safe_load(f)
    store = Store()

    for w in config["watches"]:
        source = RssSource(w["name"], w["url"])
        criteria = Path(w["criteria"]).read_text()
        cursor = store.get_cursor(w["name"])
        items, new_cursor = source.fetch_since(cursor)

        for item in items:
            if store.is_seen(w["name"], item.id):
                continue
            verdict = judge(item.render(), criteria)
            log_verdict(item, verdict, w["name"])
            store.mark_seen(w["name"], item.id)
            if verdict.relevant:
                print(f"[{w['name']}] {item.title}\n  -> {verdict.reason}\n  {item.url}\n")

        store.set_cursor(w["name"], new_cursor)


if __name__ == "__main__":
    main()
