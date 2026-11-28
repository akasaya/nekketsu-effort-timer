import unittest
import wave
from pathlib import Path
from tempfile import TemporaryDirectory

from core import Store
from effects import make_sound


class MilestoneTests(unittest.TestCase):
    def setUp(self):
        self.store = Store(':memory:')

    def tearDown(self):
        self.store.db.close()

    def test_half_hour_and_hour(self):
        self.assertIsNone(self.store.claim_milestone('2026-11-28', 1798, 1799.9))
        self.assertEqual(self.store.claim_milestone('2026-11-28', 1799.9, 1800.5), 1800)
        self.assertEqual(self.store.claim_milestone('2026-11-28', 3599.9, 3601), 3600)

    def test_no_repeat_after_deletion_or_pause(self):
        self.store.claim_milestone('2026-11-28', 1799, 1800)
        self.assertIsNone(self.store.claim_milestone('2026-11-28', 1800, 1800))
        self.assertIsNone(self.store.claim_milestone('2026-11-28', 1799, 1801))
        self.assertEqual(self.store.claim_milestone('2026-11-29', 1799, 1801), 1800)

    def test_no_startup_or_manual_backfill_burst(self):
        self.assertIsNone(self.store.claim_milestone('2026-11-28', 7200, 7201))

    def test_claim_survives_reopen(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'test.db'
            store = Store(path)
            store.claim_milestone('2026-11-28', 1799, 1801)
            store.db.close()
            store = Store(path)
            self.assertIsNone(store.claim_milestone('2026-11-28', 1799, 1801))
            store.db.close()

    def test_sound_files(self):
        with TemporaryDirectory() as directory:
            for grand in (False, True):
                path = Path(directory) / 'sound.wav'
                make_sound(path, grand)
                with wave.open(str(path), 'rb') as sound:
                    self.assertEqual(sound.getnchannels(), 1)
                    self.assertEqual(sound.getsampwidth(), 2)
                    self.assertGreater(sound.getnframes() / sound.getframerate(), 2)


if __name__ == '__main__':
    unittest.main()
