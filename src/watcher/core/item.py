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

    def render(self) -> str:
        url_line = f"URL: {self.url}\n\n" if self.url else ""
        return f"Title: {self.title}\n\n{url_line}{self.body}"
