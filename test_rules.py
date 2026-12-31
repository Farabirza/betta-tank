"""First places and stamina, the wait after a separation, what an unbeaten invader takes, and old saves."""
import json
import os
import random
import tempfile
import unittest

import contest
import game as g
import invasion
import pairs


def pair(now=1000):
    game = g.Game(now)
    game.own[:] = [g.Pet("veiltail", name, xp=60, hunger=0, sex=sex) for name, sex in (("Dad", "male"), ("Mum", "female"))]
    return game, game.own


def reload(game, change=None):
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "save.json")
        game.save(path)
        if change:
            with open(path) as f:
                data = json.load(f)
            change(data)
            with open(path, "w") as f:
                json.dump(data, f)
        return g.Game.load(path, game.last)


class Stamina(unittest.TestCase):
    def test_each_first_place_adds_ten_once(self):
        game, (dad, _) = pair()
        dad.trophies = {"0:1": 3, "1:1": 1, "2:2": 1}
        dad.race_trophies = {"0:1": 1}
        self.assertEqual(contest.max_stamina(dad), 130)
        dad.stamina, dad.stamina_at = 130.0, 1000
        back = reload(game)
        self.assertEqual(back.own[0].stamina, 130)
        self.assertEqual(contest.stamina(back.own[0], 10 ** 7), 130)

    def test_a_snack_fills_up_to_the_new_top(self):
        game, (dad, _) = pair()
        dad.trophies = {"0:1": 1}
        dad.stamina, dad.stamina_at, game.snacks = 90.0, 1000, {"caviar": 1}
        self.assertEqual(game.give_snack(dad, "caviar", 1000), 20)


class Separation(unittest.TestCase):
    def test_neither_takes_a_partner_for_a_while(self):
        game, (dad, mum) = pair()
        pairs.join(game, dad, mum)
        pairs.separate(game, dad, mum)
        self.assertIn("after separating", pairs.why_not_match(game, dad, mum, 1000))
        game.own.append(g.Pet("veiltail", "Other", xp=60, hunger=0, sex="female"))
        other = game.own[-1]
        self.assertTrue(pairs.why_not_match(game, dad, other, 1000))
        pairs.swim(game, 10 ** 6)
        self.assertIsNone(pairs.mate(game, dad))
        self.assertEqual(reload(game).own[0].single_until, 1000 + pairs.SEPARATE_REST)
        later = 1000 + pairs.SEPARATE_REST + 1
        self.assertEqual(pairs.why_not_match(game, dad, other, later), "")


class Toll(unittest.TestCase):
    def test_it_takes_some_coins_and_some_of_one_food(self):
        for seed in range(50):
            game, _ = pair()
            game.coins, game.pellets = 1000, 100
            game.food, game.snacks = {"daphnia": 10}, {"wafer": 4}
            coins, food, n = invasion.toll(game, random.Random(seed))
            self.assertTrue(100 <= coins <= 300 and game.coins == 1000 - coins)
            left = {"pellets": game.pellets, "daphnia": game.food.get("daphnia", 0), "wafer": game.snacks.get("wafer", 0)}
            start = {"pellets": 100, "daphnia": 10, "wafer": 4}
            self.assertEqual(left, {**start, food: start[food] - n})
            self.assertTrue(1 <= n <= start[food] // 2)

    def test_an_empty_larder_costs_only_coins(self):
        game, _ = pair()
        game.coins, game.pellets = 0, 0
        self.assertEqual(invasion.toll(game, random.Random(1)), (0, None, 0))


class OldSaves(unittest.TestCase):
    def test_they_start_with_a_pack_of_pellets(self):
        game, _ = pair()
        game.pellets = 3
        self.assertEqual(reload(game, lambda data: data.pop("pellets")).pellets, g.PELLET_PACK)


if __name__ == "__main__":
    unittest.main()
