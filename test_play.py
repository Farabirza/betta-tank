"""Gold hearts, petting, the decorations fish play on, food only found, and the letter you crumple."""
import json
import math
import os
import tempfile
import time
import tkinter as tk
import types
import unittest
from unittest import mock

import contest
import game as g
import petting
import test_app as T
from test_app import AppCase, b


def adult(now=1000):
    game = g.Game(now)
    pet = game.own[0]
    pet.xp, pet.hunger, pet.nature = 60, 0.0, "Zippy"
    return game, pet


def reload(game):
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "save.json")
        game.save(path)
        return g.Game.load(path, game.last)


class Rules(unittest.TestCase):
    def test_hearts_turn_gold_one_by_one(self):
        pet = adult()[1]
        seen = []
        for pet.love in range(g.LOVE_MAX + 1):
            seen.append(pet.hearts)
        self.assertEqual((seen, sorted(set(seen))), (sorted(seen), list(range(11))))
        self.assertEqual((seen.index(5), seen.index(6), seen.index(10)), (100, 140, 300))      # an old save's full hearts stay full

    def test_gold_hearts_bring_presents_sooner_and_two_at_last(self):
        def presents(love):
            game, pet = adult()
            pet.love, out = love, []
            for t in range(g.GIFT_EVERY // 10):
                pet.hunger = 0.0
                got = sum(e == ("gift", pet) for e in game.tick(game.last + 10))
                if got:
                    return t * 10, got
            return out
        plain, one, best = presents(100), presents(140), presents(300)
        self.assertEqual((plain[1], one[1], best[1]), (1, 1, 2))
        self.assertAlmostEqual(plain[0] / one[0], 1.1, delta=.02)
        self.assertAlmostEqual(plain[0] / best[0], 1.5, delta=.02)

    def test_a_decoration_works_from_the_cupboard_unless_switched_off(self):
        game, _ = adult()
        self.assertEqual(game.boon("love"), 1)
        game.owned.add("redplant")
        self.assertEqual(game.boon("love"), 2)
        game.show_decor("redplant", False)
        self.assertEqual((game.boon("love"), game.decor_out), (2, []))
        game.set_decor_effect("redplant", False)
        self.assertEqual((game.boon("love"), reload(game).boon("love")), (1, 1))
        game.show_decor("redplant", True)
        self.assertEqual(game.boon("love"), 1)                       # off is off, also in the tank
        game.set_decor_effect("redplant", True)
        self.assertEqual(reload(game).boon("love"), 2)

    def test_play_teaches_now_and_then_and_five_points_a_day_at_most(self):
        game, pet = adult()
        pet.stats = dict.fromkeys(contest.STATS, 20)
        self.assertIsNone(game.works_out(pet, "hoop", 1000))         # not yours
        game.owned |= set(g.GYM)
        game.show_decor("hoop", False)
        with mock.patch.object(game.rng, "random", lambda: 0):
            self.assertIsNone(game.works_out(pet, "hoop", 1000))     # it has to be in the tank
            game.show_decor("hoop", True)
            for kind, (stat, _) in g.GYM.items():
                self.assertIn(game.works_out(pet, kind, 1000), (stat,) if stat else contest.STATS)
            self.assertIsNone(game.works_out(pet, "hoop", 1000))
            self.assertEqual(sum(pet.stats.values()), 80 + g.GYM_DAY)
            back = reload(game)
            back.rng.random = lambda: 0
            self.assertIsNone(back.works_out(back.own[0], "hoop", 1000))         # also after a restart
            self.assertEqual(game.works_out(pet, "hoop", 1000 + 86400), "agility")
        pet.played = "", 0
        with mock.patch.object(game.rng, "random", lambda: .9):
            self.assertIsNone(game.works_out(pet, "hoop", 1000))     # it does not always pay
        with mock.patch.object(game.rng, "random", lambda: 0):
            pet.stats["agility"] = contest.STAT_CAP
            self.assertIsNone(game.works_out(pet, "hoop", 1000))
            for change in ({"xp": 0}, {"ill": True}, {"days": 9999}):
                game, pet = adult()
                game.owned.add("wheel")
                vars(pet).update(change)
                self.assertIsNone(game.works_out(pet, "wheel", 1000), change)

    def test_every_food_has_a_limit_or_is_only_found(self):
        game, _ = adult()
        game.coins = 10 ** 6
        for kind in g.TREATS:
            bought = sum(game.buy_food(kind) for _ in range(9))
            self.assertEqual(bought, 0 if kind in g.FOUND else g.TREAT_LIMIT[kind], kind)
        self.assertTrue(all(0 < sum(game.buy_snack(k) for _ in range(9)) < 9 for k in g.SNACKS))
        self.assertEqual(set(g.TREAT_LIMIT) | set(g.FOUND), set(g.TREATS))
        self.assertEqual({game.packs_left(k) for k in reload(game).packs}, {0})
        self.assertEqual([g.FINDS.count(k) for k in g.FOUND], [2] * len(g.FOUND))

    def test_daphnia_and_larvae(self):
        game, pet = adult()
        usual = game.hunger_pace(pet)
        pet.xp = 0
        game.eat(pet, "daphnia")
        self.assertEqual(game.hunger_pace(pet), usual * g.FLEA_HUNGER)
        pet.xp = 60
        game.eat(pet, "mosquito")
        self.assertEqual((pet.buffs["mosquito"], pet.buffs["daphnia"]), (3600, g.BUFF_TIME))
        game.eat(pet, "mosquito")
        self.assertEqual(reload(game).own[0].boosts(), "Daphnia 10:00, Mosquito larvae 2:00:00")

    def test_a_reward_for_the_old_quest_is_still_yours(self):
        game, _ = adult()
        game.refresh_quests(1000)
        game.unpaid = [{"of": "quest", "kind": "bubbles", "day": game.quests_day, "coins": 240}]
        game.quests[0] = {"kind": "bubbles", "have": 3}
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            back = g.Game.load(path, 1000)
        self.assertEqual((back.unpaid, back.reward_name(back.unpaid[0])), (game.unpaid, "Pop 15 bubbles"))
        back.refresh_quests(1000)
        self.assertEqual((len(back.quests), "bubbles" in [q["kind"] for q in back.quests]), (3, False))
        self.assertEqual(back.claim(back.unpaid), 240)

    def test_damaged_new_fields(self):
        game, _ = adult()
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
            data["decor_off"] = ["castle", 5, "x", "hoop"]
            for bad in (5, [], ["x"], ["d", "3"], None, ["d", -4]):
                data["fish"][0]["played"] = bad
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(data, f)
                back = g.Game.load(path, 1000)
                self.assertIsNone(back.rescued)
                self.assertEqual((back.decor_off, len(back.own), back.own[0].played[1]), ({"castle"}, 2, 0), bad)

    def test_petting_depends_on_hearts_and_mood(self):
        calm = [petting.answer(h, 1) for h in (0, 2, 4, 6, 10)]
        self.assertEqual(calm, ["dart", "nod", "nuzzle", "loop", "dance"])
        self.assertEqual([petting.answer(h, petting.GLOOMY) for h in (0, 5, 8)], ["sulk", "sulk", "nuzzle"])
        self.assertEqual((petting.answer(0, 1, feisty=True), petting.answer(10, 3, hungry=True)), ("bluff", "beg"))
        self.assertEqual([petting.answer(h, petting.FIRED) for h in (5, 7)], ["loop", "dance"])
        self.assertEqual(list(petting.FRIENDLY), sorted(petting.FRIENDLY))


class Tank(AppCase):
    def awake(self, hearts=0, coins=500):
        app = self.start(coins)
        self.now, app.hidden = 1000.0, False
        app.surprises.next_in = app.hostile.raid_in = app.hostile.algae_in = app.invasion.next_in = 1e9
        for fish in app.fishes[1:]:
            fish.pet.shown = False
        app.sync_fish()
        fish = app.fishes[0]
        fish.pet.xp, fish.pet.hunger, fish.pet.nature, fish.pet.love = 60, 0.0, "Zippy", hearts * 20 if hearts < 6 else 100 + 40 * (hearts - 5)
        fish.refresh()
        fish.mode = "idle"
        fish.sprite.move((app.left + app.right) / 2, (app.top + app.bottom) / 2)
        return app, fish

    def swim(self, app, seconds, until=lambda: False):
        for _ in range(int(seconds / .04)):
            self.now += .04
            app.ticks += 1
            app.move_items()
            app.move_fishes(self.now)
            app.move_sparkles()
            if until():
                return True
        return False

    def test_every_answer_plays_out_near_you_and_ends(self):
        for name, (limit, _) in petting.ANSWERS.items():
            app, fish = self.awake()
            at = int(fish.x) + 90, int(fish.y)
            app.root.winfo_pointerxy = lambda: at
            with mock.patch.object(app, "moment") as moment:
                petting.perform(fish, name, self.now)
                spots = []
                self.assertTrue(self.swim(app, limit + .2, lambda: spots.append((fish.x, fish.y)) or not fish.errand), name)
                shown = [c.args[0] for c in moment.call_args_list]
            far = max(math.dist(s, spots[0]) for s in spots)
            self.assertGreater(far, {"dart": 200, "bluff": -1, "beg": 5, "nod": 5}.get(name, 12), name)          # that one stands its ground
            self.assertEqual({"nuzzle": "heart", "loop": "heart", "dance": "heart"}.get(name), shown[-1] if shown else None, name)
            if name == "dance":                                       # really round it
                turned = [math.atan2(y - at[1], x - at[0]) for x, y in spots]
                self.assertEqual({(x > 0, y > 0) for x, y in ((math.cos(t), math.sin(t)) for t in turned)}, {(i, j) for i in (True, False) for j in (True, False)})
            self.assertEqual(self.errors, [], name)
            self.close()

    def test_a_click_pets_it_and_it_keeps_the_peace(self):
        app, fish = self.awake(hearts=5)
        with mock.patch.object(contest, "form", lambda *_: (2, 1)):
            fish.press(types.SimpleNamespace(x_root=int(fish.x), y_root=int(fish.y)))
            fish.release(None)
        self.assertEqual(fish.errand[0], "petted")
        self.assertGreater(fish.flare_ready, time.time() + petting.PEACE - 5)
        fish.pet.ill = True
        fish.calm(self.now)
        self.assertIsNone(petting.react(fish, self.now))

    def test_fond_fish_say_hello_where_strangers_flare(self):
        for hearts, hello in ((0, 0), (10, 40)):
            app, fish = self.awake(hearts)
            count = 0
            with mock.patch.object(contest, "form", lambda *_: (2, 1)):
                for _ in range(40):
                    count += petting.greets(fish, self.now)
            self.assertEqual(count, hello)
            self.close()

    def test_fish_play_on_every_one_and_may_gain(self):
        for kind in g.GYM:
            app, fish = self.awake()
            app.game.owned.add(kind)
            app.game.decor[kind] = (app.left + app.right) // 2
            app.sync_shop()
            app.game.rng.random = lambda: 0
            before = sum(fish.pet.stats.values())
            sprite, start = app.decor[kind], time.perf_counter()
            with mock.patch.object(app, "decor_seen", lambda: dict(app.decor)):
                self.assertTrue(b.decor.visit(fish, self.now, kind), kind)
                seen, near = set(), []
                self.assertTrue(self.swim(app, 90, lambda: seen.add(fish.mode) or near.append(abs(fish.x - sprite.x)) or not fish.errand), kind)
            self.assertEqual(sum(fish.pet.stats.values()), before + 1, kind)
            self.assertTrue(any(s.startswith("+1 ") for s in self.said), kind)
            self.assertLess(min(near), sprite.size[0] / 2 + fish.half[0], kind)
            self.assertEqual("flare" in seen, kind == "mirror")
            self.assertEqual(self.errors, [], kind)
            self.close()

    def test_moving_it_away_ends_the_game_without_a_point(self):
        app, fish = self.awake()
        app.game.owned.add("wheel")
        app.sync_shop()
        with mock.patch.object(app, "decor_seen", lambda: dict(app.decor)), mock.patch.object(app, "played") as played:
            b.decor.visit(fish, self.now, "wheel")
            self.swim(app, 1)
            app.show_decor("wheel", False)
            self.swim(app, 1)
        self.assertFalse(played.called or fish.errand and fish.errand[0] == "visit")

    def test_wiping_algae_by_hand_gives_a_wafer(self):
        app, _ = self.awake()
        app.game.owned.add("harvest")
        app.hostile.grow_algae()
        app.hostile.grow_algae()
        app.game.owned.remove("harvest")
        app.hostile.wipe(app.hostile.algae[0])                       # nobody can make a wafer of it yet
        self.assertEqual(app.game.snacks, {})
        app.game.owned.add("harvest")
        app.hostile.wipe(app.hostile.algae[0], types.SimpleNamespace(x_root=1, y_root=1))
        self.assertEqual((app.game.snacks, app.hostile.algae), ({"wafer": 1}, []))

    def test_the_shop_has_no_found_food_and_a_switch_for_each_effect(self):
        app, _ = self.awake()
        app.game.owned |= {"castle", "hoop"}
        app.sync_shop()
        app.show_game_menu("shop")
        menu = app.game_menu
        menu.pick_tab("food")
        words = []
        for menu.spread in range(menu.spreads):
            menu.refresh(force=True)
            words += T.texts(menu.view)
        self.assertFalse([w for w in words if "larvae" in w.lower() or "spirulina" in w.lower()])
        menu.pick_tab("decor")
        buttons = []

        def look(w):
            for child in w.winfo_children():
                if "text" in child.keys() and str(child.cget("text")).startswith("Effect"):
                    buttons.append(child)
                look(child)
        look(menu.view)
        self.assertEqual([x["text"] for x in buttons], ["Effect off"])          # the hoop has none to switch
        buttons[0].invoke()
        self.assertEqual(app.game.boon("rest"), 1)
        self.assertEqual(self.errors, [])

    def test_the_letter_is_crumpled_and_falls_to_the_floor(self):
        app, _ = self.awake()
        app.show_letter("tip_rest")
        sheet = app.letter
        sheet.close()
        sheet.close()                                                # twice is once
        start, shown, low = time.perf_counter(), set(), 0
        while sheet.alive() and time.perf_counter() - start < 6:
            app.root.update()
            if sheet.alive():
                shown.add(sheet.shown)
                low = max(low, sheet.at[1])
            time.sleep(.005)
        self.assertFalse(sheet.alive())
        self.assertGreater(len(shown), 6)
        self.assertAlmostEqual(low + b.parchment.HIGH / 2 + sheet.half, app.bottom, delta=1)
        self.assertEqual(self.errors, [])


if __name__ == "__main__":
    unittest.main()
