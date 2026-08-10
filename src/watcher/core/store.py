import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS seen (source TEXT, item_id TEXT, PRIMARY KEY (source, item_id));
CREATE TABLE IF NOT EXISTS cursors (source TEXT PRIMARY KEY, cursor TEXT);
"""


class Store:
    def __init__(self, path="watcher.db"):
        self.db = sqlite3.connect(path)
        self.db.executescript(SCHEMA)

    def get_cursor(self, source: str) -> str | None:
        row = self.db.execute("SELECT cursor FROM cursors WHERE source=?", (source,)).fetchone()
        return row[0] if row else None

    def set_cursor(self, source: str, cursor: str):
        self.db.execute("INSERT OR REPLACE INTO cursors VALUES (?,?)", (source, cursor))
        self.db.commit()

    def is_seen(self, source: str, item_id: str) -> bool:
        return self.db.execute(
            "SELECT 1 FROM seen WHERE source=? AND item_id=?", (source, item_id)
        ).fetchone() is not None

    def mark_seen(self, source: str, item_id: str):
        self.db.execute("INSERT OR IGNORE INTO seen VALUES (?,?)", (source, item_id))
        self.db.commit()
