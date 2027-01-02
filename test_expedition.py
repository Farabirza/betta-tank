"""Expeditions: who may go, what happens on the way, what comes home, old and damaged saves, and the window."""
import copy
import random
import time
import unittest
from unittest import mock

import contest
import expedition as x
import game as g
import genes
import test_app
import gamemenu  # noqa: E402  (after test_app, which sets up a data folder of its own)
from test_app import setUpModule, tearDownModule  # noqa: F401
from test_rules import reload

NOW = 1_000_000


def tank(stat=30, fish=4, seed=1):
    game = g.Game(NOW)
    game.rng, game.coins = random.Random(seed), 1000
    random.seed(seed)                                                # what they look like counts a little too
    game.own[:] = [g.Pet("veiltail", f"Fish{n}", xp=60, hunger=0, nature="Lazy") for n in range(fish)]
    for n, pet in enumerate(game.own):
        pet.id, pet.stats, pet.caps = n + 1, dict.fromkeys(contest.STATS, stat), dict.fromkeys(contest.STATS, 100)
    game.next_id = fish + 1
    return game


def send(game, size=3, pack=None):
    team = game.own[:size]
    assert x.start(game, team, 0, pack or {}, NOW), x.why_not_start(game, team, 0, NOW)
    return team


def travel(game, yes=True, step=.5, quiet=False):
    """To the end.  Returns (the result, the seconds it took, the kinds of events)."""
    seen, t = [], 0.0
    while game.trip:
        for what, it in x.advance(game, step, NOW, quiet):
            if what == "event":
                seen.append(it["kind"])
                if it["kind"] == "friend" and yes is not None:
                    x.answer(game, yes)
            elif what == "home":
                return it, t, seen
        t += step
        assert t < 2000


def until(game, kind, tries=300, **how):
    """A trip that has just come to an event of this kind."""
    for seed in range(tries):
        made = tank(seed=seed, **how)
        send(made)
        while made.trip:
            for what, it in x.advance(made, 1, NOW):
                if what == "event" and it["kind"] == kind:
                    return made, it
    raise AssertionError(kind)


class Rules(unittest.TestCase):
    def test_who_may_go(self):
        for change, why in (({"ill": True}, "unwell"), ({"hunger": g.HUNGRY}, "feed"), ({"xp": 0}, "young"), ({"shown": False}, "put away"),
                            ({"stamina": 5.0, "stamina_at": NOW}, "tired"), ({"care_until": NOW + 9}, "care"), ({"days": 99}, "nature")):
            game = tank()
            vars(game.own[0]).update(change)
            self.assertIn(why, x.why_not(game, game.own[0], NOW), change)
            self.assertFalse(x.start(game, game.own[:1], 0, {}, NOW))
        game = tank(fish=3)
        self.assertIn("stay", x.why_not_start(game, game.own, 0, NOW))
        self.assertIn("pick", x.why_not_start(game, [], 0, NOW))
        self.assertFalse(x.start(game, [game.own[0]] * 2, 0, {}, NOW))
        self.assertFalse(x.start(game, game.own[:1], 1, {}, NOW))                    # not there yet
        self.assertTrue(x.start(game, game.own[:2], 0, {}, NOW))
        self.assertFalse(x.start(game, game.own[2:], 0, {}, NOW))                    # one team at a time
        game = tank()
        game.sandbox = True
        self.assertFalse(x.start(game, game.own[:1], 0, {}, NOW))

    def test_one_that_is_away_can_do_nothing_else(self):
        game = tank()
        pet = send(game)[0]
        game.snacks = {"krill": 1}
        self.assertEqual(([p.name for p in game.tank], len(game.housed)), (["Fish3"], 4))
        self.assertEqual(contest.stamina(pet, NOW), contest.STAMINA - x.STAMINA)
        self.assertFalse(game.can_toggle(pet) or game.set_shown(pet, False) or game.release(pet) or game.can_spare(pet) or game.can_parent(pet))
        self.assertEqual((game.sell(pet), game.give_snack(pet, "krill", NOW), game.pellets), (0, 0, g.PELLET_PACK))
        self.assertIn("expedition", contest.why_not_train(game, pet, NOW))
        self.assertIn("expedition", contest.why_not_compete(game, pet))
        self.assertFalse(game.matches(pet, {"type": None, "pattern": None, "bonus": 1}))
        self.assertFalse(game.release(game.own[3]))                                  # the last one in the tank stays
        before = pet.hunger
        game.tick(NOW + 30)
        self.assertEqual(pet.hunger, before)

    def test_a_trip_takes_about_eight_minutes_and_meets_the_boss_last(self):
        times = []
        for seed in range(25):
            game = tank(60, seed=seed)
            send(game)
            result, took, seen = travel(game)
            self.assertTrue(result["won"])
            self.assertEqual((seen[-1], seen.count("foe"), len(seen)), ("boss", 3, len(x.PLAN)))
            self.assertLessEqual(seen.count("friend"), 1)
            self.assertIsNone(game.trip)
            self.assertFalse(any(p.away for p in game.own))
            self.assertEqual(game.trip_rank, 1)
            times.append(took)
        self.assertTrue(300 < min(times) and max(times) < 600, (min(times), max(times)))

    def test_the_odds_and_the_coins_are_what_they_were_meant_to_be(self):
        def share(stat, trips=120):
            done = []
            for seed in range(trips):
                game = tank(stat, seed=seed)
                send(game)
                done.append(travel(game, False, 1)[0])
            return sum(r["won"] for r in done) / trips, sum(r["coins"] for r in done) / trips
        even, strong = share(21), share(32)
        self.assertTrue(.35 < even[0] < .75, even)
        self.assertTrue(strong[0] > .85 and 100 < strong[1] < 150, strong)

    def test_what_they_find_is_yours_once_they_are_home(self):
        game = tank(60)
        game.food, game.snacks = {"daphnia": 2}, {"krill": 1}
        send(game, pack={"daphnia": 2, "krill": 1})
        self.assertEqual((game.food, game.snacks), ({}, {}))
        while game.trip["n"] < 6:
            x.advance(game, 1, NOW)
            self.assertEqual(game.coins, 1000)
        result = travel(game, False)[0]
        self.assertEqual(game.coins, 1000 + result["coins"])
        self.assertGreaterEqual(game.food.get("daphnia", 0), 2)

    def test_a_beaten_team_keeps_the_loot_and_goes_into_care(self):
        game = tank(1)
        team = send(game)
        result = travel(game, False)[0]
        self.assertFalse(result["won"])
        self.assertEqual(game.coins, 1000 + result["coins"] - 3 * g.CARE_COST)
        self.assertTrue(all(p.care_until == NOW + g.CARE_TIME and not p.away for p in team))
        self.assertEqual((game.trip_rank, game.tank), (0, [game.own[3]]))
        game.tick(NOW + g.CARE_TIME + 1)
        self.assertEqual(len(game.tank), 4)

    def test_one_that_gave_up_on_the_way_is_only_tired(self):
        for seed in range(200):
            game = tank(24, seed=seed)
            send(game)
            result = travel(game, False)[0]
            if result["won"] and result["fallen"]:
                break
        for pet in result["team"]:
            self.assertEqual(contest.stamina(pet, NOW), 100 - x.STAMINA - x.TIRED * (pet in result["fallen"]))
            self.assertFalse(pet.unfit)

    def test_the_next_one_faces_what_the_first_has_worn_down(self):
        game = tank(20)
        send(game)
        foe = {**x.meets({**game.trip, "plan": ["boss"]}, 0), "stats": dict.fromkeys(contest.STATS, 30)}
        for seed in range(50):
            left, steps = x.brawl(game, foe, 100, random.Random(seed))
            nerve, who = 100, 0
            for i, mine, theirs, hit in steps:
                self.assertTrue(i >= who and theirs <= nerve and (theirs < nerve) == hit)
                who, nerve = i, theirs
            self.assertTrue((nerve == 0) != (not any(left)))

    def test_stat_food_counts_and_runs_out_on_the_way(self):
        game = tank()
        game.own[0].buffs = {"beefheart": 60.0}
        send(game)
        x.advance(game, 30, NOW)
        self.assertEqual(game.own[0].buffs, {"beefheart": 30.0})
        x.advance(game, 31, NOW)
        self.assertEqual(game.own[0].buffs, {})

    def test_a_tired_fish_eats_what_is_packed(self):
        game = tank()
        game.snacks = {"wafer": 1, "krill": 1}
        send(game, 1, {"wafer": 1, "krill": 1})
        game.trip["nerve"] = [10]
        x.snack(game, 0)
        self.assertEqual((game.trip["nerve"], game.trip["pack"]), ([100], {}))

    def test_each_place_once_a_day_however_it_went(self):
        for stat in (1, 90):
            game = tank(stat, fish=5)
            game.trip_rank = 1
            send(game)
            self.assertEqual(travel(game, False)[0]["won"], stat == 90)
            for pet in game.own:
                pet.care_until, pet.ill, pet.stamina = 0, False, 100.0
            back = reload(game)
            for g_ in (game, back):
                self.assertIn("today", x.why_not_start(g_, g_.own[:1], 0, NOW))
                self.assertFalse(x.start(g_, g_.own[:1], 0, {}, NOW))
                self.assertEqual(x.why_not_start(g_, g_.own[:1], 1, NOW), "")                 # another place is fine
                self.assertEqual(x.why_not_start(g_, g_.own[:1], 0, NOW + 86400), "")         # and so is tomorrow
        for odd in (None, 3, [], {"0": 5, "x": "y", "99": "2027-01-01"}):
            self.assertEqual(reload(game, lambda data: data.update(trip_days=odd)).trip_days, {})

    def test_each_place_opens_the_next(self):
        game = tank(150, fish=5)
        for level in range(len(x.LEVELS)):
            self.assertFalse(level + 1 < len(x.LEVELS) and x.start(game, game.own[:3], level + 1, {}, NOW))
            for pet in game.own:
                pet.stamina = 100.0
            self.assertTrue(x.start(game, game.own[:3], level, {}, NOW))
            result = travel(game, False)[0]
            self.assertEqual((result["won"], result["first"], game.trip_rank), (True, True, level + 1))
        self.assertEqual(reload(game).trip_rank, len(x.LEVELS))

    def test_what_a_place_is_known_for_always_turns_up(self):
        for level, place in enumerate(x.LEVELS):
            seen = set()
            for seed in range(300):
                found = x.plan({"seed": seed, "level": level}, 50)
                self.assertTrue(len(found) == len(x.PLAN) and set(found) <= x.KINDS and found[-1] == "boss")
                self.assertTrue(not place["own"] or set(found) & set(place["own"]))
                seen |= set(found)
            self.assertEqual(seen, {*place["any"], *x.FINDS, "rest", "foe", "boss", "friend"})

    def test_deeper_is_harder_and_pays_more(self):
        coins = []
        for level, place in enumerate(x.LEVELS):
            share = []
            for stat in (place["usual"], place["usual"] + 25):
                done = []
                for seed in range(150):
                    game = tank(stat, seed=seed)
                    game.trip_rank = level
                    self.assertTrue(x.start(game, game.own[:3], level, {}, NOW))
                    done.append(travel(game, False, 1)[0])
                share.append(sum(r["won"] for r in done) / 150)
            coins.append(sum(r["coins"] for r in done) / 150)
            self.assertTrue(.25 < share[0] < .72 and share[1] > .78, (level, share))
        for made, meant in zip(coins, (134, 260, 365, 515)):
            self.assertTrue(.8 < made / meant < 1.2, coins)

    def test_it_waits_in_the_sandbox(self):
        game = tank()
        send(game)
        game.set_sandbox(True)
        self.assertEqual((x.advance(game, 100, NOW), game.trip["clock"]), ([], 0.0))


class Friends(unittest.TestCase):
    def test_the_answer_waits_a_minute_and_then_your_rule_decides(self):
        game, event = until(None, "friend")
        x.advance(game, x.ASK - 1, NOW)
        self.assertIsNone(event["answer"])
        x.advance(game, 1, NOW)
        self.assertIs(event["answer"], False)
        for rule, quiet in (("free", False), ("free", True), ("", True)):
            for seed in range(400):
                game = tank(60, seed=seed)
                game.trip_rule = rule
                send(game)
                who = next((x.meets(game.trip, n) for n, k in enumerate(game.trip["plan"]) if k == "friend"), None)
                if who and not who["asks"]:
                    break
            result = travel(game, None, quiet=quiet)[0]
            self.assertEqual(bool(result["newcomer"]), rule == "free")

    def test_it_is_paid_once_and_comes_home(self):
        paid = set()
        for seed in range(400):
            game = tank(60, seed=seed)
            game.food = {"daphnia": 1}
            send(game, pack={"daphnia": 1})
            who = next((x.meets(game.trip, n) for n, k in enumerate(game.trip["plan"]) if k == "friend"), None)
            if not who or who["asks"] in paid:
                continue
            paid.add(who["asks"])
            due = x.price(game, who)
            result = travel(game)[0]
            new = result["newcomer"]
            self.assertIn(new, game.own)
            self.assertEqual((new.genome, new.caps, new.stats, new.shown, new.away), (who["genes"], who["caps"], who["stats"], True, False))
            self.assertTrue(new.id and new.stage == ("adult" if who["asks"] == "coins" else "juvenile"))
            if who["asks"] == "coins" and not who["wild"]:
                self.assertGreaterEqual(due, game.sell_value(new))                    # no money to be made with that
            if len(paid) == 3:
                break
        self.assertEqual(paid, {"", "coins", "food"})

    def test_one_you_can_not_pay_and_a_full_tank(self):
        for asks in ("coins", "food"):
            game, event = until(None, "friend")
            event["who"]["asks"], game.coins, game.trip["coins"], game.trip["food"] = asks, 0, 0, {}
            self.assertFalse(x.answer(game, True))
            self.assertTrue(x.answer(game, False))
            self.assertFalse(x.answer(game, False))                                   # once is enough
        game, event = until(None, "friend", fish=5, stat=60)
        self.assertEqual(len(game.housed), game.capacity)
        self.assertTrue(x.answer(game, True))
        self.assertFalse(travel(game)[0]["newcomer"].shown)

    def test_who_comes_along_is_no_better_than_promised(self):
        trip, grades, wild = {"level": 0, "plan": ["friend"]}, [], 0
        for seed in range(3000):
            who = x.meets({**trip, "seed": seed}, 0)
            grades.append(contest.grade(who["caps"]))
            look = genes.phenotype(who["genes"])["pattern"]
            self.assertEqual(look in genes.WILD_PATTERNS, who["wild"])
            self.assertFalse(grades[-1] in x.GOOD and who["asks"] != "coins")
            wild += who["wild"]
        share = {k: grades.count(k) / len(grades) for k in set(grades)}
        self.assertFalse({"SS", "SSS"} & set(share))
        self.assertTrue(0 < share["S"] < .04 and share["A"] < .25, share)
        self.assertTrue(.06 < wild / 3000 < .11)

    def test_friends_from_every_place(self):
        for level, place in enumerate(x.LEVELS):
            wild = 0
            for seed in range(500):
                who = x.meets({"level": level, "plan": ["friend"], "seed": seed}, 0)
                self.assertTrue(all(0 < who["stats"][s] <= min(who["caps"][s], x.TRAINED + 6) for s in contest.STATS))
                if who["wild"]:
                    wild += 1
                    self.assertEqual(who["genes"]["pattern"], [place["wild"]] * 2)               # and hides none from another place
            self.assertGreater(wild, 10)
        self.assertEqual([p["wild"] for p in x.LEVELS], genes.WILD_PATTERNS)

    def test_codes_made_before_the_other_places_still_work(self):
        fish = genes.random_fish("halfmoon", random.Random(5), "reed tiger")
        self.assertEqual(genes.CODE_PATTERNS.index("reed tiger"), 11)
        for pattern in genes.WILD_PATTERNS:
            fish["pattern"] = [pattern] * 2
            self.assertEqual(genes.from_code(genes.to_code(fish)), fish)

    def test_the_shop_never_has_the_exclusive_one_but_it_breeds_true(self):
        rng = random.Random(3)
        for _ in range(4000):
            fish = genes.random_fish(rng.choice(list(genes.TYPES)), rng)
            self.assertFalse(set(fish["pattern"]) & set(genes.WILD_PATTERNS))
        self.assertFalse(any(genes._mutate("pattern", "koi", rng) in genes.WILD_PATTERNS for _ in range(2000)))
        mum, dad = (genes.random_fish("halfmoon", random.Random(n), "reed tiger") for n in (1, 2))
        kids = [genes.phenotype(genes.breed(mum, dad, rng))["pattern"] for _ in range(50)]
        self.assertGreater(kids.count("reed tiger"), 40)
        self.assertEqual((genes.clean(mum), genes.from_code(genes.to_code(mum))), (mum, mum))
        self.assertIn("Reed Tiger", genes.title(mum))

    def test_it_has_its_own_place_in_the_book(self):
        game = tank()
        game.own[0].genome = genes.random_fish("halfmoon", random.Random(1), "reed tiger")
        size, rows = game.book_size(), len(game.rewards())
        self.assertIn("Reed Tiger pattern", game.discover())
        back = reload(game)
        self.assertEqual((back.book["wild"], "reed tiger" in back.book["patterns"], size, rows), ({"reed tiger"}, False, 165, len(back.rewards())))
        self.assertFalse(any("reed" in combo for combo in back.book["combos"]))


class Saving(unittest.TestCase):
    def test_a_trip_goes_on_after_a_restart_and_goes_the_same_way(self):
        for stop in (5, 40, 150, 320):
            one = tank(seed=7)
            two = copy.deepcopy(one)                                     # their colours are random
            send(one)
            send(two)
            for _ in range(stop):
                x.advance(two, 1, NOW)
            two = reload(two)
            self.assertEqual((len(two.team), [p.away for p in two.own], len(two.tank)), (3, [True] * 3 + [False], 1))
            results = [travel(game, False, 1)[0] for game in (one, two)]
            self.assertEqual(*[(r["won"], r["coins"], r["food"]) for r in results])

    def test_a_trip_in_the_deep_goes_on_after_a_restart(self):
        game = tank(90)
        game.trip_rank = 3
        self.assertTrue(x.start(game, game.own[:3], 3, {}, NOW))
        for _ in range(100):
            x.advance(game, 1, NOW)
        back = reload(game)
        self.assertEqual((back.trip["level"], back.trip["plan"], back.trip_days), (3, game.trip["plan"], game.trip_days))
        self.assertEqual(travel(back, False)[0]["level"], 3)

    def test_a_restart_does_not_ask_or_pay_twice(self):
        game, event = until(None, "friend", stat=60)
        event["who"]["asks"] = ""
        x.answer(game, True)
        back = reload(game)
        result, _, seen = travel(back)
        self.assertNotIn("friend", seen)
        self.assertEqual(sum(p.genome == event["who"]["genes"] for p in back.own), 1)

    def test_a_fine_friend_is_as_fine_after_a_restart(self):
        game, event = until(None, "friend", stat=60)
        event["who"].update(asks="", caps=dict.fromkeys(contest.STATS, 125))
        x.answer(game, True)
        new = travel(reload(game))[0]["newcomer"]
        self.assertEqual((new.caps, new.grade), (dict.fromkeys(contest.STATS, 125), "S"))

    def test_a_damaged_trip_is_forgotten_and_its_fish_are_home(self):
        game = tank()
        send(game)
        for key, bad in (("team", [0, 0, 1]), ("team", [99]), ("team", []), ("plan", ["boss"]), ("plan", 3), ("nerve", [1]), ("nerve", [0, 0, 0]), ("n", -1), ("seed", "x"),
                         ("form", [[9, 9]] * 3), ("coins", None), ("joined", {"name": "x"}), ("level", 7), ("clock", "soon"), ("food", [])):
            back = reload(game, lambda data: data["trip"].update({key: bad}))
            self.assertEqual((back.trip, back.team, len(back.tank)), (None, [], 4), (key, bad))
        old = reload(tank(), lambda data: [data.pop(k) for k in ("trip", "trip_rank", "trip_rule")])
        self.assertEqual((old.trip, old.trip_rank, len(old.own)), (None, 0, 4))


def expedition_why(game, pet):
    return x.why_not(game, pet, time.time())


class Window(test_app.AppCase):
    def again(self):
        """A new app in the same test."""
        self.doCleanups()
        self.setUp()

    def begin(self, seed=3, stat=60, **kw):
        app = self.start(1000)
        app.hidden = app.user_hidden = False
        for pet in app.game.own:
            pet.stats = dict.fromkeys(contest.STATS, stat)
        app.game.rng = random.Random(seed)
        self.assertTrue(app.set_off(app.game.own[:2], 0, {}))
        return app

    def run_trip(self, app, step=.4):
        now = app.trip_last
        for _ in range(4000):
            if not app.game.trip:
                return
            now += step
            app.journey(now)
            if app.watching_trip():
                app.outing.step(step)
        self.fail("it never ended")

    def test_a_whole_trip_in_the_window(self):
        for seed in (3, 11):
            app = self.begin(seed)
            self.assertEqual([f.pet.name for f in app.fishes], ["Eve"])
            self.run_trip(app)
            self.assertTrue(app.outing.result["won"])
            self.assertEqual(len([f for f in app.fishes if f.pet.name in ("Dad", "Mum")]), 2)
            for _ in range(40):
                app.outing.step(.1)
            self.assertIn("Cleared", app.tripped)
            app.outing.close()
            self.assertEqual(self.errors, [])
            self.again()

    def test_every_place_in_the_window(self):
        for level in range(1, len(x.LEVELS)):
            app = self.start(1000)
            app.hidden = app.user_hidden = False
            app.game.trip_rank = level
            for pet in app.game.own:
                pet.stats = pet.caps = dict.fromkeys(contest.STATS, 400)
            app.show_game_menu("trip")
            self.assertEqual(app.game_menu.content.level, level)                     # the furthest one they know
            self.assertTrue(app.set_off(app.game.own[:2], level, {}))
            self.run_trip(app)
            for _ in range(40):
                app.outing.step(.1)
            self.assertIn(f"Cleared {x.LEVELS[level]['name']}", app.tripped)
            self.assertEqual("is open" in app.tripped, level < 3)
            self.assertEqual(self.errors, [])
            self.again()

    def test_the_page_offers_the_same_team_and_says_when_a_place_is_done(self):
        app = self.begin()
        self.run_trip(app)
        for pet in app.game.own:
            pet.stamina = 100.0
        app.show_game_menu("trip")
        page, press = app.game_menu.content, lambda text: next(w for w in test_app.buttons(app.game_menu.win) if w.cget("text").startswith(text))
        self.assertEqual(page.level, 1)
        press("Same team").invoke()
        self.assertEqual([p.name for p in page.team], ["Dad", "Mum"])
        self.assertEqual((press("Set off").cget("state"), press("?  ?  ?").cget("state")), ("normal", "disabled"))
        press("Reed Shallows \u2713").invoke()
        self.assertEqual(press("Set off").cget("state"), "disabled")
        self.assertIn("come back tomorrow", " ".join(test_app.texts(app.game_menu.win)))
        self.assertEqual(self.errors, [])

    def test_the_list_has_only_those_that_can_go_and_the_rested_ones_first(self):
        app = self.start(1000)
        app.hidden = app.user_hidden = False
        game = app.game
        game.rooms = 9
        while len(game.own) < 6:
            game.new_fish("halfmoon")
        now = time.time()
        for n, pet in enumerate(game.own):
            pet.name, pet.xp, pet.hunger, pet.shown, pet.fry = "ABCDEF"[n], 60, 0, True, 0
            pet.stats = dict.fromkeys(contest.STATS, 90 - n)
            pet.stamina, pet.stamina_at = 100.0, now
        tired, hungry, away, young = game.own[0], *game.own[2:5]
        tired.stamina, hungry.hunger, away.shown, young.xp = 10.0, g.HUNGRY, False, 0
        game.snacks = {"tubifex": 1}
        for page in ("trip", "cup", "race", "train"):
            app.show_game_menu(page)
            shown = list(test_app.texts(app.game_menu.content.body))
            self.assertEqual([t[0] for t in shown if t[1:] in (" \u2642", " \u2640")], ["B", "F", "A"], page)
            self.assertIn("3 more can't take part now. Feed first: C.", shown)
        app.show_game_menu("trip")
        page, press = app.game_menu.content, lambda text: next(w for w in test_app.buttons(app.game_menu.win) if w.cget("text").startswith(text))
        press("Feed").invoke()
        press("Tubifex cube").invoke()                       # fed on the spot, and ready to go
        self.assertEqual(expedition_why(game, tired), "")
        page.pick(tired)
        self.assertEqual(page.team, [tired])
        self.assertEqual(self.errors, [])

    def test_a_lost_one(self):
        app = self.begin(stat=1)
        self.run_trip(app)
        self.assertFalse(app.outing.result["won"])
        self.assertEqual([f.pet.name for f in app.fishes], ["Eve"])
        self.assertIn("fish care", app.tripped)
        self.assertEqual(self.errors, [])

    def test_it_goes_on_without_the_window_but_not_while_the_tank_is_hidden(self):
        app = self.begin()
        app.outing.close()
        app.journey(app.trip_last + .5)
        self.assertEqual(app.game.trip["clock"], .5)
        app.hidden = True
        app.journey(app.trip_last + .5)
        app.hidden = False
        app.journey(app.trip_last + 9999)                                            # it never catches up
        self.assertEqual(app.game.trip["clock"], 1.5)
        app.watch_trip()
        self.assertTrue(app.watching_trip())
        app.outing.close()
        self.run_trip(app)
        self.assertTrue(any("Your team is back" in s for s in self.said))

    def test_the_question_in_the_window_and_on_the_page(self):
        for place in ("window", "page"):
            for seed in range(60):
                app = self.start(1000)
                app.hidden = app.user_hidden = False
                app.game.rng = random.Random(seed)
                self.assertTrue(app.set_off(app.game.own[:2], 0, {}))
                if "friend" in app.game.trip["plan"]:
                    break
                app.outing.close()
                self.again()
            trip = app.game.trip
            trip["n"], trip["clock"] = trip["plan"].index("friend"), x.SWIM
            app.journey(app.trip_last + .1)
            trip["event"]["who"]["asks"] = ""
            app.outing.step(.1)
            app.show_game_menu("trip")
            top = app.outing.win if place == "window" else app.game_menu.win
            next(w for w in test_app.buttons(top) if w.cget("text") == "Take it along").invoke()
            self.assertIsNotNone(trip["joined"])
            for _ in range(30):
                app.journey(app.trip_last + .2)
                app.outing.step(.2)
            self.assertEqual(self.errors, [])
            self.again()

    def test_focus_mode_keeps_it_quiet(self):
        app = self.begin()
        app.set_focus("right")
        with mock.patch.object(app, "play") as play, mock.patch.object(app.shell, "notify", create=True) as notify:
            app.outing.close()
            self.run_trip(app)
        play.assert_not_called()
        notify.assert_not_called()

    def test_every_page_opens_while_they_are_out(self):
        app = self.begin()
        app.show_game_menu("fish", app.game.team[0])
        self.assertIn("On an expedition", " ".join(test_app.texts(app.game_menu.win)))
        for page, _ in gamemenu.PAGES:
            app.show_game_menu(page)
            app.game_menu.win.update()
        self.assertEqual(self.errors, [])

    def test_the_page_picks_a_team_and_food_and_sends_them(self):
        app = self.start(1000)
        app.hidden = app.user_hidden = False
        app.game.snacks = {"wafer": 5}
        app.show_game_menu("trip")
        press = lambda text: next(w for w in test_app.buttons(app.game_menu.win) if w.cget("text").startswith(text)).invoke()
        self.assertEqual(next(w for w in test_app.buttons(app.game_menu.win) if w.cget("text").startswith("Set off")).cget("state"), "disabled")
        press("Add")
        press("Add")
        press("Food")
        for _ in range(3):
            press("Pack")
        app.game_menu.content.take("wafer", -1)
        press("Take it if it is free")
        press("Set off")
        self.assertEqual((len(app.game.team), app.game.trip["pack"], app.game.snacks, app.game.trip_rule), (2, {"wafer": 2}, {"wafer": 3}, "free"))
        self.assertIn("They are out", " ".join(test_app.texts(app.game_menu.win)))
        self.assertEqual(self.errors, [])

    def test_starting_over_ends_it(self):
        app = self.begin()
        self.assertTrue(app.reset())
        self.assertIsNone(app.game.trip)
        self.assertFalse(app.watching_trip())


if __name__ == "__main__":
    unittest.main()
