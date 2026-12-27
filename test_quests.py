"""Claiming quest rewards: the buttons, the red dot, and what is kept."""
import test_app  # first: it points the game at a temporary folder, away from your real save
from test_app import AppCase, buttons, every

import json
import os
import tempfile
import time
import unittest

import game as g


def setUpModule():
    test_app.setUpModule()


def tearDownModule():
    test_app.tearDownModule()


class Rules(unittest.TestCase):
    def game(self, *kinds):
        game = g.Game(0)
        game.refresh_quests(0)
        game.quests = [{"kind": k, "have": g.QUESTS[k][1] - 1} for k in kinds]
        return game

    def test_yesterday_s_reward_still_waits_and_is_not_today_s(self):
        game = self.game("pet", "feed")
        game.progress_quest("pet")
        game.refresh_quests(3 * 86400)
        self.assertIsNone(game.unclaimed("quest", "pet"))
        self.assertEqual((len(game.unpaid), game.claim(game.unpaid), game.coins), (1, g.QUESTS["pet"][2], g.QUESTS["pet"][2]))

    def test_rewards_are_saved_and_damaged_ones_forgotten(self):
        game = self.game("pet", "feed", "bubbles")
        for kind in ("pet", "feed", "bubbles"):
            game.progress_quest(kind)
        path = os.path.join(tempfile.mkdtemp(), "save.json")
        game.save(path)
        back = g.Game.load(path, 0)
        self.assertEqual((back.unpaid, len(back.unpaid)), (game.unpaid, 4))
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        good = data["rewards"][0]
        data["rewards"] = [good, 5, {}, {**good, "of": "x"}, {**good, "kind": "x"}, {**good, "coins": 10 ** 9}, {**good, "coins": -5},
                           {**good, "of": []}]
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        self.assertEqual(g.Game.load(path, 0).unpaid, [good])
        del data["rewards"]                                  # an older save: those quests were paid at once
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
        self.assertEqual(g.Game.load(path, 0).unpaid, [])

    def test_none_can_be_claimed_in_the_sandbox(self):
        game = self.game("pet")
        game.progress_quest("pet")
        game.set_sandbox(True)
        self.assertEqual((game.claim(game.unpaid), game.coins, len(game.unpaid)), (0, 0, 1))


class Page(AppCase):
    def test_the_buttons_and_the_red_dot(self):
        app = self.start(0)
        game = app.game
        app.show_game_menu("fish")
        menu = app.game_menu
        self.assertEqual(menu.dot.winfo_manager(), "")
        game.quests = [{"kind": k, "have": g.QUESTS[k][1] - 1} for k in ("pet", "feed", "bubbles")]
        pay = {k: g.QUESTS[k][2] * game.quest_scale for k in ("pet", "feed", "bubbles")}
        game.progress_quest("pet")
        app.rules(time.time())
        self.assertTrue(any("to claim" in s for s in self.said))
        self.assertEqual((menu.dot.winfo_manager(), game.coins), ("place", 0))
        app.show_game_menu("quests")

        def claims():
            return [x for x in buttons(menu.view) if x["text"].startswith("Claim")]

        self.assertEqual([x["text"] for x in claims()], [f"Claim  (+{pay['pet']})"])
        claims()[0].invoke()
        self.assertEqual((game.coins, claims(), menu.dot.winfo_manager()), (pay["pet"], [], ""))
        game.progress_quest("feed")
        game.progress_quest("bubbles")
        menu.refresh()
        self.assertEqual(len(claims()), 4)                   # all, two quests, and the bonus
        claims()[0].invoke()
        self.assertEqual(game.coins, sum(pay.values()) + g.ALL_QUESTS_BONUS * game.quest_scale)
        self.assertEqual((claims(), menu.dot.winfo_manager(), self.errors), ([], "", []))

    def test_no_dot_in_the_sandbox_and_a_click_on_it_opens_the_page(self):
        app = self.start(0)
        app.game.reward("quest", "pet", 40)
        app.show_game_menu("fish")
        menu = app.game_menu
        self.assertEqual((menu.dot.winfo_manager(), menu.dot["bg"]), ("place", menu.nav["Quests"]["bg"]))
        menu.nav["Quests"].invoke()
        self.assertEqual((menu.page, menu.dot["bg"]), ("quests", menu.nav["Quests"]["bg"]))
        app.set_sandbox(True)
        self.assertEqual(menu.dot.winfo_manager(), "")

    def test_a_finished_first_step_stays_until_claimed(self):
        app = self.start(0)
        app.game.steps, app.game.unpaid = {"feed": 1}, []
        app.game.reward("step", "feed", 20)
        app.show_game_menu("quests")
        menu = app.game_menu
        self.assertIn("Feed a fish", [w["text"] for w in every(menu.view) if w.winfo_class() == "Label"])
        app.claim(app.game.unpaid)
        self.assertNotIn("Feed a fish", [w["text"] for w in every(menu.view) if w.winfo_class() == "Label"])
        self.assertEqual(app.game.coins, 20)


if __name__ == "__main__":
    unittest.main()
