"""Run:  python -m unittest test_game"""
import json
import os
import tempfile
import unittest

import game as g


def run(game, seconds, step=30):
    events = []
    end = game.last + seconds
    while game.last < end:
        events += game.tick(min(end, game.last + step))
    return events


class Rules(unittest.TestCase):
    def test_hunger_thresholds_and_single_notice(self):
        game = g.Game(0)
        game.hunger = 0
        run(game, g.PECKISH - 1)
        self.assertEqual(game.mood, "Full")
        run(game, 1)
        self.assertEqual(game.mood, "Peckish")
        events = run(game, g.SICK - g.PECKISH)
        self.assertEqual(events.count("hungry"), 1)
        self.assertEqual(events.count("sick"), 1)
        self.assertEqual(game.mood, "Sick")

    def test_coins_only_while_well_fed(self):
        game = g.Game(0)
        game.hunger = 0
        events = run(game, g.PECKISH + 600)
        self.assertEqual(events.count("coin") + events.count("bigcoin"), (g.PECKISH - 1) // g.COIN_EVERY)

    def test_big_coins_are_rare_and_worth_more(self):
        game = g.Game(0)
        game.rng.seed(1)
        drops = []
        for _ in range(200):
            game.hunger = 0
            drops += run(game, 600)
        self.assertTrue(0.03 < drops.count("bigcoin") / len(drops) < 0.10)
        self.assertEqual(game.collect(big=True), g.BIG_WORTH * game.collect())

    def test_sleeping_pc_never_makes_fish_sick(self):
        game = g.Game(0)
        game.tick(10 * 3600)
        self.assertEqual((game.mood, game.hunger), ("Hungry", g.HUNGRY))

    def test_no_sickness_while_tank_is_hidden(self):
        game = g.Game(0)
        for t in range(30, 6 * 3600, 30):
            game.tick(t, away=True)
        self.assertEqual((game.mood, game.sick), ("Hungry", False))

    def test_clock_moving_back_is_ignored(self):
        game = g.Game(1000)
        game.tick(0)
        self.assertEqual(game.hunger, g.PECKISH)

    def test_feeding_and_growth(self):
        self.assertTrue(g.Game(0).wants_food())        # a brand-new fish eats at once
        game = g.Game(0)
        game.hunger = 0
        self.assertFalse(game.eat())                   # full: ignores food
        self.assertEqual(game.xp, 0)
        grew = []
        for _ in range(50):
            game.hunger = g.HUNGRY
            grew.append(game.eat())
        self.assertEqual((game.stage, sum(grew)), ("adult", 2))

    def test_medicine_with_no_coins(self):
        game = g.Game(0)
        game.sick = True
        self.assertFalse(game.wants_food())
        self.assertTrue(game.cure())
        self.assertEqual((game.sick, game.coins), (False, 0))

    def test_shop(self):
        game = g.Game(0)
        self.assertFalse(game.buy("rainbow"))
        game.coins = 150
        self.assertTrue(game.buy("rainbow"))
        self.assertEqual((game.coins, game.fish), (0, "rainbow"))
        game.coins = 500
        self.assertFalse(game.buy("rainbow"))          # already owned
        game.choose("redblue")
        self.assertEqual(game.fish, "rainbow")


class Art(unittest.TestCase):
    def test_every_fish_in_the_shop_has_all_its_pictures(self):
        root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sprites")
        with open(os.path.join(root, "meta.json")) as f:
            meta = json.load(f)
        for fish in g.FISH:
            for stage, _ in g.STAGES:
                self.assertIn(stage, meta[fish])
                for anim, count in (("swim", 16), ("turn", 2), ("sick", 2)):
                    for i in range(count):
                        path = os.path.join(root, fish, stage, f"{anim}_{i}.png")
                        self.assertTrue(os.path.exists(path), path)


class Saving(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "save.json")

    def tearDown(self):
        self.dir.cleanup()

    def test_round_trip_and_offline_cap(self):
        game = g.Game(100)
        game.coins, game.xp, game.decor = 42, 20, {"rock": 300}
        game.owned.add("rock")
        game.save(self.path)
        back = g.Game.load(self.path, 100 + 86400)
        self.assertEqual((back.coins, back.stage, back.decor), (42, "juvenile", {"rock": 300}))
        self.assertEqual((back.hunger, back.sick), (g.HUNGRY, False))

    def test_damaged_save_is_kept_aside(self):
        with open(self.path, "w") as f:
            f.write("{nonsense")
        self.assertEqual(g.Game.load(self.path, 0).coins, 0)
        self.assertTrue(os.path.exists(self.path + ".bak"))


if __name__ == "__main__":
    unittest.main()
