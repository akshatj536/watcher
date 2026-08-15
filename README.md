# watcher

Watches sources you care about, judges each new item against plain-English
criteria, and tells you what matters — with the cost and accuracy of every
judgment measured.

## Status
Phase 1.5 — 7 live watches (Hacker News, YouTube, The Verge AI, Anthropic News,
OpenAI News, Hugging Face Blog, arXiv cs.AI), judged with `openai/gpt-oss-20b`
on Groq.

**Model decision:** stayed on `gpt-oss-20b` over `gpt-oss-120b` — a 20-item
side-by-side on real HN traces (`evals/model_compare.jsonl`) produced zero
verdict flips between the two models, while 120b took ~2x the latency
(1001ms vs 524ms avg). No accuracy signal to justify the bigger model yet;
revisit once Phase 2 has real precision/recall labels instead of an eyeball
comparison.

## Running it

```bash
uv run python run.py                  # one pass, then exit
uv run python run.py --loop           # keep going, every 15 minutes
uv run python run.py --loop --interval 300 --max-items 30
```

`--max-items` caps how many items each watch judges per run (default 15).
Groq's free tier allows 8000 tokens/minute and an item costs roughly 400, so
the default keeps a run under the ceiling. Backlogs — `openai-news` and
`hf-blog` serve their entire archives, ~1900 items between them — drain
across successive runs rather than in one burst that would trip the limit.

A watch only advances its stored cursor once it has fully drained. Stopping
at the cap leaves the cursor where it was, so the next run re-fetches the
same window and the seen-table skips whatever was already judged. A failed
fetch raises rather than returning empty, for the same reason: advancing a
cursor past items that were never seen would skip them permanently.

Runs are guarded by `watcher.lock`, so a slow run and the next scheduled one
can't overlap. `--loop` stops cleanly on Ctrl-C or SIGTERM, finishing the
pass in flight first.

To schedule with cron instead of `--loop`:

```
*/15 * * * * cd /path/to/watcher && /path/to/uv run python run.py >> watcher.log 2>&1
```

## Scoreboard
| Metric | Baseline | Current |
|---|---|---|
| Precision | — | — |
| Recall | — | — |
| Tokens / item | — | — |
| Cost / 100 items | — | — |
| Latency / item | — | — |
