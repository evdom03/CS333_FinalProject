import sys
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import CS333_FinalProject
from CS333_FinalProject import DatabaseManager, Route


def _make_mock_conn_with_cursor():
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
    return mock_conn, mock_cursor


def test_close_when_connected():
    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn = MagicMock()
    db.conn = mock_conn

    db.close()

    mock_conn.close.assert_called_once()


def test_close_when_not_connected():
    db = DatabaseManager("transit_db", "postgres", "password")
    db.conn = None

    db.close()

    assert db.conn is None


def test_connect_success(monkeypatch):
    mock_conn = MagicMock()
    monkeypatch.setattr(CS333_FinalProject.psycopg, "connect", lambda **kwargs: mock_conn)

    db = DatabaseManager("transit_db", "postgres", "password")
    result = db.connect()

    assert result is True
    assert db.conn is mock_conn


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


def test_get_trip_schedule_returns_rows():
    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    expected_rows = [(1, "First St", "08:00:00"), (2, "Second St", "08:05:00")]
    mock_cursor.fetchall.return_value = expected_rows
    db.conn = mock_conn

    schedule = db.get_trip_schedule("TRIP_1")

    assert schedule == expected_rows


def test_get_trip_schedule_returns_empty_list_on_error():
    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    mock_cursor.execute.side_effect = RuntimeError("query failed")
    db.conn = mock_conn

    schedule = db.get_trip_schedule("BAD_TRIP")

    assert schedule == []