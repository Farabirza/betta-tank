"""What food costs, the limits on decorations, the ones a win unlocks, and the what the collectors can learn."""
import time
import unittest
from unittest import mock

import test_app as T                                  # first: it sets where the save goes
import betta_tank as b
import game as g
import legacy
from test_play import reload

EFFECTS = list(g.DECOR_EFFECTS)


def keeper(coins=1000, **pet):
    game = g.Game(0)
    game.own[:] = [g.Pet("veiltail", "Dad", **{"xp": 60, "hunger": 0, "nature": "Feisty", "sex": "male", **pet})]
    game.coins = coins
    return game, game.own[0]


class FoodRules(unittest.TestCase):
    def test_pellets_come_out_of_stock_and_are_bought_by_the_pack(self):
        game, _ = keeper(500)
        self.assertEqual(game.pellets, g.PELLET_PACK)
        game.pellets = 1
        self.assertEqual((game.use_pellet(), game.pellets, game.ran_out, game.use_pellet()), (True, 0, True, False))
        game.return_food(g.PELLET, 1)
        self.assertEqual((game.pellets, game.coins), (1, 500))
        self.assertTrue(game.buy_pellets() and game.buy_pellets())             # no limit a day
        self.assertEqual((game.pellets, game.coins), (1 + 2 * g.PELLET_PACK, 500 - 2 * g.PELLET_PRICE))
        game.owned.add("premium")                                              # a better stage, the same price
        self.assertTrue(game.coins < g.PELLET_PRICE and not game.buy_pellets())
        self.assertEqual(reload(game).pellets, game.pellets)

    def test_the_auto_feeder_uses_your_pellets_unless_fish_earn_nothing(self):
        for step, away, used in ((1, False, 1), (1, True, 0)):
            game, pet = keeper(hunger=g.AUTO_FEED)
            game.owned.add("autofeeder")
            game.tick(step, away=away)
            self.assertLess(pet.hunger, g.AUTO_FEED)
            self.assertEqual(game.pellets, g.PELLET_PACK - used, (step, away))
        game, pet = keeper(hunger=g.AUTO_FEED)
        game.owned.add("autofeeder")
        game.pellets = 0
        game.tick(1)
        self.assertEqual(pet.hunger, g.AUTO_FEED + 1)

    def test_slower_hunger_saves_pellets(self):
        left = []
        for owned in ((), ("grass",)):
            game, _ = keeper()
            game.owned |= {"autofeeder", *owned}
            for t in range(30, 10 * 3600, 30):
                game.tick(t)
            left.append(game.pellets)
        self.assertGreater(left[1], left[0])


class DecorRules(unittest.TestCase):
    def test_the_tank_and_the_effects_are_limited(self):
        game, _ = keeper()
        game.owned |= set(EFFECTS)
        self.assertTrue(game.trim_decor())
        self.assertEqual((len(game.decor_out), len(game.decor_working)), (g.MAX_DECOR, g.MAX_DECOR_EFFECTS))
        self.assertFalse(game.trim_decor())
        away, idle = next(k for k in EFFECTS if k in game.decor_hidden), next(k for k in EFFECTS if k in game.decor_off)
        self.assertEqual((game.show_decor(away, True), game.set_decor_effect(idle, True)), (False, False))
        self.assertTrue(game.show_decor(game.decor_out[0], True))              # it is there already
        self.assertTrue(game.set_decor_effect(game.decor_working[0], True))
        game.show_decor(game.decor_out[0], False)
        game.set_decor_effect(game.decor_working[0], False)
        self.assertEqual((game.show_decor(away, True), game.set_decor_effect(idle, True)), (True, True))
        self.assertIn(away, game.decor_out)
        self.assertIn(idle, game.decor_working)

    def test_an_older_save_over_the_limits_loses_nothing(self):
        game, _ = keeper()
        game.owned |= set(g.DECOR)
        back = reload(game)
        self.assertEqual((back.trimmed, back.owned, len(back.decor_out), len(back.decor_working)),
                         (True, set(g.DECOR), g.MAX_DECOR, g.MAX_DECOR_EFFECTS))
        again = reload(back)
        self.assertEqual((again.trimmed, again.decor_out, again.decor_working), (False, back.decor_out, back.decor_working))

    def test_what_you_buy_or_are_given_waits_when_it_is_full(self):
        game, _ = keeper(9999)
        for kind in EFFECTS[-g.MAX_DECOR - 3:-3]:                              # so the new one comes before them in the list
            game.owned.add(kind)
        game.trim_decor()
        out, works = game.decor_out, game.decor_working
        self.assertTrue(game.buy("grass"))
        with mock.patch.object(legacy, "reached", lambda _: 2):
            self.assertEqual(legacy.promote(game)["decor"], ["stonelamp"])
        self.assertLessEqual({"grass", "stonelamp"}, game.owned)
        self.assertEqual((game.decor_out, game.decor_working), (out, works))

    def test_some_are_only_for_sale_after_a_win(self):
        self.assertEqual(set(g.TROPHY_DECOR) - set(g.DECOR), set())
        for kind, goal in g.TROPHY_DECOR.items():
            game, pet = keeper(9999)
            self.assertTrue(game.decor_lock(kind))
            self.assertFalse(game.buy(kind))
            self.assertEqual(game.coins, 9999)
            if goal.startswith("shows"):
                game.tally["shows"] = 1
            else:
                won = pet.trophies if goal.startswith("cup") else pet.race_trophies
                won[f"{goal[-1]}:2"] = 1                                       # second is no win
                self.assertTrue(game.decor_lock(kind))
                won[f"{goal[-1]}:1"] = 1
            self.assertIsNone(game.decor_lock(kind))
            legacy.new_stars(game)
            game.new_fish("plakat")
            self.assertTrue(game.sell(pet))                                    # the win stays yours
            self.assertTrue(reload(game).buy(kind), kind)

    def test_one_you_own_is_never_locked(self):
        game, _ = keeper()
        game.owned.add("hoop")
        self.assertEqual((game.decor_lock("hoop"), reload(game).decor_out), (None, ["hoop"]))


class InTheTank(T.AppCase):
    def test_dropped_pellets_leave_the_stock_and_uneaten_ones_go_back(self):
        app = self.start(100)
        app.drop(500, 300)
        self.assertEqual((app.game.pellets, app.game.coins), (g.PELLET_PACK - 1, 100))
        for _ in range(3000):
            app.ticks += 1
            app.move_items()
        self.assertEqual((app.pellets, app.game.pellets), ([], g.PELLET_PACK))
        app.game.pellets = 1
        app.drop(500, 300)
        app.rules(time.time())
        self.assertIn("last pellet", self.said[-1])
        app.drop(500, 300)                                                     # nothing left to drop
        self.assertEqual(len(app.pellets), 1)
        self.assertIn("No pellets left", self.said[-1])
        self.assertEqual(self.errors, [])

    def test_you_are_told_how_much_food_is_left_and_what_waits(self):
        app = self.start(9999)
        app.hidden = app.user_hidden = False
        for sandbox, feed, told in ((False, g.PELLET, True), (False, "daphnia", False), (True, g.PELLET, False)):
            app.game.food, app.game.feed = {"daphnia": 2}, feed
            app.set_sandbox(sandbox)
            app.toggle_feeder()
            line = next(s for s in reversed(self.said) if "Feeder on" in s)
            self.assertEqual("pellets left" in line, told, (sandbox, feed))
            app.stop_feeding()
        app.set_sandbox(False)
        app.game.owned |= set(EFFECTS) - {"grass", "stonelamp"}
        app.game.trim_decor()
        app.buy("grass")
        self.assertIn("Green plant: put away and effect off", self.said[-1])
        with mock.patch.object(legacy, "reached", lambda _: 2):
            result = legacy.promote(app.game)
        window = b.farewell.Ceremony(app, result)
        window.finish()
        words = [window.canvas.itemcget(i, "text") for i in window.canvas.find_all() if window.canvas.type(i) == "text"]
        self.assertTrue([w for w in words if "Stone lantern: put away and effect off" in w], words)
        window.win.destroy()
        self.assertEqual(self.errors, [])

    def test_algae_is_only_harvested_with_the_upgrade(self):
        app = self.start(0)
        app.game.owned = {"snail"}
        app.sync_shop()
        snail = app.helpers["snail"]
        app.hostile.grow_algae()
        patch = app.hostile.algae[0]
        snail.move(patch.x, app.floor(snail))
        for _ in range(200):
            app.hostile.graze(snail)
        self.assertEqual(app.hostile.algae, [patch])
        app.hostile.wipe(patch, mock.Mock(x_root=0, y_root=0))                 # by hand: clean, but no wafer
        self.assertEqual((app.hostile.algae, app.game.snacks), ([], {}))
        app.game.owned.add("harvest")
        app.hostile.grow_algae()
        patch = app.hostile.algae[0]
        snail.move(patch.x, app.floor(snail))
        for _ in range(200):
            app.hostile.graze(snail)
        self.assertEqual((app.hostile.algae, app.game.snacks), ([], {"wafer": 1}))
        self.assertEqual(self.errors, [])

    def test_only_one_collector_is_out_and_only_a_taught_one_guards(self):
        app = self.start(9999)
        self.assertEqual(app.game.needs("guard"), "snail")
        for kind in ("snail", "hermit"):
            app.buy(kind)
        self.assertEqual(list(app.helpers), ["hermit"])
        app.show_helper("snail", True)
        self.assertEqual(list(app.helpers), ["snail"])
        self.assertEqual(app.hostile.guards(), [])
        app.buy("guard")
        self.assertEqual(app.hostile.guards(), [app.helpers["snail"]])
        app.game.helpers_hidden.clear()                                        # an older save had all of them out
        self.assertEqual(reload(app.game).helpers, ["hermit"])
        self.assertEqual(self.errors, [])

    def test_a_grabbed_snail_hides_for_a_while_and_the_prawn_swims(self):
        app = self.start(0)
        app.game.owned = {"snail"}
        app.sync_shop()
        snail = app.helpers["snail"]
        app.grab_helper(mock.Mock(x_root=snail.x, y_root=snail.y), snail)
        app.drop_helper(snail)
        self.assertGreater(snail.shell_until, app.ticks)
        where = snail.x
        snail.goal = where + 100
        app.move_helper(snail)
        self.assertEqual(snail.x, where)
        app.ticks = snail.shell_until
        snail.goal = snail.x
        with mock.patch.object(b.random, "random", lambda: 1):                 # it has nothing to do
            app.move_helper(snail)
        self.assertEqual((snail.shell_until, snail.y), (0, app.helper_floor(snail)))
        app.game.owned = {"prawn"}
        app.sync_shop()
        prawn = app.helpers["prawn"]
        self.assertEqual(app.helper_floor(prawn), app.floor(prawn) - b.SWIM_HIGH)
        self.assertEqual(self.errors, [])

    def test_the_shop_shows_locks_and_limits(self):
        app = self.start(9999)
        app.game.owned |= set(EFFECTS)
        app.game.trim_decor()
        app.sync_shop()
        app.show_game_menu("shop")
        menu = app.game_menu
        menu.pick_tab("decor")

        def found():
            out = {}
            for menu.spread in range(menu.spreads):
                menu.refresh(force=True)
                for x in T.buttons(menu.view):
                    out.setdefault(x["text"], set()).add(str(x["state"]))
            return out
        seen = found()
        self.assertEqual((seen["Put away"], seen["Put back"], seen["Effect off"], seen["Effect on"]),
                         ({"normal"}, {"disabled"}, {"normal"}, {"disabled"}))
        self.assertEqual(seen["Locked  -  1400 coins"], {"disabled"})
        before = menu.state()
        app.game.own[0].trophies["0:1"] = 1
        self.assertNotEqual(menu.state(), before)                              # so the page is drawn again
        self.assertNotIn("Locked  -  1400 coins", found())
        app.bubble_until = 0
        app.count_stars(time.time())
        self.assertIn("New in the shop: Water wheel", self.said[-1])
        app.show_decor(next(iter(app.game.decor_hidden)), True)
        self.assertIn("The tank holds", self.said[-1])
        self.assertEqual((len(app.decor), self.errors), (g.MAX_DECOR, []))


if __name__ == "__main__":
    unittest.main()
