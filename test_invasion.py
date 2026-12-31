"""Invading fish: who comes, what a face-off does, and how it goes in the tank.  Run:  python -m unittest test_invasion"""
import random
import time
import types
import unittest
from unittest import mock

import test_app
from test_app import AppCase

import aura
import bare_tank
import betta_tank as b
import contest
import game as g
import genes
import invader
import invasion
from test_letters import reload


def setUpModule():
    bare_tank.start()


def tearDownModule():
    bare_tank.stop()


def adult(stat=50, now=1000):
    game = g.Game(now)
    game.rng = random.Random(2)
    pet = game.own[0]
    pet.xp, pet.hunger, pet.nature, pet.stats = 60, 0.0, "Lazy", {s: stat for s in contest.STATS}
    pet.genome["giant"] = [False, False]
    return game, pet


class Rules(unittest.TestCase):
    def test_who_may_come(self):
        game, pet = adult()
        self.assertTrue(invasion.may_come(game, 1000))
        for change in (lambda: setattr(game, "invaders", False), lambda: setattr(pet, "ill", True), lambda: setattr(pet, "xp", 0),
                       lambda: setattr(pet, "hunger", g.HUNGRY), lambda: setattr(game, "cup_pet", pet),
                       lambda: setattr(pet, "stats", dict.fromkeys(contest.STATS, 20)), lambda: game.set_sandbox(True)):
            game, pet = adult()
            change()
            self.assertFalse(invasion.may_come(game, 1000))
        game, pet = adult()
        game.clutch, game.keeper = {"owner": 0}, pet
        self.assertEqual(invasion.why_not(game, pet, 1000), "guarding eggs")

    def test_it_fits_your_best_fish_and_training_helps(self):
        won = {}
        with mock.patch.object(contest, "form", return_value=(2, 1)):
            for stat, level in ((25, 0), (40, 0), (46, 1), (60, 1), (68, 2), (90, 3)):
                game, pet = adult(stat)
                rng, odds = random.Random(1), []
                for _ in range(60):
                    foe = invasion.make(game, 1000, rng)
                    self.assertEqual((foe["level"], genes.phenotype(foe["genes"])["giant"]), (level, foe["boss"]))
                    if not foe["boss"]:
                        odds.append(invasion.chance(game, pet, foe, 1000))
                won[stat] = sum(odds) / len(odds)
        self.assertTrue(all(.5 < o < .97 for o in won.values()), won)
        self.assertTrue(won[25] < won[40] and won[46] < won[60], won)

    def test_every_loss_makes_it_unwell_and_a_win_pays(self):
        seen = set()
        for seed in range(30):
            game, pet = adult(35)
            game.rng = random.Random(seed)
            foe = invasion.make(game, 1000, game.rng)
            result, coins = invasion.face(game, pet, foe, 1000), game.coins
            self.assertFalse(pet.ill)                               # not before you have seen it
            self.assertEqual(contest.unfit(pet), "facing an invader")
            mood = contest.form(game, pet, 1000)[1]
            paid = invasion.settle(game, pet, foe, result["won"], 1000)
            self.assertEqual((pet.ill, pet.defended), (not result["won"], int(result["won"])))
            self.assertEqual(game.coins - coins, invasion.prize(foe) if result["won"] else 0)
            self.assertEqual(paid, game.coins - coins)
            self.assertEqual(game.grudge["name"] if game.grudge else None, None if result["won"] else foe["name"])
            if result["won"]:
                self.assertEqual(contest.form(game, pet, 1000)[1], min(mood + 1, 3))
                self.assertEqual(contest.form(game, pet, 1000 + 3 * 86400)[1], contest.form(game, types.SimpleNamespace(**{**vars(pet), "proud": "", "bonded": pet.bonded, "mood": pet.mood}), 1000 + 3 * 86400)[1])
            seen.add(result["won"])
        self.assertEqual(seen, {True, False})

    def test_an_aura_is_rare_and_helps(self):
        game, pet = adult(46)
        foe = {**invasion.make(game, 1000, random.Random(4)), "faced": 0}
        lit = 0
        for _ in range(3000):
            foe["faced"] = 0
            lit += bool(invasion.face(game, pet, foe, 1000)["aura"])
            pet.fighting = False
        self.assertTrue(.01 < lit / 3000 < .07, lit)
        rates = []
        for boost in (0, 3):
            with mock.patch.object(contest, "spark", return_value=boost):
                wins = 0
                for _ in range(600):
                    foe["faced"] = 0
                    wins += invasion.face(game, pet, foe, 1000)["won"]
                    pet.fighting = False
                rates.append(wins / 600)
        self.assertGreater(rates[1], rates[0] + .08)

    def test_three_tries_and_it_gets_tired(self):
        game, pet = adult(46)
        foe = invasion.make(game, 1000, random.Random(1))
        first = invasion.chance(game, pet, foe, 1000)
        foe["faced"] = 2
        self.assertGreater(invasion.chance(game, pet, foe, 1000), first)
        foe["faced"] = 3
        self.assertIsNone(invasion.face(game, pet, foe, 1000))
        self.assertFalse(pet.fighting)

    def test_who_steps_up(self):
        game, pet = adult(40)
        other = game.new_fish("veiltail")
        other.xp, other.hunger, other.nature, other.stats = 60, 0.0, "Feisty", dict.fromkeys(contest.STATS, 35)
        self.assertIs(invasion.volunteer(game, 1000), other)
        other.nature = "Shy"
        self.assertIs(invasion.volunteer(game, 1000), pet)
        pet.ill = other.ill = True
        self.assertIsNone(invasion.volunteer(game, 1000))

    def test_one_that_beat_you_may_come_back_for_more(self):
        game, pet = adult(46)
        foe = invasion.make(game, 1000, random.Random(1))
        invasion.settle(game, pet, foe, False, 1000)
        pet.ill = False
        rng = random.Random(3)
        came = [invasion.make(game, 1000, rng) for _ in range(200)]
        back = [f for f in came if f["back"]]
        self.assertAlmostEqual(len(back) / 200, invasion.RETURN_ODDS, delta=.12)
        self.assertTrue(all(f["genes"] == foe["genes"] and f["stats"] == foe["stats"] for f in back))
        self.assertTrue(all(f["name"] != foe["name"] for f in came if not f["back"]))
        self.assertEqual(invasion.prize(back[0]), round(invasion.prize({**foe, "back": False}) * 1.5))
        invasion.settle(game, pet, back[0], True, 1000)
        self.assertIsNone(game.grudge)
        game.grudge = {**{k: foe[k] for k in ("name", "genes", "nature", "level", "boss")}, "stats": dict.fromkeys(contest.STATS, 99)}
        self.assertFalse(any(invasion.make(game, 1000, rng)["back"] for _ in range(50)))      # far too strong now

    def test_saved_and_damage_is_forgotten(self):
        game, pet = adult(46)
        foe = invasion.make(game, 1000, random.Random(1))
        invasion.settle(game, pet, foe, False, 1000)
        pet.defended, pet.proud, game.invaders = 3, "2026-12-27", False
        back = reload(game)
        self.assertEqual((back.grudge, back.invaders, back.own[0].defended, back.own[0].proud, back.own[0].ill, back.own[0].fighting),
                         (game.grudge, False, 3, "2026-12-27", True, False))
        for bad in (3, [], {}, {**game.grudge, "genes": 1}, {**game.grudge, "level": 9}, {**game.grudge, "stats": None}, {**game.grudge, "name": ["x"]}):
            self.assertIsNone(reload(game, lambda d: d.update(grudge=bad)).grudge)

        def older(data):
            for key in ("grudge", "invaders"):
                del data[key]
            for fish in data["fish"]:
                del fish["defended"], fish["proud"]
        old = reload(game, older)
        self.assertEqual((old.grudge, old.invaders, old.own[0].defended, old.own[0].proud), (None, True, 0, ""))
        self.assertFalse(game.fresh_start(1000).invaders)


class InTheTank(AppCase):
    def awake(self):
        app = self.start(500)
        app.hidden = app.user_hidden = b.Sprite.hidden = False
        self.addCleanup(setattr, b.Sprite, "hidden", False)
        app.hostile.raid_in = app.hostile.algae_in = app.surprises.wait = 1e9
        app.shell.notify = lambda *a: self.said.append(a[0])
        for pet in app.game.own:
            pet.stats, pet.genome["giant"] = {s: 46 for s in contest.STATS}, [False, False]
        self.now = time.time()
        form = mock.patch.object(contest, "form", return_value=(2, 1))
        form.start()
        self.addCleanup(form.stop)
        return app

    def swim(self, app, seconds, until=lambda: False):
        for _ in range(round(seconds / .04)):
            self.now += .04
            app.ticks += 1
            app.move_items()
            app.move_effects()
            app.move_sparkles()
            app.move_fishes(self.now)
            app.invasion.tick(self.now)
            if until():
                return True
        return False

    def come(self, app, seed=1, boss=False):
        foe = {**invasion.make(app.game, self.now, random.Random(seed)), "boss": boss}
        foe["genes"]["giant"] = [boss, boss]
        app.unpainted.add(genes.art_id(foe["genes"]) if genes.art_id(foe["genes"]).startswith("painted") else g.Pet(g.BRED, "x", genome=foe["genes"]).painted)
        app.invasion.start(foe)
        return app.invasion

    def fixed(self, *results):
        """Face-offs that end like this: (won, boost)."""
        left = list(results)

        def face(game, pet, foe, now):
            if foe["faced"] >= invasion.TRIES or invasion.why_not(game, pet, now):
                return None
            won, boost = left.pop(0)
            foe["faced"] += 1
            pet.fighting = True
            nerves = [(80, 100, 1), (55, 100, 1), (55, 80, 0), (55, 60, 0)]
            nerves += [(55, 30, 0), (55, 0, 0)] if won else [(30, 60, 1), (0, 60, 1)]
            return {"won": won, "steps": nerves, "aura": {"boost": boost, "at": 2} if boost else None}
        patch = mock.patch.object(invasion, "face", face)
        patch.start()
        self.addCleanup(patch.stop)

    def test_it_waits_for_a_good_moment(self):
        app = self.awake()
        band = app.invasion
        self.assertTrue(invader.GAP[0] / 2 <= band.wait <= invader.GAP[1] / 2)
        with mock.patch.object(band, "start") as start:
            for block in (lambda: setattr(app.hostile, "crab", object()), lambda: setattr(app, "menu_open", True)):
                block()
                band.wait = 0
                self.swim_only(band)
                self.assertGreater(band.wait, 1)
                app.hostile.crab, app.menu_open = None, False
            start.assert_not_called()
            band.wait = 0
            self.swim_only(band)
            start.assert_called_once()

    def swim_only(self, band):
        band.tick(self.now)

    def test_no_crab_while_it_is_here(self):
        app = self.awake()
        self.come(app)
        app.hostile.raid_in = 0
        app.hostile.tick(self.now)
        self.assertIsNone(app.hostile.crab)

    def test_left_alone_one_steps_up_and_no_more_than_one_falls_ill(self):
        app = self.awake()
        self.fixed((False, 0), (False, 0), (False, 0))
        band = self.come(app)
        self.assertTrue(self.swim(app, 20, lambda: band.phase == "prowl"))
        self.assertFalse(self.swim(app, invader.WARNING - 2, lambda: band.fight))
        self.assertTrue(self.swim(app, 5, lambda: band.fight))
        fight = band.fight
        self.assertTrue(self.swim(app, 30, lambda: not band.fight))
        self.assertTrue(fight["pet"].ill)
        self.assertEqual(band.phase, "gloat")
        self.swim(app, 60)
        self.assertEqual(band.phase, "stay")
        band.clock = invader.STAY
        self.assertTrue(self.swim(app, 40, lambda: not band.foe))
        self.assertEqual(sum(p.ill for p in app.game.own), 1)
        self.assertTrue(350 <= app.game.coins <= 450, app.game.coins)      # it helped itself
        self.assertIsNotNone(app.game.grudge)
        self.assertEqual((band.fish, band.over(), band.under()), (None, [], []))
        self.assertGreater(band.wait, invader.GAP[0] - 120)
        self.assertEqual(self.errors, [])

    def test_you_may_send_three_and_every_one_that_loses_is_unwell(self):
        app = self.awake()
        self.fixed((False, 0), (False, 0), (False, 0))
        band = self.come(app)
        self.swim(app, 20, lambda: band.phase == "prowl")
        for n, fish in enumerate(app.fishes[:3]):
            if n == 0:                                                    # a click sends the first, instead of petting it
                fish.press(types.SimpleNamespace(x_root=int(fish.x), y_root=int(fish.y)))
                love = fish.pet.love
                fish.release(None)
                self.assertEqual(fish.pet.love, love)
            else:                                                         # later a click is only a click
                self.assertFalse(band.chosen(fish, self.now))
                self.assertTrue(band.send(fish.pet, self.now))
            self.assertIs(band.fight["pet"], fish.pet)
            self.assertFalse(band.send(app.fishes[(n + 1) % 3].pet, self.now))      # one at a time
            self.assertTrue(self.swim(app, 30, lambda: not band.fight))
            self.assertTrue(fish.pet.ill)
        self.assertFalse(band.open())
        self.assertEqual(sum(p.ill for p in app.game.own), 3)
        self.assertEqual(self.errors, [])

    def test_a_win_drives_it_away(self):
        app = self.awake()
        self.fixed((True, 0))
        band = self.come(app)
        self.swim(app, 20, lambda: band.phase == "prowl")
        pay, fish = invasion.prize(band.foe), app.fishes[1]
        band.send(fish.pet, self.now)
        self.assertEqual(len(band.bars), 2)
        self.assertTrue(self.swim(app, 30, lambda: not band.fight))
        self.assertEqual((app.game.coins, fish.pet.ill, fish.pet.defended, fish.errand), (500 + pay, False, 1, None))
        self.assertTrue(self.swim(app, 30, lambda: not band.foe))
        self.assertEqual(self.errors, [])

    def test_nothing_saves_a_loser(self):
        """Dragging, hiding the tank, food, quitting, putting it away: what was decided happens, once."""
        for escape in ("drag", "calm", "wait", "clear", "away", "sandbox"):
            app = self.awake()
            self.fixed((False, 0))
            band = self.come(app)
            self.swim(app, 20, lambda: band.phase == "prowl")
            fish = app.fishes[0]
            band.send(fish.pet, self.now)
            self.swim(app, 2)
            if escape == "drag":
                fish.press(types.SimpleNamespace(x_root=0, y_root=0))
                self.assertIsNone(fish.dragging)
            elif escape == "calm":
                fish.calm(self.now)
            elif escape == "wait":
                self.now += 3600                                  # hidden for an hour
            elif escape == "clear":
                app.bank()
                self.assertIsNone(band.foe)
            elif escape == "away":
                app.set_shown(fish.pet, False)
            else:
                app.set_sandbox(True)
            pet = fish.pet
            with mock.patch.object(invasion, "settle", wraps=invasion.settle) as settle:
                self.swim(app, 25, lambda: not band.fight)
                self.assertEqual(settle.call_count, escape not in ("clear", "sandbox"), escape)
            self.assertTrue(pet.ill, escape)
            self.assertFalse(pet.fighting)
            self.assertEqual(self.errors, [])
            self.close()

    def test_the_aura_in_the_tank(self):
        app = self.awake()
        self.fixed(*[(True, 2), (True, 3)] * 3)
        for n, (size, left) in enumerate(((1.0, True), (.5, False), (1.5, True))):
            app.set_size(size)
            band = self.come(app, boss=n == 2)
            self.swim(app, 30, lambda: band.phase == "prowl")
            fish = app.fishes[0]
            fish.sprite.move(1000 if left else 300, 400)
            band.fish.sprite.move(500 if left else 900, 400)
            self.assertTrue(band.send(fish.pet, self.now))
            self.assertEqual(band.under(), [])                            # nothing gives it away
            self.assertTrue(self.swim(app, 30, band.under))
            self.assertIn(aura.LOOKS[2 if n % 2 == 0 else 3]["caption"], self.said)
            self.swim(app, 1.6)
            flames, = band.under()
            w, h = band.flames.size
            self.assertEqual(fish.facing, -1 if left else 1)
            fish_left, fires_left = fish.x - w / 2, flames.x - flames.size[0] / 2
            room = aura.LEFT if not left else flames.size[0] - w - aura.LEFT
            self.assertAlmostEqual(fish_left - fires_left, room, delta=2)
            self.assertAlmostEqual((fish.y - h / 2) - (flames.y - flames.size[1] / 2), aura.TOP, delta=2)
            order = app.windows()
            self.assertLess(order.index(flames.win), order.index(fish.sprite.win))
            self.assertTrue(self.swim(app, 40, lambda: not band.foe))
            self.assertEqual(band.under(), [])
        self.assertEqual(self.errors, [])

    def test_flames_never_outlive_their_fish_nor_a_drag(self):
        for change in ("away", "size", "drag"):
            app = self.awake()
            self.fixed((True, 2))
            band = self.come(app)
            self.swim(app, 30, lambda: band.phase == "prowl")
            fish = app.fishes[0]
            band.send(fish.pet, self.now)
            self.assertTrue(self.swim(app, 30, band.under))
            self.swim(app, 1)
            if change == "away":
                app.set_shown(fish.pet, False)
            elif change == "size":
                app.set_size(1.25)
            else:
                self.assertTrue(self.swim(app, 30, lambda: not band.fight))
                fish.press(types.SimpleNamespace(x_root=int(fish.x), y_root=int(fish.y)))
                self.swim(app, invader.GLOW + 1)
                self.assertTrue(band.under())
                fish.drag(types.SimpleNamespace(x_root=int(fish.x) + 5, y_root=int(fish.y)))
                fish.release(None)
            self.swim(app, .2)
            self.assertEqual(band.under(), [], change)
            self.swim(app, 30, lambda: not band.foe)
            self.assertEqual((app.game.coins > 500, self.errors), (True, []))
            self.close()

    def test_the_flames_have_hard_edges(self):
        from PIL import Image
        import numpy as np
        fish = Image.new("RGBA", (90, 60), (0, 0, 0, 0))
        fish.paste((200, 30, 30, 255), (20, 20, 70, 40))
        for boost, look in aura.LOOKS.items():
            self.assertEqual(set(np.unique(np.asarray(aura.flames(fish, 3, look, hard=True))[..., 3])), {0, 255})
            self.assertGreater(len(np.unique(np.asarray(aura.flames(fish, 3, look))[..., 3])), 5)

    def test_without_pillow_it_still_fights(self):
        app = self.awake()
        self.fixed((True, 3))
        band = self.come(app)
        self.swim(app, 20, lambda: band.phase == "prowl")
        with mock.patch.object(aura, "Aura", side_effect=ImportError):
            band.send(app.fishes[0].pet, self.now)
        self.assertTrue(self.swim(app, 30, lambda: not band.foe))
        self.assertIn(aura.LOOKS[3]["caption"], self.said)
        self.assertEqual(self.errors, [])

    def test_it_steals_only_plain_pellets(self):
        app = self.awake()
        band = self.come(app)
        self.swim(app, 20, lambda: band.phase == "prowl")
        band.go("stay")
        band.snatch_at, band.scare_at = 0, 1e9
        for pet in app.game.own:
            pet.hunger = 0.0
        app.spawn_pellet(band.fish.x, band.fish.y, "daphnia")
        app.spawn_pellet(band.fish.x, band.fish.y, g.PELLET, app.fishes[0].pet)
        self.assertIsNone(band.prey())
        for p in app.pellets[:]:
            app.take_pellet(p)
        app.spawn_pellet(band.fish.x + 60, band.fish.y, g.PELLET)
        prey = app.pellets[-1]
        self.assertIs(band.prey(), prey)
        self.assertTrue(self.swim(app, 10, lambda: prey not in app.pellets))
        self.assertIn("Mine!", self.said)
        self.assertIsNone(band.prey())                                    # it leaves the next ones for a while

    def test_the_menus_and_the_switch(self):
        app = self.awake()
        band = self.come(app)
        self.swim(app, 20, lambda: band.phase == "prowl")
        app.game.own[1].ill = True
        shown = []

        def pop(m):
            shown.append([(m.entrycget(i, "label"), m.entrycget(i, "state")) for i in range(m.index("end") + 1) if m.type(i) == "command"])
        with mock.patch.object(app, "pop", pop):
            band.fish.press(None)
            app.menu(app.fishes[0])
        sends = [row for row in shown[0] if row[0].startswith("Send")]
        self.assertEqual([state for _, state in sends], ["normal", "normal", "disabled"])
        self.assertIn("unwell", sends[-1][0])
        self.assertTrue(any(label.startswith(f"Send against {band.foe['name']}") for label, _ in shown[1]))
        app.show_game_menu("tank")
        app.invader_choice.set(False)
        app.set_invaders()
        self.assertEqual((app.game.invaders, band.foe, band.fish), (False, None, None))
        self.assertEqual(self.errors, [])

    def test_photo_film_and_a_smaller_screen(self):
        app = self.awake()
        band = self.come(app)
        self.swim(app, 20, lambda: band.phase == "prowl")
        self.fixed((True, 2))
        band.send(app.fishes[0].pet, self.now)
        self.swim(app, 3)
        app.studio.numbers, app.studio.pictures, app.studio.cast = {}, [], {}
        keys = len(app.studio.look())
        self.assertGreaterEqual(keys, len(app.fishes) + 3)                # the invader and two bars
        with mock.patch.object(b.win, "work_area", return_value=(0, 0, 900, 600)):
            app.fit_screen()
        self.assertTrue(self.swim(app, 60, lambda: not band.fight))
        self.assertLessEqual(app.fishes[0].x, 900)
        self.assertEqual(self.errors, [])


if __name__ == "__main__":
    unittest.main()
