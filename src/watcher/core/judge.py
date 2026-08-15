import json
import os
import time
from dataclasses import dataclass

from groq import Groq, RateLimitError


@dataclass
class Verdict:
    relevant: bool
    confidence: float
    reason: str
    tokens_in: int
    tokens_out: int
    latency_ms: int
    model: str


class JudgeError(RuntimeError):
    """The model replied, but not with a verdict we can use."""


client = Groq(api_key=os.getenv("GROQ_API_KEY"))
MODEL = "openai/gpt-oss-20b"

MAX_RETRIES = 3
BACKOFF_BASE_S = 5


def judge(item_text: str, criteria: str, model: str = MODEL) -> Verdict:
    prompt = (
        f"Criteria:\n{criteria}\n\nItem:\n{item_text}\n\n"
        'Reply with strict JSON only: '
        '{"relevant": bool, "confidence": 0-1, "reason": "one sentence"}'
    )

    for attempt in range(MAX_RETRIES + 1):
        # t0 is reset per attempt so latency_ms measures the call that actually
        # succeeded, not the backoff sleeps in front of it.
        t0 = time.time()
        try:
            resp = client.chat.completions.create(
                model=model,
                max_tokens=600,
                reasoning_effort="low",
                response_format={"type": "json_object"},
                messages=[{"role": "user", "content": prompt}],
            )
            break
        except RateLimitError:
            if attempt == MAX_RETRIES:
                raise
            time.sleep(BACKOFF_BASE_S * 2**attempt)

    latency_ms = int((time.time() - t0) * 1000)

    content = resp.choices[0].message.content
    if not content:
        raise JudgeError("empty response body")
    try:
        parsed = json.loads(content)
    except json.JSONDecodeError as e:
        raise JudgeError(f"non-JSON response: {content[:200]!r}") from e
    try:
        relevant = bool(parsed["relevant"])
        confidence = float(parsed["confidence"])
        reason = str(parsed["reason"])
    except (KeyError, TypeError, ValueError) as e:
        raise JudgeError(f"malformed verdict: {parsed!r}") from e

    return Verdict(
        relevant=relevant,
        confidence=confidence,
        reason=reason,
        tokens_in=resp.usage.prompt_tokens,
        tokens_out=resp.usage.completion_tokens,
        latency_ms=latency_ms,
        model=model,
    )
