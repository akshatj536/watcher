# Project: Watcher (name TBD — avoid "mcp-watcher"/"mcp-monitor", those already
# mean MCP server observability tools, not this)

## Thesis

A source-agnostic agent that watches things you care about, judges each new
item against plain-English criteria, and reports what matters — with the cost
and accuracy of every judgment measured, not asserted.

The watcher feature itself is not novel (many digest-bot projects exist). The
differentiator is the measurement layer: token/context cost per item, latency
per item, precision/recall against a labelled eval set, and — later — the
context-tax cost of MCP tool schemas specifically. Framing: "a benchmark
harness that happens to watch things." The watcher is the workload; the
measurement is the project.

## Ground rules (apply to every phase)

1. Measure before you optimize — no optimization ships without a before/after
   number from the eval set.
2. Log from commit one — every judged item is appended to `trace.py`'s JSONL
   output. The trace log becomes the eval dataset for free.
3. Build the seam, not the feature — architectural boundaries exist even when
   only one implementation sits behind them.
4. Two implementations before an abstraction — never extract an interface
   from a single case (this already bit the `Source` protocol once, expected
   to again when GitHub/Gmail are added).
5. One phase at a time — each phase ends with something runnable and a number.

## Architecture (locked decisions — don't relitigate these)

```
watcher/
  core/
    item.py     # Item dataclass + render()
    source.py   # Source protocol
    judge.py    # judge() -> Verdict, model param, currently openai/gpt-oss-20b
    store.py    # sqlite: seen_ids + cursors (OVERWRITTEN state)
    trace.py    # append-only JSONL (PERMANENT history — this is the eval data)
    sink.py     # Sink protocol
  sources/
    rss.py      # RssSource — the only source built so far
  sinks/
    console.py
config/
  criteria/     # one .md file per watch, NOT per source (a source can be
                # watched under multiple different criteria)
  sources.yaml  # list of "watches": {name, source, url, criteria}
traces/         # gitignored raw logs, YYYY-MM-DD.jsonl
evals/          # committed once labelled (Phase 2+)
run.py          # fetch -> dedupe -> judge -> trace -> sink, runs once, exits
```

**store.py vs trace.py — the distinction that keeps causing confusion:**
store is a checklist you tick and overwrite ("have I seen this? what's my
cursor?"). trace is a diary you never erase ("what happened when I judged
this — tokens, latency, verdict, reason"). Store answers "skip or not."
Trace becomes the Phase 2 eval dataset.

**Why dedupe matters at all:** RSS feeds are stateless — every fetch returns
the same recent N items regardless of what you've already processed. Without
`store.is_seen()`, every run re-judges the same items forever.

**Contracts:**

```python
@dataclass
class Item:
    id: str; source: str; title: str; body: str
    url: str | None; created_at: datetime; meta: dict
    def render(self) -> str: ...   # how this item is shown to the judge

class Source(Protocol):
    name: str
    def fetch_since(self, cursor: str | None) -> tuple[list[Item], str]: ...
    # cursor is an OPAQUE blob owned by the source — never unify cursor
    # semantics across source types (RSS uses max timestamp seen)

@dataclass
class Verdict:
    relevant: bool; confidence: float; reason: str
    tokens_in: int; tokens_out: int; latency_ms: int; model: str
    # cost/latency live INSIDE Verdict so they can't be forgotten
```

`criteria.md` files are plain text, never code — changing what you watch for
should never require touching source.

## Phase log

**Phase 0 — done.** Skeleton created, `ping.py` verified against Groq
(originally `llama-3.1-8b-instant`), full empty-stub files in place.

**Phase 1 — done.** `RssSource` built and wired end-to-end. Two watches live:
Hacker News frontpage (`hnrss.org/frontpage`) and one YouTube channel feed
(`youtube.com/feeds/videos.xml?channel_id=...`). Full pipeline running:
fetch → dedupe → judge → trace → console print.

**Known Phase 1 issue, fix pending:** YouTube channel RSS includes Shorts,
which are near-empty (title only, no real body) and shouldn't be judged the
same way as real videos. Fix: HEAD request to
`youtube.com/shorts/{video_id}` — a 200 response means it's a Short, a 303
redirect means it's a regular video (duration-based filtering no longer works
since YouTube raised the Shorts cap to 180 seconds). Skip Shorts before they
reach `judge()`. **Status: not built, and deliberately set aside.** The
Shorts-vs-not question was briefly used as the `yt.md` criterion; that has
been replaced (2026-08-12) with a real topic filter — "is this video mainly
about AI?" — because URL-substring matching is a string operation, not a
judging task, and it made the watch useless as eval data (88% positive rate,
inflating every aggregate).

**Live caveat on `yt-channel`:** 93% of entries in this channel's feed have
an **empty `media:description`**, so `item.body` is almost always `""` and
the judge decides from the title alone. That's a real limitation of the
source, not a bug to fix — and it makes this watch a natural "is the title
sufficient?" slice for Phase 2.

**Phase 1.5 — done.**

1. **Model migration complete.** `judge.py` moved off the deprecated
   `llama-3.1-8b-instant` to a Groq gpt-oss model, with `model` now a
   parameter on `judge()` rather than a hardcoded constant.
   Deprecation confirmed for the record: Groq retires
   `llama-3.1-8b-instant` **2026-08-16** (free/dev tier only), replacement
   `openai/gpt-oss-20b` — matches what we migrated to.
2. **Model comparison run** (`compare_models.py`, 20 items from Phase 1
   HN traces, `openai/gpt-oss-20b` vs `openai/gpt-oss-120b`).
   **RESULT: kept `gpt-oss-20b`.** Zero verdict flips across all 20 items —
   both models agreed on every relevant/not-relevant call. `gpt-oss-120b`
   took ~2x the latency (1001ms vs 524ms avg) for no accuracy gain on this
   sample. Recorded in `README.md`. Revisit once Phase 2 has real
   precision/recall labels instead of an eyeball 20-item comparison.
3. **Five new watches added,** each with its own criteria file — Verge AI,
   Anthropic News, OpenAI News, Hugging Face Blog, arXiv cs.AI. Chosen to
   span different judging difficulty: excerpt-only/noisy (Verge), low-
   volume/high-stakes (Anthropic, OpenAI), tool-announcement-heavy (HF),
   dense/jargon-heavy (arXiv) — so the Phase 2 eval set isn't one content
   type.

**Open caveat on the Anthropic feed:** Anthropic has no official RSS feed;
using a third-party mirror (`rsshub.bestblogs.dev/anthropic/news`). It
resolves, but **it serves full article HTML as the RSS summary** (seen up to
28K chars on one item) instead of a normal excerpt — this single-handedly
blew Groq's 8000 TPM rate limit and crashed a run. Fixed with a body-length
cap, see "Implementation details not yet in this doc" below. If this mirror
ever goes down, drop the watch rather than build a scraper for one source
this early.

**Robustness fix needed in `sources/rss.py`:** some Atom-style feeds (arXiv
especially) don't always populate `published_parsed`. Guard with a fallback
to `updated_parsed`, and skip the entry entirely if neither exists, rather
than crashing the whole run. **Status: done** —
`e.get("published_parsed") or e.get("updated_parsed")`, `continue` if both
are `None`.

**Phase 1.5 checklist now closed:** a full 7-watch `run.py` pass completed
cleanly on 2026-08-15 — `13 judged, 7 relevant, 0 watches failed, 33.8s` at
`--max-items 2`. This had never happened before the scheduler work below;
the earlier failures were the `openai-news` backlog blowing the rate limit
and taking every watch queued behind it down too.

**Scheduler — built 2026-08-15 (unnumbered, ahead of Phase 8).**
`run.py` gained `--loop`, `--interval` (default 900s) and `--max-items`
(default 15). Four things had to be fixed first, because each is harmless
when a human is watching the terminal and severe when nothing is:

1. **Per-watch fault isolation** — one failing watch no longer aborts the
   whole run. This was the actual cause of `hf-blog` and `arxiv-cs-ai`
   never running at all in earlier attempts.
2. **Cursors are never advanced on a failed fetch.** `sources/rss.py` now
   raises `FeedError` on HTTP >= 400 or an unparseable feed instead of
   returning `[]`. The old code set the cursor to `now()` when a first fetch
   returned nothing, which silently skipped that feed's entire backlog
   forever. The dead Verge URL reproduced this exactly.
3. **Per-run item cap.** ~1900 items sit in the `openai-news` and `hf-blog`
   archives; an uncapped run cannot finish under an 8000 TPM ceiling.
   Items are now sorted **oldest-first** and a watch only calls
   `set_cursor` once it has fully drained — stopping at the cap holds the
   cursor back, costing one re-fetch and relying on the seen-table, rather
   than moving the watermark past unjudged items.
4. **Rate-limit retry + verdict validation** in `judge.py`. `RateLimitError`
   backs off and retries; `t0` resets per attempt so `latency_ms` still
   measures only the successful call and not the sleeps. A `JudgeError` is
   raised for empty/non-JSON/malformed replies, and `run.py` skips that one
   item rather than losing the run.

Also: `watcher.lock` (gitignored) prevents an overlapping run, stale locks
from dead pids are cleared automatically, and `--loop` handles SIGINT/SIGTERM
by finishing the pass in flight and then exiting 0.

## Current `sources.yaml` (7 watches, live)

```yaml
watches:
  - name: hn-frontpage
    source: rss
    url: https://hnrss.org/frontpage
    criteria: config/criteria/hn.md
  - name: yt-channel
    source: rss
    url: https://www.youtube.com/feeds/videos.xml?channel_id=<CHANNEL_ID>
    criteria: config/criteria/yt.md
  - name: verge-ai
    source: rss
    url: https://www.theverge.com/rss/ai-artificial-intelligence/index.xml
    criteria: config/criteria/verge-ai.md
  - name: anthropic-news
    source: rss
    url: https://rsshub.bestblogs.dev/anthropic/news   # unofficial mirror
    criteria: config/criteria/anthropic.md
  - name: openai-news
    source: rss
    url: https://openai.com/news/rss.xml
    criteria: config/criteria/openai.md
  - name: hf-blog
    source: rss
    url: https://huggingface.co/blog/feed.xml
    criteria: config/criteria/hf.md
  - name: arxiv-cs-ai
    source: rss
    url: http://export.arxiv.org/rss/cs.AI
    criteria: config/criteria/arxiv.md
```

**Note:** the Verge AI URL above is already corrected from the Phase 1.5
plan's original — the plan's URL
(`theverge.com/ai-artificial-intelligence/rss/index.xml`) 404s; the working
one has the path segments swapped (`theverge.com/rss/ai-artificial-intelligence/index.xml`),
as shown here.

## Criteria files (Phase 1.5, all written and committed)

Each written around the actual interest driving this project: agentic AI,
LangChain/LangGraph, RAG, agent infra (eval, guardrails, gateways,
token/latency optimization). Every file follows the same shape: relevant
bullets, near-miss "not relevant" bullets (the part that actually teaches the
judge something), and a default-when-unsure rule tuned to that feed's volume.

- `config/criteria/verge-ai.md` — high volume, default to NOT relevant when
  unsure. Excludes gadget reviews/culture pieces/funding news with no product
  detail.
- `config/criteria/anthropic.md` — low volume, default to RELEVANT when
  unsure (missing a real API change costs more than one false positive).
- `config/criteria/openai.md` — excludes consumer ChatGPT feature news unless
  it touches the API/agent tooling directly.
- `config/criteria/hf.md` — relevant if it's a tool pluggable into this
  project; not relevant if it's just an announcement with no artifact.
- `config/criteria/arxiv.md` — hardest feed, most near-misses (survey papers,
  theoretical-only papers tagged cs.AI, papers needing irreproducible
  compute). Default to NOT relevant when unsure. This is the feed to watch
  closest in Phase 2 labelling — it's the best test of whether the criteria
  file is actually specific enough.
- `config/criteria/yt.md` — "is this video mainly *about* AI?", with the
  near-misses being startup/marketing/culture videos that mention AI only in
  passing. Replaced the old `/shorts/` URL-matching criterion (see Phase 1
  note above). Judged from title alone in practice — feed has no descriptions.
- `config/criteria/hn.md` — relevant: AI/ML, dev tools, notable OSS
  launches. Not relevant: politics/finance with no technical angle, thin
  Show/Ask HN posts, AI policy debate with no technical content.

## Implementation details not yet in this doc (add here when this file is next touched)

- `Item.render()` truncates body to `Item.MAX_BODY_CHARS = 4000` chars
  (with a `[...truncated]` marker) — needed after the Anthropic-mirror
  incident above. Also includes the item's URL in the rendered text, not
  just title+body.
- `trace.py` logs `url` and `body` **raw and untruncated** (added
  2026-08-12). Rationale: `Item.render()` is a pure function of
  (title, url, body), so logging those three losslessly means the exact
  prompt the judge saw can always be reconstructed — which is the
  precondition for the Phase 2 eval corpus. Before this, trace rows carried
  only `title`, which meant `compare_models.py`'s `row.get("body", "")`
  silently sent an empty body: **the 20b-vs-120b comparison was run on bare
  titles.** Re-run it before trusting that result.
- `judge.py` calls Groq with `max_tokens=600` and `reasoning_effort="low"`,
  not the plan's original `max_tokens=200` — gpt-oss models reason in hidden
  tokens before answering, and 200 was cutting them off mid-JSON, causing a
  Groq 400 (`json_validate_failed`).
- `run.py` and `compare_models.py` both need `load_dotenv()` called
  **before** `from watcher.core.judge import judge` — `judge.py` builds its
  `Groq` client at module import time, not lazily, so the env var has to be
  loaded first or the import itself throws.
- `core/source.py` and `sinks/console.py` (referenced in the architecture
  tree above) are **not actually built yet** — `core/source.py` is still an
  empty stub, and `sinks/` only has `__init__.py`. The `Source` Protocol
  shown in "Contracts" above is the intended shape once a second source
  (Phase 3) forces the abstraction into existence per ground rule #4; right
  now `RssSource` has no formal interface it's implementing, it just happens
  to match the shape. "Relevant" currently means "printed to stdout," full
  stop — no sink abstraction exists yet.
- GitHub push auth: no `gh` CLI on this machine; SSH
  (`git@github.com:akshatj536/watcher.git`) is what's working.

## Explicitly deferred (don't build yet, in this order)

- Phase 2 — hand-label ~100 items from accumulated traces, build `eval.py`
  (precision/recall/F1/tokens/latency/cost), commit `evals/baseline.json`.
  This is the phase that makes every later optimization claim checkable —
  don't skip or rush it.
- Phase 3 — second source with a genuinely different auth/cursor/item shape
  (GitHub PAT or Gmail OAuth), to stress-test the `Source` protocol.
- Phase 4 — LiteLLM gateway, cheap-model prefilter + expensive-model
  escalation, prompt caching, prompt trimming — each measured against the
  Phase 2 baseline.
- Phase 5 — guardrails: injection detection on ingested text (treat item body
  as untrusted data, not instructions), PII redaction, output schema
  validation, adversarial cases added to the eval set.
- Phase 6 — MCP source (pick a no/low-auth server first, not Gmail/Drive —
  those need real OAuth setup separate from testing MCP itself). Measure
  context-tax: tokens consumed by tool schemas before any real work, with and
  without lazy tool loading. This is the most publishable result in the
  project.
- Phase 7 — latency profiling, parallel fetches.
- Phase 8 — Telegram sink (WhatsApp ruled out — no official personal-account
  API, unofficial routes risk bans), daily digest mode, cron/GitHub Actions
  scheduling. **Scheduling is now partly done** — see the Scheduler entry in
  the phase log; `run.py --loop` exists and cron instructions are in
  `README.md`. Still outstanding here: the Telegram sink, digest mode, and
  the `Sink` protocol (console + Telegram would be the two implementations
  that justify it under ground rule #4).

## Decisions made and why (don't re-ask these)

- MCP-first pivot considered and rejected — RSS first because it needs zero
  auth and proves the pipeline before auth complexity enters.
- WhatsApp dropped entirely — no viable personal-account API.
- Criteria keyed to **watch name**, not source — same source can be watched
  under two different criteria files if needed later.
- Judge is a near-pure function: `(item_text, criteria, model) -> Verdict`,
  doesn't know which source an item came from.
- Provider is **Groq**, not Anthropic, despite plan docs sometimes assuming
  Anthropic's SDK — this was a Phase 0 call based on which API key was
  actually available, not a quality judgment. Every `judge`/`ping` call goes
  through `groq.Groq`.
