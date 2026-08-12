# watcher — session memory

**Canonical project doc is `/CLAUDE.md` at the repo root** (auto-loaded by
Claude Code every session) — architecture, phase log, locked decisions,
gotchas, and outstanding items all live there now. This file only holds
things that don't belong in that doc: working-style preferences and
machine-local setup notes.

## GitHub push auth (this machine specifically)

No `gh` CLI installed. SSH key auth works
(`git@github.com:akshatj536/watcher.git`) — confirmed working as of the
Phase 1 push. If push ever fails with a permissions/publickey error again,
run `ssh -T git@github.com` before assuming credentials need
re-configuring from scratch.

## Working style notes for this project

- Each phase = one pasted plan doc ("plan (N).md"), implemented, tested for
  real (not just linted), then committed with a `phase N: ...` commit
  message and pushed.
- Prefer running things for real against live feeds/APIs over mocking — the
  whole point of this tool is real token/latency numbers.
- When a plan's code doesn't survive contact with real data (dead URLs,
  oversized feed bodies, model-specific quirks), fix it and say so plainly
  rather than silently patching — these fixes get called out in commit
  messages, `README.md`, and `CLAUDE.md`, not hidden.
- After each phase (and after any deep-dive Q&A about what's built), the
  user has liked a diagrammed "teach me what's built" explainer artifact —
  worth offering again after future phases even if not asked outright.
- The user asks a lot of grounded "how does X actually work" follow-ups
  (RSS vs Atom, cursor vs seen-table, model retirement timing) — answer
  with real data pulled from the live repo/feeds/APIs, not from general
  knowledge, and correct any wrong assumptions in the plan docs plainly
  when found (e.g. Verge URL 404, Groq's "faster inference" claim not
  matching observed latency).
