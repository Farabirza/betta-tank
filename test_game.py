"""Run:  python -m unittest test_game"""
import hashlib
import json
import os
import random
import tempfile
import unittest
from unittest import mock

import contest
import game as g
import bare_tank
import genes
import pairs
import rivals
import shows
import social


PERKS = g.PERKS


def setUpModule():
    bare_tank.start()
    g.PERKS = {}          # natures are random: the older rules are tested without their perks


def tearDownModule():
    bare_tank.stop()
    g.PERKS = PERKS


def adult(game, kind="halfmoon", pattern="koi", name="Kit"):
    genome = genes.random_fish(kind, random.Random(1))
    genome["pattern"] = [pattern, pattern]
    genome["tail"], genome["ears"] = [genes.TYPES[kind]] * 2, [False, False]
    pet = game.new_fish(g.BRED, genome)
    pet.xp, pet.hunger, pet.name = 60, 0.0, name
    return pet


class Extras(unittest.TestCase):
    def setUp(self):
        g.PERKS = PERKS
        self.addCleanup(setattr, g, "PERKS", {})

    def game(self, nature="Shy", **kw):
        game, pet = solo(**kw)
        pet.nature = nature
        return game, pet

    def test_orders_fill_once_a_day_and_wait_for_you(self):
        game = g.Game(0)
        self.assertTrue(game.refresh_orders(0))
        self.assertEqual(len(game.orders), g.ORDERS)
        first = list(game.orders)
        self.assertFalse(game.refresh_orders(3 * 86400))         # nothing expires
        self.assertEqual(game.orders, first)

    def test_delivering_pays_more_than_selling_and_takes_the_fish(self):
        game = g.Game(0)
        pet = adult(game)
        order = {"type": "halfmoon", "pattern": "koi", "bonus": 100}
        game.orders, game.orders_day = [order], "x"
        value = game.sell_value(pet)
        self.assertEqual(game.fill_order(pet, order), value + 100)
        self.assertEqual((game.coins, pet in game.fish, game.orders), (value + 100, False, []))
        self.assertEqual(game.fill_order(pet, order), 0)
        game.refresh_orders(86400)
        self.assertEqual(len(game.orders), g.ORDERS)

    def test_only_a_matching_adult_and_never_the_last_fish(self):
        game = g.Game(0)
        pet = adult(game)
        for order in ({"type": "plakat", "pattern": None, "bonus": 1}, {"type": None, "pattern": "alien", "bonus": 1}):
            self.assertFalse(game.matches(pet, order))
        order = {"type": None, "pattern": "koi", "bonus": 1}
        pet.xp = 20
        self.assertFalse(game.matches(pet, order))
        pet.xp = 60
        game.orders = [order]
        game.release(game.fish[0])
        self.assertEqual(game.fill_order(pet, order), 0)
        self.assertEqual((game.fish, game.orders, game.coins), ([pet], [order], 0))

    def test_one_order_a_day_can_be_turned_down(self):
        game = g.Game(0)
        game.refresh_orders(0)
        self.assertTrue(game.skip_order(game.orders[0], 0))
        self.assertFalse(game.skip_order(game.orders[0], 60))
        self.assertTrue(game.skip_order(game.orders[0], 2 * 86400))

    def test_collection_rewards_pay_once(self):
        game = g.Game(0)
        game.book["types"] = set(list(genes.TYPES)[:5])
        game.book["combos"] = {f"{kind}|koi" for kind in genes.TYPES}
        paid = dict(game.claim_rewards())
        self.assertEqual(paid["5 types"], 100)
        self.assertEqual(paid["Every type in Koi"], g.SET_REWARD)
        self.assertEqual(game.coins, sum(paid.values()))
        self.assertEqual(game.claim_rewards(), [])

    def test_hand_feeding_and_petting_bond(self):
        game, pet = self.game()
        self.assertFalse(game.pet_fish(pet, 0))
        self.assertEqual(pet.love, g.LOVE_PET)
        game.pet_fish(pet, 60)                                    # too soon to count
        self.assertEqual(pet.love, g.LOVE_PET)
        for _ in range(40):
            game.fed_by_hand(pet)
        self.assertEqual((pet.love, pet.hearts, pet.bonded), (g.LOVE_MAX, 5, True))

    def test_a_bonded_fish_brings_presents(self):
        for nature, expected in (("Zippy", 1), ("Shy", 2)):
            game, pet = self.game(nature)
            pet.love = g.BONDED
            events = []
            for _ in range(g.GIFT_EVERY):                        # kept well fed the whole time
                pet.hunger = 0.0
                events += names(game.tick(game.last + 1))
            self.assertEqual(events.count("gift"), expected, nature)

    def test_each_personality_has_its_edge(self):
        game, pet = self.game("Lazy")
        run(game, 1000)
        self.assertAlmostEqual(pet.hunger, 800)
        game, pet = self.game("Greedy", hunger=g.HUNGRY)
        for _ in range(4):
            pet.hunger = g.HUNGRY
            game.eat(pet)
        self.assertEqual(pet.xp, 5)
        game, pet = self.game("Feisty", xp=60)
        self.assertEqual(game.standing(pet) - game.beauty(pet.genome), shows.promise(pet.stats, contest.form(game, pet, game.last), "glide", 6))
        game, pet = self.game("Curious", xp=60)
        events = []
        for _ in range(20 * 60):
            pet.hunger = 0.0
            events += names(game.tick(game.last + 1))
        self.assertEqual(events.count("find"), 1)
        game, pet = self.game("Curious")                          # a baby finds nothing
        self.assertNotIn("find", names(run(game, 25 * 60)))

    def quests(self, *kinds):
        game = g.Game(0)
        game.refresh_quests(0)
        game.quests = [{"kind": k, "have": 0} for k in kinds]
        return game

    def test_three_new_quests_a_day_that_you_can_do(self):
        game = g.Game(0)
        game.hostile = game.surprises = False
        for day in range(20):
            self.assertTrue(game.refresh_quests(day * 86400))
            kinds = [q["kind"] for q in game.quests]
            self.assertEqual(len(set(kinds)), g.QUESTS_A_DAY)
            self.assertFalse({"algae", "crab", "surprise", "show"} & set(kinds))    # off, or no adult yet
        self.assertFalse(game.refresh_quests(19 * 86400))

    def test_a_quest_pays_once_and_all_three_pay_a_bonus(self):
        game = self.quests("feed", "pet", "crab")
        pet = game.fish[0]
        for _ in range(8):
            game.fed_by_hand(pet)
        self.assertEqual((game.coins, [r["coins"] for r in game.unpaid]), (0, [g.QUESTS["feed"][2]]))      # yours to claim
        for click in range(5):
            game.pet_fish(pet, click * g.PET_REST)
        game.progress_quest("crab")
        total = sum(g.QUESTS[k][2] for k in ("feed", "pet", "crab")) + g.ALL_QUESTS_BONUS
        self.assertEqual((len(game.unpaid), len(game.finished)), (4, 4))
        self.assertEqual((game.claim(game.unpaid), game.coins, game.unpaid), (total, total, []))

    def test_no_show_quest_once_every_show_is_entered(self):
        game = self.quests()
        game.fish[0].xp = 60
        self.assertTrue(game.possible("show"))
        game.refresh_shows(0)
        for show in game.shows:
            show["result"] = {"place": 4}
        self.assertFalse(game.possible("show"))
        game.refresh_quests(86400)                    # yesterday's results don't count
        self.assertTrue(game.possible("show"))

    def test_a_switched_off_quest_is_swapped(self):
        game = self.quests("algae", "feed", "pet")
        game.hostile = False
        game.refresh_quests(0)
        kinds = [q["kind"] for q in game.quests]
        self.assertEqual(len(kinds), 3)
        self.assertNotIn("algae", kinds)

    def test_quests_survive_a_save_and_the_sandbox_does_not_count(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = os.path.join(folder.name, "save.json")
        game = self.quests("feed", "pet", "bubbles")
        game.progress_quest("bubbles")
        game.save(path)
        self.assertEqual(g.Game.load(path, 0).quests, game.quests)
        game.set_sandbox(True)
        game.progress_quest("bubbles")
        self.assertEqual(game.quests[2]["have"], 1)

    def test_surprises_hold_coins_or_food(self):
        game = g.Game(0)
        game.rng = random.Random(3)
        for _ in range(30):
            before, food = game.coins, sum(game.food.values())
            coins, treat = game.open_surprise("chest")
            self.assertEqual(game.coins - before, coins)
            self.assertEqual(sum(game.food.values()) - food, g.CHEST_PIECES if treat else 0)
            self.assertTrue(treat or 30 <= coins <= 80)
        game.set_sandbox(True)
        self.assertEqual(game.open_surprise("bottle"), (0, None))

    def test_new_things_survive_a_save_and_old_or_damaged_saves_load(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = os.path.join(folder.name, "save.json")
        game = g.Game(0)
        game.refresh_orders(0)
        game.fish[0].love, game.claimed, game.surprises = 70, {"types5"}, False
        game.save(path)
        back = g.Game.load(path, 0)
        self.assertEqual((back.orders, back.orders_day, back.fish[0].love, back.claimed, back.surprises),
                         (game.orders, game.orders_day, 70, {"types5"}, False))
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        for key in ("orders", "orders_day", "skip_day", "claimed", "surprises"):
            del data[key]
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        old = g.Game.load(path, 0)
        self.assertEqual((old.orders, old.claimed, old.surprises, old.rescued), ([], set(), True, None))
        data["orders"], data["claimed"] = [5, {"type": "shark", "pattern": None, "bonus": 1}], 7
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        damaged = g.Game.load(path, 0)
        self.assertEqual((damaged.orders, damaged.claimed, damaged.rescued), ([], set(), None))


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
        coins = sum(e in g.COIN_VALUE for e in events)
        self.assertTrue(14 <= coins <= 27, coins)           # one every ~70 s, slower as it gets peckish

    def test_fish_do_not_drop_in_step(self):
        game = g.Game(0)
        game.rng = random.Random(1)                     # by pure luck, some may share a second
        pets = [g.Pet("veiltail", f"F{i}", xp=50, hunger=0) for i in range(5)]
        game.fish.extend(pets)
        first = {}
        for t in range(1, 200):
            for event, pet in game.tick(float(t)):
                if event in g.COIN_VALUE:
                    first.setdefault(pet.name, t)
        self.assertEqual(len(first), 5)
        self.assertGreaterEqual(len(set(first.values())), 4)

    def test_fuller_fish_drops_faster(self):
        full, hungry = g.Pet("veiltail", "a", xp=50, hunger=0), g.Pet("veiltail", "b", xp=50, hunger=g.PECKISH - 60)
        for pet in (full, hungry):
            pet.coin_need = 60.0
        game = g.Game(0)
        game.fish.extend([full, hungry])
        for t in range(30, 31):
            game.tick(float(t))
        self.assertGreater(full.coin_clock, hungry.coin_clock)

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
        _, got = self.drops(50)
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
        self.assertEqual([p.kind for p in game.fish], ["veiltail"])
        self.assertIsNone(game.buy_fish("veiltail"))            # no coins
        game.coins = 1000
        bought = [game.buy_fish("veiltail") for _ in range(6)]
        self.assertEqual((len(game.fish), game.coins), (7, 25))
        self.assertEqual([p.shown for p in bought], [True] * 4 + [False] * 2)
        self.assertEqual(len({p.name for p in game.fish}), 7)

    def test_show_and_hide_limits(self):
        game = g.Game(0)
        first = game.fish[0]
        self.assertFalse(game.set_shown(first, False))      # the last one stays
        others = [game.new_fish("plakat") for _ in range(5)]
        self.assertFalse(game.set_shown(others[-1], True))  # tank is full
        self.assertTrue(game.set_shown(first, False))
        self.assertTrue(game.set_shown(others[-1], True))
        self.assertEqual(len(game.tank), g.MAX_FISH)

    def test_hidden_fish_are_paused(self):
        game = g.Game(0)
        stored = game.new_fish("plakat")
        game.set_shown(stored, False)
        before = stored.hunger
        events = run(game, 10 * 3600, step=30)
        game.tick(game.last + 10 * 3600)
        self.assertEqual((stored.hunger, stored.sick), (before, False))
        self.assertNotIn(stored, [p for _, p in events])

    def test_each_fish_has_its_own_stats(self):
        game = g.Game(0)
        first, second = game.fish[0], game.new_fish("plakat")
        game.eat(first)
        self.assertEqual((first.xp, second.xp), (16, 0))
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
        stored = game.new_fish("plakat")
        game.set_shown(stored, False)
        self.assertTrue(game.release(stored))
        self.assertEqual(len(game.fish), 1)

    def test_shop(self):
        game = g.Game(0)
        game.coins = g.DECOR["rock"][1]
        self.assertTrue(game.buy("rock"))
        self.assertFalse(game.buy("rock"))
        self.assertEqual(game.coins, 0)


class Sandbox(unittest.TestCase):
    def test_free_fish_leave_your_own_alone(self):
        game = g.Game(0)
        mine = game.fish[0]
        self.assertIsNone(game.add_free("dumbo"))           # only inside the sandbox
        game.set_sandbox(True)
        self.assertEqual([(p.kind, p.name) for p in game.fish], [("veiltail", mine.name)])
        added = [game.add_free("halfmoon") for _ in range(5)]
        self.assertEqual((added[0].stage, len(game.tank), added[-1]), ("adult", g.MAX_FISH, None))
        self.assertTrue(game.release(game.fish[0]))         # the copy, not your fish
        self.assertIsNone(game.buy_fish("veiltail"))
        game.coins = 500
        self.assertFalse(game.buy("rock"))
        game.set_sandbox(False)
        self.assertEqual((game.fish, game.coins), ([mine], 500))

    def test_no_coins_no_sickness_and_your_fish_are_paused(self):
        game = g.Game(0)
        mine = game.fish[0]
        game.set_sandbox(True)
        self.assertEqual(run(game, 10 * 3600), [])
        self.assertEqual((game.fish[0].mood, game.fish[0].hunger), ("Full", 0))
        game.set_sandbox(False)
        game.tick(game.last + 1)
        self.assertLess(mine.hunger, g.PECKISH + 2)

    def test_both_tanks_are_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game = g.Game(0)
            game.set_sandbox(True)
            game.add_free("double")
            game.save(path)
            back = g.Game.load(path, 0)
            self.assertFalse(back.sandbox)
            self.assertEqual([p.kind for p in back.own], ["veiltail"])
            self.assertEqual([p.kind for p in back.play], ["veiltail", "double"])


class Trading(unittest.TestCase):
    def test_you_start_with_a_juvenile(self):
        self.assertEqual(g.Game(0).fish[0].stage, "juvenile")

    def test_juveniles_drop_less_gold_than_adults(self):
        def gold(xp):
            game, pet = solo(xp=xp)
            game.rng.seed(3)
            return sum(game.drop(pet) == "gold" for _ in range(20000))
        self.assertLess(gold(15) * 2, gold(50))

    def test_each_purchase_raises_that_types_price_only(self):
        game = g.Game(0)
        game.coins = 5000
        for _ in range(3):
            game.buy_fish("plakat")
        self.assertEqual((game.price("plakat"), game.price("dumbo"), game.coins),
                         (262, 600, 5000 - 150 - 188 - 225))
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            self.assertEqual(g.Game.load(path, 0).price("plakat"), 262)

    def test_mystery_fish_shows_itself_when_it_grows(self):
        game = g.Game(0)
        game.coins = 1000
        pet = game.buy_fish(g.MYSTERY)
        game.buy_fish(g.MYSTERY)
        self.assertEqual((game.coins, game.price(g.MYSTERY)), (500, 250))
        self.assertEqual((pet.type_name, pet.art, pet.stage), ("Mystery Fish", "types/mystery", "baby"))
        self.assertEqual(game.sell_value(pet), g.SELL_BABY)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            self.assertTrue(g.Game.load(path, 0).fish[1].hidden)
        for _ in range(15):
            pet.hunger = g.HUNGRY
            game.eat(pet)
        self.assertEqual((pet.kind, pet.art), (genes.type_of(pet.genome), pet.painted))
        self.assertEqual(pet.type_name, genes.title(pet.genome))

    def test_sandbox_keeps_the_mystery(self):
        game = g.Game(0)
        game.coins = 250
        pet = game.buy_fish(g.MYSTERY)
        game.set_sandbox(True)
        self.assertNotEqual(game.fish[-1].genome, pet.genome)

    def test_selling(self):
        game = g.Game(0)
        first = game.fish[0]
        self.assertEqual(game.sell(first), 0)                 # the last one stays
        game.coins = 1000
        pet = game.buy_fish("dumbo")
        self.assertLess(game.sell_value(pet), 600)
        pet.xp = 50
        adult = game.sell_value(pet)
        self.assertGreaterEqual(adult, 360)
        self.assertEqual((game.sell(pet), game.coins, game.fish), (adult, 400 + adult, [first]))
        self.assertLess(g.SELL_BABY, g.BREED_COST)
        self.assertTrue(os.path.exists(os.path.join("sprites", "types", "mystery", "meta.json")))

    def test_sandbox_stage_and_colours_leave_your_fish_alone(self):
        game = g.Game(0)
        mine, genome = game.fish[0], json.dumps(game.fish[0].genome)
        red, blue = (200, 0, 0), (0, 0, 200)
        self.assertFalse(game.set_stage(mine, "adult"))
        self.assertFalse(game.set_look(mine, red, blue, red, "koi"))
        game.set_sandbox(True)
        copy = game.fish[0]
        self.assertTrue(game.set_stage(copy, "baby"))
        self.assertTrue(game.set_look(copy, red, blue, red, "koi"))
        look = genes.phenotype(copy.genome)
        self.assertEqual((copy.stage, look["body"], look["fin"], look["pattern"]), ("baby", red, blue, "koi"))
        self.assertEqual(json.dumps(mine.genome), genome)
        self.assertEqual(game.sell(copy), 0)


class Helper(unittest.TestCase):
    def test_snail_and_hermit_work_side_by_side(self):
        game = g.Game(0)
        game.coins = 1000
        self.assertFalse(game.buy("hermit"))                  # the snail comes first
        self.assertTrue(game.buy("snail") and game.buy("hermit"))
        self.assertEqual(game.helpers, ["snail", "hermit"])
        game.show_helper("snail", False)
        self.assertEqual(game.helpers, ["hermit"])

    def test_helper_choices_are_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game = g.Game(0)
            game.owned |= {"snail", "hermit"}
            game.show_helper("hermit", False)
            game.save(path)
            self.assertEqual(g.Game.load(path, 0).helpers, ["snail"])
            with open(path) as f:                             # an older save that hid its collector
                data = json.load(f)
            del data["helpers_hidden"]
            data["helper_shown"] = False
            with open(path, "w") as f:
                json.dump(data, f)
            self.assertEqual(g.Game.load(path, 0).helpers, [])

    def test_pictures_exist(self):
        root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sprites", "helpers")
        for look in g.HELPERS:
            for i in range(16):
                self.assertTrue(os.path.exists(os.path.join(root, look, f"swim_{i}.png")), (look, i))


class Art(unittest.TestCase):
    def test_every_type_has_its_ready_made_pictures(self):
        root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sprites", "types")
        self.assertEqual(set(genes.TYPES), set(g.FISH))
        for kind in g.FISH:
            with open(os.path.join(root, kind, "meta.json")) as f:
                meta = json.load(f)
            for stage, _ in g.STAGES:
                self.assertIn(stage, meta)
                for anim, count in (("swim", 16), ("turn", 2), ("sick", 2)):
                    for i in range(count):
                        path = os.path.join(root, kind, stage, f"{anim}_{i}.png")
                        self.assertTrue(os.path.exists(path), path)


class RandomFish(unittest.TestCase):
    def test_a_bought_fish_is_the_type_you_chose_with_random_looks(self):
        rng = random.Random(1)
        for kind in g.FISH:
            fish = [genes.random_fish(kind, rng) for _ in range(300)]
            self.assertEqual({genes.type_of(f) for f in fish}, {kind})
            self.assertGreater(len({genes.art_id(f) for f in fish}), 290)
            for f in fish[:20]:
                self.assertEqual(genes.clean(json.loads(json.dumps(f))), json.loads(json.dumps(f)))

    def test_rare_patterns_are_rare(self):
        rng = random.Random(2)
        seen = [genes.phenotype(genes.random_fish("plakat", rng))["pattern"] for _ in range(4000)]
        self.assertGreater(seen.count("solid"), seen.count("ombre"))
        self.assertTrue(0.03 < seen.count("koi") / len(seen) < 0.11)

    def test_every_old_hand_drawn_fish_becomes_a_new_one(self):
        self.assertEqual(len(genes.LEGACY), 15)
        for number, name in enumerate(genes.LEGACY):
            kind, genome = g.read_fish({"kind": name, "name": "x"}, number)
            self.assertIn(kind, g.FISH)
            self.assertEqual(genes.type_of(genome), kind)


class MadeToOrder(unittest.TestCase):
    def test_you_get_exactly_what_you_asked_for(self):
        game = g.Game(0)
        for kind in g.FISH:
            for pattern in genes.PATTERNS:
                game.coins = game.wish_price(kind, pattern) - 1
                self.assertIsNone(game.buy_wish(kind, pattern))
                game.coins += 1
                pet = game.buy_wish(kind, pattern)
                self.assertEqual((genes.type_of(pet.genome), genes.phenotype(pet.genome)["pattern"], pet.stage, game.coins),
                                 (kind, pattern, "juvenile", 0))
        self.assertIsNotNone(game.next_wish())
        game.discover()
        self.assertIsNone(game.next_wish())                 # the book is full

    def test_a_rare_one_costs_more_than_a_customer_pays(self):
        for kind, (_, first) in g.FISH.items():
            for pattern in genes.PATTERNS[1:]:
                sold = first * g.SELL["adult"] * g.SELL_BONUS.get(pattern, 1)
                bonus = (first * g.ORDER_TYPE + g.ORDER_PATTERN / genes.RARITY[pattern]) * g.ORDER_BOTH
                if genes.RARITY[pattern] <= 3:
                    self.assertGreater(g.Game.wish_price(kind, pattern), sold + bonus)


class Balance(unittest.TestCase):
    def test_quests_pay_for_every_adult_in_the_tank(self):
        game = g.Game(0)
        self.assertEqual(game.quest_scale, 1)               # a lone juvenile
        game.own[:] = [g.Pet("veiltail", str(i), xp=50, shown=i < 3) for i in range(5)]
        game.quests = [{"kind": "crab", "have": 0}]
        game.progress_quest("crab")
        self.assertEqual(game.unpaid[0]["coins"], 3 * g.QUESTS["crab"][2])
        game.own[:] = [g.Pet("veiltail", str(i), xp=50) for i in range(40)]
        self.assertEqual(game.quest_scale, g.QUEST_SCALE)

    def test_a_fish_that_is_put_away_does_not_compete(self):
        game = g.Game(0)
        game.refresh_shows(0)
        pet = adult(game)
        self.assertTrue(game.can_enter(pet))
        self.assertEqual((contest.why_not_train(game, pet, 0), contest.why_not_enter(game, pet, 0, 0)), ("", ""))
        pet.shown = False
        self.assertFalse(game.can_enter(pet))
        self.assertIn("put away", contest.why_not_train(game, pet, 0))
        self.assertIn("put away", contest.why_not_enter(game, pet, 0, 0))

    def test_the_rarest_patterns_score_highest(self):
        score = {p: g.Game.beauty(genes.random_fish("comb", random.Random(1), p)) for p in ("koi", "samurai", "alien")}
        self.assertLess(score["koi"], score["samurai"])
        self.assertLess(score["samurai"], score["alien"])


class Away(unittest.TestCase):
    def test_a_lazy_fish_hungers_slowly_while_you_are_away_too(self):
        with mock.patch.dict(g.PERKS, {"Lazy": {"hunger": 0.8}}), tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            for nature, hunger in (("Lazy", 800), ("Shy", 1000)):
                game = g.Game(0)
                game.own[:] = [g.Pet("veiltail", "a", hunger=0, nature=nature)]
                game.save(path)
                self.assertAlmostEqual(g.Game.load(path, 1000).own[0].hunger, hunger)      # closed
                game.tick(1000)                                                            # asleep
                self.assertAlmostEqual(game.own[0].hunger, hunger)


class TankThemes(unittest.TestCase):
    NOON, MIDNIGHT = 1_800_000_000, 1_800_000_000

    def moments(self):
        import time as t
        day = t.mktime((2027, 1, 15, 12, 0, 0, 0, 0, -1))
        return day, t.mktime((2027, 1, 15, 23, 0, 0, 0, 0, -1)), day + 86400

    def test_off_changes_nothing(self):
        game = g.Game(0)
        game.backgrounds = {"sunlit", "moonlit"}
        self.assertIsNone(game.scheduled_wallpaper(self.moments()[0]))

    def test_day_and_night_use_your_picks_or_the_default_pair(self):
        game = g.Game(0)
        noon, midnight, _ = self.moments()
        game.set_theme_mode("daynight")
        self.assertIsNone(game.scheduled_wallpaper(noon))            # you own neither
        game.backgrounds = {"sunlit", "moonlit", "reef"}
        self.assertEqual((game.scheduled_wallpaper(noon), game.scheduled_wallpaper(midnight)), ("sunlit", "moonlit"))
        game.pick_for_period("reef", noon)                           # choosing one sets this time of day
        self.assertEqual((game.scheduled_wallpaper(noon), game.scheduled_wallpaper(midnight)), ("reef", "moonlit"))
        game.pick_for_period("ruins", noon)                          # not owned: ignored
        self.assertEqual(game.scheduled_wallpaper(noon), "reef")

    def test_daily_rotation_changes_each_day_and_only_uses_owned_ones(self):
        game = g.Game(0)
        game.backgrounds = {"sunlit", "reef", "ruins"}
        game.set_theme_mode("daily")
        noon, _, tomorrow = self.moments()
        a, b = game.scheduled_wallpaper(noon), game.scheduled_wallpaper(tomorrow)
        self.assertIn(a, game.backgrounds)
        self.assertNotEqual(a, b)
        self.assertEqual(game.scheduled_wallpaper(noon + 600), a)
        game.set_theme_mode("nonsense")
        self.assertEqual(game.theme_mode, "daily")

    def test_the_theme_chooses_once_a_day_or_time_of_day(self):
        noon, midnight, tomorrow = self.moments()
        game = g.Game(0)
        game.backgrounds = {"sunlit", "reef"}
        game.set_theme_mode("daily")
        self.assertIsNotNone(game.theme_due(noon))
        for key in ("ruins", "frozen", "crystal"):                   # owning more shifts the rotation...
            game.backgrounds.add(key)
            self.assertIsNone(game.theme_due(noon + 60))             # ...but not today's choice
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            back = g.Game.load(path, noon)
        self.assertIsNone(back.theme_due(noon + 120))                # nor does a restart
        self.assertIsNotNone(back.theme_due(tomorrow))
        back.backgrounds.add("moonlit")
        back.set_theme_mode("daynight")
        self.assertEqual([back.theme_due(t) for t in (noon, noon + 60, midnight)], ["sunlit", None, "moonlit"])

    def test_the_theme_is_saved(self):
        game = g.Game(0)
        game.backgrounds = {"sunlit", "moonlit", "reef"}
        game.set_theme_mode("daynight")
        game.theme_picks = {"day": "reef"}
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            back = g.Game.load(path, 0)
            data = json.load(open(path))
            data["theme"] = {"mode": "bogus", "day": "nope"}
            json.dump(data, open(path, "w"))
            ruined = g.Game.load(path, 0)
        self.assertEqual((back.theme_mode, back.theme_picks), ("daynight", {"day": "reef"}))
        self.assertEqual((ruined.theme_mode, ruined.theme_picks), ("off", {}))


class NestEggs(unittest.TestCase):
    def pair(self, game):
        game.own.clear()
        for sex in ("male", "female"):
            pet = game.new_fish(g.BRED, genes.plain("halfmoon"))
            pet.xp, pet.hunger, pet.sex = g.STAGES[-1][1], 0.0, sex
        pairs.join(game, *game.own)
        return game.own

    def test_a_pair_lays_free_eggs_that_hatch_into_a_baby_later(self):
        game = g.Game(0)
        male, female = self.pair(game)
        coins = game.coins
        self.assertTrue(game.lay(male, female, 1000, 300))
        self.assertEqual(game.coins, coins)                          # free
        self.assertIsNone(game.lay(male, female, 1000, 300))         # one clutch at a time
        self.assertIsNone(game.hatch(1000 + g.EGG_TIME - 1))
        self.assertEqual(game.egg_progress(1000 + g.EGG_TIME / 2), .5)
        count = len(game.own)
        baby = game.hatch(1000 + g.EGG_TIME)
        self.assertEqual((len(game.own), baby.stage, game.clutch), (count + 1, "baby", None))
        self.assertEqual(baby.kind, g.BRED)

    def test_same_sex_sick_or_put_away_fish_cannot_spawn(self):
        game = g.Game(0)
        male, female = self.pair(game)
        female.sick = True
        self.assertIsNone(game.lay(male, female, 0, 0))
        female.sick, female.shown = False, False
        self.assertIsNone(game.lay(male, female, 0, 0))
        female.shown, female.sex = True, "male"
        self.assertIsNone(game.lay(male, female, 0, 0))

    def test_eggs_wait_in_the_sandbox_and_cannot_be_laid_there(self):
        game = g.Game(0)
        male, female = self.pair(game)
        game.lay(male, female, 0, 0)
        game.set_sandbox(True)
        self.assertIsNone(game.hatch(10 * g.EGG_TIME))
        self.assertEqual(len(game.fish), len(game.play))
        game.set_sandbox(False)
        self.assertTrue(game.hatch(10 * g.EGG_TIME))
        game.set_sandbox(True)
        male, female = game.play[0], game.play[0]
        self.assertIsNone(game.lay(male, female, 0, 0))

    def test_eggs_are_saved_and_damaged_eggs_are_forgotten(self):
        game = g.Game(0)
        male, female = self.pair(game)
        game.lay(male, female, 5000, 321)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            back = g.Game.load(path, 0)
            self.assertEqual(back.clutch, game.clutch)
            data = json.load(open(path))
            data["clutch"]["genes"] = {"body": 1}
            json.dump(data, open(path, "w"))
            ruined = g.Game.load(path, 0)
        self.assertIsNone(ruined.clutch)
        self.assertEqual(len(ruined.own), len(game.own))

    def test_the_guard_is_found_by_more_than_its_name(self):
        game = g.Game(0)
        male, female = self.pair(game)
        female.name = male.name
        game.lay(female, male, 5000, 321)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            back = g.Game.load(path, 0)
        self.assertEqual(back.own.index(back.keeper), game.own.index(female))


class FishShows(unittest.TestCase):
    def adult(self, game, genome):
        pet = game.new_fish(g.BRED, genome)
        pet.xp, pet.hunger = g.STAGES[-1][1], 0.0
        return pet

    def test_a_show_has_a_theme_and_the_same_rivals_all_day(self):
        a, b = g.Game(0), g.Game(0)
        a.refresh_shows(1_800_000_000)
        b.refresh_shows(1_800_000_000 + 600)
        self.assertEqual(a.shows, b.shows)
        self.assertEqual(len(a.shows[0]["rivals"]), g.SHOW_RIVALS)
        self.assertFalse(a.refresh_shows(1_800_000_000 + 60))
        self.assertTrue(a.refresh_shows(1_800_000_000 + 86400 * 2))

    def test_rare_fish_that_fit_the_theme_beat_plain_ones(self):
        theme = ("pattern", "koi")
        plain = genes.plain("veiltail")
        koi = genes.plain("halfmoon")
        koi["pattern"] = ["koi", "koi"]
        self.assertGreater(g.Game.beauty(koi, theme), g.Game.beauty(plain, theme) + shows.THEME)
        self.assertTrue(g.Game.fits(theme, koi) and not g.Game.fits(theme, plain))
        self.assertEqual(g.Game.beauty(koi) , g.Game.beauty(koi, ("pattern", "ombre")))

    def test_entering_pays_by_place_gives_a_ribbon_and_happens_once(self):
        game = g.Game(0)
        game.refresh_shows(1_800_000_000)
        game.shows[0]["rivals"] = [{"title": "weak", "score": 1}] * g.SHOW_RIVALS
        pet = self.adult(game, genes.plain("rosetail"))
        before = game.coins
        result = game.enter_show(pet)
        self.assertEqual((result["place"], result["prize"], pet.ribbons), (1, g.SHOW_PRIZES[1], 1))
        self.assertEqual(game.coins, before + g.SHOW_PRIZES[1])
        self.assertEqual(sum(b["mine"] for b in result["board"]), 1)
        self.assertIsNone(game.enter_show(pet))                      # one entry a show
        self.assertIsNone(game.enter_show(self.adult(game, genes.plain("halfmoon"))))

    def test_renaming_does_not_change_the_score(self):
        game = g.Game(0)
        game.refresh_shows(1_800_000_000)
        pet = self.adult(game, genes.plain("rosetail"))
        self.assertEqual(len({(game.rename(pet, f"N{i}"), tuple(game.look_cards(pet))) for i in range(30)}), 1)

    def test_three_shows_a_day_each_judged_apart(self):
        for day in range(40):
            game = g.Game(0)
            game.refresh_shows(1_800_000_000 + 86400 * day)
            self.assertEqual(len({tuple(s["theme"]) for s in game.shows}), g.SHOWS)
        pet = self.adult(game, genes.plain("rosetail"))
        self.assertTrue(all(game.enter_show(pet, n) for n in range(g.SHOWS)))
        self.assertFalse(any(game.can_enter(pet, n) for n in range(g.SHOWS + 1)))

    def test_a_result_from_when_there_was_one_show_is_kept(self):
        game = g.Game(0)
        now = 1_800_000_000
        game.refresh_shows(now)
        first = game.shows[0]
        game.enter_show(self.adult(game, genes.plain("rosetail")))
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            with open(path) as f:
                data = json.load(f)
            data["show"] = data.pop("shows")[0]
            with open(path, "w") as f:
                json.dump(data, f)
            back = g.Game.load(path, 0)
        self.assertTrue(back.refresh_shows(now))
        self.assertEqual((back.shows[0], len(back.shows)), (first, g.SHOWS))
        self.assertTrue(back.shows[0]["result"] and not back.shows[1]["result"])

    def test_the_judges_cards_make_the_score_and_are_saved(self):
        game = g.Game(0)
        game.refresh_shows(1_800_000_000)
        pet = self.adult(game, genes.plain("rosetail"))
        result = game.enter_show(pet, 1, "spin")
        self.assertEqual((sum(result["cards"]), len(result["cards"]), result["routine"]), (result["score"], 3, "spin"))
        self.assertTrue(all(10 <= c <= shows.TOP for r in game.shows[1]["rivals"] for c in r["cards"]))
        self.assertTrue(all(sum(r["cards"]) == r["score"] for r in game.shows[1]["rivals"]))
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            self.assertEqual(g.Game.load(path, 0).shows, game.shows)
        self.assertIsNone(game.enter_show(pet, 2, "somersault"))

    def test_a_named_rival_enters_every_show_and_remembers(self):
        for day in range(30):
            game = g.Game(0)
            game.refresh_shows(86400 * day + 50_000)
            self.assertEqual([sum("rival" in r for r in s["rivals"]) for s in game.shows], [1] * g.SHOWS)
        key = next(r["rival"] for r in game.shows[0]["rivals"] if "rival" in r)
        before = next(r["cards"][2] for r in game.shows[0]["rivals"] if "rival" in r)
        game.rivals[key] = {"grow": 6, "beaten": 1, "lost": 0, "last": "beaten"}
        said = game.enter_show(self.adult(game, genes.plain("rosetail")))["said"]
        self.assertEqual(said[:2], (rivals.RIVALS[key]["name"], rivals.RIVALS[key]["lines"][rivals.REMATCH]))
        self.assertEqual(game.rivals[key]["beaten"] + game.rivals[key]["lost"], 2)
        after = next(r["cards"][2] for r in game.shows[0]["rivals"] if "rival" in r)
        self.assertEqual(after, min(shows.TOP, before + 6))

    def test_cordelia_is_the_one_to_beat(self):
        for grown in (0, rivals.GROW_MOST):
            total = {}
            for key in rivals.RIVALS:
                genome = rivals.genome(key)
                looks = shows.looks(genome, False, g.FISH[genes.type_of(genome)][1])
                total[key] = sum(looks) + min(shows.TOP, shows.NAMED_ACT[key] + grown)
            self.assertEqual(max(total, key=total.get), "cordelia", total)

    def test_training_pays_off_and_only_the_glide_is_safe(self):
        low, high = ({s: v for s in contest.STATS} for v in (10, 90))
        for routine in shows.ROUTINES:
            self.assertGreater(shows.promise(high, (2, 1), routine), shows.promise(low, (2, 1), routine) + 20)
            self.assertLessEqual(shows.risk(high, (2, 1), routine), shows.risk(low, (2, 1), routine))
        rng = random.Random(3)
        slips = {r: sum(shows.perform(low, (2, 1), r, 0, rng)[1] for _ in range(500)) for r in shows.ROUTINES}
        self.assertEqual(slips["glide"], 0)
        self.assertTrue(0 < slips["flare"] < slips["spin"])

    def test_a_show_from_before_there_were_judges(self):
        game = g.Game(0)
        game.refresh_shows(1_800_000_000)
        old = [{"title": "Koi Halfmoon", "score": 70}] * g.SHOW_RIVALS
        for show in game.shows:
            show["rivals"] = old
        game.shows[0]["result"] = {"pet": "Dad", "score": 80, "place": 1, "prize": 250,
                                   "board": [{"title": "Dad", "score": 80, "mine": True}]}
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            back = g.Game.load(path, 0)
        back.refresh_shows(1_800_000_000)
        self.assertEqual(back.shows[0], game.shows[0])            # judged already: kept as it was
        self.assertTrue(all("cards" in r for s in back.shows[1:] for r in s["rivals"]))

    def test_losing_pays_nothing(self):
        game = g.Game(0)
        game.refresh_shows(1_800_000_000)
        game.shows[0]["rivals"] = [{"title": "strong", "score": 10_000}] * g.SHOW_RIVALS
        result = game.enter_show(self.adult(game, genes.plain("veiltail")))
        self.assertEqual((result["place"], result["prize"]), (g.SHOW_RIVALS + 1, 0))

    def test_only_fed_healthy_grown_fish_in_the_real_tank_can_enter(self):
        game = g.Game(0)
        game.refresh_shows(1_800_000_000)
        pet = self.adult(game, genes.plain("plakat"))
        self.assertTrue(game.can_enter(pet))
        pet.sick = True
        self.assertFalse(game.can_enter(pet))
        pet.sick, pet.hunger = False, g.PECKISH
        self.assertFalse(game.can_enter(pet))
        pet.hunger, pet.xp = 0.0, 0
        self.assertFalse(game.can_enter(pet))
        pet.xp = g.STAGES[-1][1]
        game.set_sandbox(True)
        self.assertFalse(game.can_enter(pet))

    def test_ribbons_raise_the_sell_value_up_to_a_limit(self):
        game = g.Game(0)
        pet = self.adult(game, genes.plain("halfmoon"))
        base = game.sell_value(pet)
        pet.ribbons = 2
        self.assertEqual(game.sell_value(pet), round(base * 1.2))
        pet.ribbons = 50
        self.assertEqual(game.sell_value(pet), round(base * (1 + g.SELL_RIBBON * g.SELL_RIBBONS)))
        pet.ribbons, pet.trophies, pet.race_trophies = 1, {"0:1": 2, "0:2": 5}, {"1:1": 1}
        self.assertEqual((game.first_places(pet), game.sell_value(pet)), (4, round(base * 1.4)))

    def test_training_raises_the_sell_value_but_never_earns_its_cost_back(self):
        game = g.Game(0)
        pet = self.adult(game, genes.plain("halfmoon"))
        pet.stats = dict.fromkeys(contest.STATS, 30)               # the best a shop fish can have
        game.backgrounds, game.wallpaper = {"volcano"}, "volcano"
        base = game.sell_value(pet)
        self.assertEqual(base, 160)
        pet.stats["focus"] = 90
        self.assertEqual(game.sell_value(pet), base + 180)
        per_point = contest.train_price(game, pet, "agility") / contest.TRAIN_GAIN      # at its cheapest
        self.assertLess(g.SELL_TRAINED, per_point)

    def test_show_and_ribbons_are_saved_and_a_damaged_show_is_forgotten(self):
        game = g.Game(0)
        game.refresh_shows(1_800_000_000)
        pet = self.adult(game, genes.plain("rosetail"))
        game.shows[0]["rivals"] = [{"title": "weak", "score": 1}] * g.SHOW_RIVALS
        game.enter_show(pet)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            back = g.Game.load(path, 0)
            self.assertEqual(back.shows, game.shows)
            self.assertEqual([p.ribbons for p in back.own], [p.ribbons for p in game.own])
            data = json.load(open(path))
            data["shows"][1]["rivals"] = [{"nonsense": 1}]
            json.dump(data, open(path, "w"))
            ruined = g.Game.load(path, 0)
            self.assertEqual(ruined.shows, [])
            self.assertEqual(len(ruined.own), len(game.own))        # the save itself was not thrown away
            self.assertFalse(os.path.exists(path + ".bak"))


class FishCodes(unittest.TestCase):
    def test_every_fish_survives_a_round_trip(self):
        rng = random.Random(5)
        for kind in genes.TYPES:
            for _ in range(20):
                fish = genes.random_fish(kind, rng)
                fish["giant"] = [rng.random() < .5, rng.random() < .5]
                code = genes.to_code(fish)
                self.assertTrue(code.startswith("BETTA-"))
                self.assertEqual(genes.from_code(code), fish)

    def test_codes_forgive_spaces_and_case_but_not_typos(self):
        fish = genes.random_fish("halfmoon", random.Random(1))
        code = genes.to_code(fish)
        self.assertEqual(genes.from_code("  " + code.lower().replace("-", " ") + "\n"), fish)
        self.assertEqual(genes.from_code(code.replace("-", "")), fish)
        bad = code[:12] + ("A" if code[12] != "A" else "B") + code[13:]
        self.assertIsNone(genes.from_code(bad))
        for junk in ("", "hello", "BETTA-", code[:-5], None, 42):
            self.assertIsNone(genes.from_code(junk))

    def test_the_code_lists_cover_every_pattern_and_tail(self):
        self.assertEqual(set(genes.CODE_PATTERNS), set(genes.PATTERNS))
        self.assertEqual(set(genes.CODE_TAILS), set(genes.TAILS))
        self.assertEqual(len(set(genes.CODE_PATTERNS)), len(genes.CODE_PATTERNS))

    def test_adopting_costs_coins_and_gives_a_baby(self):
        game = g.Game(0)
        fish = genes.random_fish("comb", random.Random(2))
        self.assertIsNone(game.adopt(fish))                         # no coins
        price = game.code_price(fish)
        game.coins = price + 7
        pet = game.adopt(fish)
        self.assertEqual((pet.stage, pet.genome, game.coins), ("baby", fish, 7))
        pet.xp = 50
        self.assertLess(game.sell_value(pet), price)                # no money in copying a fish
        game.set_sandbox(True)
        before = game.coins
        self.assertTrue(game.adopt(fish))
        self.assertEqual(game.coins, before)                        # free in the sandbox
        self.assertIsNone(game.adopt(None))


class CollectionBook(unittest.TestCase):
    def test_owned_fish_go_in_the_book_and_stay_after_selling(self):
        game = g.Game(0)
        game.own.clear()                                           # not the random starter
        koi = genes.plain("halfmoon")
        koi["pattern"] = ["koi", "koi"]
        koi["giant"] = [True, True]
        game.new_fish(g.BRED, koi)
        self.assertEqual(set(game.discover()), {"Halfmoon", "Koi pattern", "Giant"})
        self.assertEqual(game.discover(), [])                      # nothing new the second time
        self.assertIn("halfmoon|koi", game.book["combos"])
        game.own.clear()
        self.assertIn("koi", game.book["patterns"])

    def test_mystery_fish_and_sandbox_fish_do_not_count(self):
        game = g.Game(0)
        game.discover()
        before = {k: set(v) for k, v in game.book.items()}
        spade = genes.plain("spade")
        game.new_fish(g.MYSTERY, spade)
        game.set_sandbox(True)
        game.add_free("rosetail")
        game.set_sandbox(False)
        game.discover()
        self.assertEqual(game.book, before)

    def test_the_book_is_saved_and_bad_entries_are_ignored(self):
        game = g.Game(0)
        game.new_fish(g.BRED, genes.plain("comb"))
        game.discover()
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            data = json.load(open(path))
            data["book"]["types"] += ["nonsense"]
            data["book"]["combos"] += ["comb|nonsense", "x"]
            json.dump(data, open(path, "w"))
            back = g.Game.load(path, 0)
        self.assertEqual(back.book, game.book)

    def test_an_older_save_starts_the_book_from_its_fish(self):
        game = g.Game(0)
        game.new_fish(g.BRED, genes.plain("round"))
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            data = json.load(open(path))
            del data["book"]
            json.dump(data, open(path, "w"))
            back = g.Game.load(path, 0)
        self.assertIn("round", back.book["types"])
        self.assertEqual(back.book_size(), 15 * 11)


class Details(unittest.TestCase):
    def test_growth_counts_the_meals_of_this_stage(self):
        pet = g.Pet("veiltail", "A", xp=3)
        self.assertEqual(pet.growth(), ("juvenile", 3, 15))
        pet.xp = 20
        self.assertEqual(pet.growth(), ("adult", 5, 35))
        pet.xp = 50
        self.assertIsNone(pet.growth())

    def test_heredity_tells_shown_from_hidden(self):
        genome = genes.plain("crowntail")
        genome["pattern"], genome["shimmer"] = ["koi", "solid"], [False, True]
        rows = {label: rest for label, *rest in genes.heredity(genome)}
        self.assertEqual(rows["Pattern"], ["Solid", "Koi"])
        self.assertEqual(rows["Tail"], ["Crowntail", ""])
        self.assertEqual((rows["Shimmer"], rows["Giant"]), (["No", "Shimmer"], ["No", ""]))

    def test_a_bred_fish_remembers_its_parents(self):
        game = g.Game(0)
        dad, mum = [g.Pet("veiltail", n, xp=60, hunger=0, sex=s) for n, s in (("Dad", "male"), ("Mum", "female"))]
        game.own[:] = [dad, mum]
        pairs.join(game, dad, mum)
        game.lay(dad, mum, 0, 0)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            game = g.Game.load(path, 0)
            game.hatch(g.EGG_TIME)
            game.save(path)
            self.assertEqual([p.parents for p in g.Game.load(path, 0).own], [[], [], ["Dad", "Mum"]])


class Giants(unittest.TestCase):
    def test_older_saves_have_no_giants_and_keep_their_painted_pictures(self):
        fish = genes.plain("plakat")
        old = {k: v for k, v in fish.items() if k != "giant"}
        self.assertEqual(genes.clean(old)["giant"], [False, False])
        self.assertEqual(genes.art_id(old), genes.art_id({**fish, "giant": [True, True]}))

    def test_only_galaxy_fish_are_repainted_for_the_night_sky(self):
        def before(fish):
            drawn = {k: v for k, v in fish.items() if k != "giant"}
            text = f"{genes.ART_VERSION}{json.dumps(drawn, sort_keys=True)}"
            return hashlib.sha1(text.encode()).hexdigest()[:12]
        fish = {p: genes.random_fish("halfmoon", random.Random(3), p) for p in ("galaxy", "koi", "solid")}
        self.assertNotEqual(genes.art_id(fish["galaxy"]), before(fish["galaxy"]))
        self.assertEqual(genes.art_id(fish["koi"]), before(fish["koi"]))
        self.assertEqual(genes.art_id(fish["solid"]), before(fish["solid"]))

    def test_a_giant_needs_the_gene_from_both_parents(self):
        fish = genes.plain("plakat")
        self.assertFalse(genes.phenotype({**fish, "giant": [False, True]})["giant"])
        self.assertTrue(genes.title({**fish, "giant": [True, True]}).startswith("Giant "))


class Breeding(unittest.TestCase):
    def parents(self):
        game = g.Game(0)
        game.coins = 200
        mum, dad = game.fish[0], game.new_fish("crowntail")
        mum.xp = dad.xp = 50
        mum.sex, dad.sex = "female", "male"
        pairs.join(game, dad, mum)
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
        self.assertEqual(baby.type_name, genes.title(baby.genome))
        game.coins = 0
        self.assertIsNone(game.breed(mum, dad))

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
            self.assertEqual([p.kind for p in back.fish], ["veiltail", "crowntail", "veiltail"])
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
        stored = game.new_fish("halfmoon")
        game.rename(stored, "Ghost")
        game.set_shown(stored, False)
        game.save(self.path)
        back = g.Game.load(self.path, 100 + 86400)
        self.assertEqual((back.coins, back.decor, back.size, back.show_names), (42, {"rock": 300}, 0.75, False))
        self.assertEqual([(p.kind, p.name, p.shown, p.stage) for p in back.fish],
                         [("veiltail", game.fish[0].name, True, "juvenile"), ("halfmoon", "Ghost", False, "baby")])
        self.assertEqual([p.hunger for p in back.fish], [g.HUNGRY, g.PECKISH])
        self.assertEqual([p.earned for p in back.fish], [1234, 0])
        self.assertFalse(back.sound)

    def test_save_from_the_one_fish_version_is_converted(self):
        self.write({"coins": 19, "xp": 14, "hunger": 1640.9, "sick": False, "fish": "redblue",
                    "owned": ["blue", "redblue"], "decor": {}, "hotkey": "ctrl+alt+f", "last": 500.0})
        game = g.Game.load(self.path, 500.0)
        self.assertFalse(os.path.exists(self.path + ".bak"))
        self.assertEqual([(p.kind, p.xp, p.shown) for p in game.fish], [("halfmoon", 14, True)])
        self.assertEqual((game.coins, game.owned), (19, set()))

    def test_save_from_the_five_fish_version_is_converted(self):
        entry = lambda kind, xp: {"kind": kind, "xp": xp, "hunger": 900.0, "sick": False}
        self.write({"version": 2, "coins": 110, "owned": ["blue", "redblue"], "decor": {}, "size": 1.0,
                    "hotkey": "ctrl+alt+f", "last": 500.0,
                    "tank": [entry("redblue", 17), entry("blue", 1), entry("blue", 0), entry("blue", 0)]})
        game = g.Game.load(self.path, 500.0)
        self.assertFalse(os.path.exists(self.path + ".bak"))
        self.assertEqual([(p.kind, p.xp, p.name, p.shown) for p in game.fish],
                         [("halfmoon", 17, "Betta 1", True), ("halfmoon", 1, "Betta 2", True),
                          ("halfmoon", 0, "Betta 3", True), ("halfmoon", 0, "Betta 4", True)])
        self.assertEqual(game.coins, 110)

    def test_unknown_values_fall_back(self):
        game = g.Game(0)
        game.save(self.path)
        with open(self.path) as f:
            data = json.load(f)
        data["size"], data["fish"][0]["kind"], data["fish"][0]["shown"] = 9, "shark", False
        self.write(data)
        back = g.Game.load(self.path, 0)
        self.assertEqual((back.size, back.fish[0].kind, back.fish[0].shown), (1.0, "veiltail", True))

    def test_damaged_save_is_kept_aside(self):
        with open(self.path, "w") as f:
            f.write("{nonsense")
        self.assertEqual(g.Game.load(self.path, 0).coins, 0)
        self.assertTrue(os.path.exists(self.path + ".bak"))

    def test_a_second_damaged_save_does_not_replace_the_first_copy(self):
        for text in ("{first", "{second"):
            with open(self.path, "w") as f:
                f.write(text)
            game = g.Game.load(self.path, 0)
            with open(game.rescued) as f:
                self.assertEqual(f.read(), text)
        with open(self.path + ".bak") as f:
            self.assertEqual(f.read(), "{first")

    def test_damaged_values_only_cost_themselves(self):
        game = g.Game(0)
        game.coins = 5000
        game.new_fish("halfmoon").xp = 60
        game.save(self.path)
        with open(self.path) as f:
            data = json.load(f)
        del data["fish"][0]["xp"], data["hotkey"]
        data["fish"][1].update(hunger="lots", earned=float("nan"), buffs={"daphnia": "x"})
        data["decor"], data["rooms"], data["food"] = {"rock": None}, "many", {"daphnia": [1]}
        self.write(data)
        back = g.Game.load(self.path, 0)
        self.assertEqual((back.coins, [p.xp for p in back.own], back.rooms, back.food), (5000, [0, 60], 0, {}))
        self.assertEqual((back.own[1].hunger, back.own[1].earned, back.own[1].buffs), (g.PECKISH, 0, {}))
        self.assertIsNone(back.rescued)

    def test_a_fish_beyond_reading_is_skipped_and_the_file_kept(self):
        game = g.Game(0)
        game.coins = 9
        game.save(self.path)
        with open(self.path) as f:
            data = json.load(f)
        data["fish"].insert(0, "???")
        self.write(data)
        back = g.Game.load(self.path, 0)
        self.assertEqual((back.coins, [p.name for p in back.own]), (9, [game.own[0].name]))
        self.assertTrue(os.path.exists(back.rescued) and os.path.exists(self.path))


class Natures(unittest.TestCase):
    def test_every_personality_has_a_behaviour(self):
        self.assertEqual(set(social.NATURES), set(g.NATURES))

    def test_a_tank_gets_a_mix_and_keeps_it(self):
        game = g.Game(0.0)
        for _ in range(len(g.NATURES) - 1):
            game.new_fish("plakat")
        self.assertEqual(sorted(p.nature for p in game.fish), sorted(g.NATURES))
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            self.assertEqual([p.nature for p in g.Game.load(path, 0.0).fish], [p.nature for p in game.fish])
            with open(path) as f:                          # a save from before personalities
                data = json.load(f)
            for entry in data["fish"]:
                del entry["nature"]
            with open(path, "w") as f:
                json.dump(data, f)
            self.assertEqual(sorted(p.nature for p in g.Game.load(path, 0.0).fish), sorted(g.NATURES))


class Daily(unittest.TestCase):
    DAY = 86400

    def test_changes_once_a_day_and_is_saved(self):
        game = g.Game(0)
        self.assertTrue(game.refresh_daily(1_000_000))
        self.assertIn(len(game.daily), range(2, 6))
        self.assertFalse(game.refresh_daily(1_000_000))
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            back = g.Game.load(path, 0)
            self.assertEqual(back.daily, game.daily)
            self.assertFalse(back.refresh_daily(1_000_000))
            self.assertTrue(back.refresh_daily(1_000_000 + self.DAY))

    def test_refreshing_the_shop_costs_more_each_time(self):
        game = g.Game(0)
        game.refresh_daily(1_000_000)
        self.assertFalse(game.restock())                                  # no coins
        game.coins, game.packs = 1000, {"bloodworm": 2}
        for price in g.RESTOCK:
            before, wall, coins = game.daily, game.daily_background["key"], game.coins
            self.assertEqual(game.restock_price, price)
            self.assertTrue(game.restock())
            self.assertEqual(coins - game.coins, price)
            self.assertNotEqual(game.daily, before)
            self.assertNotEqual(game.daily_background["key"], wall)
        self.assertEqual((game.restock_price, game.restock(), game.packs), (None, False, {"bloodworm": 2}))
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            back = g.Game.load(path, 0)
            self.assertFalse(back.refresh_daily(1_000_000) or back.restock())
            self.assertTrue(back.refresh_daily(1_000_000 + self.DAY))
            self.assertEqual(back.restock_price, g.RESTOCK[0])
        game.refresh_daily(1_000_000 + self.DAY)
        game.coins = 5000
        game.buy_background()
        self.assertIsNone(game.daily_background)
        game.restock()                                                   # there is one for sale again
        self.assertNotIn(game.daily_background["key"], game.backgrounds)
        game.backgrounds = set(g.BACKGROUNDS)
        self.assertTrue(game.restock())
        self.assertIsNone(game.daily_background)
        game.sandbox = True
        self.assertFalse(game.restock())

    def test_a_bought_fish_leaves_the_shop(self):
        game = g.Game(0)
        game.refresh_daily(1_000_000)
        offer, before = game.daily[0], len(game.daily)
        self.assertIsNone(game.buy_daily(offer))              # no coins
        game.coins = offer["price"]
        pet = game.buy_daily(offer)
        self.assertEqual((pet.genome, pet.stage, game.coins), (offer["genes"], offer["stage"], 0))
        self.assertEqual(len(game.daily), before - 1)
        game.coins = 10 ** 6
        self.assertIsNone(game.buy_daily(offer))

    def test_selling_back_never_pays(self):
        game = g.Game(0)
        for _ in range(300):
            offer = game.offer()
            pet = g.Pet("plakat", "x", genome=offer["genes"])
            pet.xp = dict(g.STAGES)[offer["stage"]]
            self.assertLess(game.sell_value(pet), offer["price"])


class Treats(unittest.TestCase):
    def pet(self, game, xp=50):
        pet = game.fish[0]
        pet.xp, pet.hunger = xp, 0.0
        return pet

    def test_bought_in_packs_and_used_up(self):
        game = g.Game(0)
        self.assertFalse(game.buy_food("daphnia"))
        game.coins = 80
        self.assertTrue(game.buy_food("daphnia") and game.buy_food("daphnia"))
        self.assertEqual((game.food, game.coins, game.feed), ({"daphnia": 20}, 0, "daphnia"))
        self.assertEqual([game.take_food() for _ in range(21)], ["daphnia"] * 20 + ["pellet"])
        self.assertEqual((game.food, game.feed), ({}, "pellet"))

    def test_coin_food_is_limited_each_day(self):
        game = g.Game(0)
        game.refresh_daily(0)
        game.coins = 5000
        self.assertEqual([game.buy_food("bloodworm") for _ in range(4)], [True] * 3 + [False])
        self.assertEqual((game.packs_left("bloodworm"), game.packs_left("brineshrimp")), (0, 3))
        self.assertIsNone(game.packs_left("daphnia"))
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            back = g.Game.load(path, 0)
        back.refresh_daily(0)
        self.assertEqual(back.packs_left("bloodworm"), 0)       # reopening is not a new day
        back.refresh_daily(2 * 86400)
        self.assertEqual(back.packs_left("bloodworm"), 3)

    def test_bloodworm_doubles_coins_and_wears_off(self):
        game = g.Game(0)
        pet = self.pet(game)
        game.eat(pet, "bloodworm")                    # taken though the fish is full
        self.assertEqual(pet.buffs, {"bloodworm": g.BUFF_TIME})
        self.assertEqual(pet.xp, 50)
        dropped = sum(len(game.tick(t)) for t in range(30, g.BUFF_TIME + 1, 30))
        self.assertTrue(12 <= dropped <= 26, dropped)           # about twice the usual
        self.assertEqual(pet.buffs, {})

    def test_shrimp_brings_gold(self):
        game = g.Game(0)
        pet = self.pet(game)
        game.rng.random = lambda: 0.8
        self.assertEqual(game.drop(pet), "silver")
        game.eat(pet, "brineshrimp")
        self.assertEqual(game.drop(pet), "gold")
        pet.xp = 0
        self.assertFalse(pet.wants("brineshrimp"))              # a baby drops no coins

    def test_buff_food_is_no_meal_and_adds_up(self):
        game = g.Game(0)
        pet = self.pet(game)
        for hunger in (0.0, float(g.HUNGRY)):                   # full or hungry, it takes it
            pet.hunger = hunger
            self.assertTrue(pet.wants("bloodworm"))
            game.eat(pet, "bloodworm")
            self.assertEqual((pet.hunger, pet.xp), (hunger, 50))
        self.assertEqual(pet.buffs, {"bloodworm": 2 * g.BUFF_TIME})
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            self.assertEqual(g.Game.load(path, 0).fish[0].buffs, {"bloodworm": 2.0 * g.BUFF_TIME})
        pet.sick = True
        self.assertFalse(pet.wants("bloodworm"))

    def test_pellet_stages_are_bought_in_order(self):
        game = g.Game(0)
        pet = self.pet(game, xp=0)
        game.coins = 10000
        self.assertFalse(game.buy("protein"))
        self.assertEqual([game.buy(k) for k in ("premium", "protein", "gourmet", "royal")], [True] * 4)
        pet.hunger = float(g.HUNGRY)
        game.eat(pet)
        self.assertEqual((pet.hunger, pet.xp), (g.HUNGRY - g.FILLS, 5))   # no more filling, more growth
        self.assertEqual([row[3] for row in g.PELLETS], [1, 2, 3, 4, 5])
        prices = [row[2] for row in g.PELLETS]
        self.assertEqual(prices, sorted(prices))

    def test_old_mealworm_packs_are_paid_back(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game = g.Game(0)
            game.food, game.feed = {"mealworm": 5}, "mealworm"
            game.save(path)
            back = g.Game.load(path, 0)
            self.assertEqual((back.coins, back.food, back.feed), (60, {}, "pellet"))
            back.save(path)
            self.assertEqual(g.Game.load(path, 0).coins, 60)        # only once

    def test_stock_and_boosts_are_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game = g.Game(0)
            game.coins = 500
            game.buy_food("daphnia")
            game.fish[0].buffs = {"daphnia": 90.0}
            game.save(path)
            back = g.Game.load(path, 0)
            self.assertEqual((back.food, back.feed, back.fish[0].buffs),
                             ({"daphnia": 10}, "daphnia", {"daphnia": 90.0}))


class GenderAndRoom(unittest.TestCase):
    def test_only_a_male_and_a_female_that_are_a_pair_breed(self):
        game = g.Game(0)
        a, b = game.fish[0], game.new_fish("plakat")
        a.xp = b.xp = 50
        a.sex = b.sex = "male"
        self.assertEqual(game.partners(a), [])
        b.sex = "female"
        self.assertEqual(game.partners(a), [])
        pairs.join(game, a, b)
        self.assertEqual(game.partners(a), [b])

    def test_room_is_bought_and_dearer_each_time(self):
        game = g.Game(0)
        game.coins = 800
        for _ in range(4):
            game.new_fish("plakat")
        self.assertFalse(game.new_fish("plakat").shown)        # five places to start
        self.assertTrue(game.buy_room())
        self.assertEqual((game.capacity, game.room_price, game.coins), (6, 500, 500))
        self.assertTrue(game.buy_room())
        self.assertFalse(game.buy_room())
        for _ in range(2):
            game.new_fish("plakat")
        game.set_shown(game.fish[5], True)
        self.assertEqual(len(game.tank), 7)
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            back = g.Game.load(path, 0)
            self.assertEqual((back.capacity, len(back.tank)), (7, 7))
            self.assertEqual([p.sex for p in back.fish], [p.sex for p in game.fish])
            with open(path) as f:                               # a save from before gender
                data = json.load(f)
            for entry in data["fish"]:
                del entry["sex"]
            with open(path, "w") as f:
                json.dump(data, f)
            sexes = [p.sex for p in g.Game.load(path, 0).fish]
            self.assertLessEqual(abs(sexes.count("male") - sexes.count("female")), 1)


class Wallpapers(unittest.TestCase):
    DAY = 86400

    def test_every_wallpaper_has_its_picture_and_prices_differ(self):
        root = os.path.dirname(os.path.abspath(__file__))
        for _, _, file in g.BACKGROUNDS.values():
            self.assertTrue(os.path.exists(os.path.join(root, "background", file)), file)
        self.assertGreater(len({price for _, price, _ in g.BACKGROUNDS.values()}), 5)

    def test_one_a_day_priced_near_its_own_price(self):
        game = g.Game(0)
        seen = set()
        for day in range(40):
            game.refresh_daily(1_000_000 + day * self.DAY)
            offer = game.daily_background
            base = g.BACKGROUNDS[offer["key"]][1]
            self.assertTrue(base * (1 - g.DAILY_HAGGLE) - 3 <= offer["price"] <= base * (1 + g.DAILY_HAGGLE) + 3)
            seen.add(offer["key"])
            self.assertFalse(game.refresh_daily(1_000_000 + day * self.DAY + 5))    # same day: same offer
        self.assertGreater(len(seen), 4)

    def test_buying_it_puts_it_on_and_ends_the_day_s_sale(self):
        game = g.Game(0)
        game.refresh_daily(1_000_000)
        offer = dict(game.daily_background)
        self.assertIsNone(game.buy_background())                  # no coins
        game.coins = offer["price"] + 7
        self.assertEqual(game.buy_background(), offer["key"])
        self.assertEqual((game.coins, game.wallpaper, game.backgrounds), (7, offer["key"], {offer["key"]}))
        self.assertIsNone(game.daily_background)
        game.coins = 10 ** 6
        self.assertIsNone(game.buy_background())                  # only one a day
        game.refresh_daily(1_000_000 + self.DAY)
        self.assertNotEqual(game.daily_background["key"], offer["key"])      # never one you own

    def test_choosing_and_selling_out(self):
        game = g.Game(0)
        game.coins = 10 ** 6
        self.assertFalse(game.use_wallpaper("moonlit"))           # not owned
        for day in range(len(g.BACKGROUNDS)):
            game.refresh_daily(1_000_000 + day * self.DAY)
            self.assertTrue(game.buy_background())
        self.assertEqual(game.backgrounds, set(g.BACKGROUNDS))
        game.refresh_daily(1_000_000 + 99 * self.DAY)
        self.assertIsNone(game.daily_background)
        self.assertTrue(game.use_wallpaper("moonlit"))
        self.assertEqual(game.wallpaper, "moonlit")
        self.assertTrue(game.use_wallpaper(""))
        self.assertEqual(game.wallpaper, "")

    def test_not_in_sandbox_mode(self):
        game = g.Game(0)
        game.refresh_daily(1_000_000)
        game.coins = 10 ** 6
        game.set_sandbox(True)
        self.assertIsNone(game.buy_background())

    def test_saved_and_old_saves_still_load(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game = g.Game(0)
            game.refresh_daily(1_000_000)
            game.coins = 10 ** 6
            game.buy_background()
            game.original_wallpaper = "C:\\Pictures\\mine.jpg"
            game.save(path)
            back = g.Game.load(path, 0)
            self.assertEqual((back.backgrounds, back.wallpaper, back.original_wallpaper, back.daily_background),
                             (game.backgrounds, game.wallpaper, game.original_wallpaper, None))
            self.assertFalse(back.refresh_daily(1_000_000))       # sold today: stays sold
            with open(path) as f:                                 # a save from before wallpapers
                data = json.load(f)
            for key in ("backgrounds", "wallpaper", "original_wallpaper"):
                del data[key]
            del data["daily"]["background"]
            data["wallpaper"] = "nonsense"
            with open(path, "w") as f:
                json.dump(data, f)
            old = g.Game.load(path, 0)
            self.assertEqual((old.backgrounds, old.wallpaper), (set(), ""))
            self.assertIn(old.daily_background["key"], g.BACKGROUNDS)
            data["daily"]["background"] = {"key": "nowhere", "price": 5}
            with open(path, "w") as f:
                json.dump(data, f)
            self.assertIsNone(g.Game.load(path, 0).daily_background)


class AutoFeeder(unittest.TestCase):
    def tank(self):
        game = g.Game(0)
        game.coins = 1000
        self.assertTrue(game.buy("autofeeder"))
        self.assertEqual(game.coins, 0)
        return game, game.fish[0]

    def test_fish_are_never_peckish_and_still_grow(self):
        game, pet = self.tank()
        meals = pet.xp
        events = [e for now in range(10, 6 * 3600, 10) for e, _ in game.tick(now, away=now > 3 * 3600)
                  if self.assertLess(pet.hunger, g.PECKISH) is None]
        self.assertFalse({"hungry", "sick"} & set(events))
        self.assertGreaterEqual(pet.xp - meals, 17)

    def test_it_feeds_after_the_pc_slept_without_a_hungry_notice(self):
        game, pet = self.tank()
        self.assertEqual(game.tick(9 * 3600), [])
        self.assertLess(pet.hunger, g.AUTO_FEED)

    def test_growing_up_is_reported(self):
        game, pet = self.tank()
        pet.xp, pet.hunger = 49, g.AUTO_FEED
        self.assertIn(("grew", pet), game.tick(1))
        pet.kind, pet.xp, pet.hunger = g.MYSTERY, 14, g.AUTO_FEED
        self.assertIn(("surprise", pet), game.tick(2))

    def test_on_screen_it_asks_for_a_pellet_and_steps_in_if_none_arrives(self):
        game, pet = self.tank()
        pet.hunger = g.AUTO_FEED
        self.assertEqual(game.tick(1, watched=True), [("feed", pet)])
        self.assertGreaterEqual(pet.hunger, g.AUTO_FEED)            # the pellet does the feeding
        pet.hunger = g.AUTO_LATE
        self.assertNotIn(("feed", pet), game.tick(2, watched=True))
        self.assertLess(pet.hunger, g.AUTO_FEED)
        self.assertLess(g.AUTO_LATE, g.PECKISH)

    def test_sick_and_put_away_fish_are_left_alone(self):
        game, pet = self.tank()
        away = game.new_fish("plakat")
        away.shown, away.hunger = False, 5000.0
        pet.sick, pet.hunger = True, float(g.SICK)
        game.tick(1)
        self.assertEqual((pet.sick, away.hunger), (True, 5000.0))

    def test_it_is_saved(self):
        game, _ = self.tank()
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            self.assertIn("autofeeder", g.Game.load(path, 0).owned)


class Murk(unittest.TestCase):
    def test_algae_makes_fish_hungry_sooner(self):
        game = g.Game(0)
        game.fish[0].hunger = 0.0
        game.murk = 3
        game.tick(10)
        self.assertAlmostEqual(game.fish[0].hunger, 10 * (1 + 3 * g.MURK_RATE))
        game.murk = 0
        game.fish[0].hunger = 0.0
        game.tick(20)
        self.assertAlmostEqual(game.fish[0].hunger, 10)

    def test_the_hostile_setting_is_saved(self):
        game = g.Game(0)
        self.assertTrue(game.hostile)
        game.hostile = False
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            self.assertFalse(g.Game.load(path, 0).hostile)


class ShopStages(unittest.TestCase):
    def test_shop_fish_arrive_as_juveniles_but_a_mystery_fish_stays_a_baby(self):
        game = g.Game(0)
        game.coins = 10 ** 5
        self.assertEqual(game.buy_fish("plakat").stage, "juvenile")
        mystery = game.buy_fish(g.MYSTERY)
        self.assertEqual((mystery.stage, mystery.hidden), ("baby", True))


class Names(unittest.TestCase):
    def test_names_come_from_the_library_and_are_not_repeated(self):
        game = g.Game(0)
        self.assertIn(game.fish[0].name, g.NAMES)
        self.assertTrue(all(len(n) <= g.NAME_LIMIT for n in g.NAMES) and len(set(g.NAMES)) == len(g.NAMES))
        game.coins = 10 ** 6
        for _ in range(len(g.NAMES) + 5):                    # past the end of the library
            game.new_fish("halfmoon")
        names = [p.name for p in game.fish]
        self.assertEqual(len(set(names)), len(names))
        self.assertTrue(all(len(n) <= g.NAME_LIMIT for n in names))

    def test_random_colours_are_sandbox_only_and_keep_the_shape(self):
        game = g.Game(0)
        pet = game.fish[0]
        self.assertFalse(game.randomize_look(pet))
        game.set_sandbox(True)
        fish = game.add_free("crowntail")
        shape = genes.type_of(fish.genome)
        seen = set()
        for _ in range(12):
            self.assertTrue(game.randomize_look(fish))
            seen.add(str(genes.phenotype(fish.genome)["body"]) + genes.phenotype(fish.genome)["pattern"])
        self.assertGreater(len(seen), 1)
        self.assertEqual(genes.type_of(fish.genome), shape)


class Stages(unittest.TestCase):
    def pair(self):
        game = g.Game(0)
        male, female = game.fish[0], game.new_fish("plakat")
        male.xp = female.xp = 50
        male.sex, female.sex = "male", "female"
        male.hunger = female.hunger = 0.0
        pairs.join(game, male, female)
        return game, male, female

    def test_breeding_on_request_costs_when_the_eggs_are_laid_and_ends_as_a_fry(self):
        game, male, female = self.pair()
        game.coins = 60
        self.assertIsNone(game.lay(male, female, 1000, 300, cost=70))        # can't pay
        self.assertTrue(game.lay(male, female, 1000, 300, cost=g.BREED_COST))
        self.assertEqual(game.coins, 10)
        baby = game.hatch(1000 + g.EGG_TIME)
        self.assertEqual((baby.stage, baby.progress(), baby.fry), ("baby", "Fry", g.FRY_TIME))
        game.tick(1000 + g.EGG_TIME)                  # the clock is running
        events = game.tick(1000 + g.EGG_TIME + 30)
        self.assertNotIn(("grown", baby), events)
        self.assertEqual(round(baby.fry), g.FRY_TIME - 30)
        events = []
        for t in range(60, g.FRY_TIME + 31, 30):
            events += game.tick(1000 + g.EGG_TIME + t)
        self.assertEqual(events.count(("grown", baby)), 1)
        self.assertEqual((baby.fry, baby.progress()), (0, "Baby"))

    def test_fry_is_saved(self):
        game, male, female = self.pair()
        game.lay(male, female, 0, 0)
        game.hatch(g.EGG_TIME).fry = 100.0
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            self.assertEqual(g.Game.load(path, 0).fish[-1].fry, 100.0)


class UnderTheWeather(unittest.TestCase):
    def setUp(self):
        self.game = g.Game(1000)
        self.game.rng = random.Random(4)
        self.game.coins = 100
        self.dad, self.mum = [g.Pet("veiltail", n, xp=60, hunger=0, sex=s, nature="Lazy")
                              for n, s in (("Dad", "male"), ("Mum", "female"))]
        self.game.own[:] = [self.dad, self.mum]
        pairs.join(self.game, self.dad, self.mum)

    def test_an_unwell_fish_takes_part_in_nothing(self):
        game, dad = self.game, self.dad

        def able():
            return [bool(x) for x in (dad in game.partners(self.mum), game.can_enter(dad, 0), not contest.why_not_train(game, dad, 1000),
                                      not contest.why_not_enter(game, dad, 0, 1000))]

        game.refresh_shows(1000)
        self.assertEqual(able(), [True] * 4)
        dad.ill = True
        self.assertEqual(able(), [False] * 4)
        self.assertTrue(game.put_in_care(dad, 1000))
        self.assertFalse(game.put_in_care(dad, 1000))                # paid once
        self.assertEqual((able(), game.coins), ([False] * 4, 100 - g.CARE_COST))
        self.assertEqual((game.tank, game.housed), ([self.mum], [dad, self.mum]))      # away, but its place is kept
        self.assertFalse(game.can_toggle(self.mum) or game.release(self.mum))         # or nobody would swim there
        game.recover(dad, 1000)
        self.assertEqual(game.tank, [dad, self.mum])

    def test_care_ends_by_the_clock_also_while_the_game_is_closed(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = os.path.join(folder.name, "save.json")
        self.dad.ill = True
        self.dad.hunger = 5000.0
        self.game.put_in_care(self.dad, 1000)
        self.game.save(path)
        soon = g.Game.load(path, 1100)
        soon.tick(1101)
        self.assertEqual((soon.own[0].mood, soon.own[0].care_until), ("In care", 1000 + g.CARE_TIME))
        late = g.Game.load(path, 1000 + g.CARE_TIME + 60)
        events = late.tick(1000 + g.CARE_TIME + 61)
        self.assertIn(("well", late.own[0]), events)
        self.assertEqual((late.own[0].unfit, late.own[0].mood), (False, "Full"))
        self.assertEqual(g.Game.load(path, 0).own[0].care_until, g.CARE_TIME)       # the clock went back

    def test_care_is_never_out_of_reach_and_not_for_healthy_fish(self):
        self.game.coins = 3
        self.assertFalse(self.game.put_in_care(self.dad, 1000))
        self.dad.ill = True
        self.assertTrue(self.game.put_in_care(self.dad, 1000))
        self.assertEqual(self.game.coins, 0)

    @mock.patch.object(g, "ILL_EVERY", 5 * 60 * 60)
    def test_fish_fall_ill_seldom_one_at_a_time_and_not_right_after_care(self):
        game, ill = self.game, 0
        for minute in range(60 * 150):                                # 150 hours in front of you
            for event, pet in game.weather(1000, g.ILL_ROLL):
                self.assertEqual(event, "ill")
                self.assertEqual(game.weather(1000, g.ILL_ROLL), [])
                ill += 1
                pet.ill = False
        self.assertTrue(25 < ill < 130, ill)                          # two fish, about once in 5 hours each
        for pet in game.own:
            pet.well_until = 2000
        self.assertFalse(any(game.weather(1000, g.ILL_ROLL) for _ in range(60 * 150)))


class SnacksAndWalls(unittest.TestCase):
    def setUp(self):
        self.game = g.Game(1000)
        self.game.rng = random.Random(4)
        self.pet = g.Pet("veiltail", "Dad", xp=60, hunger=0, sex="male", nature="Lazy")
        self.game.own[:] = [self.pet]

    def test_stamina_food_is_limited_each_day_and_saved(self):
        game = self.game
        game.refresh_daily(1000)
        game.coins = 5000
        for kind, (_, _, _, daily) in g.SNACKS.items():
            self.assertEqual([game.buy_snack(kind) for _ in range(daily + 1)], [True] * daily + [False])
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "save.json")
            game.save(path)
            back = g.Game.load(path, 1000)
        self.assertEqual((back.snacks, back.packs_left("caviar")), ({"wafer": 3, "krill": 2, "caviar": 1}, 0))
        back.refresh_daily(1000 + 2 * 86400)
        self.assertEqual(back.packs_left("caviar"), 1)

    def test_stamina_food_restores_no_more_than_all_and_is_not_wasted(self):
        game, pet = self.game, self.pet
        game.snacks = {"wafer": 1, "caviar": 2}
        self.assertEqual(game.give_snack(pet, "wafer", 1000), 0)          # rested already
        pet.stamina, pet.stamina_at = 10.0, 1000
        self.assertEqual((game.give_snack(pet, "wafer", 1000), contest.stamina(pet, 1000)), (25, 35))
        pet.ill = True
        self.assertEqual(game.give_snack(pet, "caviar", 1000), 0)
        pet.ill = False
        self.assertEqual((game.give_snack(pet, "caviar", 1000), contest.stamina(pet, 1000)), (65, 100))
        self.assertEqual((game.snacks, game.give_snack(pet, "krill", 1000)), ({"caviar": 1}, 0))

    def test_every_wallpaper_does_something(self):
        self.assertEqual(set(g.WALL_EFFECTS), set(g.BACKGROUNDS))
        self.assertEqual(self.game.boon("coins"), 1)
        self.game.wallpaper = "sunlit"
        self.assertEqual((self.game.boon("coins"), self.game.boon("gold")), (1.1, 1))

    def test_decorations_help_while_they_stand_in_the_tank(self):
        game, pet = self.game, self.pet
        self.assertEqual(set(g.DECOR_EFFECTS), set(g.DECOR))
        game.owned |= {"grass", "redplant", "rock", "castle"}
        self.assertEqual((game.boon("hunger"), game.boon("love"), game.boon("algae"), game.boon("rest")), (.85, 2, .6, 1.25))
        game.wallpaper = "sunset"                                  # both count
        self.assertEqual(game.boon("rest"), 1.5 * 1.25)
        self.assertEqual(game.boon("focus", 0), 0)
        pet.love, pet.petted = 0, None
        game.pet_fish(pet, 1000)
        self.assertEqual(pet.love, 2 * g.LOVE_PET)
        game.show_decor("redplant", False)                         # put away it does nothing
        self.assertEqual(game.boon("love"), 1)

    def test_a_wallpaper_helps_one_stat_and_one_speeds_up_rest(self):
        def gain(wallpaper, stat):
            game, pet = self.game, self.pet
            game.rng, game.wallpaper, game.coins = random.Random(1), wallpaper, 500
            pet.stats, pet.stamina, pet.stamina_at, pet.ill = dict.fromkeys(contest.STATS, 20), 100.0, 1000, False
            with mock.patch.object(contest, "form", lambda *a: (2, 2)):
                return contest.train(game, pet, stat, 1000)["gain"]

        self.assertEqual(gain("reef", "agility"), gain("", "agility") + 1)
        self.assertEqual(gain("reef", "focus"), gain("", "focus"))
        rested = []
        for wallpaper in ("", "sunset"):
            game, pet = self.game, self.pet
            game.wallpaper, game.last = wallpaper, 1000
            pet.stamina, pet.stamina_at, pet.hunger = 0.0, 1000, 0.0
            for now in range(1010, 1000 + 3601, 10):
                game.tick(now)
            rested.append(contest.stamina(pet, 4600))
        self.assertAlmostEqual(rested[0], 12.5)
        self.assertAlmostEqual(rested[1], 18.75)


if __name__ == "__main__":
    unittest.main()
