import sys
from pathlib import Path
from unittest.mock import MagicMock

from google.transit import gtfs_realtime_pb2

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import CS333_FinalProject
from CS333_FinalProject import RealtimeManager

import pytest

# using monkeypatch to use a helper object for tests
# instead of actual DB

# helper function to convert trip_id, lat, and lon
# into expected bytes format for GTFS response
def _build_feed_bytes(vehicles):
    feed = gtfs_realtime_pb2.FeedMessage()
    feed.header.gtfs_realtime_version = "2.0"
    feed.header.incrementality = gtfs_realtime_pb2.FeedHeader.FULL_DATASET
    for trip_id, lat, lon in vehicles:
        entity = feed.entity.add()
        entity.id = trip_id
        entity.vehicle.trip.trip_id = trip_id
        entity.vehicle.position.latitude = lat
        entity.vehicle.position.longitude = lon
    return feed.SerializeToString()

# helper fake db cursor function
def _make_mock_db_cursor():
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
    return mock_conn, mock_cursor

# test getting unfiltered positions of 2 vehicles
def test_get_live_positions_returns_all_vehicles_without_filter(monkeypatch):
    payload = _build_feed_bytes([("TRIP_1", 38.24, -122.03), ("TRIP_2", 38.25, -122.04),])
    mock_response = MagicMock()
    mock_response.content = payload
    monkeypatch.setattr(CS333_FinalProject.requests, "get", lambda url: mock_response)

    rt = RealtimeManager("test-key")
    positions = rt.get_live_positions()

    assert len(positions) == 2
    assert positions[0]["trip_id"] == "TRIP_1"
    assert positions[0]["lat"] == pytest.approx(38.24)
    assert positions[0]["lon"] == pytest.approx(-122.03)
    assert positions[1]["trip_id"] == "TRIP_2"
    assert positions[1]["lat"] == pytest.approx(38.25)
    assert positions[1]["lon"] == pytest.approx(-122.04)

# test filtered positions
def test_get_live_positions_filters_by_route_type(monkeypatch):
    payload = _build_feed_bytes([
        ("TRIP_BUS", 38.24, -122.03),
        ("TRIP_RAIL", 38.26, -122.05),
        ("TRIP_MISSING", 38.27, -122.06),
    ])
    mock_response = MagicMock()
    mock_response.content = payload
    monkeypatch.setattr(CS333_FinalProject.requests, "get", lambda url: mock_response)

    mock_db = MagicMock()
    mock_conn, mock_cursor = _make_mock_db_cursor()
    mock_cursor.fetchone.side_effect = [(3,), (2,), None]
    mock_db.conn = mock_conn

    rt = RealtimeManager("test-key")
    positions = rt.get_live_positions(filter_type=3, db_manager=mock_db)

    assert len(positions) == 1
    assert positions[0]["trip_id"] == "TRIP_BUS"
    assert positions[0]["lat"] == pytest.approx(38.24)
    assert positions[0]["lon"] == pytest.approx(-122.03)

# test position retrieval on error
def test_get_live_positions_returns_empty_list_on_request_error(monkeypatch, capsys):
    def raise_request_error(url):
        raise RuntimeError("511 timeout")

    monkeypatch.setattr(CS333_FinalProject.requests, "get", raise_request_error)

    rt = RealtimeManager("test-key")
    positions = rt.get_live_positions()

    assert positions == []
    captured = capsys.readouterr()
    assert "API Error: 511 timeout" in captured.out