"""Run:  python -m unittest test_game"""
import json
import os
import tempfile
import unittest

import game as g
import genes


def run(game, seconds, step=30):
    events = []
    end = game.last + seconds
    while game.last < end:
        events += game.tick(min(end, game.last + step))
    return events


def names(events):
    return [name for name, _ in events]


def solo(hunger=0, xp=0):
    game = g.Game(0)
    game.tank[0].hunger, game.tank[0].xp = hunger, xp
    return game, game.tank[0]


class Rules(unittest.TestCase):
    def test_hunger_thresholds_and_single_notice(self):
        game, pet = solo()
        run(game, g.PECKISH - 1)
        self.assertEqual(pet.mood, "Full")
        run(game, 1)
        self.assertEqual(pet.mood, "Peckish")
        events = names(run(game, g.SICK - g.PECKISH))
        self.assertEqual((events.count("hungry"), events.count("sick"), pet.mood), (1, 1, "Sick"))

    def test_babies_drop_no_coins(self):
        game, _ = solo()
        self.assertEqual(run(game, 600), [])

    def test_coins_only_while_well_fed(self):
        game, _ = solo(xp=15)
        events = names(run(game, g.PECKISH + 600))
        self.assertEqual(sum(e in g.COIN_VALUE for e in events), (g.PECKISH - 1) // g.COIN_EVERY)

    def drops(self, xp, earned=0, times=4000):
        game, pet = solo(xp=xp)
        game.rng.seed(1)
        pet.earned = earned
        return pet, [game.drop(pet) for _ in range(times)]

    def test_juveniles_drop_bronze_and_adults_silver(self):
        for xp, metal in ((15, "bronze"), (50, "silver")):
            pet, got = self.drops(xp, times=200)
            self.assertEqual(set(got) - {"gold"}, {metal})
            self.assertEqual(pet.earned, sum(g.COIN_VALUE[c] for c in got))
        self.assertEqual(g.COIN_VALUE["silver"], 2 * g.COIN_VALUE["bronze"])

    def test_gold_is_rare(self):
        _, got = self.drops(15)
        self.assertTrue(0.04 < got.count("gold") / len(got) < 0.09)

    def test_diamonds_need_a_seasoned_adult(self):
        self.assertNotIn("diamond", self.drops(50, times=300)[1])        # under 1000 produced
        self.assertNotIn("diamond", self.drops(15, earned=5000)[1])      # juvenile
        _, got = self.drops(50, earned=g.DIAMOND_AFTER + 1)
        self.assertTrue(0 < got.count("diamond") < 0.012 * len(got))
        self.assertEqual(g.COIN_VALUE["diamond"], 100)

    def test_sleeping_pc_never_makes_fish_sick(self):
        game, pet = solo(g.PECKISH)
        game.tick(10 * 3600)
        self.assertEqual((pet.mood, pet.hunger), ("Hungry", g.HUNGRY))

    def test_no_sickness_while_tank_is_hidden(self):
        game, pet = solo(g.PECKISH)
        for t in range(30, 6 * 3600, 30):
            game.tick(t, away=True)
        self.assertEqual((pet.mood, pet.sick), ("Hungry", False))

    def test_clock_moving_back_is_ignored(self):
        game = g.Game(1000)
        game.tick(0)
        self.assertEqual(game.tank[0].hunger, g.PECKISH)

    def test_feeding_and_growth(self):
        self.assertTrue(g.Game(0).tank[0].wants_food())     # a brand-new fish eats at once
        game, pet = solo()
        self.assertFalse(game.eat(pet))                     # full: ignores food
        grew = []
        for _ in range(50):
            pet.hunger = g.HUNGRY
            grew.append(game.eat(pet))
        self.assertEqual((pet.stage, sum(grew)), ("adult", 2))

    def test_medicine_with_no_coins(self):
        game, pet = solo()
        pet.sick = True
        self.assertFalse(pet.wants_food())
        self.assertTrue(game.cure(pet))
        self.assertEqual((pet.sick, game.coins), (False, 0))


class Fish(unittest.TestCase):
    def test_starts_with_one_and_each_purchase_is_a_new_fish(self):
        game = g.Game(0)
        self.assertEqual([p.kind for p in game.fish], ["blue"])
        self.assertIsNone(game.buy_fish("blue"))            # no coins
        game.coins = 1000
        bought = [game.buy_fish("blue") for _ in range(6)]
        self.assertEqual((len(game.fish), game.coins), (7, 400))
        self.assertEqual([p.shown for p in bought], [True] * 4 + [False] * 2)
        self.assertEqual(len({p.name for p in game.fish}), 7)

    def test_show_and_hide_limits(self):
        game = g.Game(0)
        first = game.fish[0]
        self.assertFalse(game.set_shown(first, False))      # the last one stays
        others = [game.new_fish("blue") for _ in range(5)]
        self.assertFalse(game.set_shown(others[-1], True))  # tank is full
        self.assertTrue(game.set_shown(first, False))
        self.assertTrue(game.set_shown(others[-1], True))
        self.assertEqual(len(game.tank), g.MAX_FISH)

    def test_hidden_fish_are_paused(self):
        game = g.Game(0)
        stored = game.new_fish("blue")
        game.set_shown(stored, False)
        before = stored.hunger
        events = run(game, 10 * 3600, step=30)
        game.tick(game.last + 10 * 3600)
        self.assertEqual((stored.hunger, stored.sick), (before, False))
        self.assertNotIn(stored, [p for _, p in events])

    def test_each_fish_has_its_own_stats(self):
        game = g.Game(0)
        first, second = game.fish[0], game.new_fish("blue")
        game.eat(first)
        self.assertEqual((first.xp, second.xp), (1, 0))
        self.assertLess(first.hunger, second.hunger)

    def test_names(self):
        game = g.Game(0)
        pet = game.fish[0]
        game.rename(pet, "  Sir   Bubbles the Third of Aquarium\n")
        self.assertEqual(pet.name, "Sir Bubbles the")
        game.rename(pet, "Nemo \U0001F420")
        self.assertEqual(pet.name, "Nemo")
        game.rename(pet, "   ")
        self.assertEqual(pet.name, "Nemo")

    def test_release(self):
        game = g.Game(0)
        self.assertFalse(game.release(game.fish[0]))
        stored = game.new_fish("blue")
        game.set_shown(stored, False)
        self.assertTrue(game.release(stored))
        self.assertEqual(len(game.fish), 1)

    def test_shop(self):
        game = g.Game(0)
        game.coins = 25
        self.assertTrue(game.buy("rock"))
        self.assertFalse(game.buy("rock"))
        self.assertEqual(game.coins, 0)


class Sandbox(unittest.TestCase):
    def test_free_fish_leave_your_own_alone(self):
        game = g.Game(0)
        mine = game.fish[0]
        self.assertIsNone(game.add_free("dumbo"))           # only inside the sandbox
        game.set_sandbox(True)
        self.assertEqual([(p.kind, p.name) for p in game.fish], [("blue", "Betta 1")])
        added = [game.add_free("sunset") for _ in range(5)]
        self.assertEqual((added[0].stage, len(game.tank), added[-1]), ("adult", g.MAX_FISH, None))
        self.assertTrue(game.release(game.fish[0]))         # the copy, not your fish
        self.assertIsNone(game.buy_fish("blue"))
        game.coins = 500
        self.assertFalse(game.buy("rock"))
        game.set_sandbox(False)
        self.assertEqual((game.fish, game.coins), ([mine], 500))

    def test_no_coins_no_sickness_and_your_fish_are_paused(self):
        game = g.Game(0)
        mine = game.fish[0]
        game.set_sandbox(True)
        game.fish[0].hunger = 0
        events = names(run(game, 10 * 3600))
        self.assertEqual(events, ["hungry"])
        game.set_sandbox(False)
        game.tick(game.last + 1)
        self.assertLess(mine.hunger, g.PECKISH + 2)

    def test_both_tanks_are_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game = g.Game(0)
            game.set_sandbox(True)
            game.add_free("alien")
            game.save(path)
            back = g.Game.load(path, 0)
            self.assertFalse(back.sandbox)
            self.assertEqual([p.kind for p in back.own], ["blue"])
            self.assertEqual([p.kind for p in back.play], ["blue", "alien"])


class Helper(unittest.TestCase):
    def test_hermit_is_a_look_for_the_snail(self):
        game = g.Game(0)
        game.coins = 1000
        self.assertFalse(game.buy("hermit"))                  # no snail yet
        self.assertTrue(game.buy("snail"))
        game.set_helper("hermit")
        self.assertEqual(game.helper, "snail")                # not bought
        self.assertTrue(game.buy("hermit"))
        self.assertEqual((game.helper, game.coins), ("hermit", 1000 - 100 - 150))
        game.set_helper("snail")
        self.assertEqual(game.helper, "snail")
        game.set_helper("dragon")
        self.assertEqual(game.helper, "snail")

    def test_helper_choices_are_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game = g.Game(0)
            game.owned |= {"snail", "hermit"}
            game.helper, game.helper_shown = "hermit", False
            game.save(path)
            back = g.Game.load(path, 0)
            self.assertEqual((back.helper, back.helper_shown), ("hermit", False))
            game.owned.discard("hermit")                      # a look you don't own is ignored
            game.save(path)
            self.assertEqual(g.Game.load(path, 0).helper, "snail")

    def test_pictures_exist(self):
        root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sprites", "helpers")
        for look in g.HELPERS:
            for i in range(16):
                self.assertTrue(os.path.exists(os.path.join(root, look, f"swim_{i}.png")), (look, i))


class Art(unittest.TestCase):
    def test_every_fish_in_the_shop_has_all_its_pictures(self):
        root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sprites")
        with open(os.path.join(root, "meta.json")) as f:
            meta = json.load(f)
        for fish in g.FISH:
            for stage, _ in g.STAGES:
                self.assertIn(stage, meta[fish])
                for anim, count in (("swim", 16), ("turn", 2), ("sick", 2)):
                    for i in range(count):
                        path = os.path.join(root, fish, stage, f"{anim}_{i}.png")
                        self.assertTrue(os.path.exists(path), path)


class Breeding(unittest.TestCase):
    def parents(self):
        game = g.Game(0)
        game.coins = 200
        mum, dad = game.fish[0], game.new_fish("crowntail")
        mum.xp = dad.xp = 50
        return game, mum, dad

    def test_two_healthy_adults_and_the_price(self):
        game, mum, dad = self.parents()
        dad.xp = 0
        self.assertIsNone(game.breed(mum, dad))              # a baby can't
        dad.xp, dad.sick = 50, True
        self.assertIsNone(game.breed(mum, dad))              # nor can a sick fish
        dad.sick = False
        self.assertIsNone(game.breed(mum, mum))
        baby = game.breed(mum, dad)
        self.assertEqual((baby.kind, baby.stage, game.coins), (g.BRED, "baby", 200 - g.BREED_COST))
        self.assertTrue(baby.type_name.startswith("Bred "))
        game.coins = 0
        self.assertIsNone(game.breed(mum, dad))

    def test_every_shop_fish_can_be_a_parent(self):
        self.assertEqual(set(genes.FOUNDERS), set(g.FISH))
        for genome in genes.FOUNDERS.values():
            self.assertEqual(genes.clean(genome), genome)

    def test_bred_fish_survive_saving_and_the_sandbox(self):
        game, mum, dad = self.parents()
        baby = game.breed(mum, dad)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            back = g.Game.load(path, 0).fish[-1]
            self.assertEqual((back.kind, back.genome, back.art), (g.BRED, baby.genome, baby.art))
            game.set_sandbox(True)
            self.assertEqual(game.fish[-1].genome, baby.genome)

    def test_damaged_genes_only_cost_that_fish_its_looks(self):
        game, mum, dad = self.parents()
        game.breed(mum, dad)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            with open(path) as f:
                data = json.load(f)
            data["fish"][-1]["genes"] = {"body": "nonsense"}
            with open(path, "w") as f:
                json.dump(data, f)
            back = g.Game.load(path, 0)
            self.assertEqual([p.kind for p in back.fish], ["blue", "crowntail", "blue"])
            self.assertFalse(os.path.exists(path + ".bak"))


class Saving(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "save.json")

    def tearDown(self):
        self.dir.cleanup()

    def write(self, data):
        with open(self.path, "w") as f:
            json.dump(data, f)

    def test_round_trip_keeps_hidden_fish_paused(self):
        game = g.Game(100)
        game.coins, game.decor, game.size, game.show_names = 42, {"rock": 300}, 0.75, False
        game.sound = False
        game.owned.add("rock")
        game.fish[0].xp, game.fish[0].earned = 20, 1234
        stored = game.new_fish("wild")
        game.rename(stored, "Ghost")
        game.set_shown(stored, False)
        game.save(self.path)
        back = g.Game.load(self.path, 100 + 86400)
        self.assertEqual((back.coins, back.decor, back.size, back.show_names), (42, {"rock": 300}, 0.75, False))
        self.assertEqual([(p.kind, p.name, p.shown, p.stage) for p in back.fish],
                         [("blue", "Betta 1", True, "juvenile"), ("wild", "Ghost", False, "baby")])
        self.assertEqual([p.hunger for p in back.fish], [g.HUNGRY, g.PECKISH])
        self.assertEqual([p.earned for p in back.fish], [1234, 0])
        self.assertFalse(back.sound)

    def test_save_from_the_one_fish_version_is_converted(self):
        self.write({"coins": 19, "xp": 14, "hunger": 1640.9, "sick": False, "fish": "redblue",
                    "owned": ["blue", "redblue"], "decor": {}, "hotkey": "ctrl+alt+f", "last": 500.0})
        game = g.Game.load(self.path, 500.0)
        self.assertFalse(os.path.exists(self.path + ".bak"))
        self.assertEqual([(p.kind, p.xp, p.shown) for p in game.fish], [("redblue", 14, True)])
        self.assertEqual((game.coins, game.owned), (19, set()))

    def test_save_from_the_five_fish_version_is_converted(self):
        entry = lambda kind, xp: {"kind": kind, "xp": xp, "hunger": 900.0, "sick": False}
        self.write({"version": 2, "coins": 110, "owned": ["blue", "redblue"], "decor": {}, "size": 1.0,
                    "hotkey": "ctrl+alt+f", "last": 500.0,
                    "tank": [entry("redblue", 17), entry("blue", 1), entry("blue", 0), entry("blue", 0)]})
        game = g.Game.load(self.path, 500.0)
        self.assertFalse(os.path.exists(self.path + ".bak"))
        self.assertEqual([(p.kind, p.xp, p.name, p.shown) for p in game.fish],
                         [("redblue", 17, "Betta 1", True), ("blue", 1, "Betta 2", True),
                          ("blue", 0, "Betta 3", True), ("blue", 0, "Betta 4", True)])
        self.assertEqual(game.coins, 110)

    def test_unknown_values_fall_back(self):
        game = g.Game(0)
        game.save(self.path)
        with open(self.path) as f:
            data = json.load(f)
        data["size"], data["fish"][0]["kind"], data["fish"][0]["shown"] = 9, "shark", False
        self.write(data)
        back = g.Game.load(self.path, 0)
        self.assertEqual((back.size, back.fish[0].kind, back.fish[0].shown), (1.0, "blue", True))

    def test_damaged_save_is_kept_aside(self):
        with open(self.path, "w") as f:
            f.write("{nonsense")
        self.assertEqual(g.Game.load(self.path, 0).coins, 0)
        self.assertTrue(os.path.exists(self.path + ".bak"))


if __name__ == "__main__":
    unittest.main()
