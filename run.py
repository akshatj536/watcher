import argparse
import logging
import os
import signal
import sys
import time
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

import yaml
from dotenv import load_dotenv

load_dotenv()

from watcher.core.judge import judge
from watcher.core.store import Store
from watcher.core.trace import log_verdict
from watcher.sources.rss import FeedError, RssSource

DEFAULT_INTERVAL_S = 900  # 15 minutes
# Groq's free tier caps at 8000 tokens/minute and an item costs ~400, so a
# per-watch batch of 15 keeps a single run comfortably under the ceiling.
# Backlogs drain across successive runs instead of in one oversized burst.
DEFAULT_MAX_ITEMS = 15
LOCK_PATH = Path("watcher.lock")

log = logging.getLogger("watcher")


@contextmanager
def single_instance():
    """Stop a slow run and the next scheduled run from overlapping."""
    if LOCK_PATH.exists():
        try:
            pid = int(LOCK_PATH.read_text().strip())
            os.kill(pid, 0)  # signal 0 only tests whether the pid is alive
        except (ValueError, ProcessLookupError):
            log.warning("clearing stale lock file")
            LOCK_PATH.unlink(missing_ok=True)
        else:
            sys.exit(f"another run is already active (pid {pid})")

    LOCK_PATH.write_text(str(os.getpid()))
    try:
        yield
    finally:
        LOCK_PATH.unlink(missing_ok=True)


def run_watch(w: dict, store: Store, max_items: int) -> tuple[int, int]:
    """Fetch, judge and record one watch. Returns (judged, relevant)."""
    name = w["name"]
    source = RssSource(name, w["url"])
    criteria = Path(w["criteria"]).read_text()

    items, new_cursor = source.fetch_since(store.get_cursor(name))
    pending = [i for i in items if not store.is_seen(name, i.id)]
    batch = pending[:max_items]
    capped = len(pending) > len(batch)

    judged = relevant = 0
    for item in batch:
        try:
            verdict = judge(item.render(), criteria)
        except Exception as e:  # noqa: BLE001 - unattended: never let one item stop a run
            # One unusable item shouldn't end the watch. It stays unmarked, so
            # the next run picks it up again.
            log.warning("%s: skipped %s (%s)", name, item.id, e)
            continue
        log_verdict(item, verdict, name)
        store.mark_seen(name, item.id)
        judged += 1
        if verdict.relevant:
            relevant += 1
            print(f"[{name}] {item.title}\n  -> {verdict.reason}\n  {item.url}\n", flush=True)

    # Only advance the cursor once a watch has fully drained. Stopping at the
    # cap and advancing anyway would move the watermark past items that were
    # never judged; leaving it alone costs one re-fetch, and the seen-table
    # skips whatever this run already handled.
    if items and not capped:
        store.set_cursor(name, new_cursor)

    if judged or capped:
        queued = f", {len(pending) - len(batch)} still queued" if capped else ""
        log.info("%s: judged %d, relevant %d%s", name, judged, relevant, queued)
    return judged, relevant


def run_once(store: Store, max_items: int) -> None:
    with open("config/sources.yaml") as f:
        config = yaml.safe_load(f)

    started = time.time()
    judged = relevant = failed = 0
    for w in config["watches"]:
        try:
            j, r = run_watch(w, store, max_items)
            judged += j
            relevant += r
        except FeedError as e:
            # Cursor deliberately untouched — see FeedError's docstring.
            log.warning("%s: fetch failed, cursor left as-is (%s)", w["name"], e)
            failed += 1
        except Exception as e:  # noqa: BLE001 - unattended: one bad watch must not stop the rest
            log.warning("%s: watch failed (%s)", w["name"], e)
            failed += 1

    log.info(
        "run complete: %d judged, %d relevant, %d watches failed, %.1fs",
        judged, relevant, failed, time.time() - started,
    )


def main() -> None:
    p = argparse.ArgumentParser(description="Fetch, judge and report watched feeds.")
    p.add_argument("--loop", action="store_true",
                   help="keep running on an interval instead of exiting after one pass")
    p.add_argument("--interval", type=int, default=DEFAULT_INTERVAL_S,
                   help=f"seconds between runs in --loop mode (default {DEFAULT_INTERVAL_S})")
    p.add_argument("--max-items", type=int, default=DEFAULT_MAX_ITEMS,
                   help=f"max items judged per watch per run (default {DEFAULT_MAX_ITEMS})")
    args = p.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )
    logging.Formatter.converter = lambda *a: datetime.now(UTC).timetuple()

    store = Store()
    with single_instance():
        if not args.loop:
            run_once(store, args.max_items)
            return

        stopping = False

        def stop(_sig, _frame):
            nonlocal stopping
            stopping = True
            log.info("stop requested, finishing current run")

        signal.signal(signal.SIGINT, stop)
        signal.signal(signal.SIGTERM, stop)

        log.info("looping every %ds (max %d items per watch per run)",
                 args.interval, args.max_items)
        while not stopping:
            run_once(store, args.max_items)
            if stopping:
                break
            # Sleep in short slices so a stop signal is honoured promptly
            # rather than after a full interval.
            for _ in range(args.interval):
                if stopping:
                    break
                time.sleep(1)
        log.info("stopped")


if __name__ == "__main__":
    main()
