"""Stats, stamina, form and the tournament.  Run:  python -m unittest test_contest"""
import json
import os
import random
import tempfile
import unittest

import contest as c
import game as g

KINDS = list(g.FISH)


def champion(stat=100, now=1000):
    game = g.Game(now)
    game.rng = random.Random(1)
    pet = game.fish[0]
    pet.xp, pet.hunger, pet.nature = 60, 0.0, "Shy"
    pet.stats = {s: stat for s in c.STATS}
    return game, pet


def finish(game):
    results = []
    while game.cup:
        results.append(c.play(game))
    return results


class Stats(unittest.TestCase):
    def test_babies_take_after_their_parents(self):
        strong, weak = {s: 100 for s in c.STATS}, {s: 1 for s in c.STATS}
        rng = random.Random(1)
        better = [c.inherit(strong, strong, rng)["strength"] for _ in range(200)]
        worse = [c.inherit(weak, weak, rng)["strength"] for _ in range(200)]
        self.assertGreater(sum(better) / 200, sum(worse) / 200 + 25)
        self.assertLessEqual(max(better), c.BIRTH_CAP)

    def test_eggs_keep_their_inheritance_after_a_parent_is_sold(self):
        game, dad = champion()
        mum = game.new_fish("veiltail")
        dad.sex, mum.sex, mum.xp = "male", "female", 60
        mum.stats = dict(dad.stats)
        egg = game.lay(dad, mum, 1000, 500)
        stats = egg["stats"]
        game.sell(mum)
        self.assertEqual(game.hatch(1000 + g.EGG_TIME).stats, stats)

    def test_stamina_comes_back_by_itself(self):
        game, pet = champion()
        self.assertTrue(c.spend(pet, 80, 1000))
        self.assertFalse(c.spend(pet, 30, 1000))
        self.assertAlmostEqual(c.stamina(pet, 1000 + c.RECOVER / 2), 70)
        self.assertEqual(c.stamina(pet, 1000 + 2 * c.RECOVER), c.STAMINA)
        self.assertEqual(c.stamina(pet, 0), 20)                  # the clock went back

    def test_training_costs_stamina_and_needs_a_fed_fish(self):
        game, pet = champion(20)
        self.assertGreater(c.train(game, pet, "agility", 1000), 0)
        self.assertEqual(c.stamina(pet, 1000), c.STAMINA - c.TRAIN_COST)
        pet.hunger = g.HUNGRY
        self.assertEqual(c.train(game, pet, "agility", 1000), 0)
        pet.hunger, pet.stats["focus"] = 0.0, c.STAT_CAP
        self.assertEqual(c.train(game, pet, "focus", 1000), 0)

    def test_form_is_fixed_for_the_day_and_changes_between_days(self):
        game, pet = champion()
        today = c.form(game, pet, 1000)
        pet.name = "Other"
        self.assertEqual(c.form(game, pet, 1000), today)
        self.assertGreater(len({c.form(game, pet, day * 86400) for day in range(60)}), 4)


class Tournament(unittest.TestCase):
    def test_a_champion_climbs_every_level_and_is_paid_once_each(self):
        game, pet = champion()
        for level in range(len(c.LEVELS)):
            pet.stamina = 100.0
            self.assertEqual(c.why_not_enter(game, pet, level, 1000), "")
            if level + 1 < len(c.LEVELS):
                self.assertIn("first", c.why_not_enter(game, pet, level + 1, 1000))
            for attempt in range(50):
                pet.stamina, coins = 100.0, game.coins
                self.assertTrue(c.enter(game, pet, level, KINDS, g.NAMES))
                results = finish(game)
                place = results[-1]["place"]
                self.assertEqual(game.coins - coins, c.LEVELS[level][2][place - 1] if place else 0)
                if place:
                    break
            self.assertEqual(pet.trophies[f"{level}:{place}"], 1)
        self.assertIsNone(c.play(game))

    def test_semi_final_losers_play_for_bronze(self):
        seen = set()
        for seed in range(200):
            game, pet = champion(20)
            game.rng = random.Random(seed)
            c.enter(game, pet, 0, KINDS, g.NAMES)
            results = finish(game)
            seen.add((len(results), results[-1]["round"], results[-1]["place"]))
        self.assertIn((3, c.BRONZE_MATCH, 3), seen)
        self.assertIn((3, c.BRONZE_MATCH, None), seen)
        self.assertIn((3, "Final", 1), seen)
        self.assertIn((3, "Final", 2), seen)
        self.assertIn((1, "Quarter-final", None), seen)

    def test_a_run_survives_a_save_and_a_damaged_one_is_forgotten(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = os.path.join(folder.name, "save.json")
        game, pet = champion()
        c.enter(game, pet, 0, KINDS, g.NAMES)
        c.play(game)
        game.save(path)
        back = g.Game.load(path, 1000)
        self.assertEqual((back.cup["round"], back.cup["results"], back.cup_pet.name),
                         (1, game.cup["results"], pet.name))
        self.assertEqual((back.fish[0].stats, back.fish[0].stamina), (pet.stats, pet.stamina))
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        data["cup"]["order"] = [9, 9]
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        damaged = g.Game.load(path, 1000)
        self.assertEqual((damaged.cup, damaged.rescued), (None, None))
        for key in ("stats", "stamina", "stamina_at", "rank", "trophies"):
            del data["fish"][0][key]
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        old, again = g.Game.load(path, 1000), g.Game.load(path, 1000)
        self.assertEqual(old.fish[0].stats, again.fish[0].stats)     # given once, the same every time
        self.assertEqual((old.fish[0].rank, old.fish[0].trophies), (0, {}))

    def test_selling_the_entrant_ends_the_run(self):
        game, pet = champion()
        game.new_fish("plakat")
        c.enter(game, pet, 0, KINDS, g.NAMES)
        game.sell(pet)
        self.assertEqual((game.cup, game.cup_pet), (None, None))


if __name__ == "__main__":
    unittest.main()
