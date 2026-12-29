import random
import unittest

from everyoneout.advice import check
from everyoneout.planner import make_plan

from .helpers import line_town


def fewest_left(town):
    """Exact answer by trying every possible sequence of moves. Tiny towns only.
    Shares no code with the planner."""
    best = sum(h.people for h in town.homes)

    def drive(v, here, time, seats, chairs, aboard, room, waiting):
        nonlocal best
        if v == len(town.vehicles):
            best = min(best, sum(town.homes[h].people for h in waiting))
            return
        van = town.vehicles[v]
        if not aboard:  # this vehicle may stop here and the next one start
            nxt = town.vehicles[v + 1] if v + 1 < len(town.vehicles) else None
            drive(v + 1, nxt and nxt.place, nxt and nxt.ready, 0, 0, 0, room, waiting)
        else:
            for s, shelter in enumerate(town.shelters):
                end = time + town.travel[here][shelter.place] + 5
                if end <= town.deadline and room[s] >= aboard and (shelter.step_free or not chairs):
                    less = room[:s] + (room[s] - aboard,) + room[s + 1:]
                    drive(v, shelter.place, end, 0, 0, 0, less, waiting)
        for h in waiting:
            home = town.homes[h]
            if seats + home.seats <= van.seats and chairs + home.wheelchairs <= van.wheelchairs:
                then = time + town.travel[here][home.place] + home.load
                if then <= town.deadline:
                    drive(v, home.place, then, seats + home.seats, chairs + home.wheelchairs,
                          aboard + home.people, room, waiting - {h})

    first = town.vehicles[0]
    drive(0, first.place, first.ready, 0, 0, 0, tuple(s.room for s in town.shelters),
          frozenset(range(len(town.homes))))
    return best


class PlannerTest(unittest.TestCase):
    def test_matches_exact_answer_on_small_towns(self):
        someone_left = 0
        for seed in range(60):
            rng = random.Random(seed)
            town = line_town(
                [(rng.randint(-25, 25), rng.randint(1, 3), int(rng.random() < .3), rng.randint(1, 8))
                 for _ in range(5)],
                [(rng.randint(-25, 25), 4, 0), (rng.randint(-25, 25), 3, 1, rng.randint(0, 15))],
                [(0, rng.randint(6, 20), True), (20, 5, False)], deadline=rng.randint(40, 90))
            plan = make_plan(town, rounds=300)
            with self.subTest(seed=seed):
                self.assertEqual(check(town, plan), [])
                left = sum(town.homes[h].people for h in plan.left)
                self.assertEqual(left, fewest_left(town))
            someone_left += left > 0
        self.assertTrue(10 < someone_left < 55)  # the towns are neither all easy nor all hopeless

    def test_makes_a_second_trip(self):
        plan = make_plan(line_town([(10, 4, 0), (12, 4, 0)], [(0, 4, 0)]))
        self.assertEqual(plan.left, ())
        self.assertEqual(len(plan.routes[0]), 2)

    def test_first_home_beats_a_bigger_one(self):
        homes = [(20, 4, 0), (-20, 1, 0)]
        self.assertEqual(make_plan(line_town(homes, [(0, 4, 0)], deadline=50)).left, (1,))
        homes[1] = (-20, 1, 0, 0, True)
        self.assertEqual(make_plan(line_town(homes, [(0, 4, 0)], deadline=50)).left, (0,))

    def test_wheelchair_users_never_go_to_a_shelter_with_steps(self):
        town = line_town([(5, 0, 1)], [(0, 3, 2)], [(6, 50, False), (-10, 50, True)])
        self.assertEqual(make_plan(town).routes, (((1, (0,)),),))

    def test_shelter_room_is_respected(self):
        town = line_town([(5, 2, 0), (6, 2, 0)], [(0, 4, 0)], [(0, 3, True)])
        self.assertEqual(len(make_plan(town).left), 1)

    def test_same_input_same_plan(self):
        homes = [(x, 1 + x % 3, 0, 3) for x in range(-20, 20, 4)]
        town = line_town(homes, [(0, 4, 0), (5, 4, 0)])
        self.assertEqual(make_plan(town, 200), make_plan(town, 200))


if __name__ == "__main__":
    unittest.main()
