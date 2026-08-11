import json
import os
import time
from dataclasses import dataclass

from groq import Groq


@dataclass
class Verdict:
    relevant: bool
    confidence: float
    reason: str
    tokens_in: int
    tokens_out: int
    latency_ms: int
    model: str


client = Groq(api_key=os.getenv("GROQ_API_KEY"))
MODEL = "openai/gpt-oss-20b"


def judge(item_text: str, criteria: str, model: str = MODEL) -> Verdict:
    t0 = time.time()
    resp = client.chat.completions.create(
        model=model,
        max_tokens=600,
        reasoning_effort="low",
        response_format={"type": "json_object"},
        messages=[{
            "role": "user",
            "content": (
                f"Criteria:\n{criteria}\n\nItem:\n{item_text}\n\n"
                'Reply with strict JSON only: '
                '{"relevant": bool, "confidence": 0-1, "reason": "one sentence"}'
            ),
        }],
    )
    parsed = json.loads(resp.choices[0].message.content)
    return Verdict(
        relevant=parsed["relevant"],
        confidence=parsed["confidence"],
        reason=parsed["reason"],
        tokens_in=resp.usage.prompt_tokens,
        tokens_out=resp.usage.completion_tokens,
        latency_ms=int((time.time() - t0) * 1000),
        model=model,
    )
