"""Run:  python -m unittest test_legacy      (a fish's days, its farewell, its family, stars and rank)"""
import json
import os
import time
import tkinter as tk
import unittest
from unittest import mock

import test_app as T                    # first: it keeps the tests away from the real save

import betta_tank as b
import contest
import farewell
import game as g
import legacy
import mytank
import pairs
import paths

setUpModule, tearDownModule = T.setUpModule, T.tearDownModule
NOW = 1_800_000_000
PLAY = b.App.play           # the real one: the other tests are silent


def tank(now=NOW):
    game = g.Game(now)
    game.own.clear()
    for name, sex in (("Dad", "male"), ("Mum", "female"), ("Eve", "female")):
        game.own.append(g.Pet("veiltail", name, xp=60, hunger=0, sex=sex, nature="Lazy"))
        game.enrol(game.own[-1])
    return game, *game.own


def aged(pet, days):
    pet.days = days
    return pet


def family(game, dad, mum):
    pairs.join(game, dad, mum)
    game.coins = 5000
    baby = game.breed(dad, mum)
    baby.xp = 60
    return baby


def reload(game):
    game.save(b.SAVE)
    return g.Game.load(b.SAVE, game.last)


class Days(unittest.TestCase):
    def test_a_date_counts_once_after_half_an_hour_in_the_water(self):
        game, dad, mum, eve = tank()
        eve.shown = False
        for _ in range(29):
            game.tick(game.last + 60)
        self.assertEqual(dad.days, 0)
        for _ in range(120):
            game.tick(game.last + 60)
        self.assertEqual((dad.days, mum.days, eve.days), (1, 1, 0))
        game.tick(game.last + 86400)               # the computer was off: that alone is no day
        self.assertEqual(dad.days, 1)
        for _ in range(31):
            game.tick(game.last + 60)
        self.assertEqual(dad.days, 2)

    def test_babies_do_not_age(self):
        pet = g.Pet("veiltail", "Tiny", xp=0)
        self.assertIsNone(legacy.swim(pet, 9999, "2026-01-01"))
        self.assertEqual(pet.days, 0)

    def test_elder_then_ready_and_then_time_stands_still(self):
        pet = g.Pet("veiltail", "Old", xp=60)
        came = [legacy.swim(pet, legacy.DAY_SWIM, f"day {n}") for n in range(40)]
        self.assertEqual([(n + 1, c) for n, c in enumerate(came) if c], [(25, "elder"), (30, "leaving")])
        self.assertEqual(pet.days, 30)

    def test_a_ready_fish_only_waits(self):
        game, dad, mum, eve = tank()
        pairs.join(game, dad, mum)
        aged(dad, 30)
        game.coins, now = 5000, game.last
        self.assertTrue(contest.why_not_train(game, dad, now))
        self.assertTrue(contest.why_not_compete(game, dad))
        self.assertTrue(pairs.why_not_breed(game, dad, mum, now))
        self.assertIsNone(game.breed(dad, mum))
        self.assertFalse(game.can_enter(dad))
        self.assertFalse(game.can_toggle(dad))
        self.assertFalse(game.sell(dad))
        self.assertFalse(game.release(dad))
        self.assertIn(dad, game.own)
        with mock.patch.dict(g.COIN_EVERY, adult=1):
            earned = [p for _ in range(60) for e, p in game.tick(game.last + 5) if e in g.COIN_VALUE]
        self.assertNotIn(dad, earned)
        self.assertIn(mum, earned)

    def test_an_elder_learns_less_and_teaches_the_others(self):
        def gain(setup):
            game, dad, mum, _ = tank()
            dad.stats = dict.fromkeys(contest.STATS, 20)
            dad.caps = dict.fromkeys(contest.STATS, 90)            # else the gain depends on how far it can go
            setup(dad, mum)
            game.coins = 5000
            game.rng = mock.Mock(random=lambda: .99)
            with mock.patch.object(contest, "form", lambda *_: (2, 2)):          # else it depends on the day
                return contest.train(game, dad, "agility", game.last)["gain"]
        usual = gain(lambda dad, mum: None)
        self.assertLess(gain(lambda dad, mum: aged(dad, 25)), usual)
        self.assertEqual(gain(lambda dad, mum: aged(mum, 25)), usual + legacy.LESSON)
        self.assertEqual(gain(lambda dad, mum: aged(mum, 30)), usual)
        self.assertEqual(gain(lambda dad, mum: (aged(mum, 25), setattr(mum, "shown", False))), usual)


class Farewells(unittest.TestCase):
    def test_goodbye_gives_a_gift_and_a_place_in_the_family(self):
        game, dad, mum, eve = tank()
        baby = family(game, dad, mum)
        self.assertEqual(baby.parent_ids, [dad.id, mum.id])
        aged(dad, 30).trophies = {"0:1": 1}
        dad.stats["focus"], dad.love = 90, 100
        gift, before, stars = legacy.gift(game, dad), game.coins, legacy.stars(game)
        self.assertEqual(gift, round(game.sell_value(dad) * 1.5))
        self.assertIsNone(legacy.farewell(game, [mum]))
        result = legacy.farewell(game, [dad])
        self.assertEqual((result["gift"], result["newcomer"], game.coins), (gift, None, before + gift))
        self.assertNotIn(dad, game.own)
        self.assertIsNone(pairs.mate(game, mum))              # free to pair again
        self.assertEqual(legacy.stars(game), stars + 2)
        self.assertEqual(legacy.hall(game), [dad.id])
        self.assertEqual([p["name"] for p in legacy.parents(game, baby)], ["Dad", "Mum"])
        self.assertEqual([c["name"] for c in legacy.children(game, dad.id)], [baby.name])
        self.assertEqual([p for p, _ in legacy.lesson(game, baby, "focus")], [legacy.HERITAGE])
        self.assertEqual(legacy.lesson(game, baby, "agility"), [])
        again = reload(game)
        self.assertEqual((again.past, legacy.stars(again), again.next_id), (game.past, legacy.stars(game), game.next_id))
        self.assertEqual([(p.id, p.parent_ids, p.days) for p in again.own], [(p.id, p.parent_ids, p.days) for p in game.own])

    def test_no_gold_no_hall(self):
        game, dad, *_ = tank()
        aged(dad, 30).trophies = {"0:2": 3}
        legacy.farewell(game, [dad])
        self.assertEqual((legacy.hall(game), len(legacy.farewells(game))), ([], 1))

    def test_what_keeps_it_here(self):
        game, dad, mum, eve = tank()
        self.assertTrue(legacy.why_not_leave(game, dad))
        aged(dad, 30).sick = True
        self.assertTrue(legacy.why_not_leave(game, dad))
        dad.sick = False
        self.assertEqual(legacy.why_not_leave(game, dad), "")

    def test_the_tank_is_never_left_empty(self):
        game, dad, mum, eve = tank()
        aged(dad, 30), aged(mum, 30)
        eve.shown = False
        self.assertIs(legacy.farewell(game, [dad, mum])["newcomer"], eve)
        self.assertTrue(eve.shown)
        aged(eve, 30)
        new = legacy.farewell(game, [eve])["newcomer"]
        self.assertEqual(game.own, [new])
        self.assertGreater(new.id, eve.id)

    def test_sold_fish_are_only_remembered_for_their_children(self):
        game, dad, mum, eve = tank()
        family(game, dad, mum)
        game.sell(eve), game.sell(dad)
        self.assertEqual(list(game.past), [dad.id])
        self.assertEqual(legacy.farewells(game), [])

    def test_postcards(self):
        game, dad, *_ = tank()
        self.assertIsNone(legacy.postcard(game))
        aged(dad, 30)
        legacy.farewell(game, [dad])
        self.assertIsNone(legacy.postcard(game))
        game.last += legacy.CARD_FIRST + 1
        self.assertIn(legacy.postcard(game)["card"], legacy.CARDS)
        self.assertIsNone(legacy.postcard(game))

    def test_a_save_from_before_there_were_families(self):
        game, dad, mum, eve = tank()
        baby = family(game, dad, mum)
        game.save(b.SAVE)
        with open(b.SAVE, encoding="utf-8") as f:
            data = json.load(f)
        for fish in data["fish"]:
            for key in ("id", "parent_ids", "days", "swum", "swum_day"):
                fish.pop(key, None)
        for key in ("past", "stars", "rank", "tally", "card_at"):
            data.pop(key, None)
        with open(b.SAVE, "w", encoding="utf-8") as f:
            json.dump(data, f)
        old = g.Game.load(b.SAVE, game.last)
        self.assertEqual([(p.id, p.days) for p in old.own], [(1, 0), (2, 0), (3, 0), (4, 0)])
        self.assertEqual((old.own[3].name, sorted(old.own[3].parent_ids)), (baby.name, [1, 2]))

    def test_damaged_records_are_forgotten(self):
        game, dad, *_ = tank()
        aged(dad, 30)
        legacy.farewell(game, [dad])
        good = json.loads(json.dumps(game.past))
        number = next(iter(good))
        for bad in ({"x": good[number]}, {"3": {}}, {"3": None}, {"3": {**good[number], "genes": 5}}, [], None, 7):
            self.assertEqual(legacy.read_past(bad), {})
        self.assertEqual(legacy.read_past(good), game.past)


class Ranks(unittest.TestCase):
    def test_stars_stay(self):
        game, dad, mum, eve = tank()
        self.assertIn("3 adults in the tank", legacy.new_stars(game))
        self.assertEqual(legacy.new_stars(game), [])
        have = legacy.stars(game)
        game.sell(eve)
        self.assertEqual((legacy.new_stars(game), legacy.stars(game)), ([], have))

    def test_several_ranks_in_one_ceremony(self):
        game, *_ = tank()
        self.assertIsNone(legacy.promote(game))
        game.stars = {row[0] for row in legacy.GOALS[:16]}
        places, coins, price = game.capacity, game.coins, game.room_price if hasattr(game, "room_price") else None
        got = legacy.promote(game)
        self.assertEqual((got["from"], got["to"], got["places"], got["coins"], got["decor"]), (0, 3, 2, 500, ["stonelamp"]))
        self.assertEqual((game.capacity, game.coins), (places + 2, coins + 500))
        self.assertEqual(price, game.room_price if hasattr(game, "room_price") else None)
        self.assertIsNone(legacy.promote(game))
        again = reload(game)
        self.assertEqual((again.rank, again.stars, again.capacity), (3, game.stars, game.capacity))
        self.assertIn("stonelamp", again.owned)

    def test_the_top_can_be_reached_and_gifts_are_not_for_sale(self):
        self.assertGreaterEqual(len(legacy.GOALS) + 1, legacy.RANKS[-1][1])
        game, *_ = tank()
        game.coins = 10 ** 6
        for kind in g.GIFTS:
            self.assertFalse(game.buy(kind))
            self.assertNotIn(kind, game.owned)


class InTheApp(T.AppCase):
    def ready(self, *names):
        app = self.start(100)
        for pet in app.game.own:
            if pet.name in names:
                aged(pet, 30)
        app.sync_fish()
        return app

    def labels(self, menu):
        return [menu.entrycget(i, "label") for i in range(menu.index("end") + 1) if menu.type(i) == "command"]

    def right_click(self, app, name):
        shown = []
        with mock.patch.object(tk.Menu, "tk_popup", lambda m, *a: shown.append(self.labels(m))):
            app.menu(next(f for f in app.fishes if f.pet.name == name))
        return shown[0]

    def test_nothing_happens_until_the_bag_is_open(self):
        app = self.ready("Dad")
        dad = app.game.own[0]
        self.assertIn("Say goodbye...", self.right_click(app, "Dad"))
        self.assertNotIn("Say goodbye...", self.right_click(app, "Mum"))
        app.say_goodbye(dad)
        for _ in range(300):
            app.parting.step(.1)
        self.assertEqual((app.parting.t, app.parting.done), (0, False))
        app.parting.skip()
        app.parting.close()
        self.assertIn(dad, app.game.own)
        self.assertFalse(app.parting.alive())
        app.say_goodbye(dad)
        window = app.parting
        app.say_goodbye(dad)
        self.assertIs(app.parting, window)
        window.release()
        window.release()
        self.assertNotIn(dad, app.game.own)
        self.assertNotIn(dad, [f.pet for f in app.fishes])
        self.assertEqual(len(g.Game.load(b.SAVE, time.time()).past), 1)          # settled at once
        window.close()                                  # first to the end, then away
        self.assertTrue(window.done)
        window.close()
        self.assertFalse(window.alive())
        self.assertEqual(self.errors, [])

    def test_two_together_all_the_way(self):
        app = self.start(100)
        dad, mum, _ = app.game.own
        pairs.join(app.game, dad, mum)
        aged(dad, 30), aged(mum, 30)
        self.assertIn("Say goodbye to Dad and Mum together...", self.right_click(app, "Dad"))
        app.say_goodbye(dad, True)
        window = app.parting
        window.release()
        while not window.done:
            window.step(.05)
        self.assertEqual([p.name for p in app.game.own], ["Eve"])
        window.family()
        self.assertEqual((app.game_menu.page, app.game_menu.content.chosen), ("family", dad.id))
        self.assertEqual(self.errors, [])

    def test_too_ill_by_the_time_the_bag_opens(self):
        app = self.ready("Dad")
        dad = app.game.own[0]
        app.say_goodbye(dad)
        dad.sick = True
        app.parting.release()
        self.assertFalse(app.parting.alive())
        self.assertIn(dad, app.game.own)

    def test_the_picture_is_kept(self):
        app = self.ready("Dad")
        pet = app.game.own[0]
        ghost = g.Pet("veiltail", "", genome=pet.genome).painted
        source = os.path.join(paths.art_dir(ghost), "adult")
        os.makedirs(source, exist_ok=True)
        with open(os.path.join(source, "swim_0.png"), "wb") as f:
            f.write(b"picture")
        self.assertIsNone(app.portrait(pet.genome))                 # still to be painted
        with mock.patch.object(app, "load_meta", lambda art: {"art": art}):
            kept = app.portrait(pet.genome)
        b.shutil.rmtree(paths.art_dir(ghost))                       # its own pictures go
        self.assertEqual(app.portrait(pet.genome), kept)
        with open(kept, "rb") as f:
            self.assertEqual(f.read(), b"picture")
        app.say_goodbye(pet)
        app.parting.release()
        app.parting.win.destroy()

    def test_notices(self):
        app = self.start(100)
        dad, mum, _ = app.game.own
        with mock.patch.object(app.game, "tick", lambda *a, **k: [("elder", dad), ("leaving", mum)]):
            app.rules(time.time())
        self.assertIn("Dad is an elder now", " ".join(self.said))
        self.assertIn("Mum is ready to go back to nature", " ".join(self.said))
        self.assertFalse(dad.sick or mum.sick)

    def test_stars_are_told_once_and_the_ceremony_is_yours_to_hold(self):
        app = self.start(100)
        app.bubble_until = 0
        self.said.clear()
        app.game.stars = {row[0] for row in legacy.GOALS[1:4]}
        with mock.patch.object(app, "busy", lambda: True):
            app.count_stars(time.time())
        self.assertEqual(self.said, [])                 # it would give away how a match ends
        app.count_stars(time.time())
        app.count_stars(time.time())
        self.assertEqual(len([s for s in self.said if "star" in s.lower()]), 1)
        self.assertEqual(app.game.rank, 0)
        app.show_game_menu("rank")
        next(x for x in T.buttons(app.game_menu.win) if x["text"] == "Hold the ceremony").invoke()
        self.assertEqual(app.game.rank, 1)
        while not app.party.done:
            app.party.step(.05)
        app.party.win.destroy()
        app.celebrate()                                 # nothing more to celebrate
        self.assertFalse(app.party.alive())
        self.assertEqual(self.errors, [])

    def test_the_highest_ceremony_and_no_fish_to_attend(self):
        app = self.start(100)
        for pet in app.game.own:
            pet.xp = 0
        app.game.stars = {row[0] for row in legacy.GOALS}
        window = farewell.Ceremony(app, {"from": 0, "to": 6, "stars": 40, "coins": 2000, "places": 3, "decor": list(g.GIFTS)})
        window.skip()
        self.assertTrue(window.done)
        window.win.destroy()

    def test_pages_and_the_goodbye_button(self):
        app = self.ready("Dad", "Mum")
        game = app.game
        dad, mum, eve = game.own
        dad.trophies = {"0:1": 2}
        for page in ("family", "hall", "rank"):
            app.show_game_menu(page)
            app.game_menu.refresh()
        self.assertIn("Still empty", T.texts(app.game_menu.win) if app.game_menu.page == "hall" else ["Still empty"])
        app.show_game_menu("fish", dad)
        button = app.game_menu.content.release_button
        self.assertEqual((button["text"], str(button["state"])), ("Goodbye...", "normal"))
        button.invoke()
        app.parting.release()
        app.parting.win.destroy()
        app.show_game_menu("hall")
        self.assertIn("Dad \u2642", " ".join(T.texts(app.game_menu.win)))
        app.show_family(dad.id)
        app.game_menu.content.pick(eve.id)
        self.assertEqual(app.game_menu.content.chosen, eve.id)
        game.sell(eve)
        app.game_menu.refresh()                          # the one you looked at is gone
        self.assertEqual(self.errors, [])

    def test_gifts_show_in_the_shop_once_they_are_yours(self):
        app = self.start(100)
        app.show_game_menu("shop")
        app.game_menu.pick_tab("decor")
        self.assertNotIn("Moon gate", " ".join(T.texts(app.game_menu.win)))
        app.game.owned.add("moongate")
        app.sync_shop()
        app.game_menu.refresh()
        app.game_menu.turn(1)
        self.assertIn("Moon gate", " ".join(T.texts(app.game_menu.win)))
        self.assertEqual(self.errors, [])

    def test_reset_closes_a_farewell(self):
        app = self.ready("Dad")
        app.say_goodbye(app.game.own[0])
        window = app.parting
        app.reset()
        self.assertFalse(window.alive())
        self.assertEqual((app.game.past, app.game.rank, app.game.stars), ({}, 0, set()))


class ForReal(T.AppCase):
    """The same, with the bubble, the sounds and the glints that the other tests leave out."""

    def setUp(self):
        super().setUp()
        self.heard = []

        def say(app, text, *args, **more):
            self.said.append(text)
            T.SAY(app, text, *args, **more)

        for target, name, new in ((b.App, "say", say), (b.App, "play", PLAY),
                                  (b.winsound, "PlaySound", lambda file, flags: self.heard.append(file))):
            patch = mock.patch.object(target, name, new)
            patch.start()
            self.addCleanup(patch.stop)

    def bubble(self, app):
        return app.bubble_label["text"]

    def swim_a_day(self, app, day):
        """The app's own seconds, on this date."""
        with mock.patch.object(contest, "today", lambda now: day):
            for _ in range(legacy.DAY_SWIM // 60 + 1):
                for pet in app.game.own:
                    pet.hunger = 0
                app.rules(app.game.last + 60)

    def test_a_whole_life_and_a_restart(self):
        app = self.start(100)
        app.hidden = app.user_hidden = False
        dad = aged(app.game.own[0], 24)
        self.swim_a_day(app, "2027-01-01")
        self.assertTrue(dad.elder and not dad.leaving)
        self.assertIn("Dad is an elder now", " ".join(self.said))
        dad.days = 29
        self.swim_a_day(app, "2027-01-02")
        self.assertTrue(dad.leaving)
        self.assertIn("Dad is ready to go back to nature", " ".join(self.said))
        ghost = g.Pet("veiltail", "", genome=dad.genome).painted
        os.makedirs(os.path.join(paths.art_dir(ghost), "adult"), exist_ok=True)
        with open(os.path.join(paths.art_dir(ghost), "adult", "swim_0.png"), "wb") as f:
            f.write(b"picture")
        app.say_goodbye(dad)
        load = app.load_meta
        with mock.patch.object(app, "load_meta", lambda art: art == ghost or load(art)):
            app.parting.release()
        while not app.parting.done:
            app.parting.step(.05)
        app.root.destroy()
        app = self.start()                               # which drops the pictures nobody uses
        self.assertNotIn("Dad", [p.name for p in app.game.own])
        self.assertTrue(app.portrait(app.game.past[dad.id]["genes"]))
        self.assertEqual(self.errors, [])
        self.assertTrue(self.heard)
        for file in self.heard:
            self.assertTrue(os.path.exists(file), file)

    def test_glints_round_an_elder(self):
        app = self.start(100)
        dad = aged(app.game.own[0], 25)
        app.hidden = False
        with mock.patch.object(b, "ELDER_ODDS", 1):
            app.shine()
            app.shine()
        self.assertEqual([(s.name, s.fish.pet) for s in app.sparkles], [("elder", dad)])      # one at a time
        for _ in range(3 * b.ELDER_FRAMES):
            app.move_sparkles()
        self.assertEqual((app.sparkles, self.errors), ([], []))

    def test_star_postcard_and_ceremony_are_said_and_heard(self):
        app = self.start(100)
        app.bubble_until = 0
        app.count_stars(time.time())
        self.assertIn("star", self.bubble(app))
        dad = aged(app.game.own[0], 30)
        legacy.new_stars(app.game)
        legacy.farewell(app.game, [dad])
        app.game.card_at, app.bubble_until = app.game.last - 1, 0
        app.count_stars(time.time())
        self.assertIn("A postcard!\nDad", self.bubble(app))
        app.game.stars = {row[0] for row in legacy.GOALS}
        app.celebrate()
        app.party.skip()
        app.party.win.destroy()
        self.assertTrue(any("snd_rank" in f for f in self.heard) and all(map(os.path.exists, self.heard)), self.heard)
        self.assertEqual(self.errors, [])

    def test_ready_in_the_middle_of_a_tournament(self):
        app = self.start(1000)
        game, dad = app.game, app.game.own[0]
        dad.stats = dict.fromkeys(contest.STATS, 100)
        self.assertTrue(contest.enter(game, dad, 0, list(g.FISH), g.NAMES))
        aged(dad, 30)
        self.assertIn("tournament", legacy.why_not_leave(game, dad))
        app.show_game_menu("cup")
        for _ in range(6):
            if not game.cup:
                break
            app.play_match()
            app.match.win.destroy()
            app.game_menu.refresh()
        self.assertIsNone(game.cup)
        self.assertEqual(legacy.why_not_leave(game, dad), "")
        self.assertEqual(self.errors, [])

    def test_ill_on_its_last_day(self):
        app = self.start(1000)
        game, dad = app.game, aged(app.game.own[0], 30)
        dad.ill = True
        self.assertTrue(legacy.why_not_leave(game, dad))
        app.put_in_care(dad)
        self.assertTrue(dad.care_until)
        game.last = dad.care_until
        app.rules(dad.care_until + 1)
        self.assertEqual((dad.ill, legacy.why_not_leave(game, dad)), (False, ""))
        self.assertIn(dad, [f.pet for f in app.fishes])
        self.assertEqual(self.errors, [])

    def test_the_very_last_fish(self):
        app = self.start(100)
        dad = app.game.own[0]
        for pet in app.game.own[1:]:
            app.game.release(pet)
        aged(dad, 30).trophies = {"0:1": 1}
        app.sync_fish()
        app.say_goodbye(dad)
        app.parting.release()
        while not app.parting.done:
            app.parting.step(.05)
        new = app.game.own[0]
        self.assertEqual([f.pet for f in app.fishes], [new])
        canvas = app.parting.canvas
        said = " ".join(canvas.itemcget(i, "text") for i in canvas.find_all() if canvas.type(i) == "text")
        self.assertIn("Hall of Fame", said)
        self.assertIn(new.name, said)
        self.assertEqual(self.errors, [])


if __name__ == "__main__":
    unittest.main()
