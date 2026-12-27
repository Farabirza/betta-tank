"""Filming: what is recorded, where the camera goes, and a real little video."""
import os
import shutil
import tempfile
import time
import unittest
from unittest import mock

import numpy as np

import test_app as T
import film
import filming

setUpModule, tearDownModule = T.setUpModule, T.tearDownModule


class Camera(unittest.TestCase):
    AREA = 0, 0, 2560, 1400

    def test_every_view_has_the_shape_of_its_frame_and_fits_the_tank(self):
        for size in (*film.FRAMES.values(), (240, 3840), (3840, 240)):
            for zoom in film.ZOOMS:
                w, h = film.view_size(self.AREA, size, zoom)
                self.assertAlmostEqual(w / h, size[0] / size[1])
                self.assertTrue(w <= 2560.001 and h <= 1400.001, (size, zoom))

    def test_sizes_you_type_are_made_to_fit(self):
        for text, size in (("1080", 1080), ("721", 720), ("5", 240), ("99999", 3840), ("", None), ("wide", None), ("inf", None), ("nan", None)):
            self.assertEqual(film.side(text), size, text)

    def test_it_keeps_the_fish_in_the_picture_and_stays_in_the_tank(self):
        times = np.arange(0, 20, .045)
        xs = 1280 + 1190 * np.sin(times * .3) + 8 * np.sin(times * 9)          # to the walls and back at a dash, and never still
        ys = np.interp(times, [0, 8, 11, 20], [200, 200, 1300, 1300])     # a dive
        at = np.arange(int(times[-1] * film.FPS)) / film.FPS
        for zoom in film.ZOOMS:
            view = film.view_size(self.AREA, (1080, 1920), zoom)
            cx, cy = film.follow(np, times, xs, ys, at, view, self.AREA)
            for path, fish, size, high in ((cx, np.interp(at, times, xs), view[0], 2560), (cy, np.interp(at, times, ys), view[1], 1400)):
                self.assertTrue((path >= size / 2 - .01).all() and (path <= high - size / 2 + .01).all(), zoom)
                self.assertLess(np.abs(path - fish).max(), size / 2, zoom)
                self.assertLess(np.abs(np.diff(path, 2)).max(), 1.5, zoom)     # no jolts

    def test_a_very_short_film_and_a_fish_that_left(self):
        view = film.view_size(self.AREA, (1080, 1920), "close")
        for at in (np.array([0.0]), np.arange(60) / 60):
            cx, cy = film.follow(np, (0.0, .045), (500, 501), (300, 300), at, view, self.AREA)
            self.assertEqual(len(cx), len(at))

    def test_things_glide_between_ticks_but_do_not_fly_to_a_new_place(self):
        now, after = [["f1", 0, 100, 100], ["b2", 1, 50, 900], ["s3", 2, 5, 5]], [["f1", 3, 110, 90], ["b2", 1, 50, 200]]
        self.assertEqual(list(film.between(now, after, .5)), [(0, 105, 95), (1, 50, 900), (2, 5, 5)])


class Studio(T.AppCase):
    def studio(self, **settings):
        app = self.start(100)
        app.hidden = app.user_hidden = False
        self.out = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.out, ignore_errors=True)
        shutil.rmtree(filming.FOLDER, ignore_errors=True)
        patch = mock.patch.object(filming.win, "pictures_folder", lambda: self.out)
        patch.start()
        self.addCleanup(patch.stop)
        app.studio.set(**{**filming.START, **settings})
        return app, app.studio

    def play(self, app, seconds):
        """The tank, much faster than it really goes."""
        clock = getattr(self, "clock", 1000.0)
        for _ in range(round(seconds / .05)):
            clock += .05
            app.ticks += 1
            app.move_items()
            app.move_fishes(time.time())
            app.bubbles.update(app.top)
            with mock.patch.object(filming.time, "perf_counter", lambda: clock):
                app.studio.note()
        self.clock = clock

    def finish(self, studio, limit=60):
        end = time.time() + limit
        while (studio.state == "saving" or studio.job) and time.time() < end:
            studio.work()
            time.sleep(.01)
        self.assertFalse(studio.job)

    @unittest.skipUnless(film.ffmpeg(), "needs ffmpeg")
    def test_a_real_video_from_start_to_finish(self):
        app, studio = self.studio(shape="own", width=270, height=480, length=15, caption=True)
        mum = app.game.own[1]
        studio.film_fish(mum)
        self.assertEqual(studio.state, "recording")
        app.chime("gold")
        self.play(app, 1)
        studio.hear("snd_gold")
        self.play(app, 1)
        studio.stop()
        self.finish(studio)
        (folder, info), = studio.takes()
        self.assertTrue(info["video"].startswith(self.out) and os.path.getsize(info["video"]) > 5000)
        self.assertEqual(info["about"], "270 x 480, following Mum")
        probe = film.ffmpeg().lower().replace("ffmpeg.exe", "ffprobe.exe")
        if os.path.exists(probe):
            import subprocess
            said = subprocess.run([probe, "-v", "error", "-show_entries", "stream=codec_name,width,height", "-of", "csv=p=0", info["video"]],
                                  capture_output=True, text=True).stdout
            self.assertIn("h264,270,480", said)
            self.assertIn("aac", said)
        self.assertEqual(sorted(f for f in os.listdir(folder) if not f[0].isdigit()),
                         ["info.json", "job.json", "take.json", "thumb.png"] + (["wallpaper"] if os.path.exists(os.path.join(folder, "wallpaper")) else []))
        for camera in ("whole", "still"):                                # the same recording, seen differently
            studio.set(camera=camera, sound=False)
            studio.order(folder)
            studio.order(folder)                                         # a second press while it is busy
            self.assertEqual(len(studio.jobs), 0)
            self.finish(studio)
        self.assertEqual(len(os.listdir(os.path.join(self.out, "Betta Tank"))), 3)
        app.show_game_menu("film")
        texts = [b.cget("text") for b in T.buttons(app.game_menu.win)]
        self.assertTrue({"Watch", "New video", "Remove"} <= set(texts), texts)
        studio.remove(folder)
        self.assertEqual(studio.takes(), [])
        self.assertEqual(len(os.listdir(os.path.join(self.out, "Betta Tank"))), 3)      # the videos stay
        self.assertEqual(self.errors, [])

    def test_it_notes_everything_in_the_tank_in_order(self):
        app, studio = self.studio()
        app.game.owned |= {"castle"}
        app.game.decor["castle"] = 900
        app.sync_shop()
        app.game.own[0].hunger = 0
        fish = app.fishes[0]
        fish.cover = app.decor["castle"]
        app.spawn_pellet(500, 300, "pellet")
        app.drop_coin(fish, "gold")
        studio.record()
        order = [e[0] for e in studio.look()]
        self.assertEqual(len(order), len(set(order)))
        self.assertLess(order.index(fish.sprite.film_key), order.index(app.decor["castle"].film_key))        # it is behind it
        for other in app.fishes[1:]:
            self.assertGreater(order.index(other.sprite.film_key), order.index(app.decor["castle"].film_key))
        self.assertTrue({s.film_key for s in [*app.pellets, *app.coins]} <= set(order))
        studio.discard()

    def test_it_stops_by_itself_and_stands_still_while_the_tank_is_hidden(self):
        app, studio = self.studio(length=15)
        studio.begin()
        self.play(app, 5)
        app.hidden = True
        self.clock += 500
        studio.work()
        app.hidden = False
        self.play(app, 5)
        self.assertAlmostEqual(studio.length, 9.9, 1)
        self.assertEqual(studio.state, "recording")
        with mock.patch.object(studio, "order"):
            self.play(app, 6)
            self.assertEqual(studio.state, "saving")
            self.finish(studio)
        self.assertEqual((studio.state, studio.panel, studio.pictures), ("idle", None, []))

    def test_the_game_itself_films(self):
        app, studio = self.studio(length=15)
        studio.begin()
        for _ in range(8):
            T.REAL_LOOP(app)
            time.sleep(.03)
        self.assertEqual(len(studio.frames), 8)
        self.assertGreater(studio.length, .2)
        app.quit()                                                       # in the middle of it
        self.assertFalse(os.path.exists(studio.folder))

    def test_discarding_leaves_nothing_behind(self):
        app, studio = self.studio(camera="still", shape="1:1", zoom="close")
        studio.begin()
        finder = studio.finder
        finder.move(-500, 99999)                                         # it cannot leave the tank
        half = finder.size[0] / 2
        self.assertEqual(finder.centre, (app.left + half, app.bottom - half))
        finder.start()
        self.assertEqual((studio.state, studio.finder, studio.centre), ("recording", None, finder.centre))
        self.play(app, 2)
        folder, panel = studio.folder, studio.panel
        studio.discard()
        self.assertFalse(os.path.exists(folder) or panel.win.winfo_exists() or panel.frame.win.winfo_exists())
        studio.begin()
        studio.finder.close()
        self.assertEqual((studio.state, studio.why_not() in ("", filming.NEEDS)), ("idle", True))
        self.assertEqual(self.errors, [])

    def test_only_the_last_recordings_are_kept(self):
        app, studio = self.studio()
        for n in range(filming.KEEP + 1):
            folder = os.path.join(filming.FOLDER, f"2020010{n}-000000")
            os.makedirs(folder)
            film.write(os.path.join(folder, "info.json"), {"when": n, "length": 3, "fish": {}, "star": None, "centre": [0, 0]})
        studio.begin()
        self.play(app, 2)
        studio.stop()
        with mock.patch.object(studio, "order"):
            self.finish(studio)
        names = [os.path.basename(f) for f, _ in studio.takes()]
        self.assertEqual(len(names), filming.KEEP)
        self.assertNotIn("20200101-000000", names)

    def test_a_recording_with_no_fish_and_one_whose_fish_leaves(self):
        app, studio = self.studio()
        mum = app.game.own[1]
        studio.film_fish(mum)
        self.play(app, 1)
        app.set_shown(mum, False)
        self.play(app, 1)
        studio.stop()
        with mock.patch.object(studio, "next_job"):
            studio.work()
            self.finish(studio)
        job = film.read(studio.jobs.pop())
        take = film.read(os.path.join(studio.takes()[0][0], "take.json"))
        job["size"] = 270, 480
        shots = [s.size for _, _, s in film.film(studio.takes()[0][0], take, job)]
        self.assertEqual(set(shots), {(270, 480)})
        self.assertAlmostEqual(len(shots), 117, delta=4)

    def test_settings_come_back_and_nonsense_does_not(self):
        app, studio = self.studio(camera="whole", length=60)
        self.assertEqual(filming.Studio(app, print).settings["camera"], "whole")
        film.write(os.path.join(filming.FOLDER, "settings.json"), {"camera": "drone", "length": [], "width": "12", "zoom": "close", "x": 1})
        self.assertEqual(filming.Studio(app, print).settings, {**filming.START, "width": 240, "zoom": "close"})
        film.write(os.path.join(filming.FOLDER, "settings.json"), [1])
        self.assertEqual(filming.Studio(app, print).settings, filming.START)

    def test_the_page_for_every_choice(self):
        app, studio = self.studio()
        app.show_game_menu("film")
        menu = app.game_menu
        for camera in dict(filming.CAMERAS):
            for shape in ("9:16", "own"):
                studio.set(camera=camera, shape=shape)
                menu.refresh(force=True)
                menu.win.update()
                self.assertLessEqual(menu.left.winfo_reqheight() if menu.left.pack_propagate() else
                                     sum(w.winfo_reqheight() for w in menu.left.winfo_children()), 574, (camera, shape))
                self.assertLessEqual(max(w.winfo_reqwidth() for w in menu.content.box.winfo_children()), 460, (camera, shape))
        menu.content.vars["width"].set("333")
        menu.content.take_size()
        self.assertEqual(studio.settings["width"], 332)
        with mock.patch.object(film, "ffmpeg", lambda: None):
            menu.refresh()
            self.assertEqual(menu.content.start["state"], "disabled")
            self.assertIn("ffmpeg", menu.content.why["text"])
        self.assertEqual(self.errors, [])


if __name__ == "__main__":
    unittest.main()
