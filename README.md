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

## Scoreboard
| Metric | Baseline | Current |
|---|---|---|
| Precision | — | — |
| Recall | — | — |
| Tokens / item | — | — |
| Cost / 100 items | — | — |
| Latency / item | — | — |
