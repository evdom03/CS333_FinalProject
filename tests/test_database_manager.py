import sys
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import CS333_FinalProject
from CS333_FinalProject import DatabaseManager, Route

# helper function to make a fake cursor
def _make_mock_conn_with_cursor():
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
    return mock_conn, mock_cursor

# tests if we can successfully connect, then close the connection
def test_close_when_connected():
    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn = MagicMock()
    db.conn = mock_conn

    db.close()

    mock_conn.close.assert_called_once()

# tests that close doesn't do anything if no connection is made
def test_close_when_not_connected():
    db = DatabaseManager("transit_db", "postgres", "password")
    db.conn = None

    db.close()

    assert db.conn is None

# tests that a proper connection can be made using monkeypatch as a substitute
def test_connect_success(monkeypatch):
    mock_conn = MagicMock()
    monkeypatch.setattr(CS333_FinalProject.psycopg, "connect", lambda **kwargs: mock_conn)

    db = DatabaseManager("transit_db", "postgres", "password")
    result = db.connect()

    assert result is True
    assert db.conn is mock_conn

# tests that a failed connection raises an error and doesn't actually connect anything
def test_connect_failure(monkeypatch):
    # fake helper function that accepts any # of keyword arguments
    # and immediately raises error
    def raise_error(**kwargs):
        raise RuntimeError("connection refused")

    monkeypatch.setattr(CS333_FinalProject.psycopg, "connect", raise_error)

    db = DatabaseManager("transit_db", "postgres", "password")
    result = db.connect()

    assert result is False
    assert db.conn is None

# tests getting routes properly
def test_get_all_routes_returns_route_objects():
    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    mock_cursor.fetchall.return_value = [
        ("R1", "10", "Downtown Express", 3),
        ("R2", "20", "Crosstown Local", 3),
    ]
    db.conn = mock_conn

    routes = db.get_all_routes()

    assert len(routes) == 2
    assert isinstance(routes[0], Route)
    assert routes[0].route_id == "R1"
    assert routes[0].long_name == "Downtown Express"
    assert routes[1].short_name == "20"

# tests that the trip schedule has correct number of rows
def test_get_trip_schedule_returns_rows():
    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    expected_rows = [(1, "First St", "08:00:00"), (2, "Second St", "08:05:00")]
    mock_cursor.fetchall.return_value = expected_rows
    db.conn = mock_conn

    schedule = db.get_trip_schedule("TRIP_1")

    assert schedule == expected_rows

# tests that an empty list is retrieved on error
def test_get_trip_schedule_returns_empty_list_on_error():
    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    mock_cursor.execute.side_effect = RuntimeError("query failed")
    db.conn = mock_conn

    schedule = db.get_trip_schedule("BAD_TRIP")

    assert schedule == []

# tests route search by id
# uses capsys to get printed messages
def test_search_route_by_id_found(capsys):
    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    mock_cursor.fetchone.return_value = ("10", "Downtown Express")
    db.conn = mock_conn

    db.search_route_by_id("R1")

    captured = capsys.readouterr()
    assert "Found Route: 10 - Downtown Express" in captured.out

# tests route not being able to be found
def test_search_route_by_id_not_found(capsys):
    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    mock_cursor.fetchone.return_value = None
    db.conn = mock_conn

    db.search_route_by_id("MISSING")

    captured = capsys.readouterr()
    assert "Route MISSING not found in database." in captured.out

# tests searching stops
def test_search_stops_returns_matches():
    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    mock_cursor.fetchall.return_value = [("S1", "Main St Station")]
    db.conn = mock_conn

    results = db.search_stops("Main")

    assert results == [("S1", "Main St Station")]

# tests searching stops reachable from another
def test_get_reachable_arrival_stops_returns_matches():
    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    mock_cursor.fetchall.return_value = [("S2", "Airport Terminal")]
    db.conn = mock_conn

    results = db.get_reachable_arrival_stops("S1", "Airport")

    assert results == [("S2", "Airport Terminal")]

# tests finding the whole trip object
def test_find_direct_trips_by_id_returns_rows():
    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    expected = [("10", "Downtown", "08:00:00", "08:20:00", "07:45:00", "08:40:00", "AC Transit")]
    mock_cursor.fetchall.return_value = expected
    db.conn = mock_conn

    results = db.find_direct_trips_by_id("S1", "S2")

    assert results == expected

# tests finding stops near specified coordinates
def test_find_nearest_stops_returns_rows():
    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    expected = [("S1", "Main St", 38.24, -122.03, 120.5)]
    mock_cursor.fetchall.return_value = expected
    db.conn = mock_conn

    results = db.find_nearest_stops(38.24, -122.03)

    assert results == expected

# tests table printing out stats
def test_get_stats_prints_table_counts(capsys):
    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    mock_cursor.fetchone.side_effect = [(10,), (25,), (5,), (100,), (500,), (2,)]
    db.conn = mock_conn

    db.get_stats()

    captured = capsys.readouterr()
    assert "Routes      : 10 rows" in captured.out
    assert "Stop_times  : 500 rows" in captured.out

# test print stats on error
def test_get_stats_prints_error_on_failure(capsys):
    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    mock_cursor.execute.side_effect = RuntimeError("stats failed")
    db.conn = mock_conn

    db.get_stats()

    captured = capsys.readouterr()
    assert "Error fetching stats: stats failed" in captured.out

# test search route id error
def test_search_route_by_id_prints_error_on_failure(capsys):
    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    mock_cursor.execute.side_effect = RuntimeError("route query failed")
    db.conn = mock_conn

    db.search_route_by_id("R1")

    captured = capsys.readouterr()
    assert "Search error: route query failed" in captured.out

# test search stops error
def test_search_stops_returns_empty_list_on_error(capsys):
    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    mock_cursor.execute.side_effect = RuntimeError("stop query failed")
    db.conn = mock_conn

    results = db.search_stops("Main")

    assert results == []
    captured = capsys.readouterr()
    assert "Stop search error: stop query failed" in captured.out

# test reachable stops error
def test_get_reachable_arrival_stops_returns_empty_list_on_error(capsys):
    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    mock_cursor.execute.side_effect = RuntimeError("reachable query failed")
    db.conn = mock_conn

    results = db.get_reachable_arrival_stops("S1", "Airport")

    assert results == []
    captured = capsys.readouterr()
    assert "Reachable stops error: reachable query failed" in captured.out

# test find direct trips error
def test_find_direct_trips_by_id_returns_empty_list_on_error(capsys):
    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    mock_cursor.execute.side_effect = RuntimeError("direct trip query failed")
    db.conn = mock_conn

    results = db.find_direct_trips_by_id("S1", "S2")

    assert results == []
    captured = capsys.readouterr()
    assert "Detailed Trip lookup error: direct trip query failed" in captured.out

# test find nearest stops error
def test_find_nearest_stops_returns_empty_list_on_error(capsys):
    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    mock_cursor.execute.side_effect = RuntimeError("proximity query failed")
    db.conn = mock_conn

    results = db.find_nearest_stops(38.24, -122.03)

    assert results == []
    captured = capsys.readouterr()
    assert "Proximity search error: proximity query failed" in captured.out