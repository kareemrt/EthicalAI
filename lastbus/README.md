# lastbus

**When a bus timetable changes, who can no longer get there *and back*?**

Give `lastbus` the current timetable, the proposed one, and the places people have to be: a hospital
shift, a dialysis chair, a supermarket. It reports which homes lose the round trip, why, and which few
withdrawn trips would win back the most of them.

It needs Python 3.10+ and nothing else. It runs offline, and no data leaves your machine.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/report-dark.png">
  <img src="docs/report-light.png" alt="Report for the demo town. A map shows orange diamonds along the southern route, where 980 of 2,280 people lose the round trip to a hospital day shift. A table lists each block, and a list names three trips to restore first.">
</picture>

## Why it matters

Among US adults without a car, 21% of those with fair or poor transit nearby skipped health care they
needed because of transport. With good transit it was 9%
([Urban Institute / RWJF, 2022 data][rwjf]). Meanwhile agencies are cutting: Portland's TriMet, facing
a $300 million annual gap, said in 2025 it would need to reduce service by at least 10%
([Metro Magazine][trimet]).

A cut is often described by its size: "22% fewer trips". That hides who is hurt. Losing the 20:00 bus
does not make a nurse's day slightly worse; it means they cannot take the shift, even though the
morning bus still runs. So `lastbus` checks both legs, at the hours people really travel.

## Try it

```bash
git clone -b claude/elegant-meitner-7v9dql https://github.com/kareemrt/EthicalAI.git
cd EthicalAI/lastbus
python -m lastbus examples/before.zip examples/after.zip \
    --places examples/places.csv --homes examples/homes.csv \
    --date 2026-03-04 --html report.html
```

The demo town, Millbrook, is invented. Its plan drops 22% of trips. Part of the output:

```text
Hospital day shift  (there by 07:00, leave 19:00)
  2,280 people could make the round trip; 980 no longer can (43%). Slower: 0. Gained: 0.
    - Block 30: no way home (was: left 06:12, home 20:09)
    ...
Withdrawn trips worth restoring first (running total)
  1. Route 3 20:00 to Riverside: 980 of 5,480 lost round trips won back
  2. Route 3 21:30 to Riverside: 1,960 of 5,480 lost round trips won back
  3. Route 3 05:30 to Central: 2,940 of 5,480 lost round trips won back
```

The plan withdraws 48 trips. Putting back three of them wins back 54% of the lost round trips.

## Use it on your town

1. **Get the timetables.** Most agencies publish theirs as a GTFS zip; the
   [Mobility Database](https://mobilitydatabase.org) lists many. Ask the agency for the proposed one.
2. **List the places** in a CSV. If `leave_after` is earlier than `arrive_by`, it means the next day,
   so night shifts work.

   ```csv
   name,lat,lon,arrive_by,leave_after
   Dialysis clinic,44.0378,-89.9825,06:30,11:00
   Warehouse night shift,44.0,-90.0525,22:00,06:00
   ```
3. **Optionally list homes** (`name,lat,lon,people`), for example census block centres with the number
   of households without a car. Without this file, every stop counts once.

No proposed feed yet? Compare two days of the same one to see what Sundays take away:
`python -m lastbus feed.zip feed.zip --date 2027-01-13 --after-date 2027-01-17 --places places.csv`

| Option | Default | Meaning |
|---|---|---|
| `--date` | required | Day to check |
| `--after-date` | same day | Day to use in the second feed, if its dates differ |
| `--homes` | every stop | Homes, weighted by people |
| `--max-minutes` | 90 | Longest acceptable leg, door to door, waiting included |
| `--max-walk` | 10 | Longest single walk, in minutes |
| `--restore` | 3 | How many trips to suggest; 0 skips the search |
| `--html`, `--csv` | off | Write a one-file report, or every home and place as rows |

**Reading the result.** *Lost*: the round trip worked and now does not. *Slower*: it still works but
takes at least 20 minutes more in total. *Gained*, *kept* and *never had it* are what they sound like.
Totals count round trips, so a person who loses two places counts twice.

## How it works

```mermaid
flowchart LR
    A[Before feed] --> G[gtfs.py<br>trips on that day]
    B[After feed] --> G
    G --> R[router.py<br>latest way there,<br>earliest way home]
    P[Places and homes] --> R
    R --> C[compare.py<br>lost, slower, gained]
    C --> F[compare.py<br>which trips to restore]
    C --> O[report.py<br>text, HTML, CSV]
    F --> O
```

- **One scan answers every home.** A backward
  [Connection Scan](https://arxiv.org/abs/1703.05997) finds the latest departure from every stop that
  still arrives on time. The trip home is the same scan on a timetable with time reversed.
- **Stops match by location**, not ID, so renumbered stops do not look like cuts. Someone whose stop
  closed can still walk to the next one.
- **Restoring trips is a greedy search.** It adds back the withdrawn trip that repairs the most
  broken legs, then repeats. The picks are good, not provably the best set.

### Codebase

```text
lastbus/
├── lastbus/
│   ├── __main__.py   command line, reads the CSV files
│   ├── gtfs.py       feed -> trips on one day (calendars, night buses, frequencies)
│   ├── router.py     walking and the connection scan
│   ├── compare.py    before vs after, and the trips worth restoring
│   └── report.py     text, CSV and HTML output
├── examples/         the invented town, and make_demo.py that builds it
├── tests/            run with: python -m unittest
└── docs/             screenshots
```

To change what counts as a loss, edit `status()` in `compare.py`. To change walking speed or transfer
time, see `Near` and `Network` in `router.py`.

## How it was checked

- **Against brute force.** On 120 random networks, every result matches a separate, much slower
  search. On 80 more, the first trip suggested is as good as the best found by trying them all.
- **On real feeds.** Comparing a Wednesday with a Sunday (13 and 17 January 2027) for one approximate
  hospital location per city, with a day and a night shift. This tests speed and parsing; it is not a
  study of those cities.

| Feed | Stops losing the day shift on Sunday | Time, with 3 suggestions |
|---|---|---|
| Halifax Transit | 314 of 1,627 | 7 s |
| TriMet, Portland | 1,090 of 4,471 | 32 s |
| MBTA, Boston | 1,717 of 5,551 | 81 s |

With `--restore 0`, the TriMet and MBTA runs each took about 11 s.

## Limits

- **It trusts the timetable.** Late, full or cancelled buses are not modelled, so real access is worse.
- **Walks are straight lines plus 30%.** It cannot see rivers, motorways or missing pavements.
- **It does not check wheelchair access**, fares, or on-demand and paratransit service.
- **Suggestions ignore cost.** Restoring a trip needs a vehicle and a driver. Treat the list as
  questions for the agency.
- **It is not a legal equity analysis**, such as a US Title VI review, though the CSV can feed one.

For street-level routing and region-wide accessibility modelling, use
[r5py](https://github.com/r5py/r5py) or [Conveyal R5](https://github.com/conveyal/r5). `lastbus`
answers one narrower question with much less setup.

[rwjf]: https://rwjf.org/en/insights/our-research/2023/04/more-than-one-in-five-adults-with-limited-public-transit-access-forgo-healthcare-because-of-transportation-barriers.html
[trimet]: https://www.metro-magazine.com/10247999/survey-open-houses-to-guide-trimet-service-reductions
