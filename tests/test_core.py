import unittest
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

from core import Store, Timer, duration


class TimeAccountingTests(unittest.TestCase):
    def setUp(self):
        self.store = Store(':memory:')
        self.timer = Timer(self.store)
        self.now = datetime(2026, 11, 28, 12)

    def tearDown(self):
        self.store.db.close()

    def test_pause_and_resume_excludes_break(self):
        self.timer.start(self.now, 0, '論文', 's')
        self.timer.tick(self.now + timedelta(seconds=10), 10)
        self.timer.running = False
        self.timer.tick(self.now + timedelta(seconds=100), 100)
        self.timer.start(self.now + timedelta(seconds=100), 100, '論文', 's')
        self.timer.tick(self.now + timedelta(seconds=110), 110)
        self.assertEqual(self.store.total(), 20)
        self.assertEqual(len(self.store.records()), 1)

    def test_midnight_split(self):
        self.store.interval(datetime(2026, 11, 28, 23, 59, 57), 8, '読書', 's')
        self.assertEqual(self.store.total('2026-11-28'), 3)
        self.assertEqual(self.store.total('2026-11-29'), 5)

    def test_sleep_not_counted(self):
        self.timer.start(self.now, 0, '勉強', 's')
        self.assertTrue(self.timer.tick(self.now + timedelta(hours=3), 10800))
        self.assertFalse(self.timer.running)
        self.assertEqual(self.store.total(), 0)

    def test_clock_change_not_counted(self):
        self.timer.start(self.now, 0, '勉強', 's')
        self.assertTrue(self.timer.tick(self.now - timedelta(hours=1), 1))
        self.assertEqual(self.store.total(), 0)

    def test_tasks_and_manual_records(self):
        self.store.add('2026-11-28', '筆記', 3600, 'manual')
        self.store.add('2026-11-28', 'ブログ', 60, 's')
        self.assertEqual(self.store.tasks('2026-11-28'), [('筆記', 3600), ('ブログ', 60)])
        key = next(row[0] for row in self.store.records() if row[2] == '筆記')
        self.store.delete(key)
        self.assertEqual(self.store.total(), 60)

    def test_persistence(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'test.db'
            first = Store(path)
            first.add('2026-11-28', '勉強', 125, 's')
            first.set_setting('goal_minutes', 180)
            first.db.close()
            second = Store(path)
            self.assertEqual(second.total(), 125)
            self.assertEqual(second.setting('goal_minutes', ''), '180')
            second.db.close()

    def test_no_hour_limit(self):
        self.assertEqual(duration(360000 + 61), '100:01:01')


if __name__ == '__main__':
    unittest.main()
