import os
import sys

from dotenv import load_dotenv
from groq import Groq

load_dotenv()


def ping(prompt: str = "Reply with exactly: pong") -> None:
    key = os.getenv("GROQ_API_KEY")
    if not key:
        sys.exit("GROQ_API_KEY not set — copy .env.example to .env")

    client = Groq(api_key=key)
    resp = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        max_tokens=64,
        messages=[{"role": "user", "content": prompt}],
    )

    text = resp.choices[0].message.content
    print(text)
    print(
        f"[in={resp.usage.prompt_tokens} "
        f"out={resp.usage.completion_tokens} "
        f"model={resp.model}]"
    )


if __name__ == "__main__":
    ping()
