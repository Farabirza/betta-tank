"""For the tests: one juvenile, no coins and no first steps, so each test counts only what it is about.

What new players really start with has tests of its own (test_start.py)."""
from unittest import mock

import game as g


def _one(game):
    game.new_fish(g.START).xp = dict(g.STAGES)["juvenile"]


PATCHES = (mock.patch.object(g, "START_COINS", 0), mock.patch.object(g.Game, "starter", _one),
           mock.patch.object(g.Game, "catch_up", lambda game: None),
           mock.patch.object(g.Game, "progress_step", lambda game, kind: None))


def start():
    for p in PATCHES:
        p.start()


def stop():
    for p in PATCHES:
        p.stop()
