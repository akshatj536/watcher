import json
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

from watcher.core.judge import judge

MODELS = ["openai/gpt-oss-20b", "openai/gpt-oss-120b"]


def run_comparison(trace_path: str, criteria_path: str, n: int = 20):
    criteria = Path(criteria_path).read_text()
    with open(trace_path) as f:
        rows = [json.loads(line) for line in f][:n]
    results = []
    for row in rows:
        item_text = f"Title: {row['title']}\n\n{row.get('body', '')}"
        for model in MODELS:
            v = judge(item_text, criteria, model=model)
            results.append({"item_id": row["item_id"], "model": model, **v.__dict__})
    return results


if __name__ == "__main__":
    out = run_comparison("traces/2026-08-10.jsonl", "config/criteria/hn.md")
    Path("evals/model_compare.jsonl").write_text(
        "\n".join(json.dumps(r) for r in out)
    )
