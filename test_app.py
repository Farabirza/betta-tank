"""The app itself, off screen: no tray icon, no sounds, no painting and never your real save.

Run:  python -m unittest test_app"""
import ctypes
import os
import queue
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
import betta_tank as b  # noqa: E402
import contest  # noqa: E402
import game as g  # noqa: E402
import gamemenu  # noqa: E402
import genes  # noqa: E402
import mytank  # noqa: E402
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
    g.PERKS = {}          # natures are random: keep their perks out of the timings


def tearDownModule():
    g.PERKS = PERKS


REAL_LOOP = b.App.loop          # the tests stub it out; a few run it for real


class AppCase(unittest.TestCase):
    def setUp(self):
        self.said, self.errors, self.app = [], [], None
        for target, name, new in ((win, "Shell", Shell), (b.App, "paint", lambda *_: None),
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

    def test_surprises_open_and_go_away(self):
        app = self.start(0)
        for kind in ("bottle", "chest"):
            app.surprises.start(kind)
            for _ in range(20):
                app.surprises.tick(time.time())
            self.assertIn(app.surprises.thing.win, app.windows())
            coins, food = app.game.coins, sum(app.game.food.values())
            app.surprises.click()
            self.assertIsNone(app.surprises.thing)
            self.assertTrue(app.game.coins > coins or sum(app.game.food.values()) > food)
        app.surprises.start("visitor")                # not painted yet: it waits
        self.assertIsNone(app.surprises.thing)
        app.unpainted.add(app.surprises.guest.painted)
        app.surprises.tick(time.time())
        self.assertEqual(app.surprises.thing.kind, "visitor")
        app.surprises.tick(time.time())
        app.set_sandbox(True)
        self.assertIsNone(app.surprises.thing)

    def test_rewards_are_announced_and_the_pages_open(self):
        app = self.start(0)
        app.game.book["types"] = set(list(genes.TYPES)[:5])
        app.rules(time.time())
        self.assertGreaterEqual(app.game.coins, 100)
        self.assertTrue(any("Reward for" in s for s in self.said))
        for page in ("book", "tank", "fish", "show"):
            app.show_game_menu(page)
            app.root.update()
        app.describe(app.fishes[0])
        self.assertTrue(any("\u2661" in s for s in self.said))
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

        q = quest("bubbles")
        app.bubbles.puff(lambda: (500, 500))
        for _ in range(8):
            app.bubbles.update(app.top)
        sprite = app.bubbles.active[0]["sprite"]
        for _ in range(3):                            # clicking it again while it bursts
            app.bubble_click(None, sprite)
        self.assertEqual(q["have"], 1)


class Arena(AppCase):
    def test_train_enter_and_watch_a_run_to_the_end(self):
        app = self.start(0)
        game = app.game
        dad = game.own[0]
        app.show_game_menu("train")
        app.train(dad, "strength")
        self.assertEqual(int(contest.stamina(dad, time.time())), contest.STAMINA - contest.TRAIN_COST)
        dad.stats = {s: 100 for s in contest.STATS}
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

    def test_the_match_animates_to_its_end(self):
        app = self.start(0)
        dad = app.game.own[0]
        app.enter_tournament(dad, 0)
        app.hidden = False
        with mock.patch.object(arena, "FRAME_MS", 1):
            app.play_match()
            end = time.time() + 20
            while not app.match.done and time.time() < end:
                app.root.update()
        self.assertTrue(app.match.done)
        app.hidden = True
        self.assertEqual(self.errors, [])


class MainLoop(AppCase):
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
        app.breed(*app.game.own[:2])
        app.born()
        app.pop_nest()
        app.game.keeper = None
        app.tend_nest()
        self.assertIsNone(app.game.clutch)
        self.assertTrue(any("eggs were lost" in s for s in self.said))

    def test_choosing_another_partner_replaces_the_dance(self):
        app = self.start(200)
        dad, mum, eve = app.game.own
        app.breed(dad, mum)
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


class Leaving(AppCase):
    def test_quitting_banks_the_coins_on_the_floor(self):
        app = self.start(5)
        app.drop_coin(app.fishes[0], "diamond")
        app.drop_coin(app.fishes[0], "gold")
        app.quit()
        self.assertEqual(g.Game.load(b.SAVE, time.time()).coins, 115)


class Menu(AppCase):
    def fish_tab(self):
        app = self.start(5000)
        app.show_game_menu()
        app.game_menu.pick_tab("fish")
        app.root.update()
        return app, app.game_menu

    def test_the_shop_stays_scrolled_when_coins_change(self):
        app, menu = self.fish_tab()
        menu.canvas.yview_moveto(1)
        app.root.update()
        at, canvas = menu.canvas.yview()[0], menu.canvas
        self.assertGreater(at, 0)
        app.game.coins += 1
        menu.refresh()
        self.assertIs(menu.canvas, canvas)            # not even redrawn, only the total
        self.assertEqual(menu.coins.cget("text"), "5001 coins")
        app.game.coins = 130                          # most things are too dear now
        menu.refresh()
        app.root.update()
        self.assertIsNot(menu.canvas, canvas)
        self.assertAlmostEqual(menu.canvas.yview()[0], at, places=2)

    def test_the_wheel_is_harmless_on_a_page_without_cards(self):
        app, menu = self.fish_tab()
        menu.win.focus_force()
        menu.win.event_generate("<MouseWheel>", delta=-120)
        app.root.update()
        self.assertGreater(menu.canvas.yview()[0], 0)
        menu.show("tank")
        menu.win.event_generate("<MouseWheel>", delta=-120)
        app.root.update()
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


    def test_a_fish_made_to_order(self):
        app = self.start(5000)
        app.show_game_menu()
        menu = app.game_menu
        menu.pick_tab("wish")
        self.assertTrue([x for x in buttons(menu.view) if x["text"].startswith("Order")])
        menu.pick_wish("dumbo", "alien")
        order = [x for x in buttons(menu.view) if x["text"].startswith("Order")]
        self.assertEqual([(x["text"], x["state"]) for x in order], [("Order  -  4600 coins", "normal")])
        order[0].invoke()
        self.assertEqual((app.game.own[-1].type_name.split()[-2:], app.game.coins), (["Alien", "Dumbo"], 400))
        menu.refresh()
        self.assertEqual([x["state"] for x in buttons(menu.view) if x["text"].startswith("Order")], ["disabled"])
        choices = [w for w in every(menu.view) if isinstance(w, tk.Menubutton)]
        self.assertEqual([w["text"] for w in choices], ["Dumbo", "Alien"])
        choices[1]["menu"] and choices[1].nametowidget(choices[1]["menu"]).invoke(0)
        self.assertEqual(menu.wish, ("dumbo", "solid"))
        self.assertEqual(self.errors, [])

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
    def test_it_comes_back_when_minimised_or_put_away_with_the_tank(self):
        app = self.start(100)
        app.show_game_menu("fish")
        window = app.game_menu.win
        for away in (window.withdraw, window.iconify):
            away()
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

    def test_a_painted_picture_appears_without_redrawing_the_shop(self):
        app = self.start(100)
        app.show_game_menu("shop")
        menu, offers = app.game_menu, len(app.game.daily)
        self.assertEqual(len(menu.pending), offers)
        view, kept = menu.view, list(menu.pending)
        for _ in range(3):
            menu.refresh()                                             # still painting: nothing moves
        self.assertIs(menu.view, view)
        label, pet, stage = kept[0]
        app.unpainted.add(pet.painted)                                 # settled, one way or the other
        menu.refresh()
        self.assertIs(menu.view, view)
        self.assertTrue(label.cget("image"))
        self.assertEqual(len(menu.pending), offers - 1)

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
            page.enter_button.invoke()
            self.assertEqual(app.game.shows[n]["result"]["pet"], "Mum")
            self.assertIsNone(page.enter_button)
        app.root.update()
        self.assertEqual(self.errors, [])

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
        app.game.owned = {kind}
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

    def test_two_helpers_take_a_patch_each(self):
        app = self.start(0)
        app.game.owned = set(g.HELPERS)
        app.sync_shop()
        app.hostile.grow_algae()
        app.hostile.grow_algae()
        for _ in range(3):
            app.ticks += 1
            app.move_items()
        self.assertEqual({h.goal for h in app.helpers.values()}, {p.x for p in app.hostile.algae})

    def test_the_auto_feeder_drops_a_pellet_from_the_top(self):
        app = self.start(1000)
        app.show_game_menu("shop")
        app.game_menu.pick_tab("upgrades")
        next(x for x in buttons(app.game_menu.view) if "1000 coins" in x.cget("text")).invoke()
        self.assertIn("autofeeder", app.game.owned)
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
    def test_the_ghost_crab_is_faster_and_can_be_put_away_by_right_click(self):
        app = self.start(5000)
        self.assertFalse(app.game.buy("ghostcrab"))              # after the hermit crab
        for kind in ("snail", "hermit", "ghostcrab"):
            app.buy(kind)
        self.assertEqual(list(app.helpers), ["snail", "hermit", "ghostcrab"])
        self.assertGreater(b.HELPER_PACE["ghostcrab"], b.HELPER_PACE["hermit"])
        with mock.patch.object(b.tk.Menu, "tk_popup"):
            app.menu(helper="ghostcrab")
        app.open_menu.invoke("Put ghost crab away")
        self.assertEqual(list(app.helpers), ["snail", "hermit"])
        self.assertIn("ghostcrab", app.game.owned)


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


if __name__ == "__main__":
    unittest.main()
