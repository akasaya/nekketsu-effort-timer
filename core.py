"""Local, transactional time accounting. No network dependencies."""
import sqlite3
from datetime import datetime, timedelta


def duration(seconds):
    seconds = max(0, int(seconds))
    return f"{seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02}"


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.executescript('''
            CREATE TABLE IF NOT EXISTS records (
                id INTEGER PRIMARY KEY, day TEXT NOT NULL, task TEXT NOT NULL,
                seconds REAL NOT NULL CHECK(seconds >= 0), session TEXT NOT NULL,
                UNIQUE(day, task, session));
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE IF NOT EXISTS milestones (
                day TEXT NOT NULL, seconds INTEGER NOT NULL, PRIMARY KEY(day, seconds));
        ''')

    def add(self, day, task, seconds, session):
        if seconds <= 0:
            return
        with self.db:
            self.db.execute('''INSERT INTO records(day,task,seconds,session) VALUES(?,?,?,?)
                ON CONFLICT(day,task,session) DO UPDATE SET seconds=seconds+excluded.seconds''',
                (day, task, seconds, session))

    def interval(self, start, seconds, task, session):
        # Splitting at local midnight preserves each day's total.
        while seconds > 0.000001:
            midnight = datetime.combine(start.date() + timedelta(days=1), datetime.min.time())
            part = min(seconds, (midnight - start).total_seconds())
            self.add(start.date().isoformat(), task, part, session)
            seconds -= part
            start += timedelta(seconds=part)

    def total(self, day=None):
        sql = 'SELECT COALESCE(SUM(seconds),0) FROM records'
        return self.db.execute(sql + (' WHERE day=?' if day else ''), (day,) if day else ()).fetchone()[0]

    def records(self):
        return self.db.execute('SELECT id,day,task,seconds FROM records ORDER BY day DESC,id DESC').fetchall()

    def days(self):
        return self.db.execute('SELECT day,SUM(seconds) FROM records GROUP BY day ORDER BY day DESC').fetchall()

    def tasks(self, day):
        return self.db.execute('SELECT task,SUM(seconds) FROM records WHERE day=? GROUP BY task ORDER BY SUM(seconds) DESC', (day,)).fetchall()

    def setting(self, key, default):
        row = self.db.execute('SELECT value FROM settings WHERE key=?', (key,)).fetchone()
        return row[0] if row else default

    def set_setting(self, key, value):
        with self.db:
            self.db.execute('INSERT OR REPLACE INTO settings VALUES(?,?)', (key, str(value)))

    def delete(self, record_id):
        with self.db:
            self.db.execute('DELETE FROM records WHERE id=?', (record_id,))

    def claim_milestone(self, day, before, after):
        """Only live crossings count; persisted claims prevent repeats after edits/restarts."""
        boundary = int(after // 1800) * 1800
        if boundary <= 0 or before >= boundary:
            return None
        with self.db:
            result = self.db.execute('INSERT OR IGNORE INTO milestones VALUES(?,?)', (day, boundary))
        return boundary if result.rowcount else None


class Timer:
    def __init__(self, store):
        self.store = store
        self.running = False
        self.elapsed = 0

    def start(self, wall, monotonic, task, session):
        self.wall, self.monotonic = wall, monotonic
        self.task, self.session = task, session
        self.running = True

    def tick(self, wall, monotonic):
        if not self.running:
            return False
        delta = monotonic - self.monotonic
        wall_delta = (wall - self.wall).total_seconds()
        if delta < 0 or delta > 15 or abs(wall_delta - delta) > 5:
            self.running = False
            return True
        self.store.interval(self.wall, delta, self.task, self.session)
        self.elapsed += delta
        self.wall, self.monotonic = wall, monotonic
        return False
