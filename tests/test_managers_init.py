import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from CS333_FinalProject import DatabaseManager, RealtimeManager, Calendar, Route, Stop, TRANSPORT_MODES, Trip


def test_database_manager_init_sets_attributes_and_no_connection():
    db = DatabaseManager("transit_db", "postgres", "password")
    assert db.dbname == "transit_db"
    assert db.user == "postgres"
    assert db.password == "password"
    assert db.conn is None


def test_realtime_manager_init_sets_key_and_base_url():
    rt = RealtimeManager("test-api-key")
    assert rt.api_key == "test-api-key"
    assert rt.base_url == "https://api.511.org/transit"


def test_stop_exact_repr():
    stop = Stop("S2", "Transit Center", 38.25, -122.04)
    assert repr(stop) == "Stop(S2: Transit Center @ 38.25, -122.04)"


def test_trip_exact_repr():
    trip = Trip("T2", "R2", "WK", "Inbound")
    assert repr(trip) == "Trip(T2 on Route R2 -> Inbound)"