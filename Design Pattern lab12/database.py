import os
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, login TEXT UNIQUE NOT NULL, pw TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS bookings(id INTEGER PRIMARY KEY, code TEXT UNIQUE, user_id INTEGER,
  movie_id INTEGER, time TEXT, seats TEXT, kind TEXT, addons TEXT, rule TEXT,
  total INTEGER, status TEXT, created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS notifications(id INTEGER PRIMARY KEY, user_id INTEGER, msg TEXT,
  created TEXT DEFAULT CURRENT_TIMESTAMP);
"""

class Database:
    _inst = None

    @classmethod
    def get(cls, path=None):
        if cls._inst is None:
            cls._inst = cls(path or os.environ.get("CINEMA_DB", "cinema.db"))
        return cls._inst

    @classmethod
    def reset(cls, path=":memory:"):
        cls._inst = cls(path)
        return cls._inst

    def __init__(self, path):
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    def q(self, sql, args=()):
        cur = self.conn.execute(sql, args)
        self.conn.commit()
        return cur