"""Stats, stamina, form and the tournament.  Run:  python -m unittest test_contest"""
import json
import os
import random
import tempfile
import unittest
from unittest import mock

import contest as c
import game as g
import bare_tank
import pairs
import races as r
import rivals

KINDS = list(g.FISH)


def champion(stat=100, now=1000):
    game = g.Game(now)
    game.rng = random.Random(1)
    pet = game.fish[0]
    pet.xp, pet.hunger, pet.nature = 60, 0.0, "Shy"
    pet.stats, pet.caps = {s: stat for s in c.STATS}, {s: 100 for s in c.STATS}
    return game, pet


def finish(game):
    results = []
    while game.cup:
        results.append(c.play(game))
    return results


def setUpModule():
    bare_tank.start()


def tearDownModule():
    bare_tank.stop()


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
        pairs.join(game, dad, mum)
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
        self.assertIsNone(c.train(game, pet, "agility", 1000))       # no coins
        game.coins = 100
        with mock.patch.object(c, "form", lambda *_: (2, 1)):
            self.assertGreater(c.train(game, pet, "agility", 1000)["gain"], 0)
        self.assertEqual((c.stamina(pet, 1000), game.coins), (c.STAMINA - c.TRAIN_COST, 80))
        pet.hunger = g.HUNGRY
        self.assertIsNone(c.train(game, pet, "agility", 1000))
        pet.hunger, pet.stats["focus"] = 0.0, c.STAT_CAP
        self.assertIsNone(c.train(game, pet, "focus", 1000))
        self.assertEqual(game.coins, 80)

    def test_a_breakthrough_is_rare_and_multiplies_the_gain(self):
        game, pet = champion(20)
        seen, gains = {1: 0, 2: 0, 3: 0}, {}
        with mock.patch.object(c, "form", lambda *_: (2, 1)):
            for _ in range(6000):
                pet.stats["focus"], pet.stamina, game.coins = 20, 100.0, 20
                session = c.train(game, pet, "focus", 1000)
                self.assertEqual((game.coins, pet.stats["focus"]), (0, 20 + session["gain"]))      # the price is the same
                seen[session["boost"]] += 1
                gains[session["boost"]] = session["gain"]
            self.assertEqual(gains, {1: gains[1], 2: gains[1] * 2, 3: gains[1] * 3})
            self.assertAlmostEqual(seen[2] / 6000, .08, delta=.015)
            self.assertAlmostEqual(seen[3] / 6000, .02, delta=.01)
            with mock.patch.object(game.rng, "random", lambda: 0.0):
                pet.stats["focus"], pet.stamina, game.coins = 98, 100.0, 100
                self.assertEqual(c.train(game, pet, "focus", 1000)["gain"], 2)              # never past the cap
                pet.stats["focus"], pet.stamina, game.coins = 99, 100.0, 100
                self.assertEqual(c.train(game, pet, "focus", 1000)["boost"], 1)
        with mock.patch.object(c, "form", lambda *_: (0, 0)), mock.patch.object(game.rng, "random", lambda: 0.0):
            pet.stats["focus"], pet.stamina, game.coins = 20, 100.0, 100
            session = c.train(game, pet, "focus", 1000)
            self.assertEqual((session["failed"], session["boost"], session["gain"]), (True, 1, 0))

    def test_only_a_fish_out_of_shape_can_fail_and_fall_ill(self):
        def sessions(form):
            results = []
            for _ in range(400):
                pet.stats["focus"], pet.stamina, pet.ill, game.coins = 20, 100.0, False, 100
                with mock.patch.object(c, "form", lambda *_: form):
                    results.append(c.train(game, pet, "focus", 1000))
            return [sum(r[k] for r in results) / 400 for k in ("failed", "unwell", "gain")]

        game, pet = champion(20)
        failed, unwell, best = sessions((4, 3))
        self.assertEqual((failed, unwell), (0, 0))
        self.assertEqual(sessions((2, 1))[:2], [0, 0])
        failed, unwell, _ = sessions((2, 0))                          # only its mood is low: it learns nothing
        self.assertTrue(failed > 0 and unwell == 0)
        failed, unwell, worst = sessions((0, 0))
        self.assertAlmostEqual(failed, .45, delta=.1)
        self.assertEqual(failed, unwell)
        self.assertGreater(best, worst * 1.5)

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
                pet.stamina, pet.entries, coins = 100.0, ("", frozenset()), game.coins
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

    def test_rivals_look_the_same_grow_and_remember(self):
        game, pet = champion()
        for key in rivals.RIVALS:
            self.assertEqual(rivals.genome(key), rivals.genome(key))
            self.assertNotIn(rivals.RIVALS[key]["name"], g.NAMES)
        self.assertEqual(rivals.greeting(game, "zip"), rivals.RIVALS["zip"]["lines"][rivals.FIRST])
        before = sum(rivals.stats(game, "zip", 62, random.Random(1)).values())
        self.assertEqual(rivals.met(game, "zip", True), rivals.RIVALS["zip"]["lines"][rivals.BEATEN])
        self.assertEqual(rivals.greeting(game, "zip"), rivals.RIVALS["zip"]["lines"][rivals.REMATCH])
        self.assertGreater(sum(rivals.stats(game, "zip", 62, random.Random(1)).values()), before)
        for _ in range(30):
            rivals.met(game, "zip", False)
        self.assertEqual((rivals.record(game, "zip")["grow"], rivals.greeting(game, "zip")),
                         (rivals.GROW_MOST, rivals.RIVALS["zip"]["lines"][rivals.AGAIN]))
        self.assertLess(rivals.stats(game, "zip", 19, random.Random(1))["focus"], 19 + 8)       # easy on beginners

    def test_two_rivals_are_in_every_run_and_the_score_is_kept(self):
        game, pet = champion()
        met = 0
        for _ in range(20):
            pet.stamina, pet.entries = 100.0, ("", frozenset())
            c.enter(game, pet, 0, KINDS, g.NAMES)
            self.assertEqual(sum(bool(e.get("rival")) for e in game.cup["entrants"]), 2)
            met += sum(bool(x["said"]) for x in finish(game))
        self.assertGreater(met, 5)
        self.assertEqual(sum(v["beaten"] + v["lost"] for v in game.rivals.values()), met)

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


class Races(unittest.TestCase):
    def test_a_race_pays_the_first_three_and_opens_the_next_level(self):
        game, pet = champion()
        self.assertIn("first", r.why_not_race(game, pet, 1, 1000))
        for _ in range(12):
            pet.stamina, pet.entries, coins = 100.0, ("", frozenset()), game.coins
            field = r.field(game, 0, KINDS, g.NAMES)
            race = r.race(game, pet, 0, KINDS, g.NAMES)
            self.assertEqual(race["swimmers"][1:], field)               # as it was announced
            self.assertEqual(game.coins - coins, race["prize"])
            self.assertEqual(race["order"][race["place"] - 1], 0)
            self.assertEqual(len(race["said"]), 2)
            self.assertEqual(c.stamina(pet, 1000), 100 - r.LEVELS[0][1])
        self.assertEqual(pet.race_rank, 1)
        self.assertEqual((pet.rank, pet.trophies), (0, {}))             # tournaments are another matter
        self.assertGreater(pet.race_trophies["0:1"], 6)
        pet.ill = True
        self.assertIsNone(r.race(game, pet, 0, KINDS, g.NAMES))

    def test_agility_counts_most_on_every_course(self):
        for level in range(len(r.LEVELS)):
            shares = r.shares(level)
            self.assertEqual(next(iter(shares)), "agility")
            self.assertAlmostEqual(sum(shares.values()), 1)

    def test_focus_keeps_a_fish_off_the_hoops(self):
        rng, fish = random.Random(1), {"genes": g.Pet("veiltail", "A").genome, "nature": "Shy", "condition": 2, "mood": 1}
        bumps = [sum(sum(r.swim({**fish, "stats": {**dict.fromkeys(c.STATS, 50), "focus": focus}}, ("hoops",) * 5, rng)[1])
                     for _ in range(200)) for focus in (5, 100)]
        self.assertGreater(bumps[0], bumps[1] * 3)

    def test_each_race_and_each_cup_once_a_day(self):
        game, pet = champion()
        pet.rank = pet.race_rank = 1
        day = 24 * 60 * 60
        self.assertTrue(r.race(game, pet, 0, KINDS, g.NAMES))
        pet.stamina = 100.0
        self.assertIn("again tomorrow", r.why_not_race(game, pet, 0, 1000))
        self.assertIsNone(r.race(game, pet, 0, KINDS, g.NAMES))
        self.assertEqual(r.why_not_race(game, pet, 1, 1000), "")               # another race, or a cup
        self.assertTrue(c.enter(game, pet, 0, KINDS, g.NAMES))
        game.cup, pet.stamina = None, 100.0
        self.assertIn("again tomorrow", c.why_not_enter(game, pet, 0, 1000))
        self.assertFalse(c.enter(game, pet, 0, KINDS, g.NAMES))
        self.assertEqual(c.why_not_enter(game, pet, 1, 1000), "")
        other = g.Pet("veiltail", "Other", xp=60, hunger=0)
        game.own.append(other)
        self.assertEqual((r.why_not_race(game, other, 0, 1000), c.why_not_enter(game, other, 0, 1000)), ("", ""))
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            self.assertEqual(g.Game.load(path, 1000).own[0].entries, pet.entries)
        self.assertEqual((r.why_not_race(game, pet, 0, 1000 + day), c.why_not_enter(game, pet, 0, 1000 + day)), ("", ""))
        for odd in (None, 7, [], ["a"], [1, 2], {"a": 1}):
            self.assertEqual(c.read_entries(odd), ("", frozenset()))

    def test_rivals_and_races_survive_a_save(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = os.path.join(folder.name, "save.json")
        game, pet = champion()
        r.race(game, pet, 0, KINDS, g.NAMES)
        c.enter(game, pet, 0, KINDS, g.NAMES)
        game.save(path)
        back = g.Game.load(path, 1000)
        self.assertEqual((back.rivals, back.races), (game.rivals, 1))
        self.assertEqual((back.own[0].race_rank, back.own[0].race_trophies), (pet.race_rank, pet.race_trophies))
        self.assertEqual([e.get("rival") for e in back.cup["entrants"]], [e.get("rival") for e in game.cup["entrants"]])
        self.assertEqual(r.field(back, 0, KINDS, g.NAMES), r.field(game, 0, KINDS, g.NAMES))
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        data["rivals"] = {"zip": {"grow": "x"}, "nobody": {}, "kage": {"grow": 99, "beaten": 1, "lost": 0, "last": "beaten"}}
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        self.assertEqual(g.Game.load(path, 1000).rivals, {"kage": {"grow": 10, "beaten": 1, "lost": 0, "last": "beaten"}})


if __name__ == "__main__":
    unittest.main()
