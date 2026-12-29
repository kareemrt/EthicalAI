from everyoneout.town import Home, Shelter, Town, Vehicle


def line_town(homes, vehicles, shelters=((0, 99, True),), deadline=60):
    """A town on one straight road, where 1 unit of distance takes 1 minute.

    homes:    (position, seats, wheelchairs[, load[, first]])
    vehicles: (position, seats, wheelchairs[, ready])
    shelters: (position, room, step_free)
    """
    at = [row[0] for row in (*homes, *vehicles, *shelters)]
    h, v = len(homes), len(vehicles)

    def home(i, _, seats, chairs, load=0, first=False):
        return Home(f"home {i}", i, seats, chairs, load, first)

    def vehicle(i, _, seats, chairs, ready=0):
        return Vehicle(f"car {i}", h + i, seats, chairs, ready)

    return Town(tuple(home(i, *row) for i, row in enumerate(homes)),
                tuple(vehicle(i, *row) for i, row in enumerate(vehicles)),
                tuple(Shelter(f"shelter {i}", h + v + i, *row[1:]) for i, row in enumerate(shelters)),
                tuple((x / 1000, 0.0) for x in at),
                tuple(tuple(abs(a - b) for b in at) for a in at), deadline, 14 * 60)
