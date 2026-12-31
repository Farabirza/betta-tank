"""Letters in bottles, the newer foods, the auto feeder's machine, and auras in the middle of a contest.

Run:  python -m unittest test_letters"""
import json
import os
import random
import tempfile
import time
import types
import unittest
from unittest import mock

import test_app
from test_app import AppCase, still

import autofeeder
import bare_tank
import betta_tank as b
import contest
import game as g
import letters
import pageant
import parchment
import races
import raceway
import shows
import stage
import surprise

KINDS = list(g.FISH)


def setUpModule():
    bare_tank.start()


def tearDownModule():
    bare_tank.stop()


def adult(now=1000, stat=40):
    game = g.Game(now)
    game.rng = random.Random(2)
    pet = game.own[0]
    pet.xp, pet.hunger, pet.nature, pet.stats = 60, 0.0, "Shy", {s: stat for s in contest.STATS}
    pet.genome["giant"] = [False, False]                            # a giant is slower and stronger
    return game, pet


def reload(game, change=lambda data: None):
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "save.json")
        game.save(path)
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        change(data)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        back = g.Game.load(path, game.last)
        assert not back.rescued
        return back


class Letters(unittest.TestCase):
    def test_every_letter_is_whole(self):
        known = letters.every()
        self.assertEqual(set(letters.tips()), set(letters.TIPS))
        for key, one in known.items():
            self.assertIn(one["kind"], letters.KINDS)
            self.assertTrue(one["title"] and one["text"])
            if one["kind"] == "riddle":
                self.assertEqual((len(one["options"]), one["right"] in range(3)), (3, True))
            if one["kind"] == "map":
                self.assertIn(one["spot"], letters.SPOTS)
            if one.get("gift"):
                self.assertTrue(one["gift"][0] in g.TREATS or one["gift"][0] in g.SNACKS)
        self.assertEqual({one["spot"] for one in known.values() if one["kind"] == "map"}, set(letters.SPOTS))

    def test_none_comes_twice_until_all_are_read_and_the_diary_is_in_order(self):
        game, count = g.Game(0), len(letters.every())
        got = [game.open_bottle()["key"] for _ in range(count)]
        self.assertEqual(len(set(got)), count)
        self.assertEqual([k for k in got if k.startswith("story")], [f"story_{n}" for n in range(1, 7)])
        again = {game.open_bottle()["key"] for _ in range(60)}
        self.assertFalse([k for k in again if letters.every()[k]["kind"] in letters.TRIES])      # those have paid

    def test_what_is_attached_is_yours_at_once(self):
        game, kinds = g.Game(0), set()
        for _ in range(200):
            coins, food, snacks = game.coins, dict(game.food), dict(game.snacks)
            gift = game.open_bottle()
            self.assertEqual(game.coins - coins, gift["coins"])
            self.assertEqual(sum(game.food.values()) + sum(game.snacks.values()) - sum(food.values()) - sum(snacks.values()), gift["pieces"])
            self.assertTrue(gift["food"] or 10 <= gift["coins"] <= 40)
            kinds.add("coins" if gift["coins"] else "treat" if gift["food"] in g.TREATS else "snack")
        self.assertEqual(kinds, {"coins", "treat", "snack"})
        game.set_sandbox(True)
        self.assertIsNone(game.open_bottle())

    def test_a_bottle_counts_as_a_surprise(self):
        for patch in bare_tank.PATCHES:
            patch.stop()
        try:
            game = g.Game(0)
            with mock.patch.object(game, "progress_quest", wraps=game.progress_quest) as told:
                self.assertFalse(game.step_done("surprise"))
                game.open_bottle()
            told.assert_called_once_with("surprise")
            self.assertTrue(game.step_done("surprise"))
        finally:
            for patch in bare_tank.PATCHES:
                patch.start()

    def test_a_riddle_has_one_try_and_a_map_three_and_they_pay_once(self):
        game = g.Game(0)
        game.letters = {"riddle_river": 1, "riddle_fire": 1, "map_ship": 3, "map_coral": 3, "story_1": 0}
        self.assertEqual(letters.answer(game, "riddle_river", 0), ("wrong", 0))
        self.assertIsNone(letters.answer(game, "riddle_river", 1))
        coins = game.coins
        self.assertEqual(letters.answer(game, "riddle_fire", 2), ("right", letters.RIDDLE))
        self.assertIsNone(letters.answer(game, "riddle_fire", 2))
        self.assertEqual(letters.dig(game, "map_ship", .9, .9), ("again", 0))
        self.assertEqual(letters.dig(game, "map_ship", .24, .445), ("right", letters.MAP))
        self.assertIsNone(letters.dig(game, "map_ship", .24, .445))
        self.assertEqual([letters.dig(game, "map_coral", .9, .1)[0] for _ in range(3)], ["again", "again", "wrong"])
        self.assertIsNone(letters.dig(game, "map_coral", .20, .885))
        self.assertEqual(game.coins, coins + letters.RIDDLE + letters.MAP)
        for odd in (("story_1", 0), ("nothing", 0), ("riddle_towel", 0)):      # asks nothing, does not exist, not read yet
            self.assertIsNone(letters.answer(game, *odd))

    def test_every_spot_is_found_and_no_two_are_the_same(self):
        for name, places in letters.SPOTS.items():
            for x, y, _ in places:
                found = []
                for key, one in letters.LETTERS.items():
                    if one["kind"] == "map":
                        game = g.Game(0)
                        game.letters = {key: 3}
                        if letters.dig(game, key, x, y)[0] == "right":
                            found.append(one["spot"])
                self.assertEqual(found, [name])

    def test_saved_and_whatever_is_odd_is_dropped(self):
        game = g.Game(0)
        game.letters = {"map_ship": 2, "tip_shy": 0}
        self.assertEqual(reload(game).letters, game.letters)
        self.assertEqual(reload(game, lambda d: d.pop("letters")).letters, {})
        for bad in (3, [1], {"map_ship": 99, "x": 1, "story_1": 5, "tip_shy": "a", "riddle_fire": True}):
            back = reload(game, lambda d: d.update(letters=bad)).letters
            self.assertEqual(back, {"map_ship": 3, "story_1": 0} if isinstance(bad, dict) else {})


class Foods(unittest.TestCase):
    def test_every_food_has_its_pictures_and_words(self):
        for kind in [*g.TREATS, *g.SNACKS]:
            for name in (kind, kind + "_shop"):
                self.assertTrue(os.path.exists(os.path.join(b.ITEMS, name + ".png")), name)
        self.assertEqual(set(b.BUFF_WORDS), set(g.TREATS))
        for kind in g.TREATS:
            self.assertTrue(os.path.exists(os.path.join(b.ITEMS, f"buff_{kind}_{b.BUFF_FRAMES - 1}.png")), kind)

    def test_who_wants_which(self):
        game, pet = adult()
        self.assertEqual({k for k in g.TREATS if not pet.wants(k)}, {"eggyolk"})
        pet.love, pet.xp = g.LOVE_MAX, 0
        self.assertEqual({k for k in g.TREATS if pet.wants(k)}, {"daphnia", "moonjelly", "eggyolk"})

    def test_stat_food_lifts_past_the_limit_for_a_while_and_changes_nothing_for_good(self):
        game, pet = adult()
        pet.stats, pet.caps = {s: 150 for s in contest.STATS}, {s: 150 for s in contest.STATS}
        worth, condition = game.sell_value(pet), contest.form(game, pet, 1000)
        plain = contest.power({**contest.entrant(game, pet, 1000)})
        for _ in range(2):
            game.eat(pet, "beefheart")
        self.assertEqual(pet.buffs, {"beefheart": 3600})
        self.assertEqual(contest.fit(pet), {"strength": 165, "agility": 150, "toughness": 150, "focus": 150})
        game.eat(pet, "royaljelly")
        self.assertEqual(contest.fit(pet), {"strength": 175, "agility": 160, "toughness": 160, "focus": 160})
        mine = contest.entrant(game, pet, 1000)
        self.assertGreater(contest.power(mine), plain)
        self.assertEqual(contest.read_stats(mine["stats"], contest.STAT_TOP), mine["stats"])         # a saved tournament keeps it
        self.assertEqual((set(pet.stats.values()), game.sell_value(pet), contest.form(game, pet, 1000)), ({150}, worth, condition))
        self.assertEqual(contest.inherit(pet.stats, pet.stats, random.Random(1)), contest.inherit({s: 150 for s in contest.STATS}, {s: 150 for s in contest.STATS}, random.Random(1)))
        pet.buffs = {}
        self.assertEqual(contest.fit(pet), pet.stats)

    def test_egg_yolk_and_sea_grapes(self):
        game, pet = adult()
        pet.xp = 0
        game.eat(pet, "eggyolk")
        pet.hunger = g.PECKISH
        game.eat(pet)
        self.assertEqual(pet.xp, 2 * game.pellet[3])
        self.assertGreater(contest.train_risk(0, 0, pet), 0)
        pet.buffs = {"seagrape": 60.0}
        self.assertEqual(contest.train_risk(0, 0, pet), 0)

    def test_waxworm(self):
        game, pet = adult()
        game._love(pet, 2)
        self.assertEqual(pet.love, 2)
        pet.buffs = {"waxworm": 60}
        game._love(pet, 2)
        self.assertEqual(pet.love, 2 + 2 * g.FOND)

    def test_mosquito_larvae(self):
        gained = []
        for buffs in ({}, {"mosquito": 600}):
            game, pet = adult()
            pet.stamina, pet.stamina_at, pet.buffs = 10.0, 1000, dict(buffs)
            for t in range(1010, 1310, 10):
                game.tick(t)
            gained.append(contest.stamina(pet, 1300) - 10)
        self.assertAlmostEqual(gained[1], gained[0] * g.LARVAE_REST, delta=.01)

    def test_moon_jelly(self):
        game, pet = adult()
        usual = game.hunger_pace(pet)
        pet.buffs = {"moonjelly": 9e9}
        self.assertEqual(game.hunger_pace(pet), usual * g.JELLY_HUNGER)
        for other in game.own[1:]:
            other.shown = False
        with mock.patch.object(g, "ILL_EVERY", 1):
            self.assertEqual(game.weather(1000, g.ILL_ROLL), [])
            pet.buffs = {}
            self.assertEqual(game.weather(1000, g.ILL_ROLL), [("ill", pet)])

    def test_spirulina_and_fire_shrimp(self):
        def many(buffs):
            out = []
            for seed in range(1500):
                game, pet = adult(stat=20)
                game.rng, game.coins, pet.buffs = random.Random(seed), 999, dict(buffs)
                out.append(contest.train(game, pet, "focus", 1000))
            return out
        with mock.patch.object(contest, "form", return_value=(3, 2)):
            plain, green, fiery = many({}), many({"spirulina": 9}), many({"fireshrimp": 9})
        self.assertTrue(all(b_["gain"] == a["gain"] + 1 for a, b_ in zip(plain, green)))
        rare = [sum(s["boost"] > 1 for s in many_) / 1500 for many_ in (plain, fiery)]
        self.assertAlmostEqual(rare[0], .10, delta=.03)
        self.assertAlmostEqual(rare[1], .20, delta=.04)


class Auras(unittest.TestCase):
    def test_it_is_rare_and_fire_shrimp_doubles_it(self):
        _, pet = adult()
        for buffs, odds in (({}, contest.AURA), ({"fireshrimp": 9}, 2 * contest.AURA)):
            pet.buffs, rng = buffs, random.Random(1)
            got = [contest.spark(pet, rng) for _ in range(20000)]
            self.assertAlmostEqual(sum(map(bool, got)) / 20000, odds, delta=.01)
            self.assertAlmostEqual(got.count(3) / sum(map(bool, got)), contest.AURA_TRIPLE, delta=.04)

    def test_without_one_a_match_is_as_it_was(self):
        game, pet = adult()
        me = contest.entrant(game, pet, 1000)
        self.assertEqual(contest.duel(me, me, random.Random(5)), contest.duel(me, me, random.Random(5), None))

    def test_in_a_match_it_comes_when_cornered_strikes_first_and_helps(self):
        game, pet = adult()
        me = contest.entrant(game, pet, 1000)
        won = {}
        for boost in (0, 2, 3):
            wins = 0
            for seed in range(1500):
                fire = {"boost": boost} if boost else None
                who, steps = contest.duel(me, me, random.Random(seed), fire)
                wins += who == 0
                if fire and "at" in fire:
                    at = fire["at"]
                    self.assertEqual(steps[at][2], 0)
                    self.assertTrue(0 < steps[at - 1][0] <= contest.CORNERED)
                    self.assertTrue(at < 2 or steps[at - 2][0] > contest.CORNERED)
                elif fire:
                    self.assertTrue(who == 0 and steps[-1][0] > contest.CORNERED)
            won[boost] = wins / 1500
        self.assertAlmostEqual(won[0], .5, delta=.05)
        self.assertTrue(won[0] + .12 < won[2] < won[3] - .03 and won[3] < .97, won)

    def test_the_tournament_saves_without_it(self):
        game, pet = adult(stat=30)
        with mock.patch.object(contest, "spark", return_value=3):
            self.assertTrue(contest.enter(game, pet, 0, KINDS, g.NAMES))
            result = contest.play(game)
        self.assertIn(result["aura"] and result["aura"]["boost"], (None, 3))
        if game.cup:
            self.assertNotIn("aura", game.cup)
            self.assertEqual(reload(game).cup["round"], 1)

    def test_in_a_race_one_later_leg_is_faster_and_clean(self):
        def run(boost):
            game, pet = adult(stat=30)
            game.rng = random.Random(3)
            with mock.patch.object(contest, "spark", return_value=boost), mock.patch.object(contest, "form", return_value=(2, 1)):
                return races.race(game, pet, 0, KINDS, g.NAMES)
        plain = run(0)
        self.assertIsNone(plain["aura"])
        for boost in (2, 3):
            lit = run(boost)
            at = lit["aura"]["at"]
            self.assertTrue(1 <= at < len(lit["course"]))
            clean = plain["times"][0][at] - races.BUMP_TIME * plain["bumps"][0][at]
            self.assertAlmostEqual(lit["times"][0][at], clean * contest.SWIMMING[boost])
            self.assertFalse(lit["bumps"][0][at])
            self.assertEqual([t for n, t in enumerate(lit["times"][0]) if n != at], [t for n, t in enumerate(plain["times"][0]) if n != at])
            self.assertEqual(lit["place"], 1 + sum(sum(t) < sum(lit["times"][0]) for t in lit["times"][1:]))

    def test_in_a_show_it_is_worth_points_but_never_after_a_slip(self):
        for slip, gain in ((False, contest.SHOWING[3]), (True, 0)):
            game, pet = adult()
            game.refresh_quests(1000)
            game.refresh_daily(1000)
            if not game.shows:
                game.shows = [game.make_show("2026-01-01", 0)]
            with mock.patch.object(contest, "spark", return_value=3), mock.patch.object(shows, "perform", return_value=(60, slip)):
                result = game.enter_show(pet, 0, "glide")
            self.assertEqual(result["cards"][2], 60 + gain)
            self.assertEqual(result["score"], sum(result["cards"]))
            self.assertEqual(result["aura"], None if slip else {"boost": 3})
            self.assertNotIn("aura", game.shows[0]["result"])


class InTheTank(AppCase):
    def awake(self, now=1000):
        app = self.start(now)
        app.hidden = app.user_hidden = b.Sprite.hidden = False
        self.addCleanup(setattr, b.Sprite, "hidden", False)
        app.hostile.raid_in = app.hostile.algae_in = app.surprises.wait = 1e9
        return app

    def test_the_machine_hangs_there_and_feeds_the_same_when_put_away(self):
        app = self.awake()
        self.assertIsNone(app.machine)
        app.game.owned.add("autofeeder")
        app.sync_shop()
        machine = app.machine
        self.assertIn(machine.win, app.windows())
        self.assertNotIn("autofeeder", app.decor)
        self.assertEqual(app.game.decor_out, [])                    # it is not a decoration: no effect, no star
        before = len(app.pellets)
        app.auto_drop(app.fishes[0])
        p = app.pellets[-1]
        self.assertEqual((len(app.pellets), p.auto), (before + 1, app.fishes[0].pet))
        self.assertLess(abs(p.x - machine.x) + abs(p.y - machine.y), 90)
        self.assertIs(machine.image, app.picture(b.ITEMS, "autofeeder_open.png"))
        for _ in range(autofeeder.OPEN + 1):
            app.ticks += 1
            app.move_items()
        self.assertIs(machine.image, app.picture(b.ITEMS, "autofeeder_shut.png"))
        app.take_pellet(p)
        app.show_feeder(False)
        self.assertIsNone(app.machine)
        self.assertIn("autofeeder", app.game.owned)
        app.auto_drop(app.fishes[0])                                # from the top, as before
        self.assertEqual(app.pellets[-1].goal, None)
        app.show_feeder(True)
        self.assertIsNotNone(app.machine)
        self.assertEqual(self.errors, [])

    def test_a_pellet_reaches_a_fish_at_the_far_side(self):
        app = self.awake()
        app.game.owned.add("autofeeder")
        app.game.feeder_at = [app.left, app.top]
        app.sync_shop()
        fish = app.fishes[0]
        fish.sprite.move(app.right - 100, fish.y)
        app.auto_drop(fish)
        p = app.pellets[-1]
        while p in app.pellets and p.y < app.floor(p):
            app.ticks += 1
            app.move_items()
        self.assertLess(abs(p.x - fish.x), 60)
        self.assertEqual(p.landed, 0)

    def test_its_place_is_kept_and_stays_on_the_screen(self):
        app = self.awake()
        app.game.owned.add("autofeeder")
        app.sync_shop()
        m = app.machine
        event = lambda x, y: types.SimpleNamespace(x_root=x, y_root=y)
        m.canvas.event_generate("<ButtonPress-1>")
        m.grip = (0, 0)
        m.drag(event(700, 200))
        self.assertEqual(app.game.feeder_at, [700, 200])
        m.drag(event(-500, 99999))
        self.assertGreaterEqual(m.x - m.size[0] / 2, app.left)
        self.assertLessEqual(m.y, (app.top + app.bottom) / 2)
        m.let_go(None)
        app.game.feeder_shown = False
        back = reload(app.game)
        self.assertEqual((back.feeder_at, back.feeder_shown, back.feeder_out), (app.game.feeder_at, False, False))
        for bad in (3, [1], ["a", 2], [None, 1], [True, 2]):
            self.assertIsNone(reload(app.game, lambda d: d.update(feeder_at=bad)).feeder_at)
        old = reload(app.game, lambda d: (d.pop("feeder_at"), d.pop("feeder_shown")))
        self.assertTrue(old.feeder_out)                             # who had one already sees it now
        self.assertEqual(self.errors, [])

    def test_the_shop_puts_it_away_and_back(self):
        app = self.awake()
        app.game.owned.add("autofeeder")
        app.sync_shop()
        app.show_game_menu("shop")
        app.game_menu.pick_tab("upgrades")
        found = lambda: [w for w in test_app.buttons(app.game_menu.win) if w["text"] in ("Put away", "Put back")]
        for text, out in (("Put away", False), ("Put back", True)):
            button, = found()
            self.assertEqual(button["text"], text)
            button.invoke()
            app.game_menu.refresh()
            self.assertEqual(bool(app.machine), out)
        self.assertEqual(self.errors, [])

    def test_from_the_bottle_to_the_letter(self):
        app = self.awake()
        app.surprises.start("bottle")
        app.surprises.wait = 1e9
        app.surprises.click()
        app.surprises.click()
        self.assertEqual(len(app.game.letters), 1)                  # yours already, and only one
        with open(b.SAVE, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["letters"], app.game.letters)
        self.assertIsNone(app.letter)
        for _ in range(round(surprise.OUT_FOR / surprise.TICK) + 2):
            app.surprises.tick(time.time())
        self.assertTrue(app.letter.alive())
        self.assertEqual(app.letter.key, *app.game.letters)
        self.assertEqual(app.surprises.sprites(), [])
        app.letter.close()
        end = time.perf_counter() + 6                                # it is crumpled and falls first
        while app.letter.alive() and time.perf_counter() < end:
            app.root.update()
        self.assertFalse(app.letter.alive())
        self.assertEqual(self.errors, [])

    def test_every_letter_fits_on_its_sheet(self):
        app = self.awake()
        for key, one in letters.every().items():
            app.game.letters[key] = letters.TRIES.get(one["kind"], 0)
            app.show_letter(key, {"key": key, "coins": 0, "food": "mosquito", "pieces": 2})
            sheet = app.letter
            boxes = [sheet.canvas.bbox(i) for i in sheet.canvas.find_all() if sheet.canvas.type(i) == "text"]
            self.assertTrue(all(b_[0] >= 40 and b_[2] <= parchment.WIDE - 40 for b_ in boxes), key)
            writing = max(b_[3] for b_ in boxes if b_[1] < parchment.END - 60)
            self.assertLess(writing, parchment.END - 40, key)
        app.letter.win.destroy()

    def test_solving_them_in_the_window(self):
        app = self.awake()
        app.game.letters = {"riddle_fire": 1, "map_ship": 3}
        coins = app.game.coins
        app.show_letter("riddle_fire")
        app.letter.answer(2)
        app.letter.answer(2)
        app.show_letter("map_ship")
        sheet, at = app.letter, lambda x, y: types.SimpleNamespace(x=x, y=y)
        sheet.dig(at(106, 271))                                     # still the side with the writing
        self.assertEqual(app.game.letters["map_ship"], 3)
        sheet.turn()
        sheet.moved = True
        sheet.dig(at(106, 271))                                     # that was moving the sheet
        sheet.moved = False
        self.assertEqual(app.game.letters["map_ship"], 3)
        sheet.dig(at(300, 300))
        self.assertEqual(app.game.letters["map_ship"], 2)
        sheet.dig(at(106, 271))
        sheet.dig(at(106, 271))
        self.assertEqual(app.game.coins, coins + letters.RIDDLE + letters.MAP)
        sheet.back()
        sheet.turn()
        sheet.close()
        self.assertEqual(self.errors, [])

    def test_read_again_from_the_collection(self):
        app = self.awake()
        app.game.letters = {"story_1": 0, "map_ship": 2}
        app.show_game_menu("book")
        app.game_menu.content.open("letters")
        texts = [w["text"] for page in app.game_menu.content.pages for w in self.labels(page)]
        self.assertIn("Part 1", texts)
        self.assertIn("Not on land  -  unsolved", texts)
        self.assertEqual(texts.count("?"), len(letters.every()) - 2)
        self.assertEqual(self.errors, [])

    def labels(self, widget):
        for child in widget.winfo_children():
            if child.winfo_class() == "Label":
                yield child
            yield from self.labels(child)

    # ------------------------------------------------------------ auras, in the windows
    def watch(self, st, heard):
        """Play it to the end.  Returns how long it stood still for the aura."""
        frozen = 0
        while not st.done:
            if st.since is None:
                self.assertFalse({"dim", "aura", "rays"} & set(st.items))         # nothing gives it away
                self.assertFalse([n for n in heard if n.startswith("charge")])
            before = st.t
            st.step(.04)
            frozen += .04 * (st.t == before)
        st.step(.04)
        return frozen

    def windows(self, app, boost):
        """Each kind of contest, with an aura."""
        game, pet = app.game, app.game.own[0]
        pet.xp, pet.hunger, pet.stats = 60, 0.0, {s: 60 for s in contest.STATS}
        with mock.patch.object(contest, "spark", return_value=boost), mock.patch.object(shows, "perform", return_value=(60, False)):
            while True:
                pet.stamina, pet.entries = 100.0, ("", frozenset())
                contest.enter(game, pet, 0, KINDS, g.NAMES)
                match = contest.play(game)
                game.cup = game.cup_pet = None
                if match["aura"]:
                    break
            pet.stamina, pet.entries = 100.0, ("", frozenset())
            race = races.race(game, pet, 0, KINDS, g.NAMES)
            game.shows = [game.make_show("2026-01-01", 0)]
            pet.stamina = 100.0
            show = game.enter_show(pet, 0, "glide")
        yield lambda: stage.Duel(app, match)
        yield lambda: raceway.Race(app, race)
        yield lambda: pageant.Pageant(app, game.shows[0], show)

    def test_an_aura_in_every_contest(self):
        app = self.awake()
        for boost, missing in ((2, False), (3, True)):
            heard = []
            with mock.patch.object(stage.Stage, "tick", still), mock.patch.object(b.App, "play", lambda _, folder, name: heard.append(name)), \
                    mock.patch.object(stage.aura, "Aura", side_effect=ImportError) if missing else mock.patch.object(stage, "SPEED", 1):
                for make in self.windows(app, boost):
                    with mock.patch.object(stage.Stage, "tick", still), \
                            mock.patch.object(b.App, "play", lambda _, folder, name: heard.append(name)):
                        heard.clear()
                        st = make()
                        self.watch(st, heard)
                        self.assertIn(f"charge_{boost}", heard)
                        self.assertEqual(heard.count(f"charge_{boost}"), 1)
                        self.assertEqual("aura" in st.items, not missing)
                        st.win.destroy()
                        for early in (0, 40):                       # skipped at once, or a little later
                            st = make()
                            for _ in range(early):
                                st.step(.04)
                            while not st.done:
                                st.skip()
                            st.step(.04)
                            st.win.destroy()
                        st = make()
                        st.step(.04)
                        st.close()
        self.assertEqual(self.errors, [])


if __name__ == "__main__":
    unittest.main()
