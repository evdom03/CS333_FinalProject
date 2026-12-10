import psycopg
import csv

from google.transit import gtfs_realtime_pb2
import requests

from datetime import datetime, timedelta

# Standard GTFS mapping for transport modes
TRANSPORT_MODES = {
    0: "Tram",
    1: "Subway",
    2: "Rail",
    3: "Bus",
    4: "Ferry",
    5: "Cable Car",
    6: "Gondola",
    7: "Funicular"
}

# class to hold "route" information
class Route:
    def __init__(self, route_id, short_name, long_name, route_type):
        self.route_id = route_id
        self.short_name = short_name
        self.long_name = long_name
        self.route_type = route_type

    def __repr__(self):
        return f"Route(ID: {self.route_id}, Name: {self.short_name} - {self.long_name})"

# class to hold "stop" information
class Stop:
    def __init__(self, stop_id, name, lat, lon):
        self.stop_id = stop_id
        self.name = name
        self.lat = lat
        self.lon = lon

    def __repr__(self):
        return f"Stop({self.stop_id}: {self.name} @ {self.lat}, {self.lon})"

# class to hold "trip" information
class Trip:
    def __init__(self, trip_id, route_id, service_id, headsign):
        self.trip_id = trip_id
        self.route_id = route_id
        self.service_id = service_id
        self.headsign = headsign

    def __repr__(self):
        return f"Trip({self.trip_id} on Route {self.route_id} -> {self.headsign})"

# class to hold "calendar" information
class Calendar:
    def __init__(self, service_id, monday, tuesday, wednesday, thursday, friday, saturday, sunday, start_date, end_date):
        self.service_id = service_id
        self.days = [monday, tuesday, wednesday, thursday, friday, saturday, sunday]
        self.start_date = start_date
        self.end_date = end_date

# manages connection to database
class DatabaseManager:
    def __init__(self, dbname, user, password):
        self.dbname = dbname
        self.user = user
        self.password = password
        self.conn = None

    def connect(self):
        try:
            self.conn = psycopg.connect(
                dbname=self.dbname,
                user=self.user,
                password=self.password
            )
            print("DB connection successful.")
            return True
        except Exception as e:
            print(f"Error connecting to the database: {e}")
            return False

    # method to get all routes from database as list
    def get_all_routes(self):
        routes_list = []
        with self.conn.cursor() as cur:
            cur.execute("SELECT route_id, route_short_name, route_long_name, route_type FROM routes;")
            rows = cur.fetchall()
            
            for row in rows:
                new_route = Route(
                    route_id=row[0], 
                    short_name=row[1], 
                    long_name=row[2], 
                    route_type=row[3]
                )
                routes_list.append(new_route)
                
        return routes_list

    # method to seed routes table from csv file
    # rougly 4500 routes
    def seed_routes(self, file_path):
        print(f"Opening {file_path}...")
        count = 0
        try:
            with open(file_path, mode='r', encoding='utf-8-sig') as f:
                reader = csv.DictReader(f)
                with self.conn.cursor() as cur:
                    for row in reader:
                        # get only the 5 needed columns as strings, ignore rest
                        cur.execute("""
                            INSERT INTO routes (route_id, agency_id, route_short_name, route_long_name, route_type)
                            VALUES (%s, %s, %s, %s, %s)
                            ON CONFLICT (route_id) DO UPDATE SET agency_id = EXCLUDED.agency_id;
                        """, (
                            row['route_id'], 
                            row['agency_id'],
                            row['route_short_name'], 
                            row['route_long_name'], 
                            int(row['route_type']) # convert to int for table type matching
                        ))
                        count += 1
                
                    self.conn.commit()
                    print(f"Successfully seeded {count} routes.")
        except Exception as e:
            print(f"Error seeding routes: {e}")
            self.conn.rollback() # undo if error

    # method to seed stops table from csv file
    # use executemany because there's like 130000 stops
    def seed_stops(self, file_path):
        print(f"Bulk loading stops from {file_path}...")
        try:
            with open(file_path, mode='r', encoding='utf-8-sig') as f:
                reader = csv.DictReader(f)
                # collect everything first
                data = [
                    (
                        row['stop_id'], 
                        row['stop_name'], 
                        float(row['stop_lat']), 
                        float(row['stop_lon']),
                        float(row['stop_lon']), 
                        float(row['stop_lat'])
                    ) for row in reader
                ]

                with self.conn.cursor() as cur:
                    # insert in one go
                    cur.executemany("""
                        INSERT INTO stops (stop_id, stop_name, stop_lat, stop_lon, geom)
                        VALUES (%s, %s, %s, %s, ST_SetSRID(ST_MakePoint(%s, %s), 4326))
                        ON CONFLICT (stop_id) DO NOTHING;
                    """, data)
                
                    self.conn.commit()
                    print(f"Successfully seeded {len(data)} stops.")
        except Exception as e:
            print(f"Error: {e}")
            self.conn.rollback()

    # method to seed trips table from csv file
    # chunking for rougly 370000 trips because that's a lot
    def seed_trips(self, file_path):
        print(f"Bulk loading trips from {file_path}...")
        try:
            with open(file_path, mode='r', encoding='utf-8-sig') as f:
                reader = csv.DictReader(f)
                chunk_size = 10000
                chunk = []
                total_processed = 0
                
                with self.conn.cursor() as cur:
                    for row in reader:
                        # get 6 parameters
                        chunk.append((
                            row['trip_id'], row['route_id'], row['service_id'], row['trip_headsign'],
                            row['route_id'], row['service_id']
                        ))
                        
                        if len(chunk) >= chunk_size:
                            cur.executemany("""
                                INSERT INTO trips (trip_id, route_id, service_id, trip_headsign)
                                SELECT %s, %s, %s, %s
                                WHERE EXISTS (SELECT 1 FROM routes WHERE route_id = %s)
                                  AND EXISTS (SELECT 1 FROM calendar WHERE service_id = %s)
                                ON CONFLICT (trip_id) DO NOTHING;
                            """, chunk)
                            total_processed += len(chunk)
                            self.conn.commit()
                            print(f"Processed {total_processed:,} trips...")
                            chunk = []

                    if chunk:
                        cur.executemany("""
                            INSERT INTO trips (trip_id, route_id, service_id, trip_headsign)
                            SELECT %s, %s, %s, %s
                            WHERE EXISTS (SELECT 1 FROM routes WHERE route_id = %s)
                              AND EXISTS (SELECT 1 FROM calendar WHERE service_id = %s)
                            ON CONFLICT (trip_id) DO NOTHING;
                        """, chunk)
                        total_processed += len(chunk)
                        self.conn.commit()

                print(f"Finished. Attempted to seed {total_processed:,} total trips.")
                self.get_stats() 
        except Exception as e:
            print(f"Error: {e}")
            self.conn.rollback()

    # method to seed calendar table from csv file
    # roughly 11000 calendar schedules, no chunking because this was fast enough
    def seed_calendar(self, file_path):
        print(f"Opening calendar file: {file_path}...")
        count = 0
        try:
            with open(file_path, mode='r', encoding='utf-8-sig') as f:
                reader = csv.DictReader(f)
                with self.conn.cursor() as cur:
                    for row in reader:
                        cur.execute("""
                            INSERT INTO calendar (service_id, monday, tuesday, wednesday, thursday, friday, saturday, sunday, start_date, end_date)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                            ON CONFLICT (service_id) DO NOTHING;
                        """, (
                            row['service_id'],
                            row['monday'] == '1',
                            row['tuesday'] == '1',
                            row['wednesday'] == '1',
                            row['thursday'] == '1',
                            row['friday'] == '1',
                            row['saturday'] == '1',
                            row['sunday'] == '1',
                            row['start_date'],
                            row['end_date']
                        ))
                        count += 1
                    self.conn.commit()
                    print(f"Successfully seeded {count} calendar schedules.")
        except Exception as e:
            print(f"Error seeding calendar: {e}")
            self.conn.rollback()

    # method to seed stop_times table from csv file
    # chunking and filtering out invalid data, WHERE EXISTS is slow because file is 2.6 GB
    # just put everything in temp table and delete invalid rows, then copy into final table
    def seed_stop_times(self, file_path):
        print(f"Starting import from {file_path}...")
        try:
            with open(file_path, mode='r', encoding='utf-8-sig') as f:
                reader = csv.DictReader(f)
                chunk_size = 20000 
                chunk = []
                total_count = 0
                
                with self.conn.cursor() as cur:
                    for row in reader:
                        arrival = row['arrival_time'] if row['arrival_time'].strip() != "" else None
                        departure = row['departure_time'] if row['departure_time'].strip() != "" else None
                        
                        # 7 params
                        chunk.append((
                            row['trip_id'], 
                            row['stop_id'], 
                            int(row['stop_sequence']), 
                            arrival, 
                            departure,
                            row['trip_id'],
                            row['stop_id']
                        ))
                        
                        if len(chunk) >= chunk_size:
                            cur.executemany("""
                                INSERT INTO stop_times (trip_id, stop_id, stop_sequence, arrival_time, departure_time)
                                SELECT %s, %s, %s, %s, %s
                                WHERE EXISTS (SELECT 1 FROM trips WHERE trip_id = %s)
                                  AND EXISTS (SELECT 1 FROM stops WHERE stop_id = %s)
                                ON CONFLICT DO NOTHING;
                            """, chunk)
                            
                            total_count += cur.rowcount
                            self.conn.commit()
                            print(f"Progress: {total_count:,} valid stop_times inserted...")
                            chunk = []
                    
                    if chunk:
                        cur.executemany("""
                            INSERT INTO stop_times (trip_id, stop_id, stop_sequence, arrival_time, departure_time)
                            SELECT %s, %s, %s, %s, %s
                            WHERE EXISTS (SELECT 1 FROM trips WHERE trip_id = %s)
                              AND EXISTS (SELECT 1 FROM stops WHERE stop_id = %s)
                            ON CONFLICT DO NOTHING;
                        """, chunk)
                        self.conn.commit()

            print("Import Complete!")
            self.get_stats()
        except Exception as e:
            print(f"Stopping import due to error: {e}")
            self.conn.rollback()

    # method to seed agencies
    def seed_agency(self, csv_path):
        with open(csv_path, 'r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            with self.conn.cursor() as cur:
                for row in reader:
                    cur.execute("""
                        INSERT INTO agency (agency_id, agency_name, agency_url, agency_timezone)
                        VALUES (%s, %s, %s, %s)
                        ON CONFLICT (agency_id) DO NOTHING;
                    """, (row.get('agency_id'), row.get('agency_name'), 
                          row.get('agency_url'), row.get('agency_timezone')))
                self.conn.commit()

    # view current db contents
    def get_stats(self):
        print("\n--- Database Contents ---")
        tables = ['routes', 'stops', 'calendar', 'trips', 'stop_times', 'agency']
        try:
            with self.conn.cursor() as cur:
                for table in tables:
                    cur.execute(f"SELECT COUNT(*) FROM {table};")
                    count = cur.fetchone()[0]
                    print(f"{table.capitalize():<12}: {count:,} rows")
            print("----------------------\n")
        except Exception as e:
            print(f"Error fetching stats: {e}")

    # get route info by id, can get from routes.csv
    def search_route_by_id(self, route_id):
        try:
            with self.conn.cursor() as cur:
                cur.execute("SELECT route_short_name, route_long_name FROM routes WHERE route_id = %s;", (route_id,))
                result = cur.fetchone()
                if result:
                    print(f"Found Route: {result[0]} - {result[1]}")
                else:
                    print(f"Route {route_id} not found in database.")
        except Exception as e:
            print(f"Search error: {e}")

    # get the schedule of stops for a trip_id
    def get_trip_schedule(self, trip_id):
        try:
            with self.conn.cursor() as cur:
                # get stop seq, name, arrival time from stop times table,
                # join with stops with matching stop id,
                # filter trip id, order by stop sequence
                cur.execute("""
                    SELECT st.stop_sequence, s.stop_name, st.arrival_time
                    FROM stop_times st
                    JOIN stops s ON st.stop_id = s.stop_id
                    WHERE st.trip_id = %s
                    ORDER BY st.stop_sequence;
                """, (trip_id,))
                return cur.fetchall()
        except Exception as e:
            print(f"Database lookup error: {e}")
            return []

    # method to find direct trips between two stops by their ids
    def find_direct_trips_by_id(self, start_id, end_id):
        # get trips where start stop is before end stop in the same trip, also get route short name and trip headsign for display
        # left join so if no agency it just becomes unknown
        query = """
            SELECT DISTINCT 
                r.route_short_name, 
                t.trip_headsign, 
                st_start.arrival_time AS dept_time, 
                st_end.arrival_time AS dest_time,
                (SELECT MIN(arrival_time) FROM stop_times WHERE trip_id = t.trip_id) as trip_start,
                (SELECT MAX(arrival_time) FROM stop_times WHERE trip_id = t.trip_id) as trip_end,
                a.agency_name
            FROM stop_times st_start
            JOIN stop_times st_end ON st_start.trip_id = st_end.trip_id
            JOIN trips t ON st_start.trip_id = t.trip_id
            JOIN routes r ON t.route_id = r.route_id
            LEFT JOIN agency a ON r.agency_id = a.agency_id 
            WHERE st_start.stop_id = %s 
              AND st_end.stop_id = %s
              AND st_start.stop_sequence < st_end.stop_sequence
            ORDER BY st_start.arrival_time
            LIMIT 15;
        """
        try:
            with self.conn.cursor() as cur:
                cur.execute(query, (start_id, end_id))
                return cur.fetchall()
        except Exception as e:
            print(f"Detailed Trip lookup error: {e}")
            return []

    # method to search for stops similar to search term
    # forces user to pick one of the actual stop names
    def search_stops(self, search_term):
        query = "SELECT stop_id, stop_name FROM stops WHERE stop_name ILIKE %s LIMIT 10;"
        try:
            with self.conn.cursor() as cur:
                cur.execute(query, (f"%{search_term}%",))
                return cur.fetchall()
        except Exception as e:
            print(f"Stop search error: {e}")
            return []

    # method to only give arrival stops that are reachable from departure stop matching search term
    def get_reachable_arrival_stops(self, departure_stop_id, search_term):
        query = """
            SELECT DISTINCT s.stop_id, s.stop_name
            FROM stop_times st1
            JOIN stop_times st2 ON st1.trip_id = st2.trip_id
            JOIN stops s ON st2.stop_id = s.stop_id
            WHERE st1.stop_id = %s 
              AND st2.stop_sequence > st1.stop_sequence
              AND s.stop_name ILIKE %s
            ORDER BY s.stop_name
            LIMIT 15;
        """
        try:
            with self.conn.cursor() as cur:
                cur.execute(query, (departure_stop_id, f"%{search_term}%"))
                return cur.fetchall()
        except Exception as e:
            print(f"Reachable stops error: {e}")
            return []

    # method to find nearest stops given latitude and longitude
    def find_nearest_stops(self, lat, lon):
        # Using PostGIS ST_Distance to calculate distance between stop geom and user location since using PostGIS anyway
        query = """
            SELECT stop_id, stop_name, stop_lat, stop_lon,
                   ST_Distance(
                       geom::geography, 
                       ST_SetSRID(ST_MakePoint(%s, %s), 4326)::geography
                   ) AS distance_meters
            FROM stops
            ORDER BY distance_meters
            LIMIT 5;
        """
        try:
            with self.conn.cursor() as cur:
                # IMPORTANT: longitude must come before latitude for ST_MakePoint
                cur.execute(query, (lon, lat)) 
                return cur.fetchall()
        except Exception as e:
            print(f"Proximity search error: {e}")
            return []

    def close(self):
        if self.conn:
            self.conn.close()
            print("Database connection closed.")

class RealtimeManager:
    def __init__(self, api_key):
        self.api_key = api_key
        self.base_url = "https://api.511.org/transit"

    def get_live_positions(self, filter_type=None, db_manager=None):
        url = f"{self.base_url}/vehiclepositions?api_key={self.api_key}&agency=RG"
        try:
            response = requests.get(url)
            feed = gtfs_realtime_pb2.FeedMessage()
            feed.ParseFromString(response.content)
            
            live_data = []
            for entity in feed.entity:
                if entity.HasField('vehicle'):
                    v = entity.vehicle
                    t_id = v.trip.trip_id
                    
                    if filter_type is not None and db_manager is not None:
                        with db_manager.conn.cursor() as cur:
                            # get route type for the trip, skip if not matching filter
                            cur.execute("""
                                SELECT r.route_type FROM trips t 
                                JOIN routes r ON t.route_id = r.route_id 
                                WHERE t.trip_id = %s
                            """, (t_id,))
                            res = cur.fetchone()
                            if not res or res[0] != filter_type:
                                continue

                    live_data.append({
                        'trip_id': t_id,
                        'lat': v.position.latitude,
                        'lon': v.position.longitude
                    })
            return live_data
        except Exception as e:
            print(f"API Error: {e}")
            return []

def main():
    DB_NAME = "ca_transit"
    USER = "postgres"
    PASS = "3ll1s0nD"

    db_manager = DatabaseManager(DB_NAME, USER, PASS)

    if db_manager.connect():
        
        print("System is ready.")

        while True:
            print("\n--- Main Menu ---")
            print("DEMO LINE TO SHOW CHANGES")
            print("1.) Seed All Data")
            print("2.) Check Database Stats")
            print("3.) Search for a Route")
            print("4.) Check Live Positions (511.org API)")
            print("5.) Find Direct Trips Between Two Stops")
            print("6.) Find Nearest Stops (Proximity Search)")
            print("7.) Exit")
            choice = input("Select an option: ")

            if choice == '1':
                db_manager.seed_routes('routes.csv')
                db_manager.seed_stops('stops.csv')
                db_manager.seed_calendar('calendar.csv')
                db_manager.seed_trips('trips.csv')
                db_manager.seed_stop_times('stop_times.csv')
                db_manager.seed_agency('agency.csv')
                pass

            elif choice == '2':
                db_manager.get_stats()

            elif choice == '3':
                rid = input("Enter Route ID to look up: ")
                db_manager.search_route_by_id(rid)

            elif choice == '4':
                api_key = "8fa0ffdb-ea08-4416-b90d-f749eeeb12de"
                rt = RealtimeManager(api_key)
                
                print("\n--- Live Vehicle Filter ---")
                do_filter = input("Filter by transit type? (y/n): ").lower()
                
                selected_type = None
                if do_filter == 'y':
                    print("\nAvailable Types:")
                    for code, name in TRANSPORT_MODES.items():
                        print(f"{code}: {name}")
                    try:
                        selected_type = int(input("Enter type code: "))
                    except ValueError:
                        print("Invalid code, showing all.")

                print("Fetching live data...")
                live_buses = rt.get_live_positions(filter_type=selected_type, db_manager=db_manager)
                
                if live_buses:
                    mode_name = TRANSPORT_MODES.get(selected_type, "All")
                    print(f"\nFound {len(live_buses)} active {mode_name} vehicles:")
                    for bus in live_buses[:10]: # Max 10, may be less if filter or invalid data hit for current trips
                        schedule = db_manager.get_trip_schedule(bus['trip_id'])
                        if schedule:
                            print(f"Trip: {bus['trip_id']:<15} | Next: {schedule[0][1]} @ {schedule[0][2]}")
                else:
                    print("No matching live vehicles found.")

            elif choice == '5':
                # pick departure stop
                # initial search
                s1 = input("\nDeparture Stop (search name): ")
                m1 = db_manager.search_stops(s1)
                if not m1: 
                    print("No stops found.")
                    continue
                for i, m in enumerate(m1): print(f"{i}.) {m[1]}")
                # select from results
                start_index = input("Select Departure: ")
                if not start_index.isdigit(): continue
                start_id = m1[int(start_index)][0]

                # pick arrival stop
                s2 = input(f"\nSearch for arrival stop reachable from {m1[int(start_index)][1]}: ")
                # only get reachable ones from arrival stop
                m2 = db_manager.get_reachable_arrival_stops(start_id, s2)
                
                if not m2:
                    print("No reachable stops found matching that name.")
                    continue
                
                for i, m in enumerate(m2): print(f"{i}.) {m[1]}")
                # pick valid one from results
                end_index = input("Select Arrival: ")
                if not end_index.isdigit(): continue
                end_id = m2[int(end_index)][0]

                # show trips between the two
                results = db_manager.find_direct_trips_by_id(start_id, end_id)
                if results:
                    now = datetime.now()
                    current_time_td = timedelta(hours=now.hour, minutes=now.minute, seconds=now.second)

                    print(f"\n--- Results for {m1[int(start_index)][1]} ---")
                    # Adjust header for the agency info
                    print(f"{'AGENCY':<12} | {'ROUTE':<8} | {'DEPARTURE':<10} | {'COUNTDOWN':<12} | {'TRIP PROGRESS'}")
                    print("-" * 85)

                    for res in results:
                        raw_agency = res[6] if res[6] else "Unknown"
                        agency_name = raw_agency[:12]
                        route_name = res[0]
                        sched_dept_td = res[2]
                        trip_start_td = res[4]
                        trip_end_td = res[5]

                        time_diff = sched_dept_td - current_time_td
                        minutes_left = int(time_diff.total_seconds() // 60)
                        if minutes_left < 0: countdown = "Departed"
                        elif minutes_left == 0: countdown = "ARRIVING"
                        else: countdown = f"{minutes_left} min"

                        # progress bar for visibility
                        total_duration = (trip_end_td - trip_start_td).total_seconds()
                        elapsed = (current_time_td - trip_start_td).total_seconds()
                        percent = max(0, min(1, elapsed / total_duration)) if total_duration > 0 else 0
                        bar_length = 10
                        filled = int(bar_length * percent)
                        bar = "=" * filled + ">" + "-" * (max(0, bar_length - filled - 1))
                        progress_str = f"[{bar}] {int(percent*100)}%"

                        dept_str = str(sched_dept_td)[:8]

                        print(f"{agency_name:<12} | {route_name:<8} | {dept_str:<10} | {countdown:<12} | {progress_str}")
                else:
                    print("No direct trips found.")

            elif choice == '6':
                print("\n--- Find Nearest Stops ---")
                try:
                    user_lat = float(input("Enter your Latitude (e.g. 38.24): "))
                    user_lon = float(input("Enter your Longitude (e.g. -122.03): "))
                    
                    nearby = db_manager.find_nearest_stops(user_lat, user_lon)
                    
                    if nearby:
                        print(f"\n{'STOP NAME':<40} | {'DISTANCE':<15}")
                        print("-" * 60)
                        for stop in nearby:
                            dist_meters = stop[4]
                            
                            if dist_meters >= 1000:
                                dist_str = f"{dist_meters / 1000:.2f} km"
                            else:
                                dist_str = f"{int(dist_meters)} m"
                                
                            print(f"{stop[1]:<40} | {dist_str:<15}")
                    else:
                        print("No stops found.")
                except ValueError:
                    print("Invalid input. Please enter numeric coordinates.")

            elif choice == '7':
                print("Exiting program...")
                break

        db_manager.close()
        

if __name__ == "__main__":
    main()