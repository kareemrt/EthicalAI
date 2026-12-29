import unittest
from dataclasses import replace

from everyoneout.advice import check, slack, smallest_ask, timetable, why_left
from everyoneout.planner import Plan, make_plan
from everyoneout.town import CLOSED

from .helpers import line_town


class AdviceTest(unittest.TestCase):
    def test_timetable(self):
        town = line_town([(10, 1, 0, 4)], [(0, 4, 0, 6)])
        home, shelter = timetable(town, 0, ((0, (0,)),))
        self.assertEqual((home.arrive, home.leave), (16, 20))
        self.assertEqual((shelter.arrive, shelter.leave), (30, 35))

    def test_check_catches_each_broken_rule(self):
        route = ((0, (0, 1)),)
        homes = [(5, 3, 0), (6, 1, 1)]
        for words, vehicles, shelters, deadline in (
                ("overloaded", [(0, 3, 1)], [(0, 9, True)], 60),
                ("has steps", [(0, 4, 1)], [(0, 9, False)], 60),
                ("over capacity", [(0, 4, 1)], [(0, 4, True)], 60),
                ("after the deadline", [(0, 4, 1)], [(0, 9, True)], 16)):
            with self.subTest(words):
                problems = check(line_town(homes, vehicles, shelters, deadline), Plan((route,), ()))
                self.assertEqual(len(problems), 1)
                self.assertIn(words, problems[0])
        good = line_town(homes, [(0, 4, 1)])
        self.assertEqual(check(good, Plan((route,), ())), [])
        self.assertTrue(check(good, Plan((((0, (0,)),),), ())))

    def test_slack_is_exactly_the_breaking_point(self):
        town = line_town([(10, 1, 0, 4)], [(0, 4, 0, 6)], deadline=45)
        plan = make_plan(town)
        factor, vehicle = slack(town, plan)
        self.assertEqual((factor, vehicle), (1.5, 0))

        def slowed(by):
            return replace(town, travel=tuple(tuple(t * by for t in row) for row in town.travel))
        self.assertEqual(check(slowed(1.5), plan), [])
        self.assertTrue(check(slowed(1.51), plan))

    def test_reasons(self):
        van = [(0, 4, 1)]
        for words, town in (
                ("2 wheelchair spaces", line_town([(5, 0, 2)], van)),
                ("step-free", line_town([(5, 0, 1)], van, [(0, 9, False)])),
                ("room for the household", line_town([(5, 3, 0)], van, [(0, 2, True)])),
                ("5 min too late", line_town([(30, 1, 0)], van)),
                ("busy", line_town([(5, 1, 0)], van))):
            with self.subTest(words):
                self.assertIn(words, why_left(town, 0))
        town = line_town([(5, 1, 0)], van)
        shut = replace(town, travel=tuple((CLOSED,) * 3 for _ in range(3)))
        self.assertIn("closed", why_left(shut, 0))
        self.assertEqual(make_plan(shut).left, (0,))

    def test_smallest_ask(self):
        # The car can only take the walker. A round trip is 45 minutes.
        town = line_town([(20, 1, 0), (-20, 0, 1)], [(0, 4, 0)], deadline=50)
        self.assertEqual(smallest_ask(town), [(0, 1, 0)])
        roomy = replace(town, deadline=75)
        self.assertEqual(smallest_ask(roomy), [(0, 1, 30)])
        hopeless = line_town([(20, 0, 3)], [(0, 4, 0)])
        self.assertEqual(smallest_ask(hopeless), [])


if __name__ == "__main__":
    unittest.main()
