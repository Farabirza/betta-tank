"""The app itself, off screen: no tray icon, no sounds, no painting and never your real save.

Run:  python -m unittest test_app"""
import json
import ctypes
import os
import queue
import random
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
import unittest
from unittest import mock

_data = tempfile.TemporaryDirectory()
os.environ["BETTA_DATA"] = _data.name                 # before the game looks where to save

import arena  # noqa: E402
import bare_tank  # noqa: E402
import betta_tank as b  # noqa: E402
import contest  # noqa: E402
import game as g
import hostile  # noqa: E402
import gamemenu  # noqa: E402
import genes  # noqa: E402
import mytank  # noqa: E402
import pairs  # noqa: E402
import races  # noqa: E402
import rivals  # noqa: E402
import shows  # noqa: E402
import stage  # noqa: E402
import surprise  # noqa: E402
import win  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


class Shell:
    def __init__(self, *_):
        self.events, self.ready = queue.Queue(), threading.Event()
        self.ready.set()

    def start(self):
        pass

    stop = start

    def notify(self, *_):
        pass


_box = mytank.box


def still(*_):
    """Instead of a tick.  It has a name: Tk names a timer after its function, and one left over from a closed
    window would run any later lambda that has the same id."""


def box(app, title):
    d = _box(app, title)
    d.withdraw()
    return d


def centre(app, d):
    d.update_idletasks()
    d.geometry("+-6000+100")                          # laid out like a real window, but out of sight
    d.deiconify()
    d.update()


def buttons(widget):
    for child in widget.winfo_children():
        if isinstance(child, tk.Button):
            yield child
        yield from buttons(child)


def every(widget):
    for child in widget.winfo_children():
        yield child
        yield from every(child)


def texts(widget):
    for child in widget.winfo_children():
        if isinstance(child, tk.Label):
            yield str(child.cget("text"))
        yield from texts(child)


PERKS = g.PERKS


def setUpModule():
    bare_tank.start()
    g.PERKS = {}          # natures are random: keep their perks out of the timings


def tearDownModule():
    bare_tank.stop()
    g.PERKS = PERKS


REAL_LOOP = b.App.loop          # the tests stub it out; a few run it for real


PLAY = b.App.play
SAY = b.App.say             # the real one: tests only note what is said


class AppCase(unittest.TestCase):
    def setUp(self):
        if not os.path.abspath(b.SAVE).startswith(os.path.abspath(_data.name)):      # never write over a real save
            raise RuntimeError(f"the tests would use the real save: {b.SAVE}")
        self.said, self.errors, self.app = [], [], None
        for target, name, new in ((win, "Shell", Shell), (b.App, "paint", lambda *_: None), (b.App, "start_painting", lambda *_: None),
                                  (b.App, "play", lambda *_: None), (g, "ILL_EVERY", float("inf")),
                                  (b.App, "chime", lambda *_: None), (b.App, "loop", lambda *_: None),
                                  (b.App, "apply_wallpaper", lambda *_: None),
                                  (b.App, "say", lambda _, text, *a, **k: self.said.append(text)),
                                  (b.Sprite, "hidden", True), (mytank, "box", box), (mytank, "centre", centre)):
            patch = mock.patch.object(target, name, new)
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(self.close)
        if os.path.exists(b.SAVE):
            os.remove(b.SAVE)

    def close(self):
        if self.app:
            try:
                self.app.root.destroy()
            except tk.TclError:
                pass                                  # it has quit already
            self.app = None

    def start(self, coins=None):
        """The app with a male and two females, or (no coins given) with whatever was saved."""
        if coins is not None:
            game = g.Game(time.time())
            game.coins = coins
            game.own[:] = [g.Pet("veiltail", name, xp=60, hunger=0, sex=sex, nature="Lazy")
                           for name, sex in (("Dad", "male"), ("Mum", "female"), ("Eve", "female"))]
            game.save(b.SAVE)
        root = tk.Tk()
        root.withdraw()
        root.report_callback_exception = lambda *e: self.errors.append(repr(e[1]))
        self.app = b.App(root)
        self.app.hidden = self.app.user_hidden = True
        return self.app


class Extras(AppCase):
    def test_delivering_an_order_from_the_menu(self):
        app = self.start(0)
        game = app.game
        eve = game.own[2]
        order = {"type": genes.type_of(eve.genome), "pattern": None, "bonus": 50}
        game.orders = [order]
        app.show_game_menu("quests")
        self.assertTrue(any("Deliver Eve" in b_.cget("text") for b_ in buttons(app.game_menu.win)))
        pay = game.order_pay(eve, order)
        mytank.confirm_order(app, eve, order).yes()
        self.assertEqual((game.coins, eve in game.own, eve in [f.pet for f in app.fishes]), (pay, False, False))

    def test_requests_can_be_refreshed_once_a_day_from_the_menu(self):
        app = self.start(0)
        app.show_game_menu("quests")
        before = list(app.game.orders)
        press = lambda: next(x for x in buttons(app.game_menu.win) if x.cget("text").startswith("Refresh"))
        press().invoke()
        self.assertFalse([o for o in app.game.orders if o in before])
        self.assertEqual((press().cget("text"), str(press().cget("state"))), ("Refreshed for today", "disabled"))
        self.assertEqual(g.Game.load(b.SAVE, time.time()).orders, app.game.orders)

    def test_a_fish_reminds_you_when_the_pellets_run_low(self):
        app = self.start(0)
        app.hidden = app.user_hidden = False
        asked = lambda: sum("left!" in s for s in self.said)
        app.game.pellets = g.PELLETS_LOW + 1
        app.remind_pellets(1000)
        self.assertEqual(asked(), 0)
        app.game.pellets = g.PELLETS_LOW
        for now, times in ((1000, 1), (1010, 1), (1000 + b.LOW_EVERY, 2)):
            app.remind_pellets(now)
            self.assertEqual(asked(), times)
        app.game.coins = g.PELLET_PRICE
        app.buy_pellets()
        app.remind_pellets(9000)
        app.game.pellets = 5
        app.set_focus("left")
        app.remind_pellets(9001)
        self.assertEqual(asked(), 2)
        app.set_focus("")
        app.remind_pellets(9001)
        self.assertEqual(asked(), 3)                                    # a new shortage is told at once

    def test_focus_mode_keeps_the_fish_in_a_corner_and_quiet(self):
        app = self.start(100)
        app.hostile.start_raid()
        for corner in ("right", "left"):
            app.set_focus(corner)
            left, top, right, bottom = app.corner()
            self.assertTrue(app.left <= left < right <= app.right and bottom == app.bottom)
            now = time.time()
            for n in range(3000):
                now += .04
                app.ticks += 1
                app.move_fishes(now)
                app.hostile.tick(now)
                if n > 1500:
                    for f in app.fishes:
                        self.assertTrue(left <= f.x <= right and top <= f.y <= bottom, (corner, f.x, f.y))
                        self.assertIn(f.mode, ("swim", "idle"))
        self.assertIsNone(app.hostile.crab)
        waits = app.hostile.raid_in, app.hostile.algae_in, app.surprises.wait, app.invasion.wait
        for part in (app.hostile, app.surprises, app.invasion):
            part.tick(now)
        self.assertEqual((app.hostile.raid_in, app.hostile.algae_in, app.surprises.wait, app.invasion.wait), waits)
        app.set_focus("")
        app.hostile.tick(now)
        self.assertLess(app.hostile.raid_in, waits[0])
        self.assertEqual(self.errors, [])

    def test_only_what_you_do_makes_a_sound_or_a_bubble_in_focus_mode(self):
        app = self.start(100)
        app.set_focus("right")
        for unasked, times in ((True, 0), (False, 1)):
            app.unasked = unasked
            with mock.patch.object(b.winsound, "PlaySound") as sound:
                PLAY(app, b.ITEMS, "snd_click")
            self.assertEqual(sound.call_count, times)
            SAY(app, "Hello", 3)
            self.assertEqual(bool(app.bubble), bool(times))
        fish = app.fishes[0]
        app.game.owned.add("autofeeder")
        fish.pet.hunger, app.game.last = float(g.AUTO_FEED), time.time() - 1
        app.rules(time.time())
        self.assertEqual((app.pellets, app.game.pellets), ([], g.PELLET_PACK - 1))
        self.assertLess(fish.pet.hunger, g.AUTO_FEED)
        app.game.pellets = 1                                             # the last one goes meanwhile: you hear it afterwards
        self.assertTrue(app.game.use_pellet())
        app.rules(time.time())
        self.assertFalse(any("last pellet" in s for s in self.said))
        app.set_focus("")
        app.rules(time.time())
        self.assertTrue(any("last pellet" in s for s in self.said))

    def tank(self, app, seconds, now=None):
        """The tank for a while, as the loop runs it."""
        now = now or time.time()
        for _ in range(round(seconds / .04)):
            now += .04
            app.ticks += 1
            app.hostile.tick(now)
            app.surprises.tick(now)
            app.move_items()
            app.move_effects()
            app.move_sparkles()
            app.move_fishes(now)
            app.bubbles.update(app.top)
        return now

    def raid(self, app):
        app.hidden = app.user_hidden = False
        app.hostile.algae_in = app.surprises.wait = 1e9
        app.hostile.raid_in = 0
        app.hostile.tick(time.time())
        return app.hostile.crab

    def test_the_wild_crab_stays_until_you_click_it(self):
        app = self.start(0)
        app.game.owned |= {"snail"}
        app.sync_shop()
        for pet in app.game.own:
            pet.nature = "Feisty"
        crab = self.raid(app)
        self.assertIn("won't leave until you click", self.said[-1])
        for x in range(5):
            app.drop_coin(app.fishes[0], "bronze")
        with mock.patch.object(hostile.random, "random", lambda: .35):      # fish that never look away, nor sleep: also not at night
            self.tank(app, 120)
        self.assertIs(app.hostile.crab, crab)
        self.assertEqual(crab.mode, "raid")
        self.assertTrue(any("Get out" in s for s in self.said))
        loot, coins = sum(crab.loot), app.game.coins
        app.hostile.click(None)
        self.assertEqual(app.game.coins, coins + loot + 5)
        self.tank(app, 25)
        self.assertIsNone(app.hostile.crab)                    # and no other one right behind it
        self.assertGreater(app.hostile.raid_in, 60)
        self.assertEqual(self.errors, [])

    def test_your_own_crab_chases_it_off(self):
        for kind in ("hermit", "ghostcrab"):
            app = self.start(0)
            app.game.owned |= {"snail", "hermit", "ghostcrab", "guard"}
            app.game.helpers_hidden = {"snail", "hermit", "ghostcrab"}
            app.sync_shop()
            crab = self.raid(app)
            now = self.tank(app, 30)
            self.assertEqual(crab.mode, "raid", kind)           # put away, they do nothing
            app.game.show_helper(kind, True)
            app.sync_shop()
            self.assertEqual(app.hostile.chaser(), app.helpers[kind])
            coins = app.game.coins
            self.tank(app, 60, now)
            self.assertIsNone(app.hostile.crab, kind)
            self.assertTrue(any("chased it off" in s for s in self.said))
            self.assertEqual(app.game.coins, coins)             # no bounty for that
            self.assertEqual(self.errors, [])
            self.close()

    def test_a_pairing_is_danced_and_told_once(self):
        def told():
            return sum("are a pair now" in s for s in self.said)

        app = self.start(0)
        dad, mum, eve = app.game.own
        app.hidden = app.user_hidden = False
        app.hostile.raid_in = app.hostile.algae_in = app.surprises.wait = 1e9
        pairs.join(app.game, dad, mum)
        app.now_a_pair(dad)
        self.assertEqual((told(), bool(app.wooing)), (0, True))
        seen, now = set(), time.time()
        for _ in range(60):
            now = self.tank(app, .2, now)
            seen |= {s.name for s in app.sparkles}
        self.assertTrue({"heart", "love"} <= seen)
        self.assertEqual((told(), app.wooing), (1, None))
        app.now_a_pair(dad)
        app.fishes[0].dragging = True                           # you pull one away
        self.tank(app, .1, now)
        self.assertEqual((told(), app.wooing), (2, None))
        app.fishes[0].dragging = None
        app.hidden = True                                       # nobody is watching
        app.now_a_pair(dad)
        self.assertEqual((told(), app.wooing), (3, None))
        app.hidden = False
        app.woo(dad, mum, False, lambda: app.squabbled(dad, mum))
        app.set_sandbox(True)
        self.assertIsNone(app.wooing)
        self.assertEqual(self.errors, [])

    def test_a_surprise_pays_once_and_shows_it(self):
        app = self.start(0)
        app.hidden = app.user_hidden = False
        app.hostile.raid_in = app.hostile.algae_in = app.surprises.wait = 1e9
        for kind, gift, light in (("chest", (50, None), "treasure"), ("chest", (0, "bloodworm"), "wonder"), ("visitor", (70, None), "stardust")):
            app.surprises.start(kind)
            if kind == "visitor":
                app.unpainted.add(app.surprises.guest.painted)
                app.surprises.arrive()
            app.surprises.wait = 1e9
            with mock.patch.object(g.Game, "open_surprise", return_value=gift) as opened:
                app.surprises.click()
                app.surprises.click()
                self.assertEqual(opened.call_count, 1)
            seen, now = set(), time.time()
            for _ in range(40):
                now = self.tank(app, .1, now)
                seen |= {s.name for s in app.sparkles}
            self.assertIn(light, seen)
            self.assertEqual(len([s for s in self.said if "50 coins" in s or "3 x" in s or "70 coins" in s]),
                             {"treasure": 1, "wonder": 2, "stardust": 3}[light])
            self.tank(app, 6, now)
            self.assertEqual(app.surprises.sprites(), [])
        self.assertEqual(self.errors, [])

    def test_surprises_open_and_go_away(self):
        app = self.start(0)
        for kind in ("bottle", "chest"):
            app.surprises.start(kind)
            for _ in range(20):
                app.surprises.tick(time.time())
            self.assertIn(app.surprises.thing.win, app.windows())
            owned = lambda: app.game.coins + sum(app.game.food.values()) + sum(app.game.snacks.values())
            before = owned()
            app.surprises.click()
            self.assertIsNone(app.surprises.thing)
            self.assertIn(app.surprises.opened.win, app.windows())        # open for a moment, then gone
            app.surprises.wait = 999
            for _ in range(80):
                app.surprises.tick(time.time())
            self.assertIsNone(app.surprises.opened)
            self.assertGreater(owned(), before)
        app.surprises.start("visitor")                # not painted yet: it waits
        self.assertIsNone(app.surprises.thing)
        app.unpainted.add(app.surprises.guest.painted)
        app.surprises.tick(time.time())
        self.assertEqual(app.surprises.thing.kind, "visitor")
        app.surprises.tick(time.time())
        app.set_sandbox(True)
        self.assertIsNone(app.surprises.thing)

    def test_a_new_player_sees_a_chest_soon_and_the_first_steps(self):
        app = self.start(0)
        app.surprises.again()
        self.assertLessEqual(app.surprises.wait, 150)
        app.surprises.wait = 0
        app.surprises.tick(time.time())
        self.assertEqual(app.surprises.thing.kind, "chest")
        for done in (False, True):
            app.game.steps = {k: row[1] for k, row in g.STEPS.items()} if done else {"feed": 1}
            app.show_game_menu("quests")
            app.game_menu.refresh(force=True)
            words = [w["text"] for w in every(app.game_menu.win) if isinstance(w, tk.Label)]
            self.assertEqual("First steps" in words, not done)
            self.assertNotIn("Feed a fish", words)                        # finished ones make room
        app.surprises.clear()
        app.surprises.again()
        self.assertGreater(app.surprises.wait, 150)

    def test_rewards_are_announced_and_the_pages_open(self):
        app = self.start(0)
        app.game.book["types"] = set(list(genes.TYPES)[:5])
        app.rules(time.time())
        app.rules(time.time())
        self.assertEqual((app.game.coins, sum("Reward for" in s for s in self.said)), (0, 1))      # said once, and yours to claim
        for page in ("book", "tank", "fish", "show"):
            app.show_game_menu(page)
            app.root.update()
        app.describe(app.fishes[0])
        self.assertEqual(self.errors, [])


class Quests(AppCase):
    def test_what_you_do_yourself_counts(self):
        app = self.start(0)
        game = app.game

        def quest(kind):
            game.quests = [{"kind": kind, "have": 0}]
            return game.quests[0]

        q = quest("coins")
        app.drop_coin(app.fishes[0], "bronze")
        app.collect(app.coins[0])                     # a collector's pickup does not count
        self.assertEqual(q["have"], 0)
        app.drop_coin(app.fishes[0], "bronze")
        app.pick_up(app.coins[0])
        self.assertEqual(q["have"], 1)

        q = quest("algae")
        app.hostile.grow_algae()
        app.hostile.wipe(app.hostile.algae[0])        # eaten by a collector
        self.assertEqual(q["have"], 0)
        app.hostile.grow_algae()
        app.hostile.wipe(app.hostile.algae[0], mock.Mock())
        self.assertEqual(q["have"], 1)

        q = quest("crab")
        app.hostile.start_raid()
        app.hostile.scare()                           # a fish chased it off
        self.assertEqual(q["have"], 0)
        app.hostile.clear()
        app.hostile.start_raid()
        app.hostile.click(None)
        self.assertEqual(q["have"], 1)
        app.bubble_until = time.time() + 60           # "Shooed!" is still up
        app.rules(time.time())
        self.assertFalse(any("Quest done" in s for s in self.said))
        app.bubble_until = 0
        app.rules(time.time())
        self.assertTrue(any("Quest done" in s for s in self.said))

        q = quest("algae")                            # a bubble is only for fun
        app.bubbles.puff(lambda: (500, 500))
        for _ in range(8):
            app.bubbles.update(app.top)
        sprite = app.bubbles.active[0]["sprite"]
        for _ in range(3):                            # clicking it again while it bursts
            app.bubble_click(None, sprite)
        self.assertEqual(q["have"], 0)


class Arena(AppCase):
    def test_train_enter_and_watch_a_run_to_the_end(self):
        app = self.start(100)
        game = app.game
        dad = game.own[0]
        app.show_game_menu("train")
        app.train(dad, "strength")
        self.assertEqual(int(contest.stamina(dad, time.time())), contest.STAMINA - contest.TRAIN_COST)
        dad.stats, dad.ill = {s: 100 for s in contest.STATS}, False      # a session can make it ill, by chance
        app.show_game_menu("cup")
        app.enter_tournament(dad, 0)
        app.game_menu.refresh(force=True)
        app.hidden = False
        app.play_match()
        first = app.match
        app.play_match()                              # one window at a time
        self.assertIs(app.match, first)
        first.win.destroy()                           # closed midway: the result stands
        app.root.update()
        while game.cup:
            app.play_match()
            app.match.skip()
            self.assertTrue(app.match.done)
            app.match.win.destroy()
        app.hidden = True
        app.show_game_menu("fish", dad)
        app.root.update()
        self.assertEqual(self.errors, [])

    def test_skip_keeps_the_result_and_closing_early_still_tells_it(self):
        app = self.start(0)
        dad = app.game.own[0]
        dad.stats = {s: 100 for s in contest.STATS}       # wins the first round, so there is a next one
        with mock.patch.object(app.game.rng, "random", lambda: 0.0):
            app.enter_tournament(dad, 0)
            app.hidden = False
            app.play_match()
            first = app.match
            first.skip()
            end = time.time() + 0.3
            while time.time() < end:
                app.root.update()
            shown = [first.canvas.itemcget(i, "text") for i in first.canvas.find_all()
                     if first.canvas.type(i) == "text"]
            self.assertIn(first.outcome()[0], shown)
            app.play_match()                              # a finished window doesn't block the next
            self.assertFalse(first.alive())
            self.assertIsNot(app.match, first)
            app.match.close()
        self.assertEqual(self.said[-1], app.match.outcome()[0])
        app.hidden = True
        self.assertEqual(self.errors, [])

    def test_the_page_never_says_an_unfit_fish_is_ready(self):
        app = self.start(100)
        with mock.patch.object(contest, "form", lambda *_: (4, 3)):
            app.show_game_menu("train")
            ready = lambda: sum("Ready to train" in t for t in texts(app.game_menu.view))
            self.assertEqual(ready(), 3)
            app.game.own[0].ill = True
            app.game_menu.refresh()
            self.assertEqual(ready(), 2)

    def test_nothing_in_a_window_jumps_from_place_to_place(self):
        app = self.start(9000)
        app.hidden = False
        dad = app.game.own[0]

        def farthest(window, where, every):
            """The most any part of the way moves in one short step, leaving out where it turns round."""
            most, last = 0, None
            for n in range(round(window.end / every)):
                window.t = n * every
                x, y, way = where()
                if last and last[2] == way:
                    most = max(most, abs(x - last[0]), abs(y - last[1]))
                last = x, y, way
            return most

        def swimmer(side):
            duel = app.match
            duel.landed = sum(duel.t >= at + long * duel.HIT for at, long in duel.times)
            return duel.place(side)[:3]

        with mock.patch.object(stage.Stage, "tick", still):
            for seed in range(6):
                dad.stamina, app.game.cup, app.game.cup_pet = 100.0, None, None
                app.game.rng.seed(seed)
                app.enter_tournament(dad, 0)
                app.play_match()
                app.match.done = True
                for side in (0, 1):
                    self.assertLess(farthest(app.match, lambda: swimmer(side), .002), 8, (seed, side))
            app.game.cup = app.game.cup_pet = None
            for stat in contest.STATS:
                for luck in (0.0, .99):
                    dad.stamina, dad.ill = 100.0, False
                    with mock.patch.object(contest, "form", lambda *_: (0, 0)), \
                            mock.patch.object(app.game.rng, "random", lambda: luck):
                        app.train(dad, stat)
                    gym = app.workout
                    self.assertLess(farthest(gym, lambda: (*getattr(gym, stat)(*gym.go())[:2], 1), .005), 16, (stat, luck))
                    gym.win.destroy()
        app.hidden = True

    def test_a_breakthrough_is_shown_in_the_last_go(self):
        app = self.start(1000)
        dad = app.game.own[0]
        app.hidden = False
        with mock.patch.object(stage.Stage, "tick", still), \
                mock.patch.object(contest, "form", lambda *_: (2, 1)), \
                mock.patch.object(app.game.rng, "random", lambda: 0.0):
            for stat in contest.STATS:
                dad.stamina = 100.0
                app.train(dad, stat)
                gym = app.workout
                caption = lambda: gym.canvas.itemcget(gym.items["caption", ""], "text") if ("caption", "") in gym.items else ""
                while gym.t < 3:
                    gym.step(.05)
                self.assertEqual(caption(), "")               # no hint before it happens
                self.assertLess(gym.bar, gym.session["before"] + gym.session["gain"] / 3 + .1)
                while gym.t < 4:
                    gym.step(.05)
                self.assertEqual(caption(), "SUPER FIRED UP!")
                self.assertIn(gym.pictures["aura"], gym.aura.made.values())
                order = [gym.canvas.find_all().index(gym.items[k]) for k in ("backdrop", "dim", "rays", "aura", "fish", ("caption", ""))]
                self.assertEqual(order, sorted(order))
                while not gym.done:
                    gym.step(.05)
                self.assertIn("Breakthrough!", caption())
                self.assertIn("Breakthrough!", app.trained)
        app.hidden = True
        self.assertEqual(self.errors, [])

    def test_the_power_up_and_its_two_looks(self):
        app = self.start(1000)
        dad = app.game.own[0]
        app.hidden = False
        heard = []
        with mock.patch.object(stage.Stage, "tick", still), mock.patch.object(b.App, "play", lambda _, folder, name: heard.append(name)):
            for boost, missing in ((2, False), (3, False), (2, True)):
                heard.clear()
                session = {"stat": "agility", "before": 20, "gain": 12, "cost": 1, "failed": False, "boost": boost, "unwell": False}
                with mock.patch.object(stage.aura, "Aura", side_effect=ImportError) if missing else mock.patch.object(stage, "SPEED", 1):
                    gym = stage.Workout(app, dad, session)
                while gym.since is None:
                    gym.step(.025)
                still_at, took = gym.t, 0
                while gym.t == still_at or gym.hold:
                    gym.step(.025)
                    took += .025
                self.assertAlmostEqual(took, stage.CHARGE + .2, delta=.06)        # time stood still
                self.assertEqual(gym.aura is None, missing)
                self.assertEqual("aura" in gym.pictures, not missing)
                gym.skip()
                self.assertIn(f"charge_{boost}", heard)
                self.assertTrue(gym.done)
                gym.win.destroy()
                heard.clear()                                       # skipped before it happens: no charging any more
                gym = stage.Workout(app, dad, session)
                gym.step(.05)
                gym.skip()
                gym.step(.05)
                self.assertEqual([n for n in heard if n.startswith("charge")], [])
                self.assertIn("aura", gym.pictures)
                gym.win.destroy()
        for boost in (2, 3):
            for sound in (f"charge_{boost}.wav",):
                self.assertTrue(os.path.exists(os.path.join(stage.ARENA, sound)))
        app.hidden = True
        self.assertEqual(self.errors, [])

    def test_every_exercise_plays_through_and_is_charged_once(self):
        app = self.start(1000)
        app.show_game_menu("train")
        app.hidden = False
        dad = app.game.own[0]
        for stat, luck, form in (("strength", .99, (2, 1)), ("agility", .99, (4, 3)), ("toughness", 0.0, (2, 0)),
                                 ("focus", 0.0, (0, 0))):
            dad.stamina, coins, price = 100.0, app.game.coins, contest.train_price(app.game, dad, stat)
            before = dad.stats[stat]
            with mock.patch.object(stage, "SPEED", 12), mock.patch.object(contest, "form", lambda *_: form), \
                    mock.patch.object(app.game.rng, "random", lambda: luck):
                app.train(dad, stat)
                window = app.workout
                app.train(dad, stat)                      # a double click
                self.assertIs(app.workout, window)
                self.assertEqual(app.game.coins, coins - price)
                app.game_menu.refresh()                   # the page does not give the ending away
                self.assertIn("A session is on...", list(texts(app.game_menu.view)))
                end = time.time() + 10
                while not window.done and time.time() < end:
                    app.root.update()
            self.assertTrue(window.done)
            self.assertEqual(dad.stats[stat] > before, luck > 0)
            app.game_menu.refresh()
            self.assertIn(app.trained, list(texts(app.game_menu.view)))
        self.assertTrue(dad.ill)
        fish_care, = [x for x in buttons(window.win) if x["text"] == "Fish care"]
        fish_care.invoke()
        self.assertEqual(app.game_menu.page, "care")
        app.hidden = True
        self.assertEqual(self.errors, [])

    def test_the_match_animates_to_its_end(self):
        app = self.start(0)
        dad = app.game.own[0]
        app.enter_tournament(dad, 0)
        app.hidden = False
        with mock.patch.object(stage, "SPEED", 12):
            app.play_match()
            end = time.time() + 20
            while not app.match.done and time.time() < end:
                app.root.update()
        self.assertTrue(app.match.done)
        app.hidden = True
        self.assertEqual(self.errors, [])


class Racing(AppCase):
    def test_a_race_is_charged_once_and_watched_to_the_end(self):
        app = self.start(0)
        game, dad = app.game, app.game.own[0]
        app.show_game_menu("race")
        page = " ".join(texts(app.game_menu.view))
        for swimmer in races.field(game, 0, list(g.FISH), g.NAMES):       # the ones it says are the ones you meet
            self.assertIn(swimmer["name"], page)
        app.hidden = False
        dad.stats = {s: 100 for s in contest.STATS}
        with mock.patch.object(stage, "SPEED", 12):
            app.race(dad, 0)
            window = app.heat
            app.race(dad, 0)
            self.assertIs(app.heat, window)
            self.assertEqual((game.races, int(contest.stamina(dad, time.time()))), (1, 100 - races.LEVELS[0][1]))
            app.game_menu.refresh()
            self.assertIn("A race is on...", list(texts(app.game_menu.view)))
            self.assertGreater(window.result["prize"], 0)
            self.assertEqual(app.game_menu.coins["text"], "0 coins")      # the prize is not shown before its time
            end = time.time() + 15
            while not window.done and time.time() < end:
                app.root.update()
        self.assertTrue(window.done)
        self.assertEqual(window.standing([window.swum(n, window.t) for n in range(6)]), window.result["place"])
        app.game_menu.refresh()
        self.assertIn(app.raced, list(texts(app.game_menu.view)))
        self.assertEqual(app.game_menu.coins["text"], f"{game.coins} coins")
        self.assertEqual(sum("beat it" in arena.score(row) for row in game.rivals.values()), 2)
        app.show_game_menu("fish", dad)
        dad.entries = "", frozenset()
        app.race(dad, 0)
        app.heat.skip()
        shown = [app.heat.canvas.itemcget(i, "text") for i in app.heat.canvas.find_all() if app.heat.canvas.type(i) == "text"]
        self.assertIn(app.heat.outcome()[0], shown)
        dad.entries = "", frozenset()
        app.race(dad, 0)
        app.heat.close()
        self.assertEqual(self.said[-1], app.heat.outcome()[0])
        app.drop_unused_art()
        app.hidden = True
        self.assertEqual(self.errors, [])

    def test_the_picture_agrees_with_the_result_and_nobody_jumps(self):
        app = self.start(0)
        app.hidden = False
        dad = app.game.own[0]
        with mock.patch.object(stage.Stage, "tick", still):
            for seed in range(4):
                app.game.rng.seed(seed)
                dad.entries = "", frozenset()
                dad.stamina, dad.race_rank = 100.0, 3
                app.race(dad, seed)
                heat = app.heat
                heat.done = True
                for n in range(races.SWIMMERS):
                    way = [heat.swum(n, t * .005) for t in range(round(heat.end * 200))]
                    self.assertLess(max(abs(b - a) for a, b in zip(way, way[1:])), 5)
                    self.assertAlmostEqual(heat.swum(n, heat.home[n]), heat.length, delta=2)
                self.assertEqual(sorted(range(races.SWIMMERS), key=heat.home.__getitem__), heat.result["order"])
                for later in (0, .5, 2, 8):                       # and they stay in that order
                    at = heat.end + later
                    self.assertEqual(sorted(range(races.SWIMMERS), key=lambda n: -heat.swum(n, at)), heat.result["order"])
        app.hidden = True

    def test_a_rival_speaks_up_in_a_match(self):
        app = self.start(0)
        dad = app.game.own[0]
        app.hidden = False
        app.enter_tournament(dad, 0)
        cup = app.game.cup
        foe = contest.next_match(cup)[1]
        cup["entrants"][foe] = contest.known_rival(app.game, "zip", 19, app.game.rng)
        app.show_game_menu("cup")
        self.assertTrue(any("Zip, the Quick" in t for t in texts(app.game_menu.view)))
        with mock.patch.object(stage.Stage, "tick", still):
            app.play_match()
            duel = app.match
            line = lambda: duel.canvas.itemcget(duel.items["line"], "text")
            while duel.t < 1:
                duel.step(.05)
            self.assertIn(rivals.RIVALS["zip"]["lines"][rivals.FIRST], line())
            while not duel.done:
                duel.step(.05)
            self.assertIn(duel.result["said"][1], line())
        app.hidden = True
        self.assertEqual(self.errors, [])


class Care(AppCase):
    def test_an_unwell_fish_leaves_the_tank_and_comes_back(self):
        app = self.start(100)
        dad, fish, now = app.game.own[0], app.fishes[0], time.time()
        dad.ill = True
        app.show_game_menu("care")
        self.assertIn("(1)", app.game_menu.nav["My fish"]["text"])
        put, = [x for x in buttons(app.game_menu.view) if x["text"].startswith("Put in care")]
        put.invoke()
        self.assertEqual((app.game.coins, dad.mood, app.care_left(dad)), (100 - g.CARE_COST, "In care", "30m of care left"))
        self.assertNotIn(fish, app.fishes)
        self.assertEqual(len(app.fishes), len(app.game.own) - 1)
        for page, _ in gamemenu.PAGES:
            app.show_game_menu(page, dad if page == "fish" else None)
        with mock.patch.object(b.time, "time", lambda: now + g.CARE_TIME + 5):
            app.game.last = now + g.CARE_TIME + 4
            app.rules(now + g.CARE_TIME + 5)
        self.assertEqual((dad.mood, dad.ill), ("Full", False))
        self.assertIn(dad, [f.pet for f in app.fishes])
        self.assertIn("Dad is well again!", self.said)
        self.assertEqual(self.errors, [])

    def test_the_only_fish_can_go_too_and_reset_closes_the_gym(self):
        app = self.start(500)
        for pet in app.game.own[1:]:
            app.release(pet)
        pet, = app.game.own
        app.hidden = False
        app.train(pet, "focus")
        pet.ill = True
        app.put_in_care(pet)
        self.assertEqual(app.fishes, [])                      # an empty tank still works
        SAY(app, "still talking")
        app.place_bubble()
        app.menu_open = False
        app.toggle_feeder()
        app.drop(300, 300)
        app.stop_feeding()
        app.move_items()
        app.move_fishes(time.time())
        app.tend_nest()
        app.rules(time.time())
        for page, _ in gamemenu.PAGES:
            app.show_game_menu(page)
        app.reset()
        self.addCleanup(os.remove, b.SAVE + ".bak")
        self.assertIsNone(app.workout)
        app.root.update()
        app.hidden = True
        self.assertEqual(self.errors, [])


class Snacks(AppCase):
    def test_a_tired_fish_is_given_stamina_food_on_the_training_page(self):
        app = self.start(100)
        dad, now = app.game.own[0], time.time()
        dad.stamina, dad.stamina_at = 10.0, now
        app.buy_snack("krill")
        self.assertEqual(app.game.coins, 10)
        for page in ("train", "cup", "race"):
            app.show_game_menu(page)
            give = [x for x in buttons(app.game_menu.view) if x["text"].startswith("Krill +50")]
            self.assertEqual(len(give), 1, page)              # only for the one that is tired
        app.show_game_menu("train")
        give, = [x for x in buttons(app.game_menu.view) if x["text"].startswith("Krill +50")]
        give.invoke()
        self.assertEqual((int(contest.stamina(dad, now)), app.game.snacks), (60, {}))
        self.assertFalse([x for x in buttons(app.game_menu.view) if x["text"].startswith("Krill")])
        self.assertEqual(self.errors, [])


    def test_and_from_its_right_click_menu(self):
        app = self.start(0)
        app.hidden = False
        fish, now = app.fishes[0], time.time()
        fish.pet.stamina, fish.pet.stamina_at, app.game.snacks = 10.0, now, {"wafer": 2}
        with mock.patch.object(b.tk.Menu, "tk_popup"):
            app.menu(fish)
            menu = app.open_menu
            at, = [i for i in range(menu.index("end") + 1) if menu.type(i) == "cascade"
                   and menu.entrycget(i, "label").startswith("Restore stamina")]
            app.root.nametowidget(menu.entrycget(at, "menu")).invoke(0)
            self.assertEqual((int(contest.stamina(fish.pet, now)), app.game.snacks), (20, {"wafer": 1}))
            self.assertTrue([s for s in app.sparkles if s.fish is fish])
            app.move_sparkles()
        app.hidden = True
        self.assertEqual(self.errors, [])


class MainLoop(AppCase):
    def test_a_tank_whose_only_fish_is_in_care(self):
        logged = []
        for target, name, new in ((win, "fullscreen_busy", lambda *_: False), (b, "log", logged.append)):
            patch = mock.patch.object(target, name, new)
            patch.start()
            self.addCleanup(patch.stop)
        now = time.time()
        game = g.Game(now)
        pet, = game.own
        pet.ill = True
        game.put_in_care(pet, now)
        game.save(b.SAVE)
        app = self.start()
        app.hidden = app.user_hidden = False
        pet, = app.game.own
        for _ in range(60):
            REAL_LOOP(app)
        self.assertEqual(app.fishes, [])
        with mock.patch.object(b.tk.Menu, "tk_popup"):
            app.menu()
        for sandbox in (True, False):                         # which starts with copies of your fish
            app.set_sandbox(sandbox)
            self.assertEqual(len(app.fishes), int(sandbox))
        pet.care_until = time.time() - 1
        for _ in range(30):
            REAL_LOOP(app)
        self.assertEqual([f.pet for f in app.fishes], [pet])
        self.assertIn(f"{pet.name} is well again!", self.said)
        app.hidden = app.user_hidden = True
        self.assertEqual((self.errors, logged), ([], []))

    def test_the_new_things_run_in_the_real_loop(self):
        g.PERKS = PERKS
        self.addCleanup(setattr, g, "PERKS", {})
        logged = []
        for target, name, new in ((win, "fullscreen_busy", lambda *_: False), (b, "log", logged.append)):
            patch = mock.patch.object(target, name, new)
            patch.start()
            self.addCleanup(patch.stop)
        app = self.start(0)
        app.hidden = app.user_hidden = False
        game = app.game
        dad, mum, eve = game.own
        dad.love, dad.gift_clock = g.BONDED, g.GIFT_EVERY - 0.1
        mum.nature, mum.find_clock = "Curious", g.PERKS["Curious"]["find"] - 0.1
        game.orders, game.orders_day = [], ""
        app.ticks = 0

        def spin(n=60):
            for _ in range(n):
                REAL_LOOP(app)
                time.sleep(0.002)

        spin()
        self.assertEqual(len(game.orders), g.ORDERS)
        self.assertTrue(any("brought you a present" in s for s in self.said))
        self.assertTrue(any("found a coin" in s for s in self.said))
        for kind in g.SURPRISES:
            app.surprises.clear()
            app.surprises.wait = 999
            app.surprises.start(kind)
            if app.surprises.guest:
                app.unpainted.add(app.surprises.guest.painted)
            spin()
            self.assertEqual(app.surprises.thing.kind, kind)
            app.surprises.click()
        app.surprises.wait = 0                        # and one that turns up by itself
        spin()
        app.welcome_back()
        spin()

        fish = next(f for f in app.fishes if f.pet is eve)
        for auto, gain in ((eve, 0), (None, g.LOVE_FED)):
            eve.hunger, before = float(g.HUNGRY), eve.love
            app.spawn_pellet(fish.x, fish.y, g.PELLET, auto)
            fish.eat(app.pellets[-1], time.time())
            self.assertEqual(eve.love - before, gain)
        fish.dragging, before = (0, 0, False), eve.love
        fish.release(None)                            # a click
        self.assertEqual(eve.love - before, g.LOVE_PET)
        spin()
        self.assertEqual((logged, self.errors), ([], []))


class Eggs(AppCase):
    def test_eggs_survive_renaming_their_guard_and_a_restart(self):
        app = self.start(200)
        dad, mum = app.game.own[:2]
        pairs.join(app.game, dad, mum)
        app.breed(dad, mum)
        app.born()                                    # the dance is over: the eggs are laid
        self.assertTrue(app.game.clutch)
        app.rename(dad, "Captain")
        app.quit()
        app = self.start()
        app.tend_nest()
        self.assertTrue(app.game.clutch and app.nest.eggs)
        self.assertEqual(app.nest.owner.name, "Captain")

    def test_losing_the_guard_says_so(self):
        app = self.start(200)
        pairs.join(app.game, *app.game.own[:2])
        app.breed(*app.game.own[:2])
        app.born()
        app.pop_nest()
        app.game.keeper = None
        app.tend_nest()
        self.assertIsNone(app.game.clutch)
        self.assertTrue(any("eggs were lost" in s for s in self.said))

    def test_choosing_another_pair_replaces_the_dance(self):
        app = self.start(200)
        dad, mum, eve = app.game.own
        pairs.join(app.game, dad, mum)
        app.breed(dad, mum)
        app.separate(dad, mum)
        self.assertIsNone(app.court)
        app.breed(dad, eve)
        self.assertIsNone(app.court)                  # not a pair
        pairs.join(app.game, dad, eve)
        app.breed(dad, eve)
        self.assertEqual((app.game.clutch, app.game.coins), (None, 200))      # nothing paid yet
        self.assertEqual([p.name for p in app.court.parents], ["Dad", "Eve"])
        app.born()
        self.assertEqual((bool(app.game.clutch), app.game.coins), (True, 200 - g.BREED_COST))


class NestAndShortcut(AppCase):
    def nest(self, app):
        return b.Nest(app.root, app.game.own[0], 500, 0, [app.picture(b.ITEMS, f"bubble_{i}.png") for i in range(3)],
                      app.nest_click)

    def test_you_are_warned_before_the_eggs_lose_their_guard(self):
        app = self.start(100)
        dad, mum = app.game.own[:2]
        app.nest = self.nest(app)
        app.nest.fill()
        pairs.join(app.game, dad, mum)
        app.lay_eggs(dad, mum)
        order = {"type": None, "pattern": None, "bonus": 5}
        for pet, warned in ((dad, True), (mum, False)):
            for d in (mytank.confirm_sell(app, pet), mytank.confirm_release(app, pet),
                      mytank.confirm_order(app, pet, order)):
                self.assertEqual("eggs" in " ".join(texts(d)), warned)

    def test_the_feeder_feeds_through_a_nest(self):
        app = self.start(100)
        app.nest = self.nest(app)
        event = mock.Mock(x_root=500, y_root=20)
        app.overlay = tk.Toplevel(app.root)
        app.nest_click(event)
        self.assertEqual((app.nest is None, len(app.pellets)), (False, 1))
        app.stop_feeding()
        app.nest_click(event)
        self.assertIsNone(app.nest)

    def test_a_nest_stays_out_of_sight_with_the_tank(self):
        app = self.start(100)
        self.assertEqual(self.nest(app).win.state(), "withdrawn")
        with mock.patch.object(b.Sprite, "hidden", False):
            self.assertEqual(self.nest(app).win.state(), "normal")

    def test_the_shortcut_box_is_kept_above_the_fish(self):
        app = self.start(100)
        app.ask_shortcut()
        self.assertEqual([d.title() for d in app.dialogs], ["Feeder shortcut"])


class FoodEffects(AppCase):
    def test_a_better_pellet_puts_on_a_better_show(self):
        app = self.start(100)
        app.hidden = False
        fish = app.fishes[0]
        for tier, shows in ((None, []), ("premium", ["bite_premium"]), ("protein", ["bite_protein"]),
                            ("gourmet", ["bite_gourmet", "cloud_gourmet"]), ("royal", ["bite_royal", "cloud_royal"])):
            if tier:
                app.game.owned.add(tier)
            fish.pet.hunger = g.PECKISH
            app.spawn_pellet(fish.x, app.bottom - 6, g.PELLET)
            self.assertEqual(app.floor(app.pellets[0]), app.bottom - 6)
            for app.ticks in range(30):                      # every picture of the trail is there
                app.move_items()
            self.assertEqual(app.floor(app.pellets[0]), app.bottom - 6)      # still lies on the floor
            fish.eat(app.pellets[0], time.time())
            self.assertEqual([s.name for s in app.sparkles], shows)
            for _ in range(60):
                app.move_sparkles()
            self.assertEqual(app.sparkles, [])

    def test_a_fish_dragged_by_its_glitter_is_let_go(self):
        app = self.start(100)
        app.hidden = False
        app.game.owned |= {"premium", "protein", "gourmet"}
        fish = app.fishes[0]
        app.spawn_pellet(fish.x, fish.y, g.PELLET)
        app.savour(app.pellets[0], fish)
        cloud = app.sparkles[-1]
        fish.press(mock.Mock(x_root=fish.x, y_root=fish.y))
        for _ in range(12):
            app.savour(app.pellets[0], app.fishes[1])         # crowding it out must not end it either
        for _ in range(80):
            app.move_sparkles()
        self.assertEqual(app.sparkles, [cloud])
        fish.release(None)
        app.move_sparkles()
        self.assertEqual((app.sparkles, fish.dragging), ([], None))

    def test_effects_stay_few_and_leave_with_their_fish(self):
        app = self.start(100)
        app.hidden = False
        app.game.owned |= {"premium", "protein", "gourmet", "royal"}
        fish = app.fishes[0]
        for _ in range(30):
            fish.pet.hunger = g.PECKISH
            app.spawn_pellet(fish.x, fish.y, g.PELLET)
            fish.eat(app.pellets[0], time.time())
        self.assertLessEqual(len(app.sparkles), b.MAX_SPARKLES)
        self.assertEqual(sum(s.fish is fish for s in app.sparkles), 1)
        app.set_shown(fish.pet, False)
        app.move_sparkles()
        self.assertFalse([s for s in app.sparkles if s.fish])
        app.spawn_pellet(300, 300, "daphnia")                 # buff food has no tier
        self.assertIsNone(app.pellets[-1].tier)


class Reset(AppCase):
    def busy(self):
        app = self.start(900)
        game = app.game
        game.owned |= {"royal", "castle", "snail"}
        game.backgrounds, game.wallpaper, game.original_wallpaper = {"reef"}, "reef", "C:/mine.jpg"
        game.size, game.sound, game.rooms = 0.5, False, 3
        app.sync_shop()
        pairs.join(game, *game.own[:2])
        app.breed(*game.own[:2])
        app.born()
        app.drop_coin(app.fishes[0], "gold")
        app.set_sandbox(True)
        app.show_game_menu("tank")
        return app

    def test_it_asks_first_and_then_starts_over(self):
        app = self.busy()
        press, = [x for x in buttons(app.game_menu.view) if x["text"].startswith("Reset")]
        with mock.patch.object(app, "reset") as reset:
            press.invoke()
            d = app.dialogs[-1]
            self.assertEqual((d.title(), reset.called), ("Reset all progress", False))
            keep, = [x for x in buttons(d) if x["text"].startswith("Keep")]
            keep.invoke()
            self.assertEqual((d.winfo_exists(), reset.called), (0, False))
        mytank.confirm_reset(app).yes()
        kept = b.SAVE + ".bak"
        self.addCleanup(os.remove, kept)
        for game in (app.game, g.Game.load(b.SAVE, time.time())):
            self.assertEqual((game.coins, len(game.own), game.own[0].stage, game.owned, game.play, game.clutch, game.rooms,
                              game.backgrounds, game.wallpaper, game.sandbox),
                             (0, 1, "juvenile", set(), [], None, 0, set(), "", False))
            self.assertEqual((game.size, game.sound, game.original_wallpaper), (0.5, False, "C:/mine.jpg"))
        self.assertEqual(([f.pet for f in app.fishes], app.decor, app.helpers, app.nest, app.coins),
                         (app.game.own, {}, {}, None, []))
        old = g.Game.load(kept, time.time())                  # the way back
        self.assertEqual((old.coins, len(old.own)), (900 - g.BREED_COST + g.COIN_VALUE["gold"], 3))
        app.move_fishes(time.time())
        app.rules(time.time())
        app.game_menu.refresh()
        self.assertEqual(self.errors, [])

    def test_your_own_wallpaper_is_only_put_back_over_the_games(self):
        for wallpaper, times in (("reef", 1), ("", 0)):
            app = self.busy()
            app.game.wallpaper = wallpaper
            with mock.patch.object(app, "apply_wallpaper") as apply:
                app.reset()
            self.assertEqual(apply.call_count, times)
            os.remove(b.SAVE + ".bak")
            self.close()
            os.remove(b.SAVE)

    def test_without_a_copy_nothing_is_reset(self):
        app = self.busy()
        before = app.game
        with mock.patch.object(b.shutil, "copyfile", side_effect=OSError), mock.patch.object(b, "log"):
            self.assertFalse(app.reset())
        self.assertIs(app.game, before)


class Leaving(AppCase):
    def test_quitting_banks_the_coins_on_the_floor(self):
        app = self.start(5)
        app.drop_coin(app.fishes[0], "diamond")
        app.drop_coin(app.fishes[0], "gold")
        app.quit()
        self.assertEqual(g.Game.load(b.SAVE, time.time()).coins, 5 + g.COIN_VALUE["gold"] + g.COIN_VALUE["diamond"])


class Menu(AppCase):
    def fish_tab(self):
        app = self.start(5000)
        app.show_game_menu()
        app.game_menu.pick_tab("fish")
        app.root.update()
        return app, app.game_menu

    def test_the_shop_stays_on_its_page_when_coins_change(self):
        app, menu = self.fish_tab()
        first = list(texts(menu.view))
        next(x for x in buttons(menu.view) if x["text"].startswith("Next page")).invoke()
        self.assertEqual((menu.spread, menu.spreads), (1, 2))
        self.assertNotEqual(list(texts(menu.view)), first)
        view = menu.view
        app.game.coins += 1
        menu.refresh()
        self.assertIs(menu.view, view)                # not even redrawn, only the total
        self.assertEqual(menu.coins.cget("text"), "5001 coins")
        app.game.coins = 130                          # most things are too dear now
        menu.refresh()
        self.assertIsNot(menu.view, view)
        self.assertEqual(menu.spread, 1)
        menu.pick_tab("food")
        self.assertEqual(menu.spread, 0)

    def test_every_thing_for_sale_is_on_some_page(self):
        app, menu = self.fish_tab()
        seen = set(texts(menu.view))
        menu.turn(1)
        self.assertTrue({row[0] for row in g.FISH.values()} <= seen | set(texts(menu.view)))

    def test_the_wheel_turns_pages_and_is_harmless_without_cards(self):
        app, menu = self.fish_tab()
        for delta, spread in ((-120, 1), (-120, 1), (120, 0)):
            menu.wheel(mock.Mock(delta=delta, x_root=-1, y_root=-1))
            self.assertEqual(menu.spread, spread)
        menu.show("tank")
        menu.wheel(mock.Mock(delta=-120, x_root=-1, y_root=-1))
        app.root.update()
        self.assertEqual(self.errors, [])

    def test_everything_on_the_cover_reacts_to_the_mouse(self):
        app = self.start(500)
        app.show_game_menu("fish")
        menu = app.game_menu
        menu.win.update()

        def click(x, y):
            menu.body.event_generate("<Motion>", x=x, y=y)
            menu.body.event_generate("<Button-1>", x=x, y=y)
            app.root.update()

        for name, keys in (*gamemenu.GROUPS, gamemenu.GROUPS[0]):
            for x in (30, 80, 140):                          # its tail, its name, and close to the cover
                other = "tank" if name != "Tank" else "fish"
                menu.show(other)
                menu.win.update()
                left, top = menu.nav[name].at
                click(x, top + 23)
                self.assertIn(menu.page, keys, (name, x))
        menu.photo.config(state="normal")                    # it is off while the tank is hidden
        with mock.patch.object(menu.photo, "command") as photo, mock.patch.object(menu.hide, "command") as hide, \
                mock.patch.object(menu.sandbox, "command") as sandbox:
            for piece, called in ((menu.photo, photo), (menu.hide, hide), (menu.sandbox, sandbox)):
                click(piece.at[0] + 80, piece.at[1] + 17)
                called.assert_called_once()
        click(menu.close.at[0] + 18, menu.close.at[1] + 18)
        self.assertFalse(menu.alive())
        self.assertEqual(self.errors, [])

    def test_the_book_moves_with_its_shadow_and_closes(self):
        app, menu = self.fish_tab()
        menu.grab(mock.Mock(x_root=menu.win.winfo_x() + 30, y_root=menu.win.winfo_y() + 10))
        menu.drag(mock.Mock(x_root=-5000, y_root=210))
        app.root.update()
        shadow = menu.shadow
        self.assertTrue(shadow.works)
        self.assertEqual((menu.win.winfo_x(), menu.win.winfo_y()), (-5030, 200))
        self.assertEqual((shadow.win.winfo_x(), shadow.win.winfo_y()), (-5030 - shadow.margin, 200 - shadow.margin))
        menu.win.withdraw()
        app.root.update()
        self.assertEqual(shadow.win.state(), "withdrawn")
        menu.win.deiconify()
        app.root.update()
        self.assertEqual(shadow.win.state(), "normal")
        menu.close.invoke()
        app.root.update()
        self.assertFalse(menu.alive() or shadow.win.winfo_exists())
        self.assertEqual(self.errors, [])

    def test_the_sandbox_has_no_shop(self):
        app = self.start(5000)
        app.set_sandbox(True)
        app.show_game_menu()
        self.assertEqual(app.game_menu.page, "fish")
        self.assertFalse([x for x in buttons(app.game_menu.view) if x["text"].startswith("Buy")])
        app.game.daily_background = {"key": "reef", "price": 1}
        app.show_game_menu("wall")
        self.assertEqual([x["state"] for x in buttons(app.game_menu.view) if x["text"].startswith("Buy")],
                         ["disabled"])

    def test_a_shared_code_can_be_added_from_the_menu(self):
        app = self.start(700)
        with mock.patch.object(tk.Menu, "tk_popup"):
            app.menu()
        menu, opened = app.open_menu, []
        at = [i for i in range(menu.index("end") + 1) if menu.type(i) == "command"
              and "from a code" in menu.entrycget(i, "label")]
        self.assertEqual(len(at), 1)
        with mock.patch.object(mytank, "ask_code", opened.append):
            menu.invoke(at[0])
        self.assertEqual(opened, [app])
        d = app.ask_code()
        d.entry.insert(0, b.genes.to_code(b.genes.plain("dumbo")))
        d.check()
        d.done()
        self.assertEqual((len(app.game.own), app.game.own[-1].stage, app.game.coins), (4, "baby", 100))


    def test_a_right_click_on_things_stops_the_feeder(self):
        app = self.start(100)
        app.overlay = tk.Toplevel(app.root)
        with mock.patch.object(app, "menu") as menu:
            app.right_click()
            self.assertEqual((app.overlay, menu.called), (None, False))
            app.right_click()
            self.assertTrue(menu.called)

    def test_sandbox_fish_cannot_be_shared(self):
        app = self.start(100)
        with mock.patch.object(app, "make_card", return_value=None) as made:
            app.share_fish(app.game.own[0])
            self.assertEqual(made.call_count, 1)
            app.set_sandbox(True)
            app.share_fish(app.game.play[0])
            self.assertEqual(made.call_count, 1)
        app.show_game_menu("fish")
        self.assertEqual([x["state"] for x in buttons(app.game_menu.view) if x["text"] == "Share..."], ["disabled"])


class OneWindow(AppCase):
    def test_it_comes_back_when_put_away_with_the_tank(self):
        app = self.start(100)
        app.show_game_menu("fish")
        window = app.game_menu.win
        window.withdraw()
        app.root.update()
        self.assertNotEqual(window.state(), "normal")
        app.show_game_menu("fish")
        app.root.update()
        self.assertEqual(window.state(), "normal")
        self.assertIs(app.game_menu.win, window)
        self.assertEqual(self.errors, [])

    def test_every_page_opens_in_the_same_window(self):
        app = self.start(5000)
        app.game.backgrounds |= {"reef", "sunlit"}
        app.show_game_menu("fish")
        window = app.game_menu.win
        for sandbox in (False, True, False):
            app.set_sandbox(sandbox)
            for page, _ in gamemenu.PAGES:
                app.show_game_menu(page)
                app.root.update()
                app.game_menu.refresh()
        self.assertIs(app.game_menu.win, window)
        self.assertEqual([d for d in app.dialogs if d.winfo_exists()], [window])
        self.assertEqual(self.errors, [])

    def test_the_details_of_the_fish_you_clicked(self):
        app = self.start(100)
        eve = app.game.own[2]
        eve.xp, eve.hunger, eve.parents = 20, g.HUNGRY / 2, ["Ann", "Bob"]
        app.show_game_menu("shop")
        app.show_game_menu("fish", eve)
        page = app.game_menu.content
        self.assertIs(page.picked(), eve)
        text = "\n".join(texts(page.info))
        for part in ("Eve", "5 of 35 meals", "30 more meals to become an adult", "50% full", "Hungry in 30 minutes",
                     "Ann and Bob", "Heredity", "Pattern"):
            self.assertIn(part, text)
        kept = page.info.winfo_children()
        eve.xp += 1
        app.game_menu.refresh()
        self.assertIn("6 of 35 meals", "\n".join(texts(page.info)))
        self.assertEqual(page.info.winfo_children(), kept)             # only the words changed

    def test_a_mystery_fish_keeps_its_secret(self):
        app = self.start(1000)
        pet = app.game.buy_fish(g.MYSTERY)
        app.show_game_menu("fish", pet)
        text = "\n".join(texts(app.game_menu.content.info))
        self.assertIn("A mystery until it grows up", text)
        self.assertNotIn("Pattern", text)
        self.assertNotIn("Grade", text)                                # and its limits would tell
        self.assertIn(f"{pet.stats['focus']} / ?", text)
        self.assertNotIn(f"/ {pet.caps['focus']}", text)
        said = []
        app.sync_fish()
        fish = next(f for f in app.fishes if f.pet is pet)
        pet.xp = 15
        pet.reveal()
        with mock.patch.object(app, "say", lambda text, *a, **k: said.append(text)):
            fish.grew(True)
        self.assertIn(f"grade is {pet.grade}", said[0])
        app.game_menu.refresh()
        self.assertIn(f"Grade {pet.grade}", texts(app.game_menu.content.info))

    def test_the_grade_shows_in_the_list_and_warns_before_a_good_one_goes(self):
        app = self.start(1000)
        pet = app.game.buy_fish("veiltail")
        order = {"type": None, "pattern": None, "bonus": 5}
        for cap, warned in ((114, False), (115, True), (150, True)):
            pet.caps = dict.fromkeys(contest.STATS, cap)
            for d in (mytank.confirm_sell(app, pet), mytank.confirm_release(app, pet), mytank.confirm_order(app, pet, order)):
                self.assertEqual("hard to breed" in " ".join(texts(d)), warned)
        app.show_game_menu("fish", pet)
        page = app.game_menu.content
        self.assertIn("SSS  \u2022  Juvenile\n", page.tree.set(str(id(pet)), "state"))
        self.assertIn("Grade SSS", texts(page.info))

    def test_every_fish_of_today_can_be_bought_however_long_its_name(self):
        app = self.start(99999)
        rng = random.Random(1)
        for many in range(1, g.DAILY_COUNT[1] + 1):
            app.game.daily = []
            for n in range(many):
                genome = genes.random_fish("overhalfmoon", rng, "dragon scale")
                genome.update(giant=[True] * 2, shimmer=[True] * 2)
                app.game.daily.append({"genes": genome, "stage": "juvenile", "price": 4005, "sex": "female"})
            app.show_game_menu("shop")
            menu = app.game_menu
            menu.refresh(force=True)
            menu.win.update()
            self.assertEqual(len(menu.pending), many)
            bottom = menu.left.winfo_rooty() + menu.left.winfo_height()
            bar = min(w.winfo_rooty() for w in menu.left.pack_slaves() if w.pack_info()["side"] == "bottom")
            buttons = []

            def look(w):
                for child in w.winfo_children():
                    if "text" in child.keys() and str(child.cget("text")).startswith("Buy"):
                        buttons.append(child)
                    look(child)
            look(menu.left)
            self.assertEqual(len(buttons), many)
            for b in buttons:
                self.assertLessEqual(b.winfo_rooty() + b.winfo_reqheight(), min(bottom, bar))

    def test_everything_stays_under_the_screen_for_marking_a_screenshot(self):
        app = self.start(500)
        app.show_game_menu("shop")
        ours = [app.game_menu.win, tk.Toplevel(app.root), tk.Toplevel(app.root)]
        screen = tk.Toplevel(app.root)
        for w in (*ours, screen):
            w.attributes("-topmost", True)
            w.deiconify()
        app.root.update()
        handles = [int(w.frame(), 16) for w in ours]
        there = int(screen.frame(), 16)

        def pile():
            found, hwnd = [], win.user32.GetTopWindow(None)
            while hwnd:
                if hwnd in handles or hwnd == there:
                    found.append(hwnd)
                hwnd = win.user32.GetWindow(hwnd, 2)
            return found
        for w in ours:
            w.lift()
        app.root.update()
        before = pile()
        self.assertEqual(before[-1], there)                            # they cover it
        with mock.patch.object(win, "snipping", lambda: there):
            app.make_way()
            self.assertEqual(pile(), [there] + before[:-1])            # under it, in the order they were in
            app.raise_all()                                            # and nothing brings them back
            self.assertEqual(pile()[0], there)
        with mock.patch.object(win, "snipping", lambda: None):
            app.make_way()
            self.assertIsNone(app.snip)

    def test_a_painted_picture_appears_without_redrawing_the_shop(self):
        app = self.start(100)
        app.show_game_menu("shop")
        menu, offers = app.game_menu, len(app.game.daily)
        self.assertEqual(len(menu.pending), offers)
        view, kept = menu.view, list(menu.pending)
        for _ in range(3):
            menu.refresh()                                             # still painting: nothing moves
        self.assertIs(menu.view, view)
        label, pet, *_ = kept[0]
        app.unpainted.add(pet.painted)                                 # settled, one way or the other
        menu.refresh()
        self.assertIs(menu.view, view)
        self.assertTrue(label.cget("image"))
        self.assertEqual(len(menu.pending), offers - 1)

    def test_refreshing_the_shop_from_the_page(self):
        app = self.start(160)
        app.show_game_menu("shop")

        def press():
            return next(x for x in buttons(app.game_menu.view) if x["text"].startswith("Refresh"))

        self.assertIn("50 coins", press()["text"])
        press().invoke()
        self.assertIn("100 coins", press()["text"])
        press().invoke()
        self.assertIn("200 coins", press()["text"])
        press().invoke()                                               # too dear
        self.assertEqual((app.game.coins, app.game.restocked), (10, 2))
        app.game.coins, app.game.daily = 200, []
        app.game_menu.refresh()
        self.assertIn("Refresh, or come back", " ".join(texts(app.game_menu.view)))
        press().invoke()
        self.assertEqual(press()["text"], "Refreshed for today")
        self.assertEqual(self.errors, [])

    def test_new_things_appear_behind_the_menu(self):
        app = self.start(100)
        app.show_game_menu("shop")
        menu = app.game_menu.win
        menu.attributes("-topmost", True)
        app.hidden = app.user_hidden = False
        with mock.patch.object(b.Sprite, "hidden", False):
            menu.deiconify()
            menu.lift()
            app.root.update()
            app.drop_coin(app.fishes[0], "gold")
            coin = app.coins[-1]
            both = {coin.handle, int(menu.frame(), 16)}
            self.assertEqual(win.lowest(both), coin.handle)            # before the loop has tidied anything
            app.root.update()
            self.assertEqual((win.lowest(both), coin.win.state()), (coin.handle, "normal"))
            self.assertEqual((coin.win.winfo_x(), coin.win.winfo_y()), coin.place[2:])
            app.game_menu.close.invoke()
            app.drop_coin(app.fishes[0], "silver")                     # and as ever without a menu
            self.assertEqual(app.coins[-1].win.state(), "normal")
        self.assertEqual(self.errors, [])

    def test_todays_fish_are_painted_before_you_open_the_shop(self):
        asked = []
        with mock.patch.object(b.App, "paint", lambda _, pet: asked.append(pet.painted)):
            app = self.start(100)
        self.assertTrue({f"painted/{b.genes.art_id(o['genes'])}" for o in app.game.daily} <= set(asked))

    def test_three_shows_from_the_page(self):
        app = self.start(100)
        app.show_game_menu("show")
        page = app.game_menu.content
        for n in range(g.SHOWS):
            page.go(n)
            page.choose(app.game.own[1])
            page.pick("flare")
            page.enter_button.invoke()                              # hidden: settled without a window
            self.assertEqual((app.game.shows[n]["result"]["pet"], app.game.shows[n]["result"]["routine"]), ("Mum", "flare"))
            self.assertIsNone(page.enter_button)
        app.root.update()
        self.assertEqual(self.errors, [])

    def test_a_show_is_watched_to_the_end_and_gives_nothing_away(self):
        app = self.start(0)
        app.hidden = False
        dad = app.game.own[0]
        dad.stats = {s: 100 for s in contest.STATS}
        app.game.refresh_shows(time.time())
        for n, routine in enumerate(shows.ROUTINES):
            coins = app.game.coins
            app.game.quests = []
            for r in app.game.shows[n]["rivals"]:                   # so there is a prize to give away
                r["score"], r["cards"] = 90, [30, 30, 30]
            app.show_game_menu("show")
            page = app.game_menu.content
            page.go(n)
            page.choose(dad)
            page.pick(routine)
            with mock.patch.object(stage.Stage, "tick", still):
                page.enter_button.invoke()
                window = app.pageant
                self.assertTrue(app.showing())
                app.game_menu.refresh()
                self.assertIn("A show is on...", list(texts(app.game_menu.view)))
                self.assertEqual(app.game_menu.coins["text"], f"{coins} coins")
                self.assertIsNone(app.enter_show(dad, (n + 1) % 3))      # one at a time
                self.assertEqual((window.result["place"], app.ribbons(dad)), (1, dad.ribbons - 1))
                for slip in (False, True):
                    window.result["slip"] = slip
                    window.t = 0.0
                    while window.t < window.end - .2:
                        window.step(.09)
                window.skip()
                self.assertEqual(window.result["place"], window.order.index(window.me) + 1)
                self.assertTrue(window.done)
                window.step(.05)
            self.assertFalse(app.showing())
            self.assertEqual(app.ribbons(dad), dad.ribbons)
            app.game_menu.refresh()
            self.assertEqual(app.game_menu.coins["text"], f"{app.game.coins} coins")
            self.assertTrue(any("Madame Pearl" in s for s in texts(app.game_menu.view)))
        self.assertEqual(self.errors, [])

    def test_what_a_fish_has_won_is_shown_as_pictures(self):
        app = self.start(0)
        dad = app.game.own[0]
        dad.trophies, dad.race_trophies = {"0:1": 2, "1:3": 1}, {"3:2": 1}
        shelf = arena.trophy_art(app, dad)
        self.assertEqual(shelf, [arena.art(app, n) for n in ("medal_3_small", "medal_1_small", "cup_0_small")])
        app.show_game_menu("fish")
        app.root.update()
        self.assertEqual(self.errors, [])

    def test_a_fish_in_care_is_seen_resting(self):
        app = self.start(0)
        dad = app.game.own[0]
        dad.ill = True
        app.show_game_menu("care")
        room = app.game_menu.content.room
        self.assertEqual(len(room.find_withtag("fish")), 0)
        dad.ill, dad.care_until = False, time.time() + 600
        picture = tk.PhotoImage(master=app.root, width=9, height=9)       # nothing is painted in the tests
        with mock.patch.object(app.game_menu, "thumb", lambda *a, **k: picture):
            app.game_menu.refresh()
        self.assertEqual(len(room.find_withtag("fish")), 1)

    def test_skipping_a_show_goes_to_your_fish_first(self):
        app = self.start(0)
        app.hidden = False
        app.game.refresh_shows(time.time())
        with mock.patch.object(stage.Stage, "tick", still):
            app.enter_show(app.game.own[0])
            window = app.pageant
            window.skip()
            self.assertEqual((window.t, window.done), (window.mine, False))
            window.close()
        self.assertTrue(any("Dad came" in s for s in self.said))
        self.assertFalse(app.showing())

    def test_the_show_says_why_nobody_can_enter(self):
        app = self.start(100)
        dad, mum, eve = app.game.own
        dad.hunger, mum.sick, eve.xp = g.PECKISH, True, 20
        app.show_game_menu("show")
        text = "\n".join(texts(app.game_menu.view))
        for part in ("peckish: feed it first", "give it medicine", "still a juvenile: 30 more meals"):
            self.assertIn(part, text)
        dad.hunger = 0
        app.game_menu.refresh()
        self.assertEqual(app.game_menu.content.enter_button.cget("text"), "Enter Dad")

    def test_the_sandbox_is_one_click_away(self):
        app = self.start(100)
        app.show_game_menu("shop")
        app.game_menu.sandbox.invoke()
        self.assertTrue(app.game.sandbox and app.game_menu.alive())
        app.game_menu.sandbox.invoke()
        self.assertFalse(app.game.sandbox)

    def test_nothing_is_lifted_over_an_open_right_click_menu(self):
        app = self.start(100)
        with mock.patch.object(tk.Toplevel, "lift") as lift:
            with mock.patch.object(tk.Menu, "tk_popup", lambda *_: app.raise_all()):
                app.menu(app.fishes[0])
            lift.assert_not_called()
            app.raise_all()                                            # closed again: back to normal
            lift.assert_called()

    def test_pages_stay_as_they_are_when_nothing_changed(self):
        def everything(widget):
            return [widget] + [w for child in widget.winfo_children() for w in everything(child)]

        app = self.start(100)
        for page, _ in gamemenu.PAGES:
            app.show_game_menu(page)
            app.game_menu.refresh()
            before = everything(app.game_menu.win)
            for _ in range(3):
                app.game_menu.refresh()
            self.assertEqual(everything(app.game_menu.win), before, page)


class Helpers(AppCase):
    def test_a_snail_eats_algae_even_while_coins_lie_about(self):
        self.clean_up("snail")

    def test_a_hermit_crab_eats_algae_too(self):
        self.clean_up("hermit")

    def clean_up(self, kind):
        app = self.start(0)
        app.game.owned = {kind, "harvest"}
        app.sync_shop()
        app.hostile.grow_algae()
        helper, patch = app.helpers[kind], app.hostile.algae[0]
        helper.move(patch.x + 60, app.floor(helper))
        app.drop_coin(app.fishes[0], "gold")                       # further off than the algae
        coin = app.coins[0]
        coin.move(patch.x + (900 if patch.x < app.right / 2 else -900), app.floor(coin))
        for _ in range(250):
            app.ticks += 1
            app.move_items()
        self.assertEqual(app.hostile.algae, [], kind)
        for _ in range(1500):
            app.ticks += 1
            app.move_items()
        self.assertEqual(app.coins, [], kind)                      # and then the coin

    def test_the_auto_feeder_drops_a_pellet_from_the_top(self):
        app = self.start(1000)
        app.show_game_menu("shop")
        app.game_menu.pick_tab("upgrades")
        next(x for x in buttons(app.game_menu.view) if "1000 coins" in x.cget("text")).invoke()
        self.assertIn("autofeeder", app.game.owned)
        app.show_feeder(False)                                 # put away: it comes from the top
        app.game.food, app.game.feed = {"daphnia": 3}, "daphnia"
        eve = app.game.own[2]
        eve.xp, eve.hunger = 49, float(g.AUTO_FEED)
        app.hidden = False
        app.rules(time.time())
        app.rules(time.time())
        pellet, = app.pellets                                  # one, however often it is asked
        self.assertEqual((pellet.auto, pellet.food, pellet.y), (eve, "pellet", app.top + 10))
        self.assertEqual(app.game.food, {"daphnia": 3})        # buff food is never the feeder's to spend
        fish = next(f for f in app.fishes if f.pet is eve)
        fish.errand = None
        fish.choose_goal(time.time())                          # it goes after it
        self.assertEqual((fish.mode, fish.prey), ("chase", pellet))
        fish.eat(pellet, time.time())
        self.assertEqual((eve.stage, app.pellets), ("adult", []))
        self.assertTrue(any("I grew into an adult!" in str(s) for s in self.said), self.said)
        eve.hunger, app.hidden = float(g.AUTO_FEED), True      # out of sight it feeds directly
        app.rules(time.time())
        self.assertEqual((app.pellets, eve.hunger < g.AUTO_FEED), ([], True))


class Collectors(AppCase):
    def test_decorations_stand_behind_other_windows_but_before_the_desktop(self):
        app = self.start(500)
        app.game.owned |= {"rock", "castle"}
        app.hidden = False
        other, desktop = tk.Toplevel(app.root), tk.Toplevel(app.root)       # stand-ins: an open app, and the desktop
        for w in (other, desktop):
            w.overrideredirect(True)
            w.geometry("60x60+-6000+100")
            w.update()
        handle = lambda w: int(w.frame(), 16)
        using = mock.patch.object(win, "in_front", return_value=handle(other))
        using.start()
        self.addCleanup(using.stop)
        app.sync_shop()
        app.root.update()
        mine = [handle(s.win) for s in app.decor.values()]
        names = {handle(other): "app", handle(desktop): "desktop", handle(app.fishes[0].sprite.win): "fish",
                 **dict.fromkeys(mine, "decor")}

        def order():
            """From front to back, as Windows has them."""
            found, w = [], win.user32.GetWindow(mine[0], 0)
            while w:
                found += [names[w]] if w in names else []
                w = win.user32.GetWindow(w, 2)
            return found

        self.assertEqual(order()[0], "fish")
        self.assertEqual(order()[-2:], ["decor", "decor"])
        app.decor["rock"].win.lift()                           # as a click does
        self.assertNotEqual(order()[-2:], ["decor", "decor"])
        app.raise_all()
        app.settle_decor()
        self.assertEqual(order()[-2:], ["decor", "decor"])
        on_it = lambda: order()[max(order().index("desktop") - 2, 0):][:3]
        with mock.patch.object(win, "is_desktop", lambda w: w == handle(desktop)):
            win.put_behind(handle(desktop), win.user32.GetWindow(handle(other), 3))        # "Show desktop"
            self.assertLess(order().index("desktop"), order().index("app"))
            for front in (desktop, other, app.decor["rock"].win, None):      # whatever you click next: still to be seen
                with mock.patch.object(win, "in_front", return_value=front and handle(front)):
                    for _ in range(2):
                        app.settle_decor()
                        self.assertEqual(on_it(), ["decor", "decor", "desktop"])
            app.decor["rock"].win.lift()                       # a click on one, with the desktop up
            app.settle_decor()
            self.assertEqual(on_it(), ["decor", "decor", "desktop"])
        with mock.patch.object(win, "is_desktop", return_value=False):       # Explorer is restarting: the very back
            app.settle_decor()
            self.assertEqual(order()[-2:], ["decor", "decor"])
        self.assertEqual(self.errors, [])

    def test_decorations_follow_the_desktop_when_only_that_moves(self):
        app = self.start(500)
        app.game.owned |= {"rock"}
        app.hidden = False
        desktop = tk.Toplevel(app.root)                        # a stand-in
        desktop.overrideredirect(True)
        desktop.geometry("60x60+-6000+100")
        desktop.update()
        handle = int(desktop.frame(), 16)
        settle = app.settle_decor
        with mock.patch.object(win, "is_desktop", lambda w: w == handle), \
                mock.patch.object(win, "in_front", return_value=1), mock.patch.object(app, "update_visibility"), \
                mock.patch.object(app, "settle_decor", side_effect=settle) as settled:
            app.sync_shop()
            app.root.update()
            settle()

            def ticks():
                settled.reset_mock()
                for _ in range(2):
                    REAL_LOOP(app)
                return settled.call_count

            def before():
                w = app.decor["rock"].handle
                while w and w != handle:
                    w = win.user32.GetWindow(w, 2)
                return w == handle

            ticks()
            self.assertTrue(before())
            win.put_behind(handle, win.user32.GetWindow(app.decor["rock"].handle, 3))      # nothing else changes
            self.assertFalse(before())
            self.assertGreaterEqual(ticks(), 1)
            self.assertTrue(before())
            self.assertEqual(ticks(), 0)                       # and then it is left alone
        self.assertEqual(self.errors, [])

    def test_the_real_desktop_is_found(self):
        desk, _ = win.desktop()
        if not desk:
            self.skipTest("no desktop here")
        self.assertIn(win.window_info(desk)[2], win.DESKTOP[:2])

    def test_decorations_stay_whole_on_the_screen_sway_and_bubble(self):
        app = self.start(500)
        app.game.owned |= set(g.DECOR)
        app.game.decor["rock"], app.game.decor["castle"] = app.left + 1, app.right - 1
        app.sync_shop()
        for s in app.decor.values():
            half = s.image.width() / 2
            self.assertTrue(app.left + half <= s.x <= app.right - half)
        app.drag_decor(mock.Mock(x_root=app.right + 500), app.decor["grass"], "grass")
        self.assertEqual(app.decor["grass"].x, app.right - app.decor["grass"].image.width() / 2)
        app.bubbles.clear()
        place, seen = app.decor["grass"].place, {kind: set() for kind in g.DECOR}
        with mock.patch.object(b.random, "random", return_value=0):
            for app.ticks in range(200):
                app.move_items()
                for kind, s in app.decor.items():
                    seen[kind].add(str(s.image))
        self.assertGreater(len(seen.pop("wheel")), 1)                       # somebody pushed it
        self.assertEqual({k: len(v) for k, v in seen.items()}, {k: 16 if k in b.SWAYING else 1 for k in g.DECOR if k != "wheel"})
        self.assertEqual(app.decor["grass"].place, place)      # the window itself never moves
        for (_, at, *_), kind in zip(app.bubbles.waiting[::3], ("castle", "wreck")):
            (x, y), from_it = at(), app.decor[kind]
            self.assertTrue(abs(x - from_it.x) < 60 and from_it.y < y < app.bottom, kind)
        self.assertEqual(self.errors, [])

    def test_a_decoration_can_be_put_away_and_comes_back_in_its_place(self):
        app = self.start(1500)
        app.buy("castle")
        app.game.decor["castle"] = 333
        with mock.patch.object(b.tk.Menu, "tk_popup"):
            app.menu(decor="castle")
        app.open_menu.invoke("Put castle away")
        self.assertEqual((app.decor, app.game.decor_out), ({}, []))
        app.root.destroy()
        app = self.start()                                     # still away after a restart, and still yours
        self.assertEqual((app.decor, "castle" in app.game.owned), ({}, True))
        app.show_game_menu("shop")
        app.game_menu.pick_tab("decor")
        for text, there in (("Put back", ["castle"]), ("Put away", []), ("Put back", ["castle"])):
            press, = [x for x in buttons(app.game_menu.view) if x["text"] == text]
            press.invoke()
            self.assertEqual(list(app.decor), there)
        self.assertEqual(app.decor["castle"].x, 333)
        self.assertEqual(self.errors, [])

    def test_the_ghost_crab_is_faster_and_can_be_put_away_by_right_click(self):
        app = self.start(5000)
        self.assertFalse(app.game.buy("ghostcrab"))              # after the hermit crab
        for kind in ("snail", "hermit", "ghostcrab"):
            app.buy(kind)
        self.assertEqual(list(app.helpers), ["ghostcrab"])      # the newest takes the place of the others
        self.assertGreater(b.HELPER_PACE["ghostcrab"], b.HELPER_PACE["hermit"])
        with mock.patch.object(b.tk.Menu, "tk_popup"):
            app.menu(helper="ghostcrab")
        app.open_menu.invoke("Put red crab away")
        self.assertEqual(list(app.helpers), [])
        self.assertIn("ghostcrab", app.game.owned)


class HelpersPage(AppCase):
    def test_it_shows_who_works_and_switches_them(self):
        app = self.start(5000)
        app.show_game_menu("shop")
        app.game_menu.pick_tab("helpers")

        def press(text):
            app.game_menu.refresh(force=True)
            return [x for x in buttons(app.game_menu.view) if x["text"] == text]

        self.assertEqual(str(press("Buy  -  250 coins")[0]["state"]), "disabled")      # the snail comes first
        app.buy("snail")
        app.buy("hermit")
        self.assertEqual((len(press("\u2713  Working")), len(press("Use"))), (1, 1))
        press("Use")[0].invoke()
        self.assertEqual((app.game.helpers, len(press("Use"))), (["snail"], 1))
        self.assertEqual(str(press("350 coins")[0]["state"]), "disabled")           # the composter needs harvesting
        app.buy("harvest")
        self.assertEqual(str(press("Learned")[0]["state"]), "disabled")
        self.assertEqual(str(press("350 coins")[0]["state"]), "normal")
        self.assertEqual(self.errors, [])


class NewSkills(AppCase):
    def ready(self):
        app = self.start(5000)
        for item in ("snail", "harvest", "composter", "guard", "bounty", "fetcher", "lucky"):
            self.assertTrue(app.game.buy(item), item)
        app.sync_shop()
        app.hidden = False
        return app, next(iter(app.helpers.values()))

    def test_composter_and_lucky_shell(self):
        app, _ = self.ready()
        with mock.patch.object(app.game.rng, "random", lambda: 0):
            self.assertEqual((app.game.harvest_algae(), app.game.snacks["wafer"]), (2, 2))
            self.assertEqual(app.game.collector_takes(3), 6)
        with mock.patch.object(app.game.rng, "random", lambda: .99):
            self.assertEqual((app.game.harvest_algae(), app.game.collector_takes(3)), (1, 3))

    def test_a_crab_it_chases_off_pays_the_bounty(self):
        app, snail = self.ready()
        app.hostile.start_raid()
        before = app.game.coins
        app.hostile.scare(by=snail)
        self.assertEqual(app.game.coins - before, hostile.BOUNTY)

    def test_it_fetches_what_you_are_about_to_miss(self):
        app, snail = self.ready()
        with mock.patch.object(app.surprises, "new_here", lambda: False):
            app.surprises.start("chest")
            chest = app.surprises.thing
            self.assertIsNone(app.surprises.job())                  # yours to click for now
            chest.age = surprise.CHEST_STAY - 1
            self.assertEqual(app.surprises.job(), chest.x)
            before = app.game.coins, sum(app.game.food.values())
            chest.age = surprise.CHEST_STAY
            app.surprises.move()
            self.assertIsNone(app.surprises.thing)
            self.assertNotEqual((app.game.coins, sum(app.game.food.values())), before)

            app.surprises.start("bottle")
            bottle, letters = app.surprises.thing, len(app.game.letters)
            bottle.way = 1
            bottle.move(app.right - 50, bottle.y)
            app.surprises.move()
            self.assertIsNone(app.surprises.thing)
            self.assertEqual(len(app.game.letters), letters + 1)
            self.assertTrue(any("caught a bottle" in s for s in self.said), self.said)
        self.assertEqual(self.errors, [])


class PelletCard(AppCase):
    def test_one_card_moves_on_to_the_next_stage(self):
        app = self.start(5000)
        app.show_game_menu("shop")
        app.game_menu.pick_tab("upgrades")

        def cards():
            app.game_menu.refresh(force=True)
            return [w.cget("text") for w in walk(app.game_menu.view)
                    if isinstance(w, tk.Label) and w.cget("text").endswith(" pellets") and w.cget("text")[0].isupper()]

        def walk(widget):
            for child in widget.winfo_children():
                yield child
                yield from walk(child)

        for name, key in (("Premium", "premium"), ("Protein", "protein"), ("Gourmet", "gourmet"), ("Royal", "royal")):
            self.assertEqual(cards(), [f"{name} pellets"])
            app.buy(key)
        self.assertEqual(cards(), ["Royal pellets"])              # all bought: the best stays, as owned
        self.assertIn("royal", app.game.owned)


class Previews(AppCase):
    def test_a_baby_looks_smaller_than_the_grown_fish(self):
        app = self.start(0)
        app.show_game_menu("shop")
        adult = os.path.join(b.SPRITES, "types", "veiltail", "adult", "swim_0.png")
        baby = os.path.join(b.SPRITES, "types", "veiltail", "baby", "swim_0.png")
        small = app.game_menu.fit(("t", "baby"), baby, like=adult)
        grown = app.game_menu.fit(("t", "adult"), adult, like=adult)
        self.assertLess(small.width(), grown.width())


class FishCard(AppCase):
    def test_a_click_shows_red_hearts_mood_and_condition_and_no_coins(self):
        app = self.start(1965)
        fish = app.fishes[0]
        fish.pet.love = 45
        with mock.patch.object(b.App, "say", SAY), mock.patch.object(contest, "form", lambda *_: (3, 2)):
            app.describe(fish)
            words = " ".join(part["text"] for part in (app.bubble_label, app.bubble_hearts.red, app.bubble_below))
            self.assertEqual((app.bubble_hearts.red["text"], app.bubble_hearts.red["fg"]), ("\u2665\u2665\u2661\u2661\u2661", "#d3322d"))
            self.assertEqual(app.bubble_hearts.golden.winfo_manager(), "")
            order = app.bubble_bar.master.pack_slaves()
            self.assertEqual(order.index(app.bubble_stamina), order.index(app.bubble_bar) + 1)      # right below it
            fish.pet.love = g.HEARTS * g.HEART + 2 * g.GOLD_HEART         # the first two turned gold
            app.describe(fish)
            self.assertEqual((app.bubble_hearts.golden["text"], app.bubble_hearts.red["text"]), ("\u2665" * 2, "\u2665" * 3))
            self.assertEqual(app.bubble_below["text"], "Mood: cheerful\nCondition: great")
            self.assertNotIn("1965", words)
            app.say("Hello!")                                      # a plain one shows none of that
            self.assertEqual([w.winfo_manager() for w in (app.bubble_hearts, app.bubble_below, app.bubble_bar, app.bubble_stamina)], [""] * 4)
        self.assertEqual(self.errors, [])

    def test_details_open_in_a_small_window_of_their_own(self):
        app = self.start(500)
        dad, mum = app.game.own[:2]
        with mock.patch.object(tk.Menu, "tk_popup"):
            app.menu(app.fishes[0])
        app.open_menu.invoke("Fish details...")
        self.assertIsNone(app.game_menu)                           # not the main window
        first = app.fish_window
        texts = [w["text"] for w in every(first.info) if isinstance(w, tk.Label)]
        self.assertTrue(any(dad.name in t for t in texts) and "Condition" in texts and "Sells for" in texts)
        app.show_fish(mum)                                         # one at a time
        self.assertEqual((first.alive(), app.fish_window.picked()), (False, mum))
        app.game.release(mum)
        app.fish_window.tick()
        self.assertFalse(app.fish_window.alive())
        app.show_fish(dad)
        app.fish_window.all_fish()
        self.assertEqual((app.fish_window.alive(), app.game_menu.content.picked()), (False, dad))
        self.assertEqual(self.errors, [])


class UsingDecor(AppCase):
    def tank(self, *kinds):
        app = self.start(500)
        app.game.owned |= set(kinds)
        app.left, app.right, app.top, app.bottom = 0, 1900, 0, 1000
        for kind in kinds:
            app.game.decor[kind] = 950
        app.hidden = False
        for name, new in (("ours_at", lambda *_: True), ("in_front", lambda: 0)):
            patch = mock.patch.object(win, name, new)
            patch.start()
            self.addCleanup(patch.stop)
        app.sync_shop()
        return app

    def topmost(self, fish):
        return bool(win.user32.GetWindowLongW(fish.sprite.handle, -20) & 8)

    def swim(self, app, fish, seconds, each=lambda now: None):
        start = time.time()
        for n in range(int(seconds * 25)):
            now = start + n / 25
            fish.step(now, 1)
            each(now)
            if not fish.errand and not fish.cover:
                break

    def test_a_fish_swims_through_the_arch_and_comes_out_in_front(self):
        for kind in ("rock", "castle", "grass"):
            with self.subTest(kind):
                app = self.tank(kind)
                fish, arch = app.fishes[0], app.decor[kind]
                fish.sprite.move(300, 400)
                app.root.update()
                self.assertTrue(self.topmost(fish))
                self.assertTrue(b.social.decor.visit(fish, time.time()))
                behind = []

                def look(now):
                    if fish.cover:
                        self.assertFalse(self.topmost(fish))
                        behind.append(fish.x)

                self.swim(app, fish, 60, look)
                self.assertLess(min(behind), arch.x - 150)         # in at the left, out at the right
                self.assertGreater(max(behind), arch.x + 100)
                self.assertIsNone(fish.cover)
                self.assertTrue(self.topmost(fish))
                self.assertEqual(self.errors, [])
                self.close()

    def test_it_comes_out_when_food_falls_or_the_decoration_goes(self):
        app = self.tank("castle")
        fish = app.fishes[0]
        for end in ("food", "away", "covered"):
            with self.subTest(end):
                app.show_decor("castle", True)
                fish.errand = None
                fish.sprite.move(950, 850)

                def hiding(f, now):
                    f.mode = "act"
                    f.go_behind(app.decor["castle"])
                    return (950, 850), 1.0

                fish.run_errand("hide", time.time() + 60, hiding)
                fish.step(time.time(), 1)
                self.assertFalse(self.topmost(fish))
                if end == "food":
                    fish.pet.hunger = g.PECKISH
                    app.drop(1200, 300)
                    fish.step(time.time(), 1)
                    app.clear_food()
                elif end == "away":
                    fish.errand = None
                    app.show_decor("castle", False)
                    fish.step(time.time(), 1)
                else:
                    with mock.patch.object(win, "ours_at", lambda *_: False):
                        app.settle_decor()
                self.assertEqual((fish.cover, self.topmost(fish)), (None, True))
        self.assertEqual(self.errors, [])

    def test_a_fish_pecks_at_the_coral_from_the_front(self):
        app = self.tank("redplant")
        fish = app.fishes[0]
        fish.sprite.move(300, 400)
        self.assertTrue(b.social.decor.visit(fish, time.time()))
        self.swim(app, fish, 80)
        self.assertLess(abs(fish.x - 950), 320)
        self.assertGreater(app.decor["redplant"].stirred, 0)
        self.assertIsNone(fish.cover)

    def test_no_visits_while_a_window_covers_it(self):
        app = self.tank("rock")
        with mock.patch.object(win, "ours_at", lambda *_: False):
            self.assertFalse(b.social.decor.visit(app.fishes[0], time.time()))

    def test_a_collector_climbs_the_arch_and_drops_down_for_a_coin(self):
        for kind in ("rock", "castle"):
            with self.subTest(kind):
                app = self.tank(kind, "snail")
                s = app.helpers["snail"]
                floor = app.floor(s)
                s.move(500, floor)
                s.goal = 500
                with mock.patch.object(b.random, "random", return_value=0):
                    app.move_helper(s)
                self.assertEqual(s.climb[0], kind)
                before, high = s.y, 0
                with mock.patch.object(b.random, "random", return_value=1):          # content to stay
                    for app.ticks in range(4000):
                        app.move_helper(s)
                        self.assertLess(abs(s.y - before), 8)      # it crawls, never jumps
                        before, high = s.y, max(high, floor - s.y)
                self.assertGreater(high, app.decor[kind].size[1] * .35)
                self.assertGreater(floor - s.y, 80)                # sitting on top
                app.drop_coin(app.fishes[0], "bronze")
                coin = app.coins[0]
                coin.move(700, app.floor(coin))
                for app.ticks in range(4000, 9000):
                    app.move_helper(s)
                    if not app.coins:
                        break
                self.assertEqual((app.coins, s.climb), ([], None))
                self.assertEqual(self.errors, [])
                self.close()


class BoostLabels(AppCase):
    def test_the_countdown_shows_only_on_a_click(self):
        app = self.start(0)
        fish = app.fishes[0]
        fish.pet.buffs = {"daphnia": 90.0}
        labels = []
        fish.sprite.set_label = labels.append
        app.rename(fish.pet, "Bubbles")
        app.names_choice.set(False)
        app.set_show_names()
        self.assertEqual(labels, [f"Bubbles {fish.pet.sign}", None])
        app.describe(fish)
        self.assertIn("Daphnia 1:30", self.said[-1])


class Screen(AppCase):
    def test_everything_moves_inside_a_smaller_screen(self):
        app = self.start(500)
        app.game.owned |= {"rock", "snail"}
        app.game.decor["rock"] = app.right - 50
        app.sync_shop()
        app.drop_coin(app.fishes[0], "gold")
        pairs.join(app.game, *app.game.own[:2])
        app.breed(*app.game.own[:2])
        app.stop_courting()
        app.fishes[2].pet.sick = True
        old = (app.left, app.top, app.right, app.bottom)
        with mock.patch.object(win, "work_area", lambda: (0, 0, 800, 600)):
            app.fit_screen()
        self.assertEqual((app.right, app.bottom), (800, 600))
        self.assertGreater(app.game.decor["rock"], 760)        # remembered for the big screen
        for i in range(300):
            app.move_fishes(time.time())
            app.move_items()
        for s in [*app.decor.values(), *app.helpers.values(), *app.coins, *app.fishes, app.nest]:
            self.assertTrue(0 <= s.x <= 800, s)
        for s in [*app.decor.values(), *app.helpers.values(), *app.coins, *app.fishes]:
            self.assertTrue(0 <= s.y <= 600, s)
        with mock.patch.object(win, "work_area", lambda: old):
            app.fit_screen()
        self.assertEqual(app.decor["rock"].x, app.game.decor["rock"])

    def test_nonsense_sizes_are_ignored(self):
        app = self.start(0)
        before = app.right
        with mock.patch.object(win, "work_area", lambda: (0, 0, 0, 0)):
            app.fit_screen()
        self.assertEqual(app.right, before)


class Fullscreen(unittest.TestCase):
    def test_windows_own_overlays_do_not_hide_the_tank(self):
        def rect(hwnd, ref):                                  # covers any screen
            ref._obj.right = ref._obj.bottom = 100_000

        with mock.patch.object(win, "user32") as user32:
            user32.IsZoomed.return_value = 0
            user32.GetSystemMetrics.return_value = 1000
            user32.GetWindowRect.side_effect = rect
            for program, kind, busy in (("SnippingTool.exe", "XamlWindow", False),
                                        ("explorer.exe", "XamlExplorerHostIslandWindow", False),
                                        ("game.exe", "UnrealWindow", True)):
                with mock.patch.object(win, "window_info", return_value=(1, program, kind)):
                    self.assertEqual(win.fullscreen_busy(2), busy, program)


class Files(AppCase):
    def test_a_locked_save_stops_the_app_and_is_left_alone(self):
        game = g.Game(0)
        game.coins = 777
        game.save(b.SAVE)
        k = ctypes.WinDLL("kernel32")
        k.CreateFileW.restype = ctypes.c_void_p
        k.CloseHandle.argtypes = [ctypes.c_void_p]
        handle = k.CreateFileW(b.SAVE, 0x80000000, 0, None, 3, 0, None)        # nobody else may open it
        try:
            with mock.patch.object(b.messagebox, "showerror") as shown, \
                    mock.patch.object(win, "single_instance", return_value=True), \
                    mock.patch.object(sys, "argv", ["betta_tank.py"]), mock.patch.object(sys, "excepthook"):
                b.main()
            self.assertEqual(shown.call_count, 1)
        finally:
            k.CloseHandle(handle)
        self.assertEqual(g.Game.load(b.SAVE, 0).coins, 777)

    def test_the_player_hears_about_a_damaged_save(self):
        with open(b.SAVE, "w") as f:
            f.write("{nonsense")
        self.start()
        self.assertTrue(any("damaged" in s for s in self.said))

    def test_the_demo_has_its_own_folder(self):
        code = "import paths, os; print(paths.DATA); print(os.environ['BETTA_DATA'])"
        out = subprocess.run([sys.executable, "-c", code, "--demo"], cwd=HERE, capture_output=True, text=True).stdout
        self.assertEqual(out.split("\n")[:2], [os.path.join(_data.name, "demo")] * 2)

    def test_the_pictures_folder_exists(self):
        self.assertTrue(os.path.isdir(win.pictures_folder()))


class Newcomers(AppCase):
    """The prawn, the floating decorations, the other shortcut, and the sounds."""

    def tank(self, *owned):
        app = self.start(1000)
        app.game.owned |= set(owned)
        app.sync_shop()
        app.hidden = b.Sprite.hidden = False
        self.addCleanup(setattr, b.Sprite, "hidden", False)
        return app

    def coin(self, app, x, y):
        app.drop_coin(app.fishes[0], "silver")
        app.coins[-1].move(x, y)
        return app.coins[-1]

    def run_items(self, app, ticks, until=lambda: False):
        for n in range(ticks):
            app.ticks += 1
            app.move_items()
            if until():
                return n
        return None

    def test_the_prawn_leaps_for_a_falling_coin(self):
        app = self.tank("snail", "hermit", "ghostcrab", "prawn")
        app.game.helpers_hidden = {"snail", "hermit", "ghostcrab"}
        app.sync_helpers()
        s = app.helpers["prawn"]
        s.move(500, app.helper_floor(s))
        ground, purse, highest = app.helper_floor(s), app.game.coins, []
        self.coin(app, 640, app.bottom - 420)
        caught = self.run_items(app, 400, lambda: highest.append(s.y) or not app.coins)
        self.assertIsNotNone(caught)
        self.assertLess(min(highest), ground - 60)                        # in the air, not off the floor
        self.assertGreater(app.game.coins, purse)
        self.run_items(app, 60)
        self.assertIsNone(s.jump)
        self.assertAlmostEqual(s.y, ground, delta=b.SWIM_BOB + 1)
        for spoil in ("gone", "grabbed", "screen"):                       # what can go wrong on the way up
            coin = self.coin(app, s.x + 60, app.bottom - 260)
            self.assertIsNotNone(self.run_items(app, 200, lambda: s.y < ground - 40), spoil)
            if spoil == "gone":
                app.collect(coin)
                self.run_items(app, 60)
            elif spoil == "grabbed":
                app.grab_helper(mock.Mock(x_root=int(s.x), y_root=int(s.y)), s)
                self.assertIsNone(s.jump)
                app.drop_helper(s)
                self.run_items(app, 400)
            else:
                with mock.patch.object(win, "work_area", lambda: (app.left, app.top, app.right - 200, app.bottom - 60)):
                    app.fit_screen()
                ground = app.helper_floor(s)
            self.assertIsNone(s.jump, spoil)
            self.assertAlmostEqual(s.y, ground, delta=b.SWIM_BOB + 1, msg=spoil)
            for c in app.coins[:]:
                app.collect(c)
        self.assertEqual(self.errors, [])

    def test_the_prawn_is_the_fastest_and_comes_last(self):
        self.assertEqual(max(b.HELPER_PACE, key=b.HELPER_PACE.get), "prawn")
        self.assertEqual(g.Game.needs("prawn"), "ghostcrab")
        self.assertEqual((g.Game.needs("ghostcrab"), g.Game.needs("hermit"), g.Game.needs("snail")), ("hermit", "snail", None))

    def test_every_decoration_can_be_moved_kept_and_visited(self):
        app = self.tank(*g.DECOR)
        self.assertEqual(set(app.decor), set(g.DECOR))
        self.assertEqual(set(g.DECOR), set(g.DECOR_EFFECTS) | set(g.GYM))
        self.assertEqual(set(g.DECOR), set(b.decor.LEVEL) & set(b.decor.SOLID))
        for kind, s in app.decor.items():
            solid = b.decor.SOLID[kind]                                   # a place that is never see-through
            for n in range(b.SWAY_FRAMES if kind in b.SWAYING else 1):
                image = app.picture(b.ITEMS, f"{kind}_{n}.png" if kind in b.SWAYING else f"{kind}.png")
                self.assertFalse(image.transparency_get(int(solid[0] * image.width()), int((1 - solid[1]) * image.height())), (kind, n))
            app.drag_decor(mock.Mock(x_root=700, y_root=app.top + 330), s, kind)
            if kind in g.FLOATING:
                self.assertAlmostEqual(s.base, app.top + 330, delta=60)
                self.assertLess(s.y + s.size[1] / 2, app.bottom - 20)
            else:
                self.assertEqual(s.y, app.floor(s))
        app.drag_decor(mock.Mock(x_root=700, y_root=99999), app.decor["lantern"], "lantern")
        self.assertLess(app.decor["lantern"].base, app.bottom)
        low, seen = app.decor["island"].base, set()
        self.run_items(app, 300, lambda: seen.add(round(app.decor["island"].y)))
        self.assertLessEqual(max(seen) - min(seen), 2 * b.BOB)
        self.assertGreater(len(seen), 4)                                  # it bobs
        app.persist()
        again = g.Game.load(b.SAVE, 0)
        self.assertEqual(again.decor_y["island"], low)                    # and that is not saved
        fish = app.fishes[0]
        for kind in g.DECOR:
            with mock.patch.object(app, "decor_seen", lambda: dict(app.decor)):
                fish.errand = None
                fish.ready.clear()
                self.assertTrue(b.decor.visit(fish, 100.0, kind), kind)
                goal, _ = fish.errand[3](fish, 100.0)
                self.assertTrue(app.top <= goal[1] <= app.bottom, kind)
        with mock.patch.object(win, "work_area", lambda: (app.left, app.top, app.left + 900, app.top + 600)):
            app.fit_screen()
        for kind, s in app.decor.items():
            self.assertLessEqual(s.y + s.size[1] / 2, app.bottom + 1, kind)
        self.assertEqual(self.errors, [])

    def test_a_pair_shows_one_heart_each_time_it_touches(self):
        app = self.tank()
        one, two = app.fishes[:2]
        hearts = []
        with mock.patch.object(b.social.pairs, "couples", lambda game: [[one.pet, two.pet]]), \
                mock.patch.object(app, "moment", lambda name, *_: hearts.append(name)):
            for now, gap in ((0, 900), (1, 0), (2, 5), (3, 900), (4, 0), (5, 900), (30, 0), (31, 0)):
                one.sprite.move(600, 500)
                two.sprite.move(600 + gap, 500)
                b.social.contacts(app, 100.0 + now)
        self.assertEqual(hearts, ["heart", "heart"])                      # at 1 and at 30: 4 is too soon after the first

    def test_changing_food(self):
        app = self.tank()
        app.game.food = {"daphnia": 3, "bloodworm": 2}
        self.assertEqual(app.game.foods, ["pellet", "bloodworm", "daphnia"])
        heard = []
        with mock.patch.object(b.App, "play", lambda _, folder, name: heard.append(name)):
            app.shell.events.put(("hotkey", "food_key"))
            app.handle_shell()
            self.assertIsNone(app.overlay)                                # it is not the feeder's
            self.assertEqual((app.game.feed, app.food_sign.text), ("bloodworm", "Bloodworm  x2"))
            self.assertIn(app.food_sign.win, app.windows())
            app.next_food()
            self.assertEqual(app.game.feed, "daphnia")
            app.next_food()
            self.assertEqual(app.game.feed, "pellet")
            app.next_food(-1)
            self.assertEqual(app.game.feed, "daphnia")
        self.assertEqual(heard, ["snd_switch"] * 4)
        app.ticks += b.SIGN_TICKS + 1
        app.move_food_sign()
        self.assertIsNone(app.food_sign)
        app.shell.events.put(("hotkey", "hotkey"))
        app.shell.events.put(("bound", True, "ctrl+alt+j", "food_key"))
        app.handle_shell()
        self.assertIsNotNone(app.overlay)
        self.assertEqual((app.game.hotkey, app.game.food_key), ("ctrl+alt+f", "ctrl+alt+j"))
        app.stop_feeding()
        app.hidden, app.game.feed = True, "pellet"
        app.next_food()
        self.assertEqual(app.game.feed, "pellet")

    def test_buff_food_makes_a_show(self):
        app = self.tank()
        fish = app.fishes[0]
        for food, words in b.BUFF_WORDS.items():
            app.spawn_pellet(fish.x, fish.y, food)
            app.savour(app.pellets[-1], fish)
            show = app.sparkles[-1]
            self.assertEqual((show.name, show.text, show.fish), (f"buff_{food}", words, fish))
        self.assertEqual(len(app.sparkles), 1)
        for _ in range(b.BUFF_FRAMES + 1):
            app.move_sparkles()
        self.assertEqual(app.sparkles, [])
        fish.pet.stage_now = None
        app.power_up(fish, "stamina", "+25 stamina")
        self.assertEqual(app.sparkles[-1].name, "buff_stamina")
        self.assertEqual(self.errors, [])

    def test_the_two_sound_switches(self):
        app = self.tank()
        played = []
        real = type(self).real_play
        with mock.patch.object(b.winsound, "PlaySound", lambda path, flags: played.append(os.path.basename(path))):
            for sound, sfx, want in ((True, False, ["snd_coin_0.wav"]), (False, True, ["snd_buy.wav", "charge_2.wav"])):
                played.clear()
                app.game.sound, app.game.sfx = sound, sfx
                for folder, name in ((b.ITEMS, "snd_coin_0"), (b.ITEMS, "snd_buy"), (stage.ARENA, "charge_2")):
                    real(app, folder, name)
                self.assertEqual(played, want)
        order = []
        with mock.patch.object(b.App, "play", lambda _, folder, name: order.append(name)):
            app.show_game_menu("shop")
            app.game.coins = 5000
            order.clear()
            b.paper.Press(app.game_menu.left, "Buy", lambda: app.buy("grass")).invoke()
            self.assertEqual(order, ["snd_click", "snd_buy"])             # the last one is the one you hear out
            order.clear()
            app.buy("grass")                                              # yours already
            app.game.coins = 0
            app.buy("castle")
            self.assertEqual(order, [])
        for name in ("click", "page", "buy", "switch", "plop", "train", "buff"):
            self.assertTrue(os.path.exists(os.path.join(b.ITEMS, f"snd_{name}.wav")), name)

    def test_an_older_save(self):
        app = self.tank()
        app.game.sound = False
        app.persist()
        with open(b.SAVE, encoding="utf-8") as f:
            data = json.load(f)
        for key in ("sfx", "food_key", "decor_y"):
            del data[key]
        data["hotkey"] = "ctrl+alt+g"
        with open(b.SAVE, "w", encoding="utf-8") as f:
            json.dump(data, f)
        game = g.Game.load(b.SAVE, 0)
        self.assertEqual((game.sfx, game.food_key, game.decor_y), (False, "ctrl+alt+f", {}))

    def test_the_wild_crab_looks_where_it_goes(self):
        app = self.tank()
        app.hostile.start_raid()
        crab = app.hostile.crab
        for goal in (app.left + 100, app.right - 100):
            crab.move((app.left + app.right) / 2, crab.y)
            crab.goal, crab.pause = goal, 0
            app.hostile.move_crab(0)
            self.assertIs(crab.image, app.picture_facing(crab.facing, b.ITEMS, f"crab_{crab.stride // 2 % 16}.png"))


Newcomers.real_play = b.App.play


if __name__ == "__main__":
    unittest.main()
