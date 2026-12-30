"""What food costs, the limits on decorations, the ones a win unlocks, and the collectors that algae makes faster."""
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
    def test_a_pellet_costs_what_you_can_afford(self):
        for coins, paid in ((100, g.PELLET_PRICE), (3, 3), (0, 0)):
            game, _ = keeper(coins)
            self.assertEqual((game.pay_pellet(), game.coins), (paid, coins - paid))
            game.return_food(g.PELLET, paid)
            self.assertEqual(game.coins, coins)
        game.coins = 50
        game.set_sandbox(True)
        self.assertEqual((game.pay_pellet(), game.coins), (0, 50))

    def test_the_auto_feeder_pays_unless_fish_earn_nothing(self):
        for step, away, paid in ((1, False, g.PELLET_PRICE), (1, True, 0), (g.GAP + 1, False, 0)):
            game, pet = keeper(hunger=g.AUTO_FEED)
            game.owned.add("autofeeder")
            game.tick(step, away=away)
            self.assertLess(pet.hunger, g.AUTO_FEED)
            self.assertEqual(game.coins, 1000 - paid, (step, away))

    def test_slower_hunger_saves_coins(self):
        left = []
        for owned in ((), ("grass",)):
            game, _ = keeper()
            game.owned |= {"autofeeder", *owned}
            for t in range(30, 10 * 3600, 30):
                game.tick(t)
            left.append(game.coins)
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
    def test_dropped_pellets_are_paid_for_and_uneaten_ones_paid_back(self):
        app = self.start(100)
        app.drop(500, 300)
        self.assertEqual(app.game.coins, 100 - g.PELLET_PRICE)
        for _ in range(3000):
            app.ticks += 1
            app.move_items()
        self.assertEqual((app.pellets, app.game.coins), ([], 100))
        app.drop(500, 300)
        app.clear_food()
        self.assertEqual(app.game.coins, 100)
        app.drop(500, 300)
        app.fishes[0].pet.hunger = g.HUNGRY
        app.fishes[0].eat(app.pellets[0], time.time())
        self.assertEqual(app.game.coins, 100 - g.PELLET_PRICE)
        app.game.food, app.game.feed = {"daphnia": 2}, "daphnia"
        app.drop(500, 300)                                                     # its pack was paid for
        app.game.coins = 2
        app.auto_drop(app.fishes[0])
        self.assertEqual((app.game.coins, [p.paid for p in app.pellets]), (0, [0, 2]))
        self.assertEqual(self.errors, [])

    def test_you_are_told_what_food_costs_and_what_waits(self):
        app = self.start(9999)
        app.hidden = app.user_hidden = False
        for sandbox, feed, told in ((False, g.PELLET, True), (False, "daphnia", False), (True, g.PELLET, False)):
            app.game.food, app.game.feed = {"daphnia": 2}, feed
            app.set_sandbox(sandbox)
            app.toggle_feeder()
            line = next(s for s in reversed(self.said) if "Feeder on" in s)
            self.assertEqual("coins" in line, told, (sandbox, feed))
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

    def test_a_collector_that_eats_algae_is_faster_for_a_while(self):
        app = self.start(0)
        app.game.owned = {"snail", "hermit"}
        app.sync_shop()
        snail, other = app.helpers["snail"], app.helpers["hermit"]
        app.hostile.grow_algae()
        patch = app.hostile.algae[0]
        snail.move(patch.x, app.floor(snail))
        while app.hostile.algae:
            app.hostile.graze(snail)

        def pace(helper):
            helper.move(app.left + 100, app.floor(helper))
            app.ticks += 3 - app.ticks % 3
            with mock.patch.object(b.random, "random", lambda: 1):
                helper.goal = app.left + 400
                app.move_helper(helper)
            return helper.x - app.left - 100
        self.assertAlmostEqual(pace(snail), b.HELPER_PACE["snail"] * b.ALGAE_BOOST)
        self.assertAlmostEqual(pace(other), b.HELPER_PACE["hermit"])
        app.ticks += b.BOOST_TICKS
        self.assertAlmostEqual(pace(snail), b.HELPER_PACE["snail"])
        app.hostile.grow_algae()
        app.hostile.wipe(app.hostile.algae[0], mock.Mock())                    # one you wipe off feeds nobody
        self.assertAlmostEqual(pace(snail), b.HELPER_PACE["snail"])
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
