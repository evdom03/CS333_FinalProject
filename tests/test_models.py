import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from CS333_FinalProject import Calendar, Route, Stop, TRANSPORT_MODES, Trip


def test_transport_modes_mapping():
    assert TRANSPORT_MODES[0] == "Tram"
    assert TRANSPORT_MODES[3] == "Bus"
    assert len(TRANSPORT_MODES) == 8


def test_route_repr_and_attributes():
    route = Route("R1", "10", "Downtown Express", 3)
    assert route.route_id == "R1"
    assert route.short_name == "10"
    assert route.long_name == "Downtown Express"
    assert route.route_type == 3
    assert "R1" in repr(route)
    assert "Downtown Express" in repr(route)


def test_stop_and_trip_repr():
    stop = Stop("S1", "Main St", 38.24, -122.03)
    trip = Trip("T1", "R1", "WK", "Northbound")
    assert stop.lat == 38.24
    assert "Main St" in repr(stop)
    assert trip.service_id == "WK"
    assert "Northbound" in repr(trip)


def test_calendar_days():
    cal = Calendar("WK", True, True, True, True, True, False, False, "20260101", "20261231")
    assert cal.days == [True, True, True, True, True, False, False]
    assert cal.start_date == "20260101"