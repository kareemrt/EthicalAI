# everyoneout

**Get every neighbour out before the deadline, or find out early who needs help.**

When a fire or flood is coming, "leave now" only works for people who can. everyoneout matches
the cars you have with the people who can't leave on their own: those with no car, those who can't
drive, and those who must travel in a wheelchair. It prints one sheet per driver. If someone can't
be reached in time, it names them, says why, and works out the smallest extra help that would fix it.

It runs on a laptop with no internet, no account and nothing to install beyond Python.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/plan-dark.png">
  <img src="docs/plan-light.png" alt="A plan for the invented town of Millbrook. 31 of 36 people are out by 15:54 and 5 are left behind. A red box names three homes without a ride and says one more wheelchair van, on the road by 14:40, would fix it. Below are a timeline of trips for four vehicles and a map.">
</picture>

## Why this matters

- Of the 30 people who died in the January 2025 Los Angeles fires, all but two were
  [over 60 or disabled](https://www.sfchronicle.com/health/aging-longevity/article/disaster-risk-older-adults-20339638.php).
  Their average age was 77.
- In a UN survey of 6,342 people with disabilities in 132 countries, only 39% said they could evacuate
  without difficulty [even with enough warning](https://www.undrr.org/report/2023-gobal-survey-report-on-persons-with-disabilities-and-disasters).
  Another 6% could not leave on their own at all.

Neighbourhood groups, care homes and volunteer drivers often fill this gap with a phone and a
notepad. The hard part is that cars make several trips, only some take wheelchairs, and time runs out.

## Try it

You need Python 3.9 or newer.

```bash
cd everyoneout
python -m everyoneout examples/millbrook --now 14:00 --deadline 16:00 --html plan.html
```

```
Millbrook: 14:00 to 16:00

31 of 36 people out by 15:54. 5 left behind.

NO RIDE. Get these people help now:
  The Tran household (2 seats + 1 wheelchair): suitable vehicles are all busy with other homes
  Old Mill flat 5 (1 wheelchair): suitable vehicles are all busy with other homes
  Ravi Menon (1 wheelchair): suitable vehicles are all busy with other homes
...
SMALLEST FIX FOUND, any one of:
  1 more wheelchair van (3 seats, 2 wheelchair spaces), on the road by 14:40
```

One more ordinary car would not have been enough. That is worth knowing at 14:00, not at 15:30.

`plan.html` prints with one page per driver. A driver's page names only their own passengers.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/sheet-dark.png">
  <img src="docs/sheet-light.png" alt="The Community van driver's sheet: arrival times, names, addresses, seats needed and notes such as 'Home oxygen. Bring the spare cylinder', beside a map of the route.">
</picture>

## Use it for your area

Make a folder with three CSV files. Any spreadsheet can save them. Copy
[`examples/millbrook`](examples/millbrook) to start.

| File | Columns | Optional columns |
|---|---|---|
| `homes.csv` | `name, lat, lon, seats, wheelchairs` | `address`, `load_min` (default 5), `first` (yes/no), `note` |
| `vehicles.csv` | `name, lat, lon, seats, wheelchairs` | `ready` (HH:MM), `note` |
| `shelters.csv` | `name, lat, lon, room, step_free` (yes/no) | |
| `travel.csv` (optional file) | `from, to, minutes` | |

- **`seats`** in `homes.csv` counts people who can sit in a car seat. In `vehicles.csv` it counts
  passenger seats, so leave out the driver.
- **`wheelchairs`** counts people who must stay in their wheelchair. Someone who can move to a car
  seat counts under `seats`.
- **`load_min`** is the time from pulling up to pulling away. Be generous with stairs and equipment.
- **`first`** puts a home ahead of all others, for example someone who depends on powered equipment.
- **`travel.csv`** replaces an estimated drive with a time you know, or with `closed`. Each row works
  both ways unless you add the opposite row.

| Option | Meaning |
|---|---|
| `--deadline HH:MM` | Everyone must be inside a shelter by then |
| `--now HH:MM` | Start time. The default is the current time |
| `--speed KMH` | Average speed with traffic. The default is 25 |
| `--detour X` | Road distance divided by straight-line distance. The default is 1.4 |
| `--html FILE` | Also write the printable page |

The exit code is 0 if everyone has a ride, 1 if someone does not, and 2 if a file needs fixing.

**When things change on the day**, delete the homes already collected, update where the cars are, and
run it again. It takes seconds.

## How it works

```mermaid
flowchart LR
    A[homes, vehicles,<br>shelters] --> B[Travel times]
    T[known times,<br>closed roads] -.-> B
    B --> C[Search for<br>the best plan]
    C --> D{Separate check:<br>every rule kept?}
    D -- no --> X[Stop, print no plan]
    D -- yes --> E[Driver sheets<br>and safety margin]
    D -- someone left --> F[Who, why, and the<br>smallest fix]
```

1. **Search.** It builds a plan, pulls out a few homes, puts them back in better places, and keeps
   any improvement. It does this 1,500 times. The same files always give the same plan.
2. **Order of importance.** First, leave behind as few `first` people as possible. Then as few people
   as possible. Then get everyone safe as early as possible.
3. **Check.** Separate code replays the plan and tests seats, wheelchair spaces, steps, shelter room
   and the deadline. A plan that fails is never printed.
4. **Margin.** It works out how much slower driving can get before the tightest car misses the deadline.
5. **Smallest fix.** It adds one, two, then three cars or wheelchair vans at the largest step-free
   shelter until everyone gets out. Then it finds the latest time they could set off.

## Does it work?

**Against the exact answer.** On 60 small random towns, the tests compare it with a solver that tries
every possibility. It leaves behind the same number of people every time.

**Against dispatch by hand.** Here, "by hand" is a simulated rule: the first free car goes to the
nearest home it can take and fills up nearby, and the van takes wheelchair users first. Each row covers
the same 100 random towns, with 4,825 people, 371 of them wheelchair users, and four vehicles per town.

| Time available | Left behind, by hand | Left behind, everyoneout | Wheelchair users left, by hand → everyoneout |
|---|---:|---:|---:|
| 2 h | 1,441 | **767** | 91 → 84 |
| 2 h 30 | 781 | **192** | 53 → 41 |
| 3 h | 279 | **19** | 30 → 12 |

These are simulations with made-up towns and no surprises, not results from a real evacuation.

```bash
python -m unittest             # 19 tests, about 3 seconds
python examples/benchmark.py   # the table above, about a minute on 4 cores
```

## A choice you should know about

Saving the most people sounds neutral, but it isn't. Someone who needs a ramp and 12 minutes to board
"costs" more than someone who hops into a car, so a plan that only counts heads leaves disabled people
behind more often. The table above shows it: with 2 h 30, 11% of wheelchair users are left, against
3% of everyone else.

everyoneout doesn't hide this. When wheelchair users are left behind at a higher rate, the report says
so, with the numbers. The best answer is more suitable vehicles, so it tells you what to ask for. If
there are none, the `first` column lets people make that choice, rather than the software.

## Limits

- **It is a planning aid, not an emergency service.** Follow official orders. If someone is in danger,
  call emergency services. Don't send volunteers into an area that officials have closed.
- **Drive times are estimates** from straight-line distance. It knows nothing about traffic, smoke or
  water. Use a low `--speed`, add known times, and practise the plan before you need it.
- **The search can miss a better plan** in a large town. "All busy with other homes" means it found
  no way, not that no way exists.
- **A household always travels together.** Split a large one into two rows if it can use two cars.
- **The list is sensitive.** It says who is vulnerable and where they live. The tool sends nothing
  anywhere, but keep the files and printed sheets safe, ask people before adding them, and delete old copies.

## Codebase

```
everyoneout/
├── everyoneout/
│   ├── __main__.py     command line
│   ├── town.py         reads the CSV files, clock times and travel times
│   ├── planner.py      searches for the best plan
│   ├── advice.py       timetable, rule check, margin, reasons, smallest fix
│   └── report.py       terminal text and the printable page
├── examples/
│   ├── millbrook/      an invented town to copy
│   └── benchmark.py    comparison with dispatch by hand
├── tests/
│   ├── helpers.py      builds tiny towns on a straight road
│   ├── test_planner.py includes the exact solver
│   ├── test_advice.py
│   └── test_cli.py     files, errors, privacy of driver sheets
└── docs/               images for this page
```

Data flows one way: `town → planner → advice → report`. There are no dependencies outside Python's
standard library.
