"""What each fish can ever reach, the rewards you claim yourself, who can train, the shapes in the shop, and
rivals that are painted in time for the show."""
import json
import os
import random
import tempfile
import time
import tkinter as tk
import unittest
from unittest import mock

import test_app as T                                  # first: it sets where the save goes
import betta_tank as b
import contest as c
import game as g
import genes
import pageant
import pairs
import stage
from test_balance import keeper
from test_play import reload

START_PAINTING = b.App.start_painting                 # the tests switch it off


def couple():
    game, dad = keeper()
    mum = g.Pet("veiltail", "Mum", xp=60, hunger=0, sex="female")
    game.own.append(mum)
    dad.id, mum.id = 1, 2
    pairs.join(game, dad, mum)
    return game, dad, mum


class Grades(unittest.TestCase):
    def test_the_grade_follows_the_average_cap(self):
        for name, least in c.GRADES[1:]:
            caps = {s: least for s in c.STATS}
            self.assertEqual(c.grade(caps), name)
            caps["focus"] -= 1
            self.assertNotEqual(c.grade(caps), name)
        rng = random.Random(1)
        self.assertEqual({c.grade(c.fresh_caps(rng)) for _ in range(3000)}, set("EDCB"))     # better ones are bred
        self.assertEqual(c.grade({s: c.STAT_CAP for s in c.STATS}), "SSS")
        self.assertEqual({name for name, _ in c.GRADES}, set(g.SELL_GRADE))

    def test_a_better_grade_sells_for_more_but_a_baby_does_not(self):
        game, _ = keeper()
        def value(cap, pattern="solid", xp=60):
            pet = g.Pet(g.BRED, "Kit", xp=xp, genome=genes.plain("halfmoon"))
            pet.genome["pattern"] = [pattern] * 2
            pet.stats, pet.caps = {s: 20 for s in c.STATS}, {s: cap for s in c.STATS}
            return game.sell_value(pet)
        self.assertEqual([value(n) for n in (75, 82, 86, 91, 100, 115, 130, 145)], [144, 152, 160, 176, 200, 240, 320, 480])
        self.assertEqual(value(145, "galaxy") - value(86, "galaxy"), 320)          # a rare look does not multiply it
        self.assertEqual((value(75, xp=0), value(145, xp=0)), (g.SELL_BABY,) * 2)
        self.assertLess(value(99), game.price("halfmoon"))                         # none from the shop makes a profit


class Caps(unittest.TestCase):
    def test_training_and_play_stop_at_the_cap_of_the_fish(self):
        for cap in (80, 130):
            game, pet = keeper(10 ** 6)
            pet.caps, pet.stats = {s: cap for s in c.STATS}, {s: 20 for s in c.STATS}
            with mock.patch.object(c, "form", lambda *_: (2, 1)):
                for n in range(400):
                    pet.stamina = 100.0
                    if not c.train(game, pet, "agility", 1000):
                        break
            self.assertEqual(pet.stats["agility"], cap)
            self.assertLess(n, 90)
            game.owned.add("hoop")
            with mock.patch.object(game.rng, "random", lambda: 0):
                self.assertIsNone(game.works_out(pet, "hoop", 1000))
                pet.stats["agility"] -= 1
                self.assertEqual(game.works_out(pet, "hoop", 1000), "agility")

    def test_babies_often_go_further_than_their_parents(self):
        rng = random.Random(1)
        fresh = [c.fresh_cap(rng) for _ in range(500)]
        self.assertEqual((min(fresh), max(fresh)), c.CAP_FRESH)
        for mum, dad, least in ((90, 90, .65), (82, 90, .5), (75, 100, .5)):
            above = sum(c.inherit_cap(mum, dad, rng) > max(mum, dad) for _ in range(2000)) / 2000
            self.assertGreater(above, least)
            self.assertLess(above, .9)                                   # but not always
        cap = 90
        for _ in range(100):
            cap = c.inherit_cap(cap, cap, rng)
        self.assertGreater(cap, 100)
        self.assertLessEqual(max(c.inherit_cap(c.STAT_CAP, c.STAT_CAP, rng) for _ in range(200)), c.STAT_CAP)

    def test_bred_babies_and_eggs_get_theirs_from_both(self):
        game, dad, mum = couple()
        dad.caps = mum.caps = {s: 140 for s in c.STATS}
        self.assertGreaterEqual(min(game.breed(dad, mum).caps.values()), 134)
        egg = game.lay(dad, mum, 1000, 500)
        self.assertGreaterEqual(min(egg["caps"].values()), 134)
        back = reload(game)
        dad.caps = mum.caps = {s: 75 for s in c.STATS}
        for one in (game, back):
            self.assertEqual(one.hatch(1000 + g.EGG_TIME).caps, egg["caps"])

    def test_near_the_top_babies_are_as_often_worse_and_a_weak_mate_costs_a_lot(self):
        rng = random.Random(3)
        mean = lambda mum, dad: sum(c.inherit_cap(mum, dad, rng) for _ in range(2000)) / 2000
        self.assertGreater(mean(90, 90), 93)
        self.assertLess(mean(146, 146), 146)
        self.assertLess(mean(150, 87), 136)
        level = lambda n: {s: n for s in c.STATS}
        grades = [c.grade(c.inherit_caps(level(146), level(146), rng)) for _ in range(500)]
        self.assertEqual(set(grades), {"SS", "SSS"})
        self.assertNotIn("SSS", [c.grade(c.inherit_caps(level(150), level(87), rng)) for _ in range(500)])

    def test_each_stat_has_a_cap_of_its_own(self):
        self.assertGreater(len(set(c.fresh_caps(random.Random(2)).values())), 1)
        self.assertEqual(set(g.Game(1000).fish[0].caps), set(c.STATS))

    def test_saves(self):
        game, pet = keeper()
        pet.caps["focus"], pet.stats["focus"] = 137, 131
        caps = dict(pet.caps)
        back = reload(game).own[0]
        self.assertEqual((back.caps, back.stats["focus"]), (caps, 131))
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            with open(path, encoding="utf-8") as f:
                data = json.load(f)

            def load(focus=20, **fields):
                fish = data["fish"][0]
                fish.pop("caps", None), fish.pop("cap", None)
                fish.update(fields)
                fish["stats"]["focus"] = focus
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(data, f)
                old = g.Game.load(path, 0)
                self.assertIsNone(old.rescued)
                return old.own[0].caps

            for odd in ({}, {"caps": None}, {"caps": "x"}, {"caps": []}, {"caps": {"focus": 4.5}}, {"cap": True}):
                self.assertEqual(load(**odd), load(**odd))                  # the same each time
                self.assertTrue(all(75 <= v <= 100 for v in load(**odd).values()), load(**odd))
                self.assertGreaterEqual(load(120, **odd)["focus"], 120)     # never below what it has
            older = load(cap=90)                                            # one cap for all: spread around it
            self.assertGreater(len(set(older.values())), 1)
            self.assertTrue(all(90 - c.CAP_SPREAD <= v <= 90 + c.CAP_SPREAD for v in older.values()), older)


    def test_contests_work_at_the_very_top(self):
        import races
        rng = random.Random(1)
        top = {**c.stranger(80, "Top", ["veiltail"], rng), "stats": {s: c.STAT_CAP for s in c.STATS}, "condition": 4, "mood": 3}
        for _ in range(100):
            other = c.stranger(80, "Other", ["veiltail"], rng)
            self.assertLessEqual(max(other["stats"].values()), c.RIVAL_CAP)
            for pair in ((top, other), (other, top), (top, top)):
                self.assertLess(len(c.duel(*pair, rng)[1]), 40)
            times, bumps = races.swim(top, races.LEVELS[3][4], rng)
            self.assertGreater(min(times), 1)
            self.assertFalse(any(bumps))


class Rewards(T.AppCase):
    def test_you_claim_them_yourself(self):
        app = self.start(0)
        game = app.game
        game.book["types"] = set(list(genes.TYPES)[:10])
        app.show_game_menu("fish")
        menu = app.game_menu
        seal = lambda: menu.body.itemcget(menu.album_seal, "state")      # noqa: E731
        app.rules(time.time())
        self.assertEqual((game.coins, seal()), (0, "normal"))
        self.assertTrue(any("to claim" in s for s in self.said))
        menu.open_rewards()

        def claims():
            return [x for x in T.buttons(menu.view) if x["text"].startswith("Claim")]

        ready = [coins for _, _, coins in game.ready_rewards()]
        self.assertEqual((len(claims()), menu.tabs == {}, menu.content.tabs["rewards"]["text"]), (len(ready) + 1, True, f"Rewards ({len(ready)})"))
        claims()[0].invoke()
        self.assertEqual((game.coins, len(claims())), (ready[0], 1 if len(ready) == 2 else len(ready)))
        claims()[0].invoke()
        self.assertEqual((game.coins, claims(), seal()), (sum(ready), [], "hidden"))
        self.assertEqual((len(g.Game.load(b.SAVE, time.time()).claimed), self.errors), (len(ready), []))

    def test_the_seal_works_from_another_tab_and_old_ones_are_not_announced_again(self):
        app = self.start(0)
        app.game.book["types"] = set(list(genes.TYPES)[:5])
        app.persist()
        self.close()
        app = self.start()
        app.rules(time.time())
        self.assertFalse([s for s in self.said if "Reward for" in s])
        app.show_game_menu("book")
        menu = app.game_menu
        self.assertEqual((menu.album, menu.body.itemcget(menu.album_seal, "state")), ("types", "normal"))
        menu.open_rewards()
        self.assertTrue([x for x in T.buttons(menu.view) if x["text"].startswith("Claim")])

    def test_not_in_the_sandbox(self):
        app = self.start(0)
        app.game.book["types"] = set(list(genes.TYPES)[:5])
        app.set_sandbox(True)
        app.show_game_menu("book")
        app.game_menu.open_rewards()
        app.claim_milestones()
        self.assertEqual((app.game.ready_rewards(), app.game.claimed), ([], set()))
        self.assertFalse([x for x in T.buttons(app.game_menu.view) if x["text"].startswith("Claim")])


class Pages(T.AppCase):
    def test_only_fish_in_the_tank_are_listed_for_training(self):
        app = self.start(100)
        dad, mum, eve = app.game.own
        mum.shown, dad.caps["focus"], dad.stats["focus"] = False, 91, 91
        app.show_game_menu("train")
        text = "\n".join(T.texts(app.game_menu.view))
        self.assertIn("Dad", text)
        self.assertNotIn("Mum", text)
        self.assertTrue(any("Focus 91 / 91" in x["text"] and "at its limit" in x["text"] for x in T.buttons(app.game_menu.view)))
        dad.shown = eve.shown = False
        app.game_menu.refresh()
        self.assertIn("None of your grown fish are in the tank right now.", T.texts(app.game_menu.view))

    def test_the_shop_shows_only_the_shape_of_a_fish(self):
        app = self.start(100)
        app.show_game_menu("shop")
        menu = app.game_menu
        for kind in (*g.FISH, g.MYSTERY):
            shape, real = menu.silhouette(kind), menu.type_art(kind)
            self.assertEqual((shape.width(), shape.height()), (real.width(), real.height()))
            y = real.height() // 2
            seen = {shape.get(x, y) for x in range(real.width()) if not shape.transparency_get(x, y)}
            self.assertEqual(len(seen), 1, kind)
            self.assertEqual([shape.transparency_get(x, y) for x in range(real.width())], [real.transparency_get(x, y) for x in range(real.width())])


class Painting(T.AppCase):
    def rivals(self, app):
        return ["painted/" + genes.art_id(r["genes"]) for s in app.game.shows for r in s["rivals"]]

    def test_todays_rivals_are_painted_ahead_but_after_everything_else(self):
        app = self.start(100)
        self.assertEqual(set(app.later), set(self.rivals(app)))          # from the moment the game starts
        started = []

        def start(_, art, genome):
            started.append(art)
            app.painting[art] = None

        with mock.patch.object(b.App, "start_one", start), mock.patch.object(b.App, "start_painting", START_PAINTING):
            app.waiting["painted/baby"] = {}
            app.start_painting()
            self.assertEqual(started, ["painted/baby", self.rivals(app)[0]])
            app.painting.clear()
            app.start_painting()
            self.assertEqual(started[2:], self.rivals(app)[1:3])

    def test_the_show_you_enter_goes_first(self):
        app = self.start(100)
        rivals = app.game.shows[2]["rivals"]
        app.waiting = {"painted/other": {}}
        with mock.patch.object(b.App, "paint", lambda _, pet: app.waiting.setdefault(pet.painted, pet.genome)):
            app.paint_first(rivals)
        self.assertEqual(list(app.waiting), [*self.rivals(app)[-len(rivals):], "painted/other"])

    def test_a_rival_on_stage_changes_into_its_colours_once_they_are_painted(self):
        app = self.start(100)
        app.hidden = False
        with mock.patch.object(stage.Stage, "tick", T.still):
            app.enter_show(app.game.own[0])
            window = app.pageant
            window.t = window.clock = window.begins(1) + .1
            window.draw(0.0)
            self.assertTrue(window.worn[1].startswith("types/"))
            art, plain = window.pets[1].painted, app.art_for(window.pets[1])
            app.meta[art] = app.meta[plain]                              # its painting is ready
            with mock.patch.object(pageant.Pageant, "load", return_value=window.art[1]) as load:
                window.t = window.clock = window.t + pageant.LOOK + .1
                window.draw(0.0)
                window.clock += pageant.LOOK + .1
                window.draw(0.0)                                         # and only once
            self.assertEqual((window.worn[1], load.call_count), (art, 1))
            window.close()


if __name__ == "__main__":
    unittest.main()
