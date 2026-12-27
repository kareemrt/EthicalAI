import tempfile
import unittest
from datetime import date
from pathlib import Path

from lastbus.gtfs import FeedError, load, seconds

DAY = date(2026, 3, 4)  # a Wednesday
BASE = {
    "stops.txt": "stop_id,stop_name,stop_lat,stop_lon\nA,Alder,44,-63\nB,Birch,44.01,-63\n"
                 "C,Cedar,44.02,-63\nX,No place,,\n",
    "routes.txt": "route_id,route_short_name,route_long_name\nr,,Coast Line\n",
    "calendar.txt": "service_id,monday,tuesday,wednesday,thursday,friday,saturday,sunday,"
                    "start_date,end_date\nwk,1,1,1,1,1,0,0,20260101,20261231\n",
    "trips.txt": "route_id,service_id,trip_id,trip_headsign\nr,wk,t,Pier\n",
    "stop_times.txt": "trip_id,arrival_time,departure_time,stop_id,stop_sequence\n"
                      "t,08:20:00,08:20:00,C,30\nt, 8:00:00, 8:00:00,A,1\nt,,,B,7\n",
}


class Loading(unittest.TestCase):
    def load(self, day=DAY, start=0, end=86400, **changes):
        with tempfile.TemporaryDirectory() as folder:
            for name, body in (BASE | {k + ".txt": v for k, v in changes.items()}).items():
                Path(folder, name).write_text(body, encoding="utf-8-sig")
            return load(folder, day, start, end)

    def test_orders_stops_and_fills_blank_times(self):
        trip, = self.load().trips
        self.assertEqual([c.arr for c in trip.calls], [28800, 29400, 30000])
        self.assertEqual((trip.route, trip.headsign), ("Coast Line", "Pier"))

    def test_calendar_exceptions(self):
        with self.assertRaises(FeedError):
            self.load(date(2026, 3, 7))
        with self.assertRaises(FeedError):
            self.load(calendar_dates="service_id,date,exception_type\nwk,20260304,2\n")
        added = self.load(date(2026, 3, 7),
                          calendar_dates="service_id,date,exception_type\nwk,20260307,1\n")
        self.assertEqual(len(added.trips), 1)

    def test_yesterdays_night_bus_counts_this_morning(self):
        late = BASE["stop_times.txt"].replace("08:", "24:").replace(" 8:", "24:")
        self.assertEqual([t.calls[0].dep for t in self.load(stop_times=late, end=7200).trips], [0])
        monday = self.load(date(2026, 3, 2), stop_times=late, end=7200)
        self.assertEqual(monday.trips, [])  # Sunday had no service

    def test_frequencies_repeat_the_trip(self):
        feed = self.load(frequencies="trip_id,start_time,end_time,headway_secs\n"
                                     "t,06:00:00,07:00:00,1200\n")
        self.assertEqual([t.calls[0].dep for t in feed.trips], [21600, 22800, 24000])

    def test_no_pickup_and_no_drop_off(self):
        rows = ("trip_id,arrival_time,departure_time,stop_id,stop_sequence,pickup_type,"
                "drop_off_type\nt,8:00:00,8:00:00,A,1,0,1\nt,8:20:00,8:20:00,C,2,1,0\n")
        calls = self.load(stop_times=rows).trips[0].calls
        self.assertEqual([(c.board, c.alight) for c in calls], [(True, False), (False, True)])

    def test_bad_input_is_explained(self):
        with self.assertRaises(FeedError):
            load("/nonexistent.zip", DAY, 0, 1)
        for text in ("7", "7:75", "-1:00", "noon"):
            with self.assertRaises(ValueError):
                seconds(text)


if __name__ == "__main__":
    unittest.main()
