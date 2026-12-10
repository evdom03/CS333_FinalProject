import sys
from pathlib import Path
from unittest.mock import MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from CS333_FinalProject import DatabaseManager

# helper function to make a fake cursor
def _make_mock_conn_with_cursor():
    mock_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_conn.cursor.return_value.__enter__.return_value = mock_cursor
    return mock_conn, mock_cursor

# tests making a temp csv with mock data and seeing if it is
# is successfully saved into the DB
def test_seed_routes_inserts_rows_and_commits(tmp_path):
    csv_file = tmp_path / "routes.csv"
    csv_file.write_text(
        "route_id,agency_id,route_short_name,route_long_name,route_type\n"
        "R1,A1,10,Downtown Express,3\n",
        encoding="utf-8",
    )

    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    db.conn = mock_conn

    db.seed_routes(str(csv_file))

    mock_cursor.execute.assert_called_once()
    args, _ = mock_cursor.execute.call_args
    assert args[1] == ("R1", "A1", "10", "Downtown Express", 3)
    mock_conn.commit.assert_called_once()
    mock_conn.rollback.assert_not_called()

# tests for a rollback on failed insert
def test_seed_routes_rolls_back_on_error(tmp_path):
    csv_file = tmp_path / "routes.csv"
    csv_file.write_text(
        "route_id,agency_id,route_short_name,route_long_name,route_type\n"
        "R1,A1,10,Downtown Express,3\n",
        encoding="utf-8",
    )

    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    mock_cursor.execute.side_effect = RuntimeError("insert failed")
    db.conn = mock_conn

    db.seed_routes(str(csv_file))

    mock_conn.rollback.assert_called_once()
    mock_conn.commit.assert_not_called()

# tests bulk insert
def test_seed_stops_bulk_inserts_and_commits(tmp_path):
    csv_file = tmp_path / "stops.csv"
    csv_file.write_text(
        "stop_id,stop_name,stop_lat,stop_lon\n"
        "S1,Main St,38.24,-122.03\n",
        encoding="utf-8",
    )

    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    db.conn = mock_conn

    db.seed_stops(str(csv_file))

    mock_cursor.executemany.assert_called_once()
    args, _ = mock_cursor.executemany.call_args
    assert args[1] == [("S1", "Main St", 38.24, -122.03, -122.03, 38.24)]
    mock_conn.commit.assert_called_once()

# tests conversion of day flags to boolean values
def test_seed_calendar_converts_day_flags_to_booleans(tmp_path):
    csv_file = tmp_path / "calendar.csv"
    csv_file.write_text(
        "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
        "WK,1,1,1,1,1,0,0,20260101,20260630\n",
        encoding="utf-8",
    )

    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    db.conn = mock_conn

    db.seed_calendar(str(csv_file))

    mock_cursor.execute.assert_called_once()
    args, _ = mock_cursor.execute.call_args
    assert args[1] == (
        "WK",
        True, True, True, True, True, False, False,
        "20260101",
        "20260630",
    )
    mock_conn.commit.assert_called_once()

# tests agency inserts
def test_seed_agency_inserts_and_commits(tmp_path):
    csv_file = tmp_path / "agency.csv"
    csv_file.write_text(
        "agency_id,agency_name,agency_url,agency_timezone\n"
        "RG,Rio Grande,https://example.org,America/Los_Angeles\n",
        encoding="utf-8",
    )

    db = DatabaseManager("transit_db", "postgres", "password")
    mock_conn, mock_cursor = _make_mock_conn_with_cursor()
    db.conn = mock_conn

    db.seed_agency(str(csv_file))

    mock_cursor.execute.assert_called_once()
    args, _ = mock_cursor.execute.call_args
    assert args[1] == ("RG", "Rio Grande", "https://example.org", "America/Los_Angeles")
    mock_conn.commit.assert_called_once()