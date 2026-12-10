import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from CS333_FinalProject import Calendar, Route, Stop, TRANSPORT_MODES, Trip

# tests that each transport mode is present and correctly mapped
def test_transport_modes_mapping():
    assert TRANSPORT_MODES[0] == "Tram"
    assert TRANSPORT_MODES[3] == "Bus"
    assert len(TRANSPORT_MODES) == 8

# tests each mode exists in more detail
def test_transport_modes_known_entries():
    for code in [0, 1, 2, 3, 4, 5, 6, 7]:
        assert code in TRANSPORT_MODES
        assert isinstance(TRANSPORT_MODES[code], str)
        assert len(TRANSPORT_MODES[code]) > 0

# tests that route has all 4 attributes
def test_route_repr_and_attributes():
    route = Route("R1", "10", "Downtown Express", 3)
    assert route.route_id == "R1"
    assert route.short_name == "10"
    assert route.long_name == "Downtown Express"
    assert route.route_type == 3
    assert "R1" in repr(route)
    assert "Downtown Express" in repr(route)

# tests stop and trip strings
def test_stop_and_trip_repr():
    stop = Stop("S1", "Main St", 38.24, -122.03)
    trip = Trip("T1", "R1", "WK", "Northbound")
    assert stop.lat == 38.24
    assert "Main St" in repr(stop)
    assert trip.service_id == "WK"
    assert "Northbound" in repr(trip)

# tests behavior of an unknown transport mode
def test_route_unknown_mode_repr_behavior():
    route = Route("R_UNK", "99", "Unknown Line", 99)
    assert route.route_type == 99
    assert repr(route) == "Route(ID: R_UNK, Name: 99 - Unknown Line)"

# tests coordinates of a stop
def test_stop_coordinates_and_repr():
    stop = Stop("S_ZERO", "Origin Point", 0.0, 0.0)
    assert stop.stop_id == "S_ZERO"
    assert stop.lat == 0.0
    assert stop.lon == 0.0
    assert "S_ZERO" in repr(stop)
    assert "Origin Point" in repr(stop)

# tests attributes and string of a trip
def test_trip_attributes_and_repr():
    trip = Trip("T_100", "R1", "WE", "Southbound")
    assert trip.trip_id == "T_100"
    assert trip.route_id == "R1"
    assert trip.service_id == "WE"
    assert trip.headsign == "Southbound"
    assert "T_100" in repr(trip)

# tests a calendar storing all the days and start and end date correctly (weekday)
def test_calendar_weekday_schedule():
    cal = Calendar("WK", True, True, True, True, True, False, False, "20260101", "20260630")
    assert cal.days == [True, True, True, True, True, False, False]
    assert cal.start_date == "20260101"
    assert cal.end_date == "20260630"

# tests a weekend calendar
def test_calendar_weekend_schedule():
    cal = Calendar("WE", False, False, False, False, False, True, True, "20260101", "20260630")
    assert cal.days == [False, False, False, False, False, True, True]
    assert cal.service_id == "WE"

# tests a daily calendar
def test_calendar_seven_day_schedule():
    cal = Calendar("DAILY", True, True, True, True, True, True, True, "20260101", "20261231")
    assert cal.days == [True, True, True, True, True, True, True]
    assert cal.end_date == "20261231"

# tests a no service calendar
def test_calendar_no_service_schedule():
    cal = Calendar("NONE", False, False, False, False, False, False, False, "20260101", "20260102")
    assert cal.days == [False, False, False, False, False, False, False]
    assert cal.start_date == "20260101"