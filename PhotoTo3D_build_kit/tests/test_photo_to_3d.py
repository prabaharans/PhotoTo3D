"""Automated tests for Photo to 3D Wallpaper.

Run:  python -m unittest discover -s tests -v
Real AI-model test (downloads the model, slow):  set PHOTO3D_REAL_MODEL=1
"""
import glob
import json
import subprocess
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import types
import unittest
import zipfile
import warnings
from unittest import mock

warnings.simplefilter("ignore", ResourceWarning)   # noise from imageio's ffmpeg reader

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

# ---- tkinter may be missing on build machines / CI: stub it so the module imports ----
HAVE_TK = True
try:
    import tkinter  # noqa: F401
except Exception:
    HAVE_TK = False
    for _m in ("tkinter", "tkinter.ttk", "tkinter.filedialog", "tkinter.messagebox"):
        sys.modules[_m] = types.ModuleType(_m)
    sys.modules["tkinter"].ttk = sys.modules["tkinter.ttk"]
    sys.modules["tkinter"].filedialog = sys.modules["tkinter.filedialog"]
    sys.modules["tkinter"].messagebox = sys.modules["tkinter.messagebox"]

import cv2
import imageio
import numpy as np
from PIL import Image, ImageSequence

import photo_to_3d_gui as g


# ----------------------------------------------------------------- helpers
def make_image(path, w=640, h=360, mode="RGB"):
    yy, xx = np.mgrid[0:h, 0:w]
    img = np.stack([xx * 255 // w, yy * 255 // h, (xx + yy) * 255 // (w + h)], -1).astype("uint8")
    cv2.circle(img, (w // 2, h // 2), max(2, h // 4), (255, 255, 255), -1)
    im = Image.fromarray(img)
    if mode != "RGB":
        im = im.convert(mode)
    im.save(path)


def fake_pipe_factory(kind="gradient"):
    def factory(*a, **k):
        def pipe(img):
            w, h = img.size
            if kind == "gradient":
                arr = np.tile(np.linspace(0, 255, w, dtype=np.uint8), (h, 1))
            else:
                arr = np.zeros((h, w), np.uint8)
            return {"depth": Image.fromarray(arr)}
        return pipe
    return factory


def read_frames(path):
    if path.lower().endswith(".gif"):
        with Image.open(path) as im:
            return [np.array(f.convert("RGB")) for f in ImageSequence.Iterator(im)]
    r = imageio.get_reader(path)
    try:
        return [np.array(f) for f in r]
    finally:
        r.close()


def read_text(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def gif_total_ms(path):
    """Pillow merges identical neighbouring GIF frames (adding their delays), so
    the loop length is checked by total duration rather than frame count."""
    with Image.open(path) as im:
        total = 0
        for fr in ImageSequence.Iterator(im):
            total += fr.info.get("duration", 0)
        return total


def mad(a, b):
    return float(np.mean(np.abs(a.astype(np.float32) - b.astype(np.float32))))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.img = os.path.join(self.tmp, "photo.jpg")
        make_image(self.img)
        self.patch_pipe("gradient")
        self.logs, self.prog = [], []

    def patch_pipe(self, kind):
        p = mock.patch.object(g, "get_pipe", fake_pipe_factory(kind))
        p.start()
        self.addCleanup(p.stop)

    def opts(self, **kw):
        o = dict(g.DEFAULTS)
        o.update(duration=1, fps="10", out_dir=os.path.join(self.tmp, "out"))
        o.update(kw)
        return o

    def run_it(self, path=None, cancel=None, **kw):
        return g.process(path or self.img, self.opts(**kw), self.logs.append,
                         self.prog.append, cancel or threading.Event())


# ----------------------------------------------------------------- helpers/units
class TestHelpers(unittest.TestCase):
    def test_crop_wide_to_square(self):
        self.assertEqual(g.crop_to_aspect(Image.new("RGB", (1000, 500)), 1.0).size, (500, 500))

    def test_crop_tall_to_wide(self):
        self.assertEqual(g.crop_to_aspect(Image.new("RGB", (500, 1000)), 2.0).size, (500, 250))

    def test_crop_same_aspect_unchanged(self):
        self.assertEqual(g.crop_to_aspect(Image.new("RGB", (1600, 900)), 16 / 9).size, (1600, 900))

    def test_unique_names(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        p = os.path.join(d, "a.mp4")
        self.assertEqual(g.unique(p), p)
        open(p, "w").close()
        self.assertEqual(g.unique(p), os.path.join(d, "a_2.mp4"))
        open(os.path.join(d, "a_2.mp4"), "w").close()
        self.assertEqual(g.unique(p), os.path.join(d, "a_3.mp4"))

    def test_screen_size_is_positive(self):
        w, h = g.screen_size()
        self.assertTrue(w > 0 and h > 0)

    def test_defaults_are_valid_choices(self):
        d = g.DEFAULTS
        self.assertIn(d["format"], g.FORMATS)
        self.assertIn(d["size"], g.SIZES)
        self.assertIn(d["motion"], g.MOTIONS)
        self.assertIn(d["model"], g.MODELS)
        self.assertIn(d["fps"], ["15", "24", "30", "60"])
        self.assertEqual(set(g.EXTS), set(g.FORMATS))

    def test_every_option_has_a_widget(self):
        src = read_text(os.path.join(ROOT, "photo_to_3d_gui.py"))
        for key in g.DEFAULTS:
            self.assertRegex(src, r'(combo|check|slider|var)\([^\n]*"%s"' % key,
                             f"option '{key}' has no widget in the GUI")

    def test_models_are_depth_anything_v2(self):
        for name in g.MODELS.values():
            self.assertTrue(name.startswith("depth-anything/Depth-Anything-V2-"))


class TestSettings(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        p = mock.patch.object(g, "config_dir", return_value=os.path.join(self.tmp, g.APP))
        p.start()
        self.addCleanup(p.stop)

    def test_missing_file_gives_defaults(self):
        self.assertEqual(g.load_settings(), g.DEFAULTS)

    def test_round_trip(self):
        s = dict(g.DEFAULTS, fps="60", motion="Figure-8", strength=77.0)
        g.save_settings(s)
        self.assertEqual(g.load_settings(), s)

    def test_unknown_keys_ignored(self):
        g.save_settings({"fps": "24", "bogus": 1})
        loaded = g.load_settings()
        self.assertEqual(loaded["fps"], "24")
        self.assertNotIn("bogus", loaded)

    def test_missing_keys_filled_from_defaults(self):
        g.save_settings({"fps": "24"})
        self.assertEqual(g.load_settings()["motion"], g.DEFAULTS["motion"])

    def test_corrupt_file_gives_defaults(self):
        os.makedirs(os.path.dirname(g.settings_path()), exist_ok=True)
        with open(g.settings_path(), "w") as f:
            f.write("{not json")
        self.assertEqual(g.load_settings(), g.DEFAULTS)

    def test_settings_file_is_valid_json(self):
        g.save_settings(g.DEFAULTS)
        with open(g.settings_path()) as f:
            self.assertEqual(json.load(f), g.DEFAULTS)


# ----------------------------------------------------------------- conversion
class TestFormatsAndMotions(Base):
    def test_every_format_and_motion(self):
        for fmt in g.FORMATS:
            for motion in g.MOTIONS:
                with self.subTest(format=fmt, motion=motion):
                    r = self.run_it(format=fmt, motion=motion)
                    self.assertTrue(os.path.getsize(r["video"]) > 1000)
                    self.assertTrue(r["video"].endswith(g.EXTS[fmt]))
                    if fmt == "GIF":
                        self.assertEqual(gif_total_ms(r["video"]), 1000)   # 10 frames at 10 fps
                    else:
                        self.assertEqual(len(read_frames(r["video"])), 10)

    def test_frame_count_follows_duration_and_fps(self):
        r = self.run_it(duration=2, fps="15", format="GIF")
        self.assertEqual(gif_total_ms(r["video"]), 2000)       # exact despite 10 ms GIF steps
        r = self.run_it(duration=2, fps="15", format="MP4 (H.264)")
        self.assertEqual(len(read_frames(r["video"])), 30)

    def test_gif_fps_is_capped_at_50(self):
        r = self.run_it(format="GIF", fps="60")
        self.assertEqual(gif_total_ms(r["video"]), 1000)
        with Image.open(r["video"]) as im:
            delays = [f.info.get("duration", 0) for f in ImageSequence.Iterator(im)]
        self.assertTrue(all(d >= 20 for d in delays), delays)

    def test_gif_timing_exact_for_every_fps(self):
        for fps in ("15", "24", "30"):
            with self.subTest(fps=fps):
                r = self.run_it(format="GIF", fps=fps, duration=3)
                self.assertEqual(gif_total_ms(r["video"]), 3000)

    def test_gif_loops_forever_with_right_delay(self):
        r = self.run_it(format="GIF")
        with Image.open(r["video"]) as im:
            self.assertEqual(im.info.get("loop"), 0)
            self.assertEqual(im.info.get("duration"), 100)


class TestSizing(Base):
    def frame_shape(self, r):
        return read_frames(r["video"])[0].shape  # (h, w, 3)

    def test_large_photo_capped_to_selected_size(self):
        big = os.path.join(self.tmp, "big.jpg")
        make_image(big, 3001, 2001)
        r = self.run_it(path=big, size="1280 px")
        h, w, _ = self.frame_shape(r)
        self.assertEqual(max(h, w), 1280)
        self.assertTrue(h % 2 == 0 and w % 2 == 0)

    def test_small_photo_not_upscaled(self):
        small = os.path.join(self.tmp, "small.jpg")
        make_image(small, 400, 300)
        h, w, _ = self.frame_shape(self.run_it(path=small, size="1920 px (Full HD)"))
        self.assertEqual((w, h), (400, 300))

    def test_odd_dimensions_become_even(self):
        odd = os.path.join(self.tmp, "odd.png")
        make_image(odd, 501, 333)
        h, w, _ = self.frame_shape(self.run_it(path=odd))
        self.assertEqual((w, h), (500, 332))

    def test_gif_is_capped_at_960(self):
        wide = os.path.join(self.tmp, "wide.jpg")
        make_image(wide, 2000, 1000)
        r = self.run_it(path=wide, format="GIF", size="3840 px (4K)")
        with Image.open(r["video"]) as im:
            self.assertEqual(max(im.size), 960)

    def test_crop_to_screen_shape(self):
        with mock.patch.object(g, "screen_size", return_value=(1000, 500)):
            h, w, _ = self.frame_shape(self.run_it(crop_screen=True))
        self.assertEqual((w, h), (640, 320))

    def test_no_crop_keeps_photo_shape(self):
        h, w, _ = self.frame_shape(self.run_it(crop_screen=False))
        self.assertEqual((w, h), (640, 360))

    def test_rgba_png_and_grayscale_inputs(self):
        for mode in ("RGBA", "L", "P"):
            with self.subTest(mode=mode):
                p = os.path.join(self.tmp, f"in_{mode}.png")
                make_image(p, 320, 180, mode=mode)
                self.assertTrue(os.path.exists(self.run_it(path=p)["video"]))

    def test_exif_rotation_is_applied(self):
        p = os.path.join(self.tmp, "rot.jpg")
        im = Image.fromarray(np.zeros((200, 400, 3), np.uint8))
        exif = Image.Exif()
        exif[274] = 6  # rotate 90 degrees
        im.save(p, exif=exif)
        h, w, _ = self.frame_shape(self.run_it(path=p))
        self.assertGreater(h, w)


class TestDepthOptions(Base):
    def depth_row(self, **kw):
        r = self.run_it(blur=0.0, save_depth=True, **kw)
        d = cv2.imread(r["depth"], cv2.IMREAD_GRAYSCALE)
        return d[d.shape[0] // 2].astype(np.float32)

    def test_depth_map_saved_and_increasing(self):
        row = self.depth_row()
        self.assertLess(row[5], row[-5])

    def test_invert_reverses_depth(self):
        row = self.depth_row(invert=True)
        self.assertGreater(row[5], row[-5])

    def test_gamma_changes_contrast(self):
        mid1 = self.depth_row(gamma=1.0)[320]
        mid2 = self.depth_row(gamma=2.0)[320]
        self.assertAlmostEqual(mid1, 127, delta=10)
        self.assertAlmostEqual(mid2, 64, delta=10)

    def test_blur_smooths_depth(self):
        r0 = self.run_it(blur=0.0)
        r1 = self.run_it(blur=15.0)
        d0 = cv2.imread(r0["depth"], 0).astype(np.float32)
        d1 = cv2.imread(r1["depth"], 0).astype(np.float32)
        self.assertLessEqual(np.abs(np.diff(d1, axis=1)).max(), np.abs(np.diff(d0, axis=1)).max())

    def test_depth_not_saved_when_disabled(self):
        r = self.run_it(save_depth=False)
        self.assertNotIn("depth", r)
        self.assertEqual(glob.glob(os.path.join(self.tmp, "out", "*_depth.png")), [])

    def test_flat_depth_does_not_crash(self):
        self.patch_pipe("flat")
        self.assertTrue(os.path.exists(self.run_it()["video"]))


class TestMotionBehaviour(Base):
    def frames(self, **kw):
        return read_frames(self.run_it(**kw)["video"])

    def test_first_frame_is_unshifted_for_symmetric_motions(self):
        ref = np.array(Image.open(self.img).convert("RGB"))
        for motion in ("Horizontal sway", "Vertical sway", "Figure-8", "Zoom (dolly)"):
            with self.subTest(motion=motion):
                f0 = self.frames(motion=motion, quality=10.0)[0]
                self.assertLess(mad(f0, ref), 6.0)

    def test_stronger_motion_moves_more(self):
        weak = self.frames(motion="Horizontal sway", strength=10.0, quality=10.0)
        strong = self.frames(motion="Horizontal sway", strength=100.0, quality=10.0)
        self.assertGreater(mad(strong[0], strong[2]), mad(weak[0], weak[2]))

    def test_flat_depth_at_focus_is_static_but_depth_moves(self):
        moving = self.frames(motion="Horizontal sway", strength=100.0, quality=10.0)
        self.patch_pipe("flat")
        still = self.frames(motion="Horizontal sway", strength=100.0, quality=10.0, focus=0.0)
        self.assertLess(mad(still[0], still[2]), 1.0)
        self.assertGreater(mad(moving[0], moving[2]), 1.5)

    def test_reverse_direction_mirrors_the_loop(self):
        kw = dict(motion="Horizontal sway", strength=100.0, quality=10.0)
        fwd, rev = self.frames(**kw), self.frames(reverse=True, **kw)
        self.assertGreater(mad(fwd[1], rev[1]), 1.0)          # different at same index
        self.assertLess(mad(rev[1], fwd[9]), 1.0)             # reverse(i) == forward(n-i)

    def test_motion_types_look_different(self):
        outs = {m: self.frames(motion=m, strength=100.0, quality=10.0)[2] for m in g.MOTIONS}
        names = list(outs)
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                self.assertGreater(mad(outs[names[i]], outs[names[j]]), 0.2,
                                   f"{names[i]} and {names[j]} look identical")


class TestOutputsAndCallbacks(Base):
    def test_output_folder_created_and_used(self):
        r = self.run_it()
        self.assertEqual(r["folder"], os.path.join(self.tmp, "out"))
        self.assertTrue(r["video"].startswith(r["folder"]))

    def test_empty_out_dir_saves_next_to_photo(self):
        r = self.run_it(out_dir="")
        self.assertEqual(os.path.dirname(r["video"]), self.tmp)

    def test_never_overwrites_existing_output(self):
        a, b = self.run_it(), self.run_it()
        self.assertNotEqual(a["video"], b["video"])
        self.assertTrue(os.path.exists(a["video"]) and os.path.exists(b["video"]))

    def test_still_image_saved(self):
        r = self.run_it(save_still=True)
        with Image.open(r["still"]) as im:
            self.assertEqual(im.size, (640, 360))

    def test_no_still_by_default(self):
        self.assertNotIn("still", self.run_it())

    def test_progress_is_monotonic_and_completes(self):
        self.run_it()
        self.assertEqual(self.prog, sorted(self.prog))
        self.assertEqual(self.prog[-1], 1.0)
        self.assertTrue(all(0 <= p <= 1 for p in self.prog))

    def test_log_messages(self):
        self.run_it()
        text = "\n".join(self.logs)
        for word in ("Loading photo", "Estimating depth", "Rendering", "Done"):
            self.assertIn(word, text)

    def test_missing_photo_raises(self):
        with self.assertRaises(Exception):
            self.run_it(path=os.path.join(self.tmp, "nope.jpg"))

    def test_not_an_image_raises(self):
        bad = os.path.join(self.tmp, "bad.jpg")
        with open(bad, "w") as f:
            f.write("not an image")
        with self.assertRaises(Exception):
            self.run_it(path=bad)


class TestWallpaperSetting(Base):
    def test_sets_wallpaper_with_still_image(self):
        with mock.patch.object(g, "set_wallpaper") as sw:
            r = self.run_it(set_wallpaper=True)
        sw.assert_called_once_with(r["still"])
        self.assertTrue(os.path.exists(r["still"]))

    def test_does_not_touch_wallpaper_by_default(self):
        with mock.patch.object(g, "set_wallpaper") as sw:
            self.run_it()
        sw.assert_not_called()

    def test_wallpaper_failure_does_not_break_conversion(self):
        with mock.patch.object(g, "set_wallpaper", side_effect=OSError("no desktop")):
            r = self.run_it(set_wallpaper=True)
        self.assertTrue(os.path.exists(r["video"]))
        self.assertIn("Could not set wallpaper", "\n".join(self.logs))


class TestCancel(Base):
    def test_cancel_before_start(self):
        ev = threading.Event()
        ev.set()
        with self.assertRaises(g.Cancelled):
            self.run_it(cancel=ev)

    def test_cancel_during_render(self):
        ev = threading.Event()

        def prog(p):
            if p > 0.3:
                ev.set()
        with self.assertRaises(g.Cancelled):
            g.process(self.img, self.opts(duration=3), lambda m: None, prog, ev)
        # writer must have been closed, so the partial file can be removed
        for f in glob.glob(os.path.join(self.tmp, "out", "*")):
            os.remove(f)



# ----------------------------------------------------------------- cross-platform behaviour
class TestPlatforms(unittest.TestCase):
    def test_platform_names(self):
        for raw, want in (("win32", "windows"), ("cygwin", "linux"), ("darwin", "macos"),
                          ("linux", "linux"), ("freebsd13", "linux")):
            self.assertEqual(g.platform_name(raw), want, raw)

    def test_config_dir_per_os(self):
        join = os.path.join
        self.assertEqual(g.config_dir("win32", {"APPDATA": r"C:\A"}, "H"), join(r"C:\A", g.APP))
        self.assertEqual(g.config_dir("win32", {}, "H"), join("H", g.APP))
        self.assertEqual(g.config_dir("darwin", {}, "H"), join("H", "Library", "Application Support", g.APP))
        self.assertEqual(g.config_dir("linux", {}, "H"), join("H", ".config", g.APP))
        self.assertEqual(g.config_dir("linux", {"XDG_CONFIG_HOME": "X"}, "H"), join("X", g.APP))

    def test_open_path_uses_each_oss_opener(self):
        with mock.patch.object(g.subprocess, "Popen") as popen:
            g.open_path("/tmp/x", "darwin")
            self.assertEqual(popen.call_args[0][0], ["open", "/tmp/x"])
            g.open_path("/tmp/x", "linux")
            self.assertEqual(popen.call_args[0][0], ["xdg-open", "/tmp/x"])
        with mock.patch.object(g.os, "startfile", create=True) as sf:
            g.open_path("C:/x", "win32")
            sf.assert_called_once_with("C:/x")

    def test_open_path_never_raises(self):
        with mock.patch.object(g.subprocess, "Popen", side_effect=FileNotFoundError):
            g.open_path("/tmp/x", "linux")

    def test_screen_size_override(self):
        with mock.patch.object(g, "_SCREEN", (2560, 1440)):
            self.assertEqual(g.screen_size(), (2560, 1440))
        g.set_screen_size(1366, 768)
        self.addCleanup(setattr, g, "_SCREEN", None)
        self.assertEqual(g.screen_size(), (1366, 768))

    def test_pick_device(self):
        def torch(cuda=False, mps=None):
            t = types.SimpleNamespace(cuda=types.SimpleNamespace(is_available=lambda: cuda))
            if mps is not None:
                t.backends = types.SimpleNamespace(mps=types.SimpleNamespace(is_available=lambda: mps))
            return t
        self.assertEqual(g.pick_device(torch(cuda=True), False), -1)
        self.assertEqual(g.pick_device(torch(cuda=True), True), 0)
        self.assertEqual(g.pick_device(torch(mps=True), True), "mps")
        self.assertEqual(g.pick_device(torch(mps=False), True), -1)
        self.assertEqual(g.pick_device(torch(), True), -1)          # old torch without backends
        self.assertEqual(g.pick_device(torch(cuda=True, mps=True), True), 0)

    def test_gpu_flag_off_never_picks_gpu_in_get_pipe(self):
        fake_torch = types.ModuleType("torch")
        fake_torch.cuda = types.SimpleNamespace(is_available=lambda: True)
        fake_tf = types.ModuleType("transformers")
        fake_tf.pipeline = mock.MagicMock(return_value="P")
        with mock.patch.dict(sys.modules, {"torch": fake_torch, "transformers": fake_tf}), \
             mock.patch.dict(g._pipes, clear=True):
            g.get_pipe("Small (fast)", False)
            self.assertEqual(fake_tf.pipeline.call_args[1]["device"], -1)


class TestSetWallpaperEverywhere(unittest.TestCase):
    PATH = os.path.abspath("/tmp/my photo_still.jpg")

    def cmds(self, desktop, platform="linux", have=lambda c: True):
        return g.wallpaper_commands(self.PATH, desktop, platform, have)

    def test_macos_uses_osascript(self):
        c = self.cmds("", "darwin")
        self.assertEqual(c[0][:2], ["osascript", "-e"])
        self.assertIn(self.PATH, c[0][2])
        self.assertIn("every desktop", c[0][2])

    def test_macos_path_with_quotes_is_escaped(self):
        c = g.wallpaper_commands('/tmp/a"b.jpg', "", "darwin")
        self.assertIn('a\\"b.jpg', c[0][2])

    def test_gnome_family_sets_light_and_dark(self):
        for d in ("GNOME", "ubuntu:GNOME", "Budgie:GNOME", "Pop", "Unity"):
            c = self.cmds(d)
            keys = [x[3] for x in c]
            self.assertIn("picture-uri", keys, d)
            self.assertIn("picture-uri-dark", keys, d)
            self.assertTrue(c[0][4].startswith("file://"))
            self.assertIn("%20", c[0][4])          # spaces are URL-encoded

    def test_kde_xfce_mate_cinnamon(self):
        self.assertEqual(self.cmds("KDE")[0][0], "plasma-apply-wallpaperimage")
        self.assertEqual(self.cmds("XFCE")[0][0], "xfconf-query")
        self.assertEqual(self.cmds("MATE")[0][3], "picture-filename")
        self.assertIn("cinnamon", self.cmds("X-Cinnamon")[0][2])
        self.assertEqual(self.cmds("X-Cinnamon")[0][3], "picture-uri")

    def test_unknown_desktop_falls_back_to_feh_or_nothing(self):
        self.assertEqual(self.cmds("i3", have=lambda c: c == "feh")[0][0], "feh")
        self.assertEqual(self.cmds("i3", have=lambda c: False), [])

    def test_no_desktop_variable_uses_gsettings_when_present(self):
        self.assertEqual(self.cmds("", have=lambda c: c == "gsettings")[0][0], "gsettings")

    def test_windows_calls_win32_api(self):
        fake = mock.MagicMock()
        with mock.patch.object(g, "ctypes", fake):
            g.set_wallpaper(self.PATH, "win32")
        fake.windll.user32.SystemParametersInfoW.assert_called_once_with(20, 0, self.PATH, 3)

    def test_linux_runs_every_command(self):
        with mock.patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": "GNOME"}), \
             mock.patch.object(g.shutil, "which", return_value="/usr/bin/x"), \
             mock.patch.object(g.subprocess, "run") as run:
            g.set_wallpaper(self.PATH, "linux")
        self.assertEqual(run.call_count, 3)

    def test_unsupported_desktop_raises_clear_error(self):
        with mock.patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": "i3"}), \
             mock.patch.object(g.shutil, "which", return_value=None):
            with self.assertRaisesRegex(RuntimeError, "not supported"):
                g.set_wallpaper(self.PATH, "linux")

    def test_command_failure_propagates(self):
        with mock.patch.dict(os.environ, {"XDG_CURRENT_DESKTOP": "KDE"}), \
             mock.patch.object(g.shutil, "which", return_value="/x"), \
             mock.patch.object(g.subprocess, "run", side_effect=g.subprocess.CalledProcessError(1, "x")):
            with self.assertRaises(g.subprocess.CalledProcessError):
                g.set_wallpaper(self.PATH, "linux")


# ----------------------------------------------------------------- installer hook
class TestDownloadModelHook(unittest.TestCase):
    def run_main(self, args, **kw):
        with mock.patch.object(sys, "argv", ["PhotoTo3D.exe"] + args), \
             mock.patch.object(g, "get_pipe", **kw) as gp, \
             mock.patch.object(g.tk, "Tk", side_effect=AssertionError("GUI must not open"), create=True):
            g.main()
        return gp

    def test_model_sizes_map_to_labels(self):
        for arg, label in (("small", "Small (fast)"), ("base", "Base (balanced)"),
                           ("large", "Large (best quality, slow)"), ("LARGE", "Large (best quality, slow)"),
                           ("whatever", "Small (fast)")):
            with self.subTest(arg=arg):
                gp = self.run_main(["--download-model", arg])
                gp.assert_called_once_with(label, False)

    def test_download_failure_is_swallowed(self):
        self.run_main(["--download-model", "small"], side_effect=RuntimeError("offline"))


class TestPipeCache(unittest.TestCase):
    def test_model_loaded_once_per_choice(self):
        fake_torch = types.ModuleType("torch")
        fake_torch.cuda = types.SimpleNamespace(is_available=lambda: False)
        fake_tf = types.ModuleType("transformers")
        pipeline = mock.MagicMock(return_value="PIPE")
        fake_tf.pipeline = pipeline
        with mock.patch.dict(sys.modules, {"torch": fake_torch, "transformers": fake_tf}), \
             mock.patch.dict(g._pipes, clear=True):
            self.assertEqual(g.get_pipe("Base (balanced)", True), "PIPE")
            g.get_pipe("Base (balanced)", True)
            self.assertEqual(pipeline.call_count, 1)
            pipeline.assert_called_with("depth-estimation", model=g.MODELS["Base (balanced)"], device=-1)
            g.get_pipe("Large (best quality, slow)", True)
            self.assertEqual(pipeline.call_count, 2)

    def test_gpu_used_only_when_available_and_enabled(self):
        fake_torch = types.ModuleType("torch")
        fake_torch.cuda = types.SimpleNamespace(is_available=lambda: True)
        fake_tf = types.ModuleType("transformers")
        pipeline = mock.MagicMock(return_value="PIPE")
        fake_tf.pipeline = pipeline
        with mock.patch.dict(sys.modules, {"torch": fake_torch, "transformers": fake_tf}), \
             mock.patch.dict(g._pipes, clear=True):
            g.get_pipe("Small (fast)", True)
            self.assertEqual(pipeline.call_args[1]["device"], 0)
            g.get_pipe("Small (fast)", False)
            self.assertEqual(pipeline.call_args[1]["device"], -1)


# ----------------------------------------------------------------- installer script
class TestInstallerScript(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.iss = read_text(os.path.join(ROOT, "installer.iss"))

    def section(self, name):
        m = re.search(r"^\[%s\]\s*$(.*?)(?=^\[|\Z)" % name, self.iss, re.S | re.M)
        self.assertIsNotNone(m, f"[{name}] section missing")
        return [ln for ln in m.group(1).splitlines() if ln.strip() and not ln.strip().startswith(";")]

    def test_has_all_sections(self):
        for s in ("Setup", "Types", "Components", "Tasks", "Files", "Icons", "Registry", "Run"):
            self.section(s)

    def test_app_identity(self):
        self.assertRegex(self.iss, r"AppId=\{\{[0-9A-F-]{36}\}")
        self.assertIn("OutputBaseFilename=PhotoTo3D_Setup", self.iss)
        self.assertIn("PrivilegesRequired=lowest", self.iss)
        self.assertIn("PrivilegesRequiredOverridesAllowed=dialog", self.iss)

    def test_components_offered(self):
        text = "\n".join(self.section("Components"))
        for c in ("main", "model_small", "model_base", "model_large"):
            self.assertIn(f'Name: "{c}"', text)

    def test_tasks_offered(self):
        text = "\n".join(self.section("Tasks"))
        self.assertIn('Name: "desktopicon"', text)
        self.assertIn('Name: "contextmenu"', text)

    def test_files_come_from_pyinstaller_output(self):
        text = "\n".join(self.section("Files"))
        self.assertIn(r"dist\PhotoTo3D\*", text)
        self.assertIn("recursesubdirs", text)

    def test_context_menu_registered_for_each_photo_type(self):
        reg = "\n".join(self.section("Registry"))
        exts = set(re.findall(r"SystemFileAssociations\\(\.\w+)\\shell\\PhotoTo3D\"", reg))
        self.assertEqual(exts, {".jpg", ".jpeg", ".png", ".webp", ".bmp"})
        self.assertEqual(reg.count("uninsdeletekey"), 5)
        self.assertEqual(reg.count('""%1""'), 5)
        self.assertEqual(reg.count("Tasks: contextmenu"), 10)
        self.assertIn("Root: HKA", reg)

    def test_every_registered_type_is_openable_in_the_app(self):
        src = read_text(os.path.join(ROOT, "photo_to_3d_gui.py"))
        for ext in (".jpg", ".jpeg", ".png", ".webp", ".bmp"):
            self.assertIn("*" + ext, src)

    def test_model_downloads_match_app_and_components(self):
        runs = self.section("Run")
        comps = set(re.findall(r'Name: "(\w+)"', "\n".join(self.section("Components"))))
        seen = set()
        for ln in runs:
            m = re.search(r'--download-model (\w+)', ln)
            if not m:
                continue
            size = m.group(1)
            seen.add(size)
            self.assertIn("runasoriginaluser", ln)
            self.assertIn(f"Components: model_{size}", ln)
            self.assertIn(f"model_{size}", comps)
        self.assertEqual(seen, {"small", "base", "large"})

    def test_launch_after_install_option(self):
        last = self.section("Run")[-1]
        self.assertIn("postinstall", last)
        self.assertIn("skipifsilent", last)

    def test_exe_name_matches_build(self):
        bat = read_text(os.path.join(ROOT, "build_all.bat"))
        self.assertIn('#define MyAppExe "PhotoTo3D.exe"', self.iss)
        self.assertIn("--name PhotoTo3D", bat)


# ----------------------------------------------------------------- build scripts
class TestBuildScripts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bats = sorted(glob.glob(os.path.join(ROOT, "*.bat")))
        with open(os.path.join(ROOT, "build_all.bat"), "rb") as f:
            cls.raw = f.read()
        cls.text = cls.raw.decode("utf-8")

    def test_bat_files_use_windows_line_endings(self):
        self.assertTrue(self.bats)
        for p in self.bats:
            with open(p, "rb") as f:
                data = f.read()
            self.assertEqual(data.count(b"\n"), data.count(b"\r\n"), f"{os.path.basename(p)} has LF-only lines")

    def test_bat_files_are_plain_ascii(self):
        for p in self.bats:
            with open(p, "rb") as f:
                f.read().decode("ascii")

    def test_every_goto_and_call_label_exists(self):
        for p in self.bats:
            t = read_text(p)
            defined = re.findall(r"^:(\w+)\s*$", t, re.M)
            self.assertEqual(len(defined), len(set(defined)), f"duplicate label in {os.path.basename(p)}")
            used = set(re.findall(r"(?:goto|call)\s+:(\w+)", t, re.I)) - {"eof"}
            self.assertEqual(used - set(defined), set(), f"undefined label in {os.path.basename(p)}")

    def test_files_it_needs_are_present(self):
        for name in ("photo_to_3d_gui.py", "installer.iss"):
            self.assertTrue(os.path.exists(os.path.join(ROOT, name)))
            self.assertIn(name, self.text)

    def test_installs_missing_tools_automatically(self):
        self.assertIn("winget install -e --id Python.Python.3.12", self.text)
        self.assertIn("winget install -e --id JRSoftware.InnoSetup", self.text)
        self.assertIn("--accept-package-agreements", self.text)

    def test_python_dependencies_listed(self):
        for pkg in ("torch", "transformers", "pillow", "numpy", "opencv-python",
                    "imageio", "imageio-ffmpeg", "pyinstaller"):
            self.assertRegex(self.text, r"pip install [^\r\n]*\b%s\b" % re.escape(pkg))

    def test_pyinstaller_flags(self):
        for flag in ("--windowed", "--onedir", "--collect-all transformers", "--collect-all torch",
                     "--collect-all imageio_ffmpeg", "--collect-all tokenizers", "--collect-all safetensors"):
            self.assertIn(flag, self.text)

    def test_supports_switches(self):
        for sw in ("/rebuild", "/silent", "/skiptests"):
            self.assertIn(sw, self.text)

    def test_runs_tests_before_building(self):
        self.assertIn("unittest discover", self.text)
        self.assertLess(self.text.index("unittest discover"), self.text.index("pyinstaller.exe"))

    def test_gui_imports_are_all_installed_by_the_build(self):
        src = read_text(os.path.join(ROOT, "photo_to_3d_gui.py"))
        third_party = {"numpy": "numpy", "cv2": "opencv-python", "imageio": "imageio",
                       "PIL": "pillow", "torch": "torch", "transformers": "transformers"}
        for mod, pkg in third_party.items():
            if re.search(r"^\s*(import|from)\s+%s\b" % mod, src, re.M):
                self.assertIn(pkg, self.text, f"{mod} used but {pkg} not installed by build")


class TestSourceQuality(unittest.TestCase):
    def test_python_files_compile(self):
        for p in glob.glob(os.path.join(ROOT, "*.py")) + glob.glob(os.path.join(ROOT, "tests", "*.py")):
            with open(p, encoding="utf-8") as f:
                compile(f.read(), p, "exec")

    def test_windowed_app_survives_missing_stdio(self):
        src = read_text(os.path.join(ROOT, "photo_to_3d_gui.py"))
        self.assertIn("sys.stdout is None", src)
        self.assertIn("sys.stderr is None", src)



# ----------------------------------------------------------------- install / uninstall scripts
class TestInstallUninstallScripts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inst = read_text(os.path.join(ROOT, "install.bat"))
        cls.uninst = read_text(os.path.join(ROOT, "uninstall.bat"))
        cls.iss = read_text(os.path.join(ROOT, "installer.iss"))
        cls.build = read_text(os.path.join(ROOT, "build_all.bat"))

    def var(self, text, name):
        m = re.search(r'^set "%s=(.*)"\s*$' % name, text, re.M)
        self.assertIsNotNone(m, f"{name} not set")
        return m.group(1)

    def test_install_options(self):
        for sw in ("/silent", "/nodesktop", "/nocontext", "/allusers", "/model", "/dir"):
            self.assertIn(sw, self.inst)

    def test_uninstall_options(self):
        for sw in ("/silent", "/purge", "/_tmp"):
            self.assertIn(sw, self.uninst)

    def test_same_identity_in_both_scripts_and_inno(self):
        for name in ("EXE", "APPNAME", "UNKEY"):
            self.assertEqual(self.var(self.inst, name), self.var(self.uninst, name))
        self.assertIn('#define MyAppName "%s"' % self.var(self.inst, "APPNAME"), self.iss)
        self.assertIn('#define MyAppExe "%s"' % self.var(self.inst, "EXE"), self.iss)

    def test_same_photo_types_everywhere(self):
        pat = r"for %%[A-Z] in \(([^)]*)\) do"
        inst_exts = [set(m.split()) for m in re.findall(pat, self.inst) if m.startswith(".")]
        un_exts = [set(m.split()) for m in re.findall(pat, self.uninst) if m.startswith(".")]
        iss_exts = set(re.findall(r"SystemFileAssociations\\(\.\w+)\\shell\\PhotoTo3D\"", self.iss))
        self.assertEqual(inst_exts, [iss_exts])
        self.assertEqual(un_exts, [iss_exts])

    def test_context_menu_matches_inno_installer(self):
        for text in (self.inst, self.uninst):
            self.assertIn(r"shell\PhotoTo3D", text)
        self.assertIn("Convert to 3D wallpaper", self.inst)
        self.assertIn("Convert to 3D wallpaper", self.iss)

    def test_uninstall_removes_both_user_and_machine_registrations(self):
        for hive in ("HKCU", "HKLM"):
            self.assertIn(hive, self.uninst)
            self.assertRegex(self.uninst, r"reg delete \"%s\\%%UNKEY%%\"" % hive)

    def test_install_registers_a_working_uninstall_entry(self):
        for value in ("DisplayName", "InstallLocation", "UninstallString", "QuietUninstallString", "DisplayIcon"):
            self.assertIn(f"/v {value}", self.inst)
        self.assertIn("uninstall.bat", self.inst)
        self.assertIn("/silent", self.inst[self.inst.index("QuietUninstallString"):][:200])

    def test_install_ships_the_uninstaller(self):
        self.assertTrue(os.path.exists(os.path.join(ROOT, "uninstall.bat")))
        self.assertRegex(self.inst, r'copy /y "%~dp0uninstall\.bat" "%DEST%\\uninstall\.bat"')

    def test_install_only_ever_mirrors_into_a_phototo3d_folder(self):
        self.assertIn('set "DEST=%PARENT%\\PhotoTo3D"', self.inst)
        self.assertIn("robocopy", self.inst)
        self.assertRegex(self.inst, r"robocopy [^\r\n]*/MIR")

    def test_uninstall_will_only_delete_a_phototo3d_folder(self):
        self.assertIn(r'"%DEST:~-10%"=="\PhotoTo3D"', self.uninst)
        self.assertLess(self.uninst.index("DEST:~-10"), self.uninst.index("rmdir /s /q \"%DEST%\""))
        self.assertEqual(len(r"\PhotoTo3D"), 10)

    def test_uninstall_runs_from_a_temp_copy_so_it_can_delete_itself(self):
        self.assertIn("photo3d_uninstall.bat", self.uninst)
        self.assertIn('del "%~f0"', self.uninst)

    def test_model_choices_match_the_app(self):
        for size in ("small", "base", "large"):
            self.assertIn(f'"%MODEL%"=="{size}"', self.inst)
        self.assertIn("--download-model %MODEL%", self.inst)

    def test_purge_deletes_exactly_the_models_the_app_downloads(self):
        sizes = set(re.search(r"for %%M in \(([^)]*)\)", self.uninst).group(1).split())
        from_app = set()
        for name in g.MODELS.values():
            m = re.fullmatch(r"depth-anything/Depth-Anything-V2-(\w+)-hf", name)
            self.assertIsNotNone(m, name)
            from_app.add(m.group(1))
        self.assertEqual(sizes, from_app)
        self.assertIn("models--depth-anything--Depth-Anything-V2-%%M-hf", self.uninst)

    def test_purge_removes_the_settings_folder_the_app_writes(self):
        self.assertIn("%APPDATA%" + chr(92) + g.APP, self.uninst)

    def test_all_users_install_checks_for_admin(self):
        self.assertIn("net session", self.inst)
        self.assertIn("HKLM", self.inst)
        self.assertIn("%ProgramFiles%", self.inst)

    def test_build_all_can_install_when_done(self):
        self.assertIn("/install", self.build)
        self.assertIn('call "%~dp0install.bat" /silent', self.build)

    def test_installed_user_files_are_not_touched(self):
        self.assertIn("were not touched", self.uninst)
        # the uninstaller must never delete converted output
        self.assertNotIn("*.mp4", self.uninst)



# ----------------------------------------------------------------- packaging for every OS
import importlib

BASH = shutil.which("bash")
POSIX = os.name == "posix" and BASH is not None


def kit(name):
    return os.path.join(ROOT, name)


class TestRequirements(unittest.TestCase):
    def test_requirements_cover_every_third_party_import(self):
        reqs = read_text(kit("requirements.txt")).split()
        src = read_text(kit("photo_to_3d_gui.py"))
        for mod, pkg in {"numpy": "numpy", "cv2": "opencv-python-headless", "imageio": "imageio",
                         "PIL": "pillow", "torch": "torch", "transformers": "transformers"}.items():
            if re.search(r"^\s*(import|from)\s+%s\b" % mod, src, re.M):
                self.assertIn(pkg, reqs, f"{mod} used but {pkg} missing from requirements.txt")
        self.assertIn("imageio-ffmpeg", reqs)          # bundled ffmpeg for MP4/WebM on every OS

    def test_build_requirements_add_pyinstaller(self):
        text = read_text(kit("requirements-build.txt"))
        self.assertIn("-r requirements.txt", text)
        self.assertIn("pyinstaller", text)

    def test_no_gui_opencv_anywhere(self):
        # the GUI build of OpenCV needs libGL on Linux; headless works everywhere
        for name in ("requirements.txt", "build_all.bat", "run_tests.bat"):
            self.assertNotRegex(read_text(kit(name)), r"opencv-python(?!-headless)", name)


class TestShellScripts(unittest.TestCase):
    SCRIPTS = ["install.sh", "uninstall.sh", "build_all.sh", "run_from_source.sh"]

    def test_scripts_exist_with_unix_line_endings_and_shebang(self):
        for n in self.SCRIPTS:
            with open(kit(n), "rb") as f:
                data = f.read()
            self.assertTrue(data.startswith(b"#!/usr/bin/env bash\n"), n)
            self.assertNotIn(b"\r", data, f"{n} has Windows line endings")

    @unittest.skipUnless(POSIX, "bash not available")
    def test_scripts_have_valid_bash_syntax(self):
        for n in self.SCRIPTS:
            r = subprocess.run([BASH, "-n", kit(n)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f"{n}: {r.stderr}")

    @unittest.skipUnless(POSIX, "bash not available")
    def test_help_and_bad_options(self):
        for n in ("install.sh", "uninstall.sh"):
            r = subprocess.run([BASH, kit(n), "--help"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, n)
            self.assertIn("--", r.stdout)
        for args in (["--bogus"], ["--model", "huge"], ["--model"]):
            r = subprocess.run([BASH, kit("install.sh")] + args, capture_output=True, text=True)
            self.assertNotEqual(r.returncode, 0, args)

    def test_build_script_flow(self):
        t = read_text(kit("build_all.sh"))
        for needle in ("python3.12", "brew install python@3.12", "apt-get install", "dnf install", "pacman -S",
                       "zypper install", "download.pytorch.org/whl/cpu", "requirements-build.txt",
                       "unittest discover", "xvfb-run", "python build.py", "--install", "--skip-tests", "--cuda"):
            self.assertIn(needle, t)
        self.assertLess(t.index("unittest discover"), t.index("python build.py"))

    def test_run_from_source_scripts(self):
        self.assertIn("requirements.txt", read_text(kit("run_from_source.sh")))
        self.assertIn("photo_to_3d_gui.py", read_text(kit("run_from_source.sh")))
        bat = read_text(kit("run_from_source.bat"))
        self.assertIn("requirements.txt", bat)
        self.assertIn("photo_to_3d_gui.py", bat)


@unittest.skipUnless(POSIX and os.name == "posix", "needs bash on a Unix system")
class TestInstallUninstallUnix(unittest.TestCase):
    """Runs the real install.sh / uninstall.sh against a fake build, in a throwaway HOME."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.home = os.path.join(self.tmp, "home")
        os.makedirs(os.path.join(self.home, "Desktop"))
        self.fake_exe = '#!/bin/sh\nfor a in "$@"; do echo "[$a]"; done\n'
        # fake Linux build: folder with executable + a library file
        self.linux_src = os.path.join(self.tmp, "src", "PhotoTo3D")
        os.makedirs(os.path.join(self.linux_src, "_internal"))
        self._exe(os.path.join(self.linux_src, "PhotoTo3D"))
        # fake macOS build
        self.mac_src = os.path.join(self.tmp, "src", "PhotoTo3D.app")
        os.makedirs(os.path.join(self.mac_src, "Contents", "MacOS"))
        self._exe(os.path.join(self.mac_src, "Contents", "MacOS", "PhotoTo3D"))

    def _exe(self, path):
        with open(path, "w") as f:
            f.write(self.fake_exe)
        os.chmod(path, 0o755)

    def run_script(self, script, args, osname="Linux", stdin=subprocess.DEVNULL, extra_env=None):
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("XDG_", "HF_", "HUGGINGFACE")) and k not in ("DISPLAY",)}
        env.update(HOME=self.home, PHOTO3D_FORCE_OS=osname)
        env.update(extra_env or {})
        return subprocess.run([BASH, kit(script)] + args, env=env, stdin=stdin,
                              capture_output=True, text=True, timeout=120)

    # ---------- Linux ----------
    @property
    def L(self):
        d = os.path.join(self.home, ".local", "share")
        return types.SimpleNamespace(
            app=os.path.join(d, "PhotoTo3D"), exe=os.path.join(d, "PhotoTo3D", "PhotoTo3D"),
            link=os.path.join(self.home, ".local", "bin", "phototo3d"),
            entry=os.path.join(d, "applications", "phototo3d.desktop"),
            desk=os.path.join(self.home, "Desktop", "Photo to 3D Wallpaper.desktop"),
            naut=os.path.join(d, "nautilus", "scripts", "Convert to 3D wallpaper"),
            kio=os.path.join(d, "kio", "servicemenus", "phototo3d.desktop"),
            nemo=os.path.join(d, "nemo", "actions", "phototo3d.nemo_action"))

    def linux_install(self, *extra):
        r = self.run_script("install.sh", ["--src", self.linux_src] + list(extra))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        return r

    def test_linux_install_creates_everything(self):
        self.linux_install()
        L = self.L
        self.assertTrue(os.access(L.exe, os.X_OK))
        self.assertTrue(os.path.isfile(os.path.join(L.app, "_internal")) or os.path.isdir(os.path.join(L.app, "_internal")))
        self.assertEqual(os.path.realpath(L.link), os.path.realpath(L.exe))
        entry = read_text(L.entry)
        self.assertIn('Exec="%s" %%F' % L.exe, entry)
        for mime in ("image/jpeg", "image/png", "image/webp", "image/bmp"):
            self.assertIn(mime, entry)
        for f in (L.desk, L.naut, L.kio, L.nemo):
            self.assertTrue(os.path.exists(f), f)
        self.assertTrue(os.access(L.naut, os.X_OK))
        self.assertIn("Convert to 3D wallpaper", read_text(L.kio))
        self.assertIn("jpg;jpeg;png;webp;bmp;", read_text(L.nemo))

    def test_linux_install_ships_uninstaller(self):
        self.linux_install()
        self.assertTrue(os.access(os.path.join(self.L.app, "uninstall.sh"), os.X_OK) or
                        os.path.exists(os.path.join(self.L.app, "uninstall.sh")))

    def test_nautilus_script_passes_every_selected_file_even_with_spaces(self):
        self.linux_install()
        env = dict(os.environ, NAUTILUS_SCRIPT_SELECTED_FILE_PATHS="/a b/one.jpg\n/c/two.png\n")
        r = subprocess.run([BASH, self.L.naut], env=env, capture_output=True, text=True)
        self.assertEqual(r.stdout.split("\n")[:2], ["[/a b/one.jpg]", "[/c/two.png]"])

    def test_linux_install_options(self):
        self.linux_install("--no-desktop", "--no-context")
        self.assertFalse(os.path.exists(self.L.desk))
        self.assertFalse(os.path.exists(self.L.naut))
        self.assertTrue(os.path.exists(self.L.entry))

    def test_linux_model_download_hook_is_called(self):
        r = self.linux_install("--model", "base")
        self.assertIn("[--download-model]", r.stdout)
        self.assertIn("[base]", r.stdout)

    def test_reinstall_upgrades_and_removes_stale_files(self):
        self.linux_install()
        stale = os.path.join(self.L.app, "old_file.so")
        open(stale, "w").close()
        self.linux_install()
        self.assertFalse(os.path.exists(stale))
        self.assertTrue(os.access(self.L.exe, os.X_OK))

    def test_linux_missing_source_gives_clear_error(self):
        r = self.run_script("install.sh", ["--src", os.path.join(self.tmp, "nope")])
        self.assertNotEqual(r.returncode, 0)

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "would really install system-wide when run as root")
    def test_all_users_install_needs_root(self):
        r = self.run_script("install.sh", ["--all", "--src", self.linux_src])
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("root", r.stdout + r.stderr)

    def keep_files(self):
        keep = [os.path.join(self.home, "Desktop", "notes.txt"),
                os.path.join(self.home, "Pictures", "holiday_3d.mp4"),
                os.path.join(self.home, ".cache", "huggingface", "hub", "models--other--keep", "w.bin")]
        for k in keep:
            os.makedirs(os.path.dirname(k), exist_ok=True)
            open(k, "w").close()
        return keep

    def test_linux_uninstall_removes_only_what_install_made(self):
        keep = self.keep_files()
        self.linux_install()
        r = self.run_script("uninstall.sh", ["--yes"])
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        L = self.L
        for f in (L.app, L.link, L.entry, L.desk, L.naut, L.kio, L.nemo):
            self.assertFalse(os.path.lexists(f), f)
        for k in keep:
            self.assertTrue(os.path.exists(k), f"uninstall deleted {k}")

    def test_purge_removes_settings_and_only_our_models(self):
        keep = self.keep_files()
        cfg = os.path.join(self.home, ".config", "PhotoTo3D", "settings.json")
        os.makedirs(os.path.dirname(cfg))
        open(cfg, "w").close()
        hub = os.path.join(self.home, ".cache", "huggingface", "hub")
        ours = [os.path.join(hub, f"models--depth-anything--Depth-Anything-V2-{n}-hf") for n in ("Small", "Base", "Large")]
        for d in ours:
            os.makedirs(d)
        self.linux_install()
        # without --purge: settings and models stay
        self.run_script("uninstall.sh", ["--yes"])
        self.assertTrue(os.path.exists(cfg) and all(os.path.isdir(d) for d in ours))
        self.linux_install()
        self.run_script("uninstall.sh", ["--yes", "--purge"])
        self.assertFalse(os.path.exists(os.path.dirname(cfg)))
        self.assertFalse(any(os.path.exists(d) for d in ours))
        for k in keep:
            self.assertTrue(os.path.exists(k), k)

    def test_uninstall_without_yes_and_no_terminal_cancels(self):
        self.linux_install()
        r = self.run_script("uninstall.sh", [])
        self.assertEqual(r.returncode, 0)
        self.assertIn("Cancelled", r.stdout)
        self.assertTrue(os.path.exists(self.L.exe))

    def test_uninstall_when_not_installed(self):
        r = self.run_script("uninstall.sh", ["--yes"])
        self.assertEqual(r.returncode, 1)
        self.assertIn("not installed", r.stdout)

    def test_uninstall_can_run_from_inside_the_installed_folder(self):
        self.linux_install()
        inner = os.path.join(self.L.app, "uninstall.sh")
        env = dict(os.environ, HOME=self.home, PHOTO3D_FORCE_OS="Linux")
        for k in [k for k in env if k.startswith(("XDG_", "HF_"))]:
            del env[k]
        r = subprocess.run([BASH, inner, "--yes"], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(self.L.app))

    def test_xdg_data_home_is_respected(self):
        custom = os.path.join(self.tmp, "xdg")
        r = self.run_script("install.sh", ["--src", self.linux_src, "--no-desktop"],
                            extra_env={"XDG_DATA_HOME": custom})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.access(os.path.join(custom, "PhotoTo3D", "PhotoTo3D"), os.X_OK))
        r = self.run_script("uninstall.sh", ["--yes"], extra_env={"XDG_DATA_HOME": custom})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(os.path.join(custom, "PhotoTo3D")))

    # ---------- macOS (simulated on any Unix) ----------
    def test_macos_install_and_uninstall(self):
        app = os.path.join(self.home, "Applications", "PhotoTo3D.app")
        link = os.path.join(self.home, "Desktop", "Photo to 3D Wallpaper")
        r = self.run_script("install.sh", ["--src", self.mac_src, "--model", "large"], osname="Darwin")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(os.access(os.path.join(app, "Contents", "MacOS", "PhotoTo3D"), os.X_OK))
        self.assertTrue(os.path.islink(link))
        self.assertIn("[--download-model]", r.stdout)
        cfg = os.path.join(self.home, "Library", "Application Support", "PhotoTo3D")
        os.makedirs(cfg)
        keep = os.path.join(self.home, "Desktop", "notes.txt")
        open(keep, "w").close()
        r = self.run_script("uninstall.sh", ["--yes", "--purge"], osname="Darwin")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertFalse(os.path.exists(app))
        self.assertFalse(os.path.lexists(link))
        self.assertFalse(os.path.exists(cfg))
        self.assertTrue(os.path.exists(keep))

    def test_macos_no_desktop_option(self):
        self.run_script("install.sh", ["--src", self.mac_src, "--no-desktop"], osname="Darwin")
        self.assertFalse(os.path.lexists(os.path.join(self.home, "Desktop", "Photo to 3D Wallpaper")))

    def test_unsupported_os_message(self):
        r = self.run_script("install.sh", ["--src", self.linux_src], osname="Haiku")
        self.assertNotEqual(r.returncode, 0)


class TestBuildPy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.b = importlib.import_module("build")

    def test_target_names(self):
        t = self.b.target
        self.assertEqual(t("Windows", "AMD64"), "windows-x64")
        self.assertEqual(t("Darwin", "arm64"), "macos-arm64")
        self.assertEqual(t("Darwin", "x86_64"), "macos-x64")
        self.assertEqual(t("Linux", "x86_64"), "linux-x64")
        self.assertEqual(t("Linux", "aarch64"), "linux-arm64")

    def test_pyinstaller_flags(self):
        for system in ("Windows", "Darwin", "Linux"):
            cmd = self.b.pyinstaller_command(system)
            for flag in ("--windowed", "--onedir", "--noconfirm", "--clean"):
                self.assertIn(flag, cmd)
            self.assertEqual(cmd[-1], "photo_to_3d_gui.py")
            for pkg in ("transformers", "torch", "tokenizers", "safetensors", "imageio_ffmpeg", "imageio"):
                self.assertIn(pkg, cmd)
            self.assertEqual("--osx-bundle-identifier" in cmd, system == "Darwin")

    def test_light_build_skips_the_ai_libraries(self):
        cmd = self.b.pyinstaller_command("Linux", light=True)
        self.assertNotIn("torch", cmd)
        self.assertIn("imageio_ffmpeg", cmd)

    def test_matches_the_windows_batch_build(self):
        bat = read_text(kit("build_all.bat"))
        for pkg in self.b.ALWAYS + self.b.HEAVY:
            self.assertIn("--collect-all " + pkg, bat)

    def test_dry_run_prints_plan_without_building(self):
        r = subprocess.run([sys.executable, kit("build.py"), "--dry-run"], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        plan = json.loads(r.stdout)
        self.assertRegex(plan["target"], r"^(windows|macos|linux)-(x64|arm64)")
        self.assertIn("PyInstaller", plan["command"])

    def fake_root(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        for n in ("install.sh", "uninstall.sh", "install.bat", "uninstall.bat", "README.md"):
            with open(os.path.join(tmp, n), "w") as f:
                f.write("x")
        p = mock.patch.object(self.b, "ROOT", tmp)
        p.start()
        self.addCleanup(p.stop)
        return tmp

    def test_linux_package_layout(self):
        tmp = self.fake_root()
        os.makedirs(os.path.join(tmp, "dist", "PhotoTo3D", "_internal"))
        with open(os.path.join(tmp, "dist", "PhotoTo3D", "PhotoTo3D"), "w") as f:
            f.write("bin")
        out = self.b.package("Linux", "aarch64")
        self.assertEqual([os.path.basename(o) for o in out], ["PhotoTo3D-linux-arm64.tar.gz"])
        import tarfile
        with tarfile.open(out[0]) as t:
            names = t.getnames()
            modes = {m.name: m.mode & 0o777 for m in t.getmembers()}
        base = "PhotoTo3D-linux-arm64"
        for n in ("PhotoTo3D/PhotoTo3D", "install.sh", "uninstall.sh", "README.md"):
            self.assertIn(f"{base}/{n}", names)
        self.assertEqual(modes[f"{base}/install.sh"], 0o755)
        self.assertEqual(modes[f"{base}/uninstall.sh"], 0o755)
        self.assertFalse(os.path.exists(os.path.join(tmp, "release", base)))     # staging folder cleaned up

    def test_windows_package_layout(self):
        tmp = self.fake_root()
        os.makedirs(os.path.join(tmp, "dist", "PhotoTo3D"))
        with open(os.path.join(tmp, "dist", "PhotoTo3D", "PhotoTo3D.exe"), "w") as f:
            f.write("exe")
        with mock.patch.object(self.b.shutil, "which", return_value=None), \
             mock.patch.dict(os.environ, {"ProgramFiles": tmp, "ProgramFiles(x86)": tmp, "LocalAppData": tmp}):
            out = self.b.package("Windows", "AMD64")
        self.assertEqual([os.path.basename(o) for o in out], ["PhotoTo3D-windows-x64.zip"])
        with zipfile.ZipFile(out[0]) as z:
            names = z.namelist()
        for n in ("PhotoTo3D/PhotoTo3D.exe", "install.bat", "uninstall.bat"):
            self.assertIn(n, names)

    def test_macos_dmg_staging_has_applications_shortcut(self):
        tmp = self.fake_root()
        os.makedirs(os.path.join(tmp, "dist", "PhotoTo3D.app", "Contents"))
        os.makedirs(os.path.join(tmp, "release"))
        stage = self.b.stage_macos(os.path.join(tmp, "release"))
        self.assertTrue(os.path.isdir(os.path.join(stage, "PhotoTo3D.app", "Contents")))
        self.assertEqual(os.readlink(os.path.join(stage, "Applications")), "/Applications")

    def test_macos_package_calls_codesign_and_hdiutil(self):
        tmp = self.fake_root()
        os.makedirs(os.path.join(tmp, "dist", "PhotoTo3D.app", "Contents"))
        calls = []
        with mock.patch.object(self.b.subprocess, "check_call", side_effect=lambda c, **k: calls.append(c)), \
             mock.patch.object(self.b.subprocess, "call", side_effect=lambda c, **k: calls.append(c)), \
             mock.patch.object(self.b.shutil, "which", return_value="/usr/bin/codesign"):
            out = self.b.package("Darwin", "arm64")
        self.assertEqual(os.path.basename(out[0]), "PhotoTo3D-macos-arm64.dmg")
        self.assertEqual(calls[0][:4], ["codesign", "--force", "--deep", "--sign"])
        self.assertEqual(calls[1][:2], ["hdiutil", "create"])

    def test_unsupported_system(self):
        self.fake_root()
        with self.assertRaises(SystemExit):
            self.b.package("Plan9", "x86_64")


class TestGitHubWorkflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            import yaml
        except ImportError:
            raise unittest.SkipTest("pyyaml not installed")
        cls.text = read_text(os.path.join(ROOT, ".github", "workflows", "build.yml"))
        cls.wf = yaml.safe_load(cls.text)

    def test_builds_every_platform(self):
        oses = [m["os"] for m in self.wf["jobs"]["build"]["strategy"]["matrix"]["include"]]
        self.assertTrue(any(o.startswith("windows") for o in oses))
        self.assertEqual(sum(o.startswith("macos") for o in oses), 2)       # Apple Silicon + Intel
        self.assertTrue(any(o.startswith("ubuntu") and not o.endswith("arm") for o in oses))
        self.assertTrue(any(o.endswith("-arm") for o in oses))

    def test_intel_mac_is_best_effort_only(self):
        for m in self.wf["jobs"]["build"]["strategy"]["matrix"]["include"]:
            if m["os"].startswith("macos") and "intel" in m["os"]:
                self.assertTrue(m.get("experimental"))
        self.assertFalse(self.wf["jobs"]["build"]["strategy"]["fail-fast"])

    def test_pipeline_steps(self):
        steps = "\n".join(str(s) for s in self.wf["jobs"]["build"]["steps"])
        for needle in ("requirements-build.txt", "unittest discover", "xvfb", "python build.py",
                       "upload-artifact", "innosetup", "download.pytorch.org/whl/cpu", "setup-python"):
            self.assertIn(needle, steps)

    def test_tests_run_before_build(self):
        names = [s.get("name", "") for s in self.wf["jobs"]["build"]["steps"]]
        self.assertLess(names.index("Run tests"), names.index("Build and package"))

    def test_release_only_on_version_tags(self):
        job = self.wf["jobs"]["release"]
        self.assertIn("refs/tags/v", job["if"])
        self.assertEqual(job["needs"], "build")
        self.assertEqual(job["permissions"]["contents"], "write")

    def test_triggers(self):
        on = self.wf.get("on", self.wf.get(True))
        for k in ("push", "pull_request", "workflow_dispatch"):
            self.assertIn(k, on)


class TestWebVersion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = read_text(os.path.join(ROOT, "web", "index.html"))
        m = re.search(r'<script type="module">(.*?)</script>', cls.html, re.S)
        cls.js = m.group(1)

    def test_page_is_mobile_friendly(self):
        self.assertIn('name="viewport"', self.html)
        self.assertIn("prefers-color-scheme: dark", self.html)
        self.assertIn('accept="image/*"', self.html)
        self.assertIn("safe-area-inset", self.html)

    def test_all_controls_exist(self):
        ids = set(re.findall(r'id="(\w+)"', self.html))
        for need in ("file", "view", "motion", "strength", "focus", "gamma", "blur", "duration",
                     "invert", "crop", "reverse", "record", "still", "depthbtn", "status", "download"):
            self.assertIn(need, ids)

    def test_every_getElementById_target_exists(self):
        ids = set(re.findall(r'id="(\w+)"', self.html))
        used = set(re.findall(r'\$\("(\w+)"\)', self.js)) | {n + "V" for n in ("strength", "focus", "gamma", "blur")}
        used -= {"strengthV", "focusV", "gammaV", "blurV"} - ids
        self.assertEqual(used - ids, set())

    def test_same_motion_types_as_the_desktop_app(self):
        for m in g.MOTIONS:
            self.assertIn(f"<option>{m}</option>", self.html)
            self.assertIn(f'"{m}"' if m not in ("Circle",) else "Circle", self.js)

    def test_uses_the_same_depth_model_family(self):
        self.assertIn("onnx-community/depth-anything-v2-small", self.js)
        self.assertIn("@huggingface/transformers@3", self.js)

    def test_graceful_fallbacks(self):
        self.assertIn('device: "wasm"', self.js)                  # no WebGPU -> CPU/WASM
        self.assertIn("MediaRecorder.isTypeSupported", self.js)   # mp4 on Safari, webm elsewhere
        self.assertIn("Could not load the AI library", self.js)   # offline message
        self.assertIn("WebGL is not available", self.js)

    def test_photo_never_uploaded(self):
        self.assertNotRegex(self.js, r"\bfetch\(")
        self.assertNotIn("XMLHttpRequest", self.js)
        self.assertNotIn("FormData", self.js)

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_javascript_syntax(self):
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        p = os.path.join(d, "page.mjs")
        with open(p, "w", encoding="utf-8") as f:
            f.write(self.js)
        r = subprocess.run(["node", "--check", p], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_depth_smoothing_matches_a_reference_implementation(self):
        fn = re.search(r"function boxBlur\(.*?\n}\n", self.js, re.S).group(0)
        script = fn + """
function naive(src,w,h,r){let cur=Float32Array.from(src);
  for(let pass=0;pass<2;pass++){const a=new Float32Array(cur.length);
    for(let y=0;y<h;y++)for(let x=0;x<w;x++){let s=0;for(let k=-r;k<=r;k++)s+=cur[y*w+Math.min(w-1,Math.max(0,x+k))];a[y*w+x]=s/(2*r+1);}
    const b=new Float32Array(cur.length);
    for(let y=0;y<h;y++)for(let x=0;x<w;x++){let s=0;for(let k=-r;k<=r;k++)s+=a[Math.min(h-1,Math.max(0,y+k))*w+x];b[y*w+x]=s/(2*r+1);}
    cur=b;} return cur;}
let worst=0;
for(const [w,h,r] of [[16,9,1],[37,23,3],[64,64,5],[10,40,10]]){
  const src=new Float32Array(w*h).map((_,i)=>((i*2654435761)%1000)/1000);
  const a=boxBlur(src,w,h,r),b=naive(src,w,h,r);
  for(let i=0;i<a.length;i++)worst=Math.max(worst,Math.abs(a[i]-b[i]));}
const flat=new Float32Array(100).fill(0.7);
const ok=boxBlur(flat,10,10,3).every(v=>Math.abs(v-0.7)<1e-5)&&boxBlur(flat,10,10,0)===flat;
console.log(JSON.stringify({worst,ok}));
"""
        r = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertLess(out["worst"], 1e-4)
        self.assertTrue(out["ok"])


class TestLineEndingProtection(unittest.TestCase):
    def test_gitattributes_keeps_scripts_working_on_every_checkout(self):
        t = read_text(kit(".gitattributes"))
        self.assertRegex(t, r"\*\.sh\s+text eol=lf")
        self.assertRegex(t, r"\*\.bat\s+text eol=crlf")


class TestReadme(unittest.TestCase):
    def test_readme_covers_every_platform_and_entry_point(self):
        t = read_text(kit("README.md"))
        for needle in ("Windows", "macOS", "Linux", "Raspberry Pi", "Chromebook", "web/index.html",
                       "install.bat", "install.sh", "uninstall.sh", "build_all.sh", "run_from_source",
                       ".github/workflows/build.yml", "Apple Silicon"):
            self.assertIn(needle, t)

    def test_every_file_the_readme_names_exists(self):
        t = read_text(kit("README.md"))
        for name in ("install.bat", "uninstall.bat", "install.sh", "uninstall.sh", "build_all.bat",
                     "build_all.sh", "run_from_source.sh", "run_from_source.bat", "run_tests.bat",
                     "web/index.html", ".github/workflows/build.yml"):
            self.assertTrue(os.path.exists(kit(name)), name)
            self.assertIn(name.split("/")[-1], t)


# ----------------------------------------------------------------- real GUI (needs a display)
def _make_root():
    if not HAVE_TK:
        return None
    try:
        import tkinter as tk
        r = tk.Tk()
        r.withdraw()
        return r
    except Exception:
        return None


class TestGui(Base):
    def setUp(self):
        super().setUp()
        self.root = _make_root()
        if self.root is None:
            self.skipTest("no tkinter / display available")
        self.addCleanup(self.root.destroy)
        p = mock.patch.object(g, "config_dir", return_value=os.path.join(self.tmp, g.APP))
        p.start()
        self.addCleanup(p.stop)
        self.app = g.App(self.root, [])
        self.addCleanup(lambda: self.root.after_cancel(self.app._poll_id))

    def test_all_options_have_variables_matching_defaults(self):
        self.assertEqual(set(self.app.vars), set(g.DEFAULTS))
        got = self.app.collect()
        for k, v in g.DEFAULTS.items():
            self.assertEqual(got[k], v, k)

    def test_add_remove_clear(self):
        self.app.add_file(self.img)
        self.app.add_file(self.img)          # duplicate ignored
        self.app.add_file(os.path.join(self.tmp, "missing.jpg"))  # nonexistent ignored
        self.assertEqual(len(self.app.files), 1)
        self.app.lb.selection_set(0)
        self.app.remove_sel()
        self.assertEqual(self.app.files, [])
        self.app.add_file(self.img)
        self.app.clear()
        self.assertEqual(self.app.lb.size(), 0)

    def test_reset_restores_defaults(self):
        self.app.vars["fps"].set("60")
        self.app.vars["motion"].set("Figure-8")
        self.app.reset()
        self.assertEqual(self.app.collect(), g.DEFAULTS)

    def test_convert_with_no_photos_shows_message(self):
        with mock.patch.object(g.messagebox, "showinfo") as info:
            self.app.start()
        info.assert_called_once()

    def test_full_conversion_through_the_ui(self):
        self.app.add_file(self.img)
        for k, v in dict(duration=1, fps="10", format="GIF", open_folder=False,
                         out_dir=os.path.join(self.tmp, "ui_out")).items():
            self.app.vars[k].set(v)
        self.app.start()
        end = time.time() + 60
        while time.time() < end:
            self.root.update()
            if str(self.app.go["state"]) == "normal" and self.app.pb["value"] >= 99:
                break
            time.sleep(0.05)
        self.assertEqual(len(glob.glob(os.path.join(self.tmp, "ui_out", "*.gif"))), 1)
        self.assertTrue(os.path.exists(g.settings_path()))   # settings saved on convert

    def test_cancel_button_enabled_only_while_running(self):
        self.assertEqual(str(self.app.stop["state"]), "disabled")


# ----------------------------------------------------------------- real AI model (opt-in)
@unittest.skipUnless(os.environ.get("PHOTO3D_REAL_MODEL") == "1",
                     "set PHOTO3D_REAL_MODEL=1 to test with the real AI model (downloads ~100 MB)")
class TestRealModel(unittest.TestCase):
    def test_real_depth_model_end_to_end(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, True)
        img = os.path.join(tmp, "p.jpg")
        make_image(img, 480, 270)
        o = dict(g.DEFAULTS, duration=1, fps="10", out_dir=tmp, model="Small (fast)", gpu=False)
        r = g.process(img, o, print, lambda p: None, threading.Event())
        self.assertEqual(len(read_frames(r["video"])), 10)
        depth = cv2.imread(r["depth"], 0)
        self.assertGreater(int(depth.max()) - int(depth.min()), 50)   # a real depth map has contrast


if __name__ == "__main__":
    unittest.main(verbosity=2)
