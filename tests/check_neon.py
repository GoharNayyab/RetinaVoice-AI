"""Create the new demo schema and verify a synthetic record in Neon, without printing credentials."""
import sys
import uuid
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
load_dotenv(ROOT / ".env.local")
from retinavoice_db import Store, StorageError

try:
    store = Store(require_cloud=True)
    store.initialize()
    scope = "integration-test:" + uuid.uuid4().hex
    try:
        ref = store.insert_id(
            "INSERT INTO rv_appointments(scope,patient_id,doctor,date,time) VALUES (?,?,?,?,?)",
            (scope, "RV1001", "Dr. Demo", "2099-01-01", "10:00 AM"),
        )
        assert ref
        store.log_event(scope, "test-call", "synthetic_check")
        assert len(store.dashboard_rows(scope)[0][1]) == 1
        assert len(store.call_events(scope, "test-call")) == 1
        assert not store.call_events("unrelated-scope", "test-call")
    finally:
        store.write("DELETE FROM rv_appointments WHERE scope=?", (scope,))
        store.write("DELETE FROM rv_call_events WHERE scope=?", (scope,))
    print("NEON CONNECTION AND STORAGE CHECK: PASS")
except StorageError as exc:
    print("NEON STORAGE CHECK FAILED:", exc)
    sys.exit(1)
