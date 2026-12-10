import os
import sys
from pathlib import Path
from unittest.mock import MagicMock

import psycopg
import pytest
from google.transit import gtfs_realtime_pb2

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import CS333_FinalProject
from CS333_FinalProject import DatabaseManager, RealtimeManager

pytestmark = pytest.mark.integration

DB_CONFIG = {
    "dbname": os.getenv("TEST_DB_NAME", "ca_transit_test"),
    "user": os.getenv("TEST_DB_USER", "postgres"),
    "password": os.getenv("TEST_DB_PASSWORD", "postgres"),
    "host": os.getenv("TEST_DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("TEST_DB_PORT", "5432")),
}

# makes a DB manager instance with a live connection
def _connect_db_manager():
    db = DatabaseManager(DB_CONFIG["dbname"], DB_CONFIG["user"], DB_CONFIG["password"])
    db.conn = psycopg.connect(**DB_CONFIG)
    return db

# initial DB setup
@pytest.fixture
def live_db():
    db = _connect_db_manager()
    with db.conn.cursor() as cur:
        cur.execute("CREATE EXTENSION IF NOT EXISTS postgis;")
        cur.execute("""
            DROP TABLE IF EXISTS stop_times, trips, calendar, stops, routes, agency CASCADE;

            CREATE TABLE agency (
                agency_id TEXT PRIMARY KEY,
                agency_name TEXT,
                agency_url TEXT,
                agency_timezone TEXT
            );
            CREATE TABLE routes (
                route_id TEXT PRIMARY KEY,
                agency_id TEXT,
                route_short_name TEXT,
                route_long_name TEXT,
                route_type INT
            );
            CREATE TABLE stops (
                stop_id TEXT PRIMARY KEY,
                stop_name TEXT,
                stop_lat DOUBLE PRECISION,
                stop_lon DOUBLE PRECISION,
                geom GEOMETRY(Point, 4326)
            );
            CREATE TABLE calendar (
                service_id TEXT PRIMARY KEY,
                monday BOOLEAN, tuesday BOOLEAN, wednesday BOOLEAN,
                thursday BOOLEAN, friday BOOLEAN, saturday BOOLEAN, sunday BOOLEAN,
                start_date TEXT, end_date TEXT
            );
            CREATE TABLE trips (
                trip_id TEXT PRIMARY KEY,
                route_id TEXT REFERENCES routes(route_id),
                service_id TEXT REFERENCES calendar(service_id),
                trip_headsign TEXT
            );
            CREATE TABLE stop_times (
                trip_id TEXT REFERENCES trips(trip_id),
                stop_id TEXT REFERENCES stops(stop_id),
                stop_sequence INT,
                arrival_time INTERVAL,
                departure_time INTERVAL,
                PRIMARY KEY (trip_id, stop_sequence)
            );
        """)
    db.conn.commit()
    yield db
    db.close()

# test getting routes from a seeded temp routes.csv file
def test_integration_seed_and_get_all_routes(live_db, tmp_path):
    routes_csv = tmp_path / "routes.csv"
    routes_csv.write_text(
        "route_id,agency_id,route_short_name,route_long_name,route_type\n"
        "R1,AG1,10,Downtown Express,3\n"
        "R2,AG1,B,Bay Rail,2\n",
        encoding="utf-8",
    )

    live_db.seed_routes(str(routes_csv))
    routes = live_db.get_all_routes()

    assert len(routes) == 2
    assert routes[0].route_id == "R1"
    assert routes[0].route_type == 3

# test finding nearby stops from a seeded temp stops.csv file
def test_integration_seed_stops_and_find_nearest_postgis(live_db, tmp_path):
    stops_csv = tmp_path / "stops.csv"
    stops_csv.write_text(
        "stop_id,stop_name,stop_lat,stop_lon\n"
        "S_CLOSE,Reno Downtown,39.5296,-119.8138\n"
        "S_FAR,Sacramento Station,38.5841,-121.5006\n",
        encoding="utf-8",
    )

    live_db.seed_stops(str(stops_csv))
    nearest = live_db.find_nearest_stops(39.5300, -119.8140)

    assert len(nearest) == 2
    assert nearest[0][0] == "S_CLOSE"
    assert nearest[0][4] < 100  # PostGIS ST_Distance in meters

# tests that a direct trip can be formulated from data seeded
# from 6 temp csvs
def test_integration_full_gtfs_seed_and_direct_trip_lookup(live_db, tmp_path):
    (tmp_path / "agency.csv").write_text(
        "agency_id,agency_name,agency_url,agency_timezone\n"
        "AG1,RTC Washoe,https://example.com,America/Los_Angeles\n",
        encoding="utf-8",
    )
    (tmp_path / "routes.csv").write_text(
        "route_id,agency_id,route_short_name,route_long_name,route_type\n"
        "R1,AG1,1,Virginia Line,3\n",
        encoding="utf-8",
    )
    (tmp_path / "calendar.csv").write_text(
        "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
        "WK,1,1,1,1,1,0,0,20260101,20261231\n",
        encoding="utf-8",
    )
    (tmp_path / "stops.csv").write_text(
        "stop_id,stop_name,stop_lat,stop_lon\n"
        "S1,4th St Station,39.529,-119.813\n"
        "S2,Meadowood Mall,39.475,-119.784\n",
        encoding="utf-8",
    )
    (tmp_path / "trips.csv").write_text(
        "trip_id,route_id,service_id,trip_headsign\n"
        "T100,R1,WK,Southbound\n",
        encoding="utf-8",
    )
    (tmp_path / "stop_times.csv").write_text(
        "trip_id,stop_id,stop_sequence,arrival_time,departure_time\n"
        "T100,S1,1,08:00:00,08:01:00\n"
        "T100,S2,2,08:25:00,08:26:00\n",
        encoding="utf-8",
    )

    live_db.seed_agency(str(tmp_path / "agency.csv"))
    live_db.seed_routes(str(tmp_path / "routes.csv"))
    live_db.seed_calendar(str(tmp_path / "calendar.csv"))
    live_db.seed_stops(str(tmp_path / "stops.csv"))
    live_db.seed_trips(str(tmp_path / "trips.csv"))
    live_db.seed_stop_times(str(tmp_path / "stop_times.csv"))

    trips = live_db.find_direct_trips_by_id("S1", "S2")
    assert len(trips) == 1
    assert trips[0][0] == "1"
    assert trips[0][1] == "Southbound"
    assert trips[0][6] == "RTC Washoe"

# test reachable stops from seeded data
def test_integration_reachable_stops_and_schedule(live_db, tmp_path):
    (tmp_path / "routes.csv").write_text(
        "route_id,agency_id,route_short_name,route_long_name,route_type\n"
        "R1,AG1,1,Virginia Line,3\n",
        encoding="utf-8",
    )
    (tmp_path / "calendar.csv").write_text(
        "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
        "WK,1,1,1,1,1,0,0,20260101,20261231\n",
        encoding="utf-8",
    )
    (tmp_path / "stops.csv").write_text(
        "stop_id,stop_name,stop_lat,stop_lon\n"
        "S1,North Terminal,39.55,-119.81\n"
        "S2,Midtown Plaza,39.51,-119.80\n",
        encoding="utf-8",
    )
    (tmp_path / "trips.csv").write_text(
        "trip_id,route_id,service_id,trip_headsign\n"
        "T200,R1,WK,Midtown\n",
        encoding="utf-8",
    )
    (tmp_path / "stop_times.csv").write_text(
        "trip_id,stop_id,stop_sequence,arrival_time,departure_time\n"
        "T200,S1,1,09:00:00,09:00:00\n"
        "T200,S2,2,09:15:00,09:15:00\n",
        encoding="utf-8",
    )

    live_db.seed_routes(str(tmp_path / "routes.csv"))
    live_db.seed_calendar(str(tmp_path / "calendar.csv"))
    live_db.seed_stops(str(tmp_path / "stops.csv"))
    live_db.seed_trips(str(tmp_path / "trips.csv"))
    live_db.seed_stop_times(str(tmp_path / "stop_times.csv"))

    reachable = live_db.get_reachable_arrival_stops("S1", "Midtown")
    schedule = live_db.get_trip_schedule("T200")

    assert reachable == [("S2", "Midtown Plaza")]
    assert len(schedule) == 2
    assert schedule[1][1] == "Midtown Plaza"

# tests live positions from seeded data
def test_integration_realtime_manager_filters_against_real_db(live_db, tmp_path, monkeypatch):
    (tmp_path / "routes.csv").write_text(
        "route_id,agency_id,route_short_name,route_long_name,route_type\n"
        "R_BUS,AG1,5,Bus Route,3\n"
        "R_RAIL,AG1,9,Rail Route,2\n",
        encoding="utf-8",
    )
    (tmp_path / "calendar.csv").write_text(
        "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
        "WK,1,1,1,1,1,0,0,20260101,20261231\n",
        encoding="utf-8",
    )
    (tmp_path / "trips.csv").write_text(
        "trip_id,route_id,service_id,trip_headsign\n"
        "T_BUS,R_BUS,WK,Bus Trip\n"
        "T_RAIL,R_RAIL,WK,Rail Trip\n",
        encoding="utf-8",
    )
    live_db.seed_routes(str(tmp_path / "routes.csv"))
    live_db.seed_calendar(str(tmp_path / "calendar.csv"))
    live_db.seed_trips(str(tmp_path / "trips.csv"))

    feed = gtfs_realtime_pb2.FeedMessage()
    feed.header.gtfs_realtime_version = "2.0"
    feed.header.incrementality = gtfs_realtime_pb2.FeedHeader.FULL_DATASET
    for tid in ("T_BUS", "T_RAIL"):
        ent = feed.entity.add()
        ent.id = tid
        ent.vehicle.trip.trip_id = tid
        ent.vehicle.position.latitude = 39.52
        ent.vehicle.position.longitude = -119.81

    mock_resp = MagicMock()
    mock_resp.content = feed.SerializeToString()
    monkeypatch.setattr(CS333_FinalProject.requests, "get", lambda url: mock_resp)

    rt = RealtimeManager("dummy-key")
    buses = rt.get_live_positions(filter_type=3, db_manager=live_db)

    assert len(buses) == 1
    assert buses[0]["trip_id"] == "T_BUS"

# tests stat display from seeded data
def test_integration_search_stops_and_get_stats(live_db, tmp_path, capsys):
    (tmp_path / "agency.csv").write_text(
        "agency_id,agency_name,agency_url,agency_timezone\n"
        "AG1,RTC Washoe,https://example.com,America/Los_Angeles\n",
        encoding="utf-8",
    )
    (tmp_path / "routes.csv").write_text(
        "route_id,agency_id,route_short_name,route_long_name,route_type\n"
        "R1,AG1,1,Virginia Line,3\n",
        encoding="utf-8",
    )
    (tmp_path / "calendar.csv").write_text(
        "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,start_date,end_date\n"
        "WK,1,1,1,1,1,0,0,20260101,20261231\n",
        encoding="utf-8",
    )
    (tmp_path / "stops.csv").write_text(
        "stop_id,stop_name,stop_lat,stop_lon\n"
        "S1,4th Street Station,39.529,-119.813\n"
        "S2,University Ridge,39.545,-119.816\n",
        encoding="utf-8",
    )
    (tmp_path / "trips.csv").write_text(
        "trip_id,route_id,service_id,trip_headsign\n"
        "T1,R1,WK,Northbound\n",
        encoding="utf-8",
    )
    (tmp_path / "stop_times.csv").write_text(
        "trip_id,stop_id,stop_sequence,arrival_time,departure_time\n"
        "T1,S1,1,07:30:00,07:30:00\n"
        "T1,S2,2,07:42:00,07:42:00\n",
        encoding="utf-8",
    )

    live_db.seed_agency(str(tmp_path / "agency.csv"))
    live_db.seed_routes(str(tmp_path / "routes.csv"))
    live_db.seed_calendar(str(tmp_path / "calendar.csv"))
    live_db.seed_stops(str(tmp_path / "stops.csv"))
    live_db.seed_trips(str(tmp_path / "trips.csv"))
    live_db.seed_stop_times(str(tmp_path / "stop_times.csv"))

    matches = live_db.search_stops("street")
    assert matches == [("S1", "4th Street Station")]

    live_db.get_stats()
    out = capsys.readouterr().out
    assert "Routes      : 1 rows" in out
    assert "Stops       : 2 rows" in out
    assert "Stop_times  : 2 rows" in out