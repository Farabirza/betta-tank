"""What a new player starts with: a pair of fish, some coins, and the first steps."""
import json
import os
import random
import tempfile
import unittest

import contest
import game as g
import pairs


def saved(**changes):
    """A save as version 3 wrote it before the first steps: one juvenile unless told otherwise."""
    game = g.Game(0)
    path = os.path.join(tempfile.mkdtemp(), "save.json")
    game.save(path)
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    del data["steps"]
    data.update({"coins": 65, "fish": [{**data["fish"][0], "xp": 17, "sex": "female"}], **changes})
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f)
    return path


class Start(unittest.TestCase):
    def test_a_pair_one_nearly_grown_and_coins_for_a_third(self):
        for seed in range(10):
            random.seed(seed)
            game = g.Game(0)
            first, second = game.own
            self.assertEqual({first.sex, second.sex}, set(g.SEXES))
            self.assertEqual((first.stage, second.stage), ("juvenile", "juvenile"))
            self.assertLessEqual(first.growth()[2] - first.growth()[1], 5)
            self.assertIsNotNone(game.buy_fish("veiltail"))

    def test_they_can_breed_once_grown(self):
        game = g.Game(0)
        for pet in game.own:
            pet.xp, pet.hunger = 50, 0.0
        self.assertEqual(game.partners(game.own[0]), [])
        pairs.join(game, *game.own)
        self.assertIn(game.own[1], game.partners(game.own[0]))


class Steps(unittest.TestCase):
    def test_each_pays_once(self):
        game = g.Game(0)
        game.quests = []
        for _ in range(12):
            game.progress_quest("coins")
        self.assertEqual(game.finished, [("Pick up 5 coins yourself", 30)])
        self.assertEqual((game.claim(game.unpaid), game.claim(game.unpaid), game.coins), (30, 0, 130))

    def test_every_one_can_be_done_by_playing(self):
        game = g.Game(0)
        game.rng = random.Random(1)
        game.refresh_shows(0)
        game.quests = []
        first = game.own[0]
        game.fed_by_hand(first)
        game.pet_fish(first, 0)
        for _ in range(5):
            game.progress_quest("coins")
        self.assertIsNone(game.open_surprise("chest")[1])                 # the first always holds coins
        game.coins = 1000
        game.buy_fish("veiltail")
        for _ in range(20):
            first.hunger = 1200.0
            game.eat(first)
        self.assertEqual(first.stage, "adult")
        self.assertTrue(contest.train(game, first, "focus", 0))
        first.ill = first.sick = False
        self.assertTrue(game.enter_show(first))
        self.assertTrue(all(map(game.step_done, g.STEPS)))
        self.assertEqual(sorted(c for _, c in game.finished), sorted(row[2] for row in g.STEPS.values()))

    def test_none_in_the_sandbox(self):
        game = g.Game(0)
        game.set_sandbox(True)
        game.progress_step("feed")
        self.assertEqual(game.steps, {})

    def test_they_are_saved_and_damage_is_survived(self):
        game = g.Game(0)
        game.steps = {"feed": 1, "coins": 3}
        path = os.path.join(tempfile.mkdtemp(), "save.json")
        game.save(path)
        back = g.Game.load(path, 0)
        self.assertEqual((back.steps, back.gifted, len(back.own), back.coins), (game.steps, False, 2, 100))
        self.assertEqual(g.Game.load(saved(steps={"feed": "x", "nonsense": 4, "coins": 999}), 0).steps, {"coins": 5})


class OlderSaves(unittest.TestCase):
    def test_one_only_just_begun_catches_up_once(self):
        path = saved()
        game = g.Game.load(path, 0)
        self.assertEqual((game.gifted, game.coins, [(p.xp, p.sex) for p in game.own]),
                         (True, 165, [(17, "female"), (g.START_MEALS, "male")]))
        self.assertEqual(game.steps, {})
        game.save(path)
        again = g.Game.load(path, 0)
        self.assertEqual((again.gifted, again.coins, len(again.own)), (False, 165, 2))

    def test_a_longer_game_is_left_alone(self):
        for changes in ({"owned": ["snail"]}, {"bought": {"veiltail": 1}}, {"rooms": 1}):
            game = g.Game.load(saved(**changes), 0)
            self.assertEqual((game.gifted, game.coins, len(game.own)), (False, 65, 1), changes)
            self.assertTrue(all(map(game.step_done, g.STEPS)))


if __name__ == "__main__":
    unittest.main()
