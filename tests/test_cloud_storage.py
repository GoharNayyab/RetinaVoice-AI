import os
import sys
import tempfile
import unittest
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from retinavoice_db import Store, Conflict, QuotaReached, scope_for_room


class StorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Store(url="", sqlite_path=Path(self.temp.name) / "test.db")
        self.db.initialize()
        self.a, self.b = uuid.uuid4().hex, uuid.uuid4().hex

    def tearDown(self):
        self.temp.cleanup()

    def test_private_records(self):
        q = "INSERT INTO rv_appointments(scope,patient_id,doctor,date,time) VALUES (?,?,?,?,?)"
        ref = self.db.insert_id(q, (self.a, "RV1001", "Dr. Hassan Malik", "2099-01-01", "10:00 AM"))
        with self.assertRaises(Conflict):
            self.db.insert_id(q, (self.a, "RV1002", "Dr. Hassan Malik", "2099-01-01", "10:00 AM"))
        self.db.insert_id(q, (self.b, "RV1001", "Dr. Hassan Malik", "2099-01-01", "10:00 AM"))
        self.assertEqual(self.db.write("DELETE FROM rv_appointments WHERE id=? AND scope=?", (ref, self.b)), 0)
        self.assertEqual(len(self.db.dashboard_rows(self.a)[0][1]), 1)
        self.assertEqual(len(self.db.dashboard_rows(self.b)[0][1]), 1)
        self.db.log_event(self.a, "room", "user_transcript", "synthetic test")
        self.assertEqual(len(self.db.call_events(self.a, "room")), 1)
        self.assertEqual(self.db.call_events(self.b, "room"), [])
        review = self.db.insert_id("INSERT INTO rv_review_requests(scope,patient_id,reason) VALUES (?,?,?)", (self.a, "RV1001", "Synthetic test"))
        self.assertGreater(review, 0)
        self.assertEqual(self.db.dashboard_rows(self.b)[2][1], [])
        self.assertEqual(self.db.write("UPDATE rv_appointments SET time=? WHERE scope=? AND id=?", ("11:30 AM", self.a, ref)), 1)
        self.assertEqual(self.db.write("DELETE FROM rv_appointments WHERE scope=? AND id=?", (self.a, ref)), 1)

    def test_quota_and_room_claim(self):
        for i in range(3):
            room = f"retinavoice-{self.a}-{uuid.uuid4().hex}"
            self.assertEqual(scope_for_room(room), self.a)
            self.db.reserve_public_call(self.a, room)
            self.assertTrue(self.db.claim_public_call(room))
            self.assertFalse(self.db.claim_public_call(room))
        with self.assertRaises(QuotaReached):
            self.db.reserve_public_call(self.a, f"retinavoice-{self.a}-{uuid.uuid4().hex}")
        # Rejected reservations must not consume the global allowance.
        for i in range(2):
            self.db.reserve_public_call(self.b, f"retinavoice-{self.b}-{uuid.uuid4().hex}")
        with self.assertRaises(QuotaReached):
            self.db.reserve_public_call(self.b, f"retinavoice-{self.b}-{uuid.uuid4().hex}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
