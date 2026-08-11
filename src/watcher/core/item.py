from dataclasses import dataclass
from datetime import datetime


@dataclass
class Item:
    id: str
    source: str
    title: str
    body: str
    url: str | None
    created_at: datetime
    meta: dict

    MAX_BODY_CHARS = 4000

    def render(self) -> str:
        url_line = f"URL: {self.url}\n\n" if self.url else ""
        body = self.body[: self.MAX_BODY_CHARS]
        if len(self.body) > self.MAX_BODY_CHARS:
            body += " [...truncated]"
        return f"Title: {self.title}\n\n{url_line}{body}"
