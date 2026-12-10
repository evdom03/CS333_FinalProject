import sys
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import CS333_FinalProject


def test_main_exits_early_when_connection_fails(monkeypatch, capsys):
    mock_db = MagicMock()
    mock_db.connect.return_value = False
    monkeypatch.setattr(
        CS333_FinalProject,
        "DatabaseManager",
        lambda dbname, user, password: mock_db,
    )

    CS333_FinalProject.main()

    mock_db.connect.assert_called_once()
    mock_db.get_stats.assert_not_called()
    captured = capsys.readouterr()
    assert "" in captured.out


def test_main_stats_option_and_exit(monkeypatch, capsys):
    inputs = iter(["2", "7"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    mock_db = MagicMock()
    mock_db.connect.return_value = True
    monkeypatch.setattr(
        CS333_FinalProject,
        "DatabaseManager",
        lambda dbname, user, password: mock_db,
    )

    CS333_FinalProject.main()

    mock_db.connect.assert_called_once()
    mock_db.get_stats.assert_called_once()
    mock_db.close.assert_called_once()
    captured = capsys.readouterr()
    assert "--- Main Menu ---" in captured.out
    assert "Exiting program..." in captured.out

def test_main_seed_all_option_and_exit(monkeypatch, capsys):
    inputs = iter(["1", "7"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    mock_db = MagicMock()
    mock_db.connect.return_value = True
    monkeypatch.setattr(
        CS333_FinalProject,
        "DatabaseManager",
        lambda dbname, user, password: mock_db,
    )

    CS333_FinalProject.main()

    mock_db.seed_routes.assert_called_once_with("routes.csv")
    mock_db.seed_stops.assert_called_once_with("stops.csv")
    mock_db.seed_calendar.assert_called_once_with("calendar.csv")
    mock_db.seed_trips.assert_called_once_with("trips.csv")
    mock_db.seed_stop_times.assert_called_once_with("stop_times.csv")
    mock_db.seed_agency.assert_called_once_with("agency.csv")
    captured = capsys.readouterr()
    assert "Exiting program..." in captured.out


def test_main_search_route_option_and_exit(monkeypatch):
    inputs = iter(["3", "R10", "7"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    mock_db = MagicMock()
    mock_db.connect.return_value = True
    monkeypatch.setattr(
        CS333_FinalProject,
        "DatabaseManager",
        lambda dbname, user, password: mock_db,
    )

    CS333_FinalProject.main()

    mock_db.search_route_by_id.assert_called_once_with("R10")


def test_main_live_positions_with_filter_and_schedule(monkeypatch, capsys):
    inputs = iter(["4", "y", "not-a-number", "7"])
    monkeypatch.setattr("builtins.input", lambda _: next(inputs))

    mock_db = MagicMock()
    mock_db.connect.return_value = True
    mock_db.get_trip_schedule.return_value = [(1, "Transit Center", "08:15:00")]
    monkeypatch.setattr(
        CS333_FinalProject,
        "DatabaseManager",
        lambda dbname, user, password: mock_db,
    )

    mock_rt = MagicMock()
    mock_rt.get_live_positions.return_value = [
        {"trip_id": "TRIP_9", "lat": 38.24, "lon": -122.03}
    ]
    monkeypatch.setattr(
        CS333_FinalProject,
        "RealtimeManager",
        lambda api_key: mock_rt,
    )

    CS333_FinalProject.main()

    mock_rt.get_live_positions.assert_called_once_with(
        filter_type=None,
        db_manager=mock_db,
    )
    mock_db.get_trip_schedule.assert_called_once_with("TRIP_9")
    captured = capsys.readouterr()
    assert "Invalid code, showing all." in captured.out
    assert "Found 1 active All vehicles:" in captured.out
    assert "Transit Center @ 08:15:00" in captured.out