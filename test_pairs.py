"""Pairs, automatic breeding, the grouped menu, and the wait between wallpapers."""
import json
import os
import random
import tempfile
import time
import unittest
from unittest import mock

import test_app  # first: it points the game at a temporary folder, away from your real save
from test_app import AppCase, b, buttons

import contest
import game as g
import gamemenu
import mytank
import pairs
import races
import social

HOUR = 60 * 60


def setUpModule():
    test_app.setUpModule()


def tearDownModule():
    test_app.tearDownModule()


def tank(sexes=("male", "female"), now=1000):
    game = g.Game(now)
    game.rng = random.Random(3)
    game.coins = 500
    game.own[:] = [g.Pet("veiltail", f"F{n}", xp=60, hunger=0, sex=s, nature="Lazy") for n, s in enumerate(sexes)]
    return game


def reload(game, now=None, change=None):
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "save.json")
        game.save(path)
        if change:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            change(data)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f)
        return g.Game.load(path, game.last if now is None else now)


class Bonding(unittest.TestCase):
    def live(self, game, seconds):
        """Fed fish in a tank you can see, for this long."""
        events = []
        for _ in range(int(seconds // 5)):
            for pet in game.own:
                pet.hunger = 0.0
            events += game.tick(game.last + 5)
        return [e for e in events if e[0] == "paired"]

    def test_it_takes_about_two_hours_and_is_told_once(self):
        game = tank()
        self.assertEqual(self.live(game, 1.4 * HOUR), [])
        self.assertGreater(pairs.look(game, *game.own)["bond"], .5)
        self.assertEqual(self.live(game, 1.5 * HOUR), [("paired", game.own[0])])
        self.assertIs(pairs.mate(game, game.own[0]), game.own[1])

    def test_everyone_has_one_partner_at_most(self):
        game = tank(("male", "male", "female", "female", "female"))
        self.assertEqual(len(self.live(game, 4 * HOUR)), 2)
        seen = [p for two in pairs.couples(game) for p in two]
        self.assertEqual((len(seen), len(set(seen))), (4, 4))
        self.assertTrue(all(a.sex == "male" for a, _ in pairs.couples(game)))

    def test_only_healthy_adults_in_the_tank_bond(self):
        for change in ({"sex": "male"}, {"xp": 20}, {"shown": False}, {"ill": True}, {"care_until": 10 ** 9}):
            game = tank()
            for key, value in change.items():
                setattr(game.own[1], key, value)
            pairs.swim(game, HOUR)
            self.assertEqual(pairs.look(game, *game.own)["bond"], 0, change)

    def test_not_while_the_game_was_closed_and_never_in_the_sandbox(self):
        game = tank()
        game.tick(game.last + 9 * HOUR)
        self.assertEqual(game.bonds, {})
        game.set_sandbox(True)
        self.assertEqual(pairs.swim(game, 9 * HOUR), [])
        a, b2 = game.play
        self.assertIn(b2, game.partners(a))                       # any two can, there
        self.assertTrue(game.breed(a, b2))

    def test_lotus_pond_is_half_as_fast_again(self):
        game, other = tank(), tank()
        other.own = game.own
        other.backgrounds, other.wallpaper = {"lotus"}, "lotus"
        for one in (game, other):
            pairs.swim(one, HOUR / 2)
        self.assertAlmostEqual(pairs.look(other, *game.own)["bond"], 1.5 * pairs.look(game, *game.own)["bond"])

    def test_separated_fish_stay_apart_until_you_match_them(self):
        game = tank()
        pairs.join(game, *game.own)
        self.assertTrue(pairs.separate(game, *game.own))
        self.assertFalse(pairs.separate(game, *game.own))
        self.assertEqual((game.partners(game.own[0]), self.live(game, 4 * HOUR)), ([], []))
        with mock.patch.object(game.rng, "random", lambda: 0.0):
            self.assertTrue(pairs.match(game, *game.own, game.last))
        self.assertEqual(game.partners(game.own[0]), [game.own[1]])


class Matching(unittest.TestCase):
    def test_the_chance_grows_with_the_bond(self):
        game = tank()
        self.assertAlmostEqual(pairs.chance(game, *game.own), .35)
        pairs.record(game, *game.own)["bond"] = 1.0
        self.assertAlmostEqual(pairs.chance(game, *game.own), .90)

    def test_failing_costs_coins_bond_and_half_an_hour(self):
        game = tank()
        a, c = game.own
        pairs.record(game, a, c)["bond"] = .5
        with mock.patch.object(game.rng, "random", lambda: .999):
            self.assertIs(pairs.match(game, a, c, 1000), False)
        self.assertEqual((game.coins, pairs.look(game, a, c)["bond"]), (470, .4))
        self.assertIsNone(pairs.match(game, a, c, 1000 + 29 * 60))
        self.assertEqual(game.coins, 470)
        self.assertIsNotNone(pairs.match(game, a, c, 1000 + 30 * 60))

    def test_not_without_coins_or_with_a_fish_that_is_taken_or_ill(self):
        game = tank(("male", "female", "female"))
        a, c, d = game.own
        game.coins = pairs.MATCH_COST - 1
        self.assertIsNone(pairs.match(game, a, c, 1000))
        game.coins = 500
        c.ill = True
        self.assertIsNone(pairs.match(game, a, c, 1000))
        c.ill = False
        pairs.join(game, a, d)
        self.assertIsNone(pairs.match(game, a, c, 1000))
        self.assertIsNone(pairs.match(game, c, d, 1000))
        self.assertEqual(game.coins, 500)


class Alone(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.object(contest, "form", lambda *_: (2, 1))
        patch.start()
        self.addCleanup(patch.stop)

    def able(self):
        game = tank()
        pairs.join(game, *game.own)
        game.auto_breed = True
        return game

    def test_only_when_it_is_on_and_everything_is_right(self):
        game = self.able()
        self.assertEqual(pairs.ready(game, 1000), game.own)
        game.auto_breed = False
        self.assertIsNone(pairs.ready(game, 1000))
        for change in (lambda x: setattr(x.own[0], "hunger", g.PECKISH), lambda x: setattr(x.own[1], "ill", True),
                       lambda x: setattr(x.own[1], "shown", False), lambda x: x.own.extend(tank(["male"] * 3).own),
                       lambda x: x.lay(*x.own, 1000, 0), lambda x: pairs.separate(x, *x.own), lambda x: x.set_sandbox(True)):
            game = self.able()
            change(game)
            self.assertIsNone(pairs.ready(game, 1000))
        with mock.patch.object(contest, "form", lambda *_: (1, 1)):
            self.assertIsNone(pairs.ready(self.able(), 1000))

    def test_six_hours_rest_also_while_closed_and_after_breeding_them_yourself(self):
        game = self.able()
        self.assertTrue(game.lay(*game.own, 1000, 0, cost=g.BREED_COST))
        game.hatch(1000 + g.EGG_TIME)
        self.assertIsNone(pairs.ready(game, 1000 + 6 * HOUR - 1))
        back = reload(game, 1000 + 6 * HOUR)
        self.assertTrue(back.auto_breed)
        for pet in back.own:
            pet.hunger = 0.0
        self.assertTrue(pairs.ready(back, 1000 + 6 * HOUR))
        self.assertTrue(game.lay(*game.own[:2], 1000 + HOUR, 0, cost=g.BREED_COST))      # you can still pay

    def test_separating_and_matching_again_does_not_skip_the_rest(self):
        game = self.able()
        game.lay(*game.own, 1000, 0)
        game.clutch = None
        pairs.separate(game, *game.own)
        pairs.join(game, *game.own)
        self.assertIsNone(pairs.ready(game, 1000 + HOUR))


class Saving(unittest.TestCase):
    def test_bonds_survive_and_go_with_the_fish(self):
        game = tank(("male", "female", "female", "male"))
        a, c, d, e = game.own
        pairs.join(game, a, d)
        pairs.record(game, e, c)["bond"] = .25
        back = reload(game)
        self.assertEqual([[p.name for p in two] for two in pairs.couples(back)], [["F0", "F2"]])
        self.assertEqual(pairs.look(back, back.own[3], back.own[1])["bond"], .25)
        self.assertTrue(game.release(d))
        self.assertIsNone(pairs.mate(game, a))
        self.assertEqual(len(game.bonds), 1)
        self.assertEqual(pairs.couples(reload(game)), [])

    def test_damaged_rows_are_forgotten_and_waits_are_never_too_long(self):
        game = tank(("male", "female", "female"))
        good = {"bond": .5, "paired": True, "apart": False, "retry": 1e12, "bred": 1e12}

        def ruin(data):
            data["bonds"] = [3, {"fish": [0]}, {"fish": [0, 9], **good}, {"fish": [1, 2], **good}, {"fish": [0, 1], **good, "bond": "x"},
                             {"fish": [-1, 0], **good}, {"fish": [0, 1], **good}, {"fish": [0, 2], **good}, {"fish": [0, 0], **good}]
        back = reload(game, change=ruin)
        self.assertEqual([[p.name for p in two] for two in pairs.couples(back)], [["F0", "F1"]])
        row = pairs.look(back, *back.own[:2])
        self.assertEqual((row["bond"], row["retry"], row["bred"]), (1.0, 1000 + pairs.MATCH_REST, 1000 + pairs.BREED_REST))

    def test_an_older_save_has_no_pairs_and_keeps_its_eggs(self):
        game = tank()
        pairs.join(game, *game.own)
        game.lay(*game.own, 1000, 0)

        def older(data):
            del data["bonds"], data["auto_breed"], data["wall_until"], data["clutch"]["wait"]
        back = reload(game, change=older)
        self.assertEqual((back.bonds, back.auto_breed, back.wall_until), ({}, False, 0.0))
        self.assertEqual(back.egg_progress(1000 + g.EGG_TIME / 2), .5)
        self.assertTrue(back.hatch(1000 + g.EGG_TIME))


class Wallpapers(unittest.TestCase):
    def test_half_an_hour_between_switches(self):
        game = tank()
        game.backgrounds = {"kelp", "lotus"}
        self.assertTrue(game.switch_wallpaper("kelp", 1000))
        self.assertFalse(game.switch_wallpaper("lotus", 1000 + g.WALL_REST - 1))
        self.assertEqual(game.wallpaper, "kelp")
        self.assertTrue(game.switch_wallpaper("", 1001))                      # your own, at any time...
        self.assertFalse(game.switch_wallpaper("lotus", 1002))                # ...which is no way round it
        self.assertEqual(reload(game, 1000).wall_until, 1000 + g.WALL_REST)
        self.assertEqual(reload(game, 0).wall_until, g.WALL_REST)             # the clock was changed
        self.assertTrue(game.use_wallpaper("lotus"))                          # the theme's own changes are free
        self.assertTrue(game.switch_wallpaper("kelp", 1000 + g.WALL_REST))

    def test_a_new_one_goes_on_at_once_and_then_stays(self):
        game = tank()
        game.backgrounds = {"kelp"}
        game.switch_wallpaper("kelp", 1000)
        game.daily_background = {"key": "lotus", "price": 10}
        game.last = 1500
        self.assertEqual((game.buy_background(), game.wallpaper), ("lotus", "lotus"))
        self.assertFalse(game.switch_wallpaper("kelp", 1500 + g.WALL_REST - 1))

    def test_what_the_new_ones_do(self):
        def on(key):
            game = tank()
            game.backgrounds, game.wallpaper = {key}, key
            return game
        plain = tank()
        self.assertAlmostEqual(on("kelp").hunger_pace(plain.own[0]), .9 * plain.hunger_pace(plain.own[0]))
        game = on("mangrove")
        pairs.join(game, *game.own)
        game.lay(*game.own, 1000, 0)
        game.wallpaper = ""                                       # settled when they were laid
        self.assertAlmostEqual(game.egg_progress(1000 + g.EGG_TIME * .375), .5)
        self.assertTrue(game.hatch(1000 + g.EGG_TIME * .75))
        game = on("jellyfish")
        game.fed_by_hand(game.own[0])
        self.assertEqual((game.own[0].love, type(game.own[0].love)), (5, int))      # 3 and a half as much again
        game, pet = on("volcano"), plain.own[0]
        pet.stats["focus"] = 80
        self.assertEqual(contest.train_price(game, pet, "focus"), round(.9 * contest.train_price(plain, pet, "focus")))
        game = on("atlantis")
        game.cup, game.cup_pet = {"level": 0}, game.own[0]
        self.assertEqual((contest.finish(game, 1), game.coins), (165, 665))
        self.assertEqual((game.prize(races.LEVELS[0][2][0]), game.prize(0)), (round(1.1 * races.LEVELS[0][2][0]), 0))


class InTheApp(AppCase):
    def paired(self, coins=500):
        app = self.start(coins)
        pairs.join(app.game, *app.game.own[:2])
        app.hidden = False
        app.menu_open = False
        return app

    def test_matching_from_the_pairs_page(self):
        app = self.start(100)
        app.hidden = False
        dad, mum, eve = app.game.own
        app.show_game_menu("pairs")
        press = [x for x in buttons(app.game_menu.view) if x["text"].startswith("Match")]
        self.assertEqual(len(press), 2)
        with mock.patch.object(app.game.rng, "random", lambda: .999):
            press[0].invoke()
            self.assertFalse(any("squabbled" in s for s in self.said))         # they dance first
            app.wooing.end(time.time())
            app.wooing = None
        self.assertTrue(any("squabbled" in s for s in self.said))
        with mock.patch.object(app.game.rng, "random", lambda: 0.0):
            app.matchmake(dad, eve)
            app.wooing.end(time.time())
            app.wooing = None
        self.assertIn("Dad and Eve are a pair now!", self.said)
        self.assertEqual(app.game.coins, 40)
        app.game_menu.refresh()
        self.assertEqual([x["text"] for x in buttons(app.game_menu.view) if x["text"].startswith("Match")], [])
        for _ in range(50):
            app.move_fishes(time.time())
        self.assertEqual(self.errors, [])

    def test_a_heart_by_their_names_goes_when_they_separate(self):
        app = self.paired()
        labels = {}
        for fish in app.fishes:
            fish.sprite.set_label = lambda text, n=fish.pet.name: labels.update({n: text})
            fish.label()
        self.assertEqual([("\u2665" in labels[n]) for n in ("Dad", "Mum", "Eve")], [True, True, False])
        dad, mum = app.game.own[:2]
        mytank.confirm_separate(app, dad, mum)
        app.dialogs[-1].yes()
        self.assertNotIn("\u2665", labels["Dad"])
        self.assertIsNone(pairs.mate(app.game, dad))

    def test_a_pair_swims_together_and_never_quarrels(self):
        app = self.paired()
        dad, mum, eve = app.fishes
        now = time.time()
        for fish in app.fishes:
            fish.calm(now)
            fish.mode, fish.errand, fish.rival_ready = "idle", None, 0.0
            fish.sprite.move(500, 400)
        with mock.patch.object(social, "trait", lambda fish, key: {**social.USUAL, "flare": True}[key]):
            dad.meet(mum, now)
            self.assertIsNone(dad.rival)
            dad.meet(eve, now)
            self.assertIs(dad.rival, eve)
        dad.rival = eve.rival = None
        dad.calm(now)
        social.seek_company(mum, now)
        self.assertEqual(mum.errand[0], "along")
        social.seek_company(eve, now)
        self.assertIsNone(eve.errand)

    def test_a_pair_breeds_by_itself_for_free(self):
        app = self.paired(500)
        app.game.rooms = 3
        now = time.time()
        with mock.patch.object(contest, "form", lambda *_: (2, 1)):
            app.breed_alone(now)
            self.assertIsNone(app.court)                      # off to begin with
            app.show_game_menu("tank")
            app.auto_choice.set(True)
            app.set_auto_breed()
            app.breed_alone(now)
            self.assertIsNotNone(app.court)
            app.born()
        self.assertTrue(app.game.clutch and app.nest.eggs)
        self.assertEqual(app.game.coins, 500)
        app.game.clutch = None
        app.pop_nest()
        with mock.patch.object(contest, "form", lambda *_: (2, 1)):
            app.breed_alone(now + 120)
        self.assertIsNone(app.court)

    def test_the_menu_has_eight_entries_and_tabs(self):
        app = self.start(500)
        app.show_game_menu("race")
        menu = app.game_menu
        self.assertEqual(len(menu.nav), 8)
        self.assertEqual(sorted(k for _, keys in gamemenu.GROUPS for k in keys), sorted(k for k, _ in gamemenu.PAGES))
        self.assertNotIn("Rivals", str(gamemenu.PAGES))
        self.assertEqual([t["text"] for t in menu.tabs.values()], ["Training", "Tournament", "Races", "Fish show", "Expedition"])
        menu.nav["My fish"].invoke()
        self.assertEqual((menu.page, list(menu.tabs)), ("fish", ["fish", "pairs", "care", "family", "hall"]))
        menu.nav["Competition"].invoke()                       # where you were
        self.assertEqual(menu.page, "race")
        menu.tabs["cup"].invoke()
        self.assertEqual(menu.page, "cup")
        app.set_sandbox(True)
        self.assertEqual((menu.page, menu.nav["Competition"]["state"], menu.nav["My fish"]["state"]), ("fish", "disabled", "normal"))
        self.assertEqual([str(t["state"]) for t in menu.tabs.values()], ["normal"] + ["disabled"] * 4)
        menu.nav["My fish"].invoke()
        self.assertEqual(self.errors, [])

    def test_a_theme_button_is_no_way_round_the_wait(self):
        app = self.start(500)
        app.game.backgrounds = {"kelp", "lotus"}
        now = time.time()
        theirs = next(k for k in ("kelp", "lotus") if self.today(app.game, now) != k)
        app.use_wallpaper(theirs)
        app.set_theme("daily")
        self.assertEqual(app.game.wallpaper, theirs)
        later = now + g.WALL_REST + 5
        app.check_theme(later)                                 # not lost, only later
        self.assertEqual(app.game.wallpaper, self.today(app.game, later))

    @staticmethod
    def today(game, now):
        with mock.patch.object(game, "theme_mode", "daily"):
            return game.scheduled_wallpaper(now)

    def test_the_wallpaper_page_says_how_long(self):
        app = self.start(500)
        app.game.backgrounds = {"kelp", "lotus"}
        app.show_game_menu("wall")
        press = [x for x in buttons(app.game_menu.view) if x["text"] == "Use"]
        press[0].invoke()
        wait = [x for x in buttons(app.game_menu.view) if x["text"].startswith("Wait")]
        self.assertEqual([(x["text"], str(x["state"])) for x in wait], [("Wait 30m", "disabled")])


if __name__ == "__main__":
    unittest.main()
