# -*- coding: utf-8 -*-
"""Moteur 3D moderne — Phase 6 : finition, cache d'ombre, cache d'uniformes,
FX sans allocations par triangle, budgets CPU et audit visuel de toutes les vues."""
import copy
import math
import os
import sys
import tempfile
import time
from types import SimpleNamespace

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.pop("QT_QPA_PLATFORM", None)
os.environ.pop("FM2027_ALLOW_3D_OFFSCREEN", None)
os.environ.pop("FM2027_LEGACY_3D", None)
sys.path.insert(0, r"C:\FM2027V2")
import app
import numpy as np

TMP = tempfile.mkdtemp(prefix="fm_modern3d_p6_")
os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
DB = os.path.join(TMP, "saves", "p.db")
app.SAVE_DIR = os.path.join(TMP, "saves")
app.DEFAULT_DB_PATH = DB
app.DB_PATH = DB
app.DATA_DIR = TMP
app.BASE_DIR = TMP
app.OPTIONS_FILE = os.path.join(TMP, "game_options.json")
app.ROSTER_COLS_FILE = os.path.join(TMP, "roster_cols.json")
app.ERROR_LOG = os.path.join(TMP, "error.log")
app.active_save_path = lambda: DB
app.set_active_save_path = lambda p: None

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from match_pitch2d import Pitch2DWidget
from match_pitch3d import MatchPitchView
from match_render import MatchCamera, build_match_frame
from match_render import humanoid as H
from match_render.renderer import ModernRenderer

q = QApplication.instance() or QApplication([])
q.setStyleSheet(app.style_for_theme("Nuit violette"))


def people(prefix):
    out = [{"id": 100 + (0 if prefix == "h" else 50), "first_name": "G", "last_name": "K",
            "position": "Gardien", "shirt_number": 1, "condition": 88, "age": 26,
            "speed": 68, "passing": 66, "dribble": 64, "positioning": 68,
            "technique": 65, "finishing": 58, "defense": 67, "stamina": 78}]
    for i in range(4):
        out.append({"id": 101 + i + (0 if prefix == "h" else 50), "first_name": "J",
                    "last_name": f"{prefix}{i}",
                    "position": ["Défenseur", "Ailier", "Pivot", "Universel"][i],
                    "shirt_number": 2 + i, "condition": 88, "age": 25,
                    "speed": 68, "passing": 66, "dribble": 64, "positioning": 68,
                    "technique": 65, "finishing": 58, "defense": 67, "stamina": 78})
    return out


STATE = {"elapsed_seconds": 300, "hg": 1, "ag": 0, "is_home": True,
         "lineup": people("h"), "opponent_lineup": people("a"),
         "possession_side": "h", "passes": {"h": 1, "a": 0},
         "players_on": {"h": 5, "a": 5}, "conditions": {}, "opponent_conditions": {},
         "finished": False, "half_time_break": False}


def build_model():
    model = Pitch2DWidget()
    model.reset_teams("Horizon Futsal", "Olympique Rouge", "#2f6fed", "#e0b13c")
    model.set_atmosphere(2600, 3200, ["KimoRent", "AeroFly", "JGames"], "Arena Horizon",
                         arena_colors=("#1f6f8f", "#0d2538"), arena_level=6,
                         arena_lighting=7, arena_vip=1, arena_video=2,
                         arena_club="Horizon Futsal", arena_division=2)
    model.note_state(copy.deepcopy(STATE))
    return model


# --------------------------------------------------------------------------- 1) cache d'ombre
cam = MatchCamera()
m1 = cam.shadow_light_matrix()
m2 = cam.shadow_light_matrix()
assert m1.shape == (4, 4) and np.isfinite(m1).all()
assert m1 is m2, "la matrice d'ombre doit être servie depuis le cache"
assert np.allclose(m1, cam._compute_shadow_light_matrix())
model = build_model()
frame = build_match_frame(model, time.monotonic())
for mode in ("tv", "but", "celebration", "realisation", "tactique"):
    cam.set_camera_mode(mode, now=1.0)
    cam.update(frame, 1.2, 16 / 9)
    assert cam.shadow_light_matrix() is m1
    assert np.allclose(cam.shadow_light_matrix(), m1)
print("1) cache d'ombre : matrice unique calculée une fois, stable sur toutes les caméras")

# --------------------------------------------------------------------------- 2) FX sans allocation par triangle
fx0 = ModernRenderer._build_fx_mesh(None, frame, time.monotonic(), None, None)
assert isinstance(fx0, np.ndarray) and fx0.dtype == np.float32
assert fx0.ndim == 2 and fx0.shape[1] == 10 and fx0.shape[0] % 3 == 0
assert fx0.shape[0] > 0, "anneau de possession attendu"
assert np.isfinite(fx0).all()
assert np.allclose(fx0[:, 3:6], [0.0, 0.0, 1.0])
assert fx0[:, 9].min() >= 0.0 and fx0[:, 9].max() <= 1.0
# traînée + rebond du ballon : plus de sommets, toujours fini
trail = [(i * 0.25, i * 0.05, 0.2) for i in range(10)]
ball_state = SimpleNamespace(speed=15.0, trail=trail, bounce_h=0.08, x=1.0, y=0.5)
fx1 = ModernRenderer._build_fx_mesh(None, frame, time.monotonic(), None, None, ball_state)
assert fx1.shape[0] > fx0.shape[0] and np.isfinite(fx1).all()
frameless = SimpleNamespace(
    now=time.monotonic(), players=(), referees=(), ball=SimpleNamespace(x=0, y=0, z=0.115, vx=0, vy=0),
    possession=None, action_actor_id=0, receive_fx=None, duel=None, pass_fx=None, goal_flash=None,
    celebrate=None, team_pulse=None, extra={}, arena=frame.arena, colors=frame.colors,
)
fx_empty = ModernRenderer._build_fx_mesh(None, frameless, time.monotonic(), None, None)
assert fx_empty.shape == (0, 10) and fx_empty.dtype == np.float32
t0 = time.perf_counter()
for _ in range(100):
    ModernRenderer._build_fx_mesh(None, frame, time.monotonic(), None, None, ball_state)
fx_ms = (time.perf_counter() - t0) / 100.0 * 1000.0
assert fx_ms < 4.0, round(fx_ms, 2)
print("2) FX : grille plate sans allocation par triangle,", fx0.shape[0], "→", fx1.shape[0],
      "sommets,", round(fx_ms, 2), "ms/image")


# --------------------------------------------------------------------------- 3) cache de couleurs de kit
class _Uni:
    def __init__(self):
        self.value = None


class _DummyProg:
    def __init__(self):
        self.data = {}

    def __getitem__(self, name):
        return self.data.setdefault(name, _Uni())


renderer_stub = ModernRenderer.__new__(ModernRenderer)
renderer_stub._char_color_cache = {}
prog = _DummyProg()
colors = {"primary": (0.2, 0.4, 0.9), "shorts": (0.8, 0.85, 0.92), "trim": (0.9, 0.9, 1.0),
          "socks": (0.3, 0.5, 0.95), "skin": (0.84, 0.61, 0.38), "hair": (0.1, 0.08, 0.06),
          "shoe": (0.04, 0.07, 0.11), "glove": (0.84, 0.61, 0.38), "sole": (0.03, 0.03, 0.04),
          "band": (0.84, 0.61, 0.38)}
w1 = renderer_stub._set_char_colors(prog, colors)
assert w1 == 10, w1
assert tuple(prog.data["uColPrimary"].value) == (0.2, 0.4, 0.9)
w2 = renderer_stub._set_char_colors(prog, dict(colors))
assert w2 == 0, "aucun téléversement si les couleurs n'ont pas changé"
changed = dict(colors)
changed["primary"] = (0.9, 0.2, 0.1)
changed["skin"] = (0.95, 0.77, 0.55)
w3 = renderer_stub._set_char_colors(prog, changed)
assert w3 == 2, w3
assert tuple(prog.data["uColPrimary"].value) == (0.9, 0.2, 0.1)
assert tuple(prog.data["uColSkin"].value) == (0.95, 0.77, 0.55)
print("3) cache de couleurs : 10 écritures au 1er tirage, 0 au suivant, 2 si 2 changent")

# --------------------------------------------------------------------------- 4) budgets CPU
now = time.monotonic()
t0 = time.perf_counter()
for _ in range(40):
    fr = build_match_frame(model, time.monotonic())
frame_ms = (time.perf_counter() - t0) / 40.0 * 1000.0
t0 = time.perf_counter()
for _ in range(40):
    draws = H.build_character_draws(fr, time.monotonic())
anim_ms = (time.perf_counter() - t0) / 40.0 * 1000.0
assert frame_ms < 3.0, round(frame_ms, 2)
assert anim_ms < 4.0, round(anim_ms, 2)
assert len(draws) == 12
print("4) budgets CPU : frame", round(frame_ms, 2), "ms + animation", round(anim_ms, 2), "ms")

# --------------------------------------------------------------------------- 5) vue native / audit visuel
before = copy.deepcopy(STATE)
view = MatchPitchView()
view.setAttribute(Qt.WA_DontShowOnScreen, True)
view.resize(1000, 560)
view.show(); q.processEvents()
view.reset_teams("Horizon Futsal", "Olympique Rouge", "#2f6fed", "#e0b13c")
view.set_atmosphere(2600, 3200, ["KimoRent", "AeroFly", "JGames"], "Arena Horizon",
                    arena_colors=("#1f6f8f", "#0d2538"), arena_level=6,
                    arena_lighting=7, arena_vip=1, arena_video=2,
                    arena_club="Horizon Futsal", arena_division=2)
view.note_state(copy.deepcopy(STATE), animate=True)
assert view.set_view_mode("3d") == "3d"
QTest.qWait(900); q.processEvents()
if view.pitch3d.gl_ok:
    QTest.qWait(100); q.processEvents()
    pd = view.pitch3d
    r = pd._renderer
    assert r is not None and isinstance(r._char_color_cache, dict)
    # rendu direct : budget CPU et stabilité mémoire/scène
    QTest.qWait(30); q.processEvents()
    pd.stop(); q.processEvents()
    pd.makeCurrent()
    builds0 = r._scene_builds
    mem0 = r.gpu_memory_bytes()
    for _ in range(4):
        fr = build_match_frame(view.model, time.monotonic())
        r.render(fr, 1000, 560, 1.0, quality_level=0, render_scale=1.0,
                 target_fbo=int(pd.defaultFramebufferObject()), shadow_on=True)
    t0 = time.perf_counter()
    for _ in range(20):
        fr = build_match_frame(view.model, time.monotonic())
        r.render(fr, 1000, 560, 1.0, quality_level=0, render_scale=1.0,
                 target_fbo=int(pd.defaultFramebufferObject()), shadow_on=True)
    render_ms = (time.perf_counter() - t0) / 20.0 * 1000.0
    assert render_ms < 9.0, round(render_ms, 2)
    assert r._scene_builds == builds0, "la scène ne doit pas être reconstruite par image"
    assert abs(r.gpu_memory_bytes() - mem0) <= 65536, (mem0, r.gpu_memory_bytes())
    pd.doneCurrent()
    # audit visuel : toutes les vues + profils, images non nulles et variées
    pd.start(); q.processEvents()
    modes = ("tactique", "tv", "but", "panoramique", "ballon", "celebration", "realisation")
    checked = 0
    for mode in modes:
        view.set_camera_mode(mode)
        QTest.qWait(160); q.processEvents()
        pm = view.grab(); img = pm.toImage()
        assert not pm.isNull() and pm.width() > 400
        pal = {}
        for yy in range(0, img.height(), 16):
            for xx in range(0, img.width(), 16):
                c = img.pixelColor(xx, yy)
                pal[(c.red() // 32, c.green() // 32, c.blue() // 32)] = 1
        assert len(pal) > 6, (mode, len(pal))
        checked += 1
    for profile in ("cinema", "equilibre", "performance", "auto"):
        pd.set_quality_profile(profile)
        QTest.qWait(80); q.processEvents()
        pm = view.grab(); assert not pm.isNull()
        rep = pd.quality_report()
        if profile == "auto":
            assert rep.get("quality_locked") is False
        else:
            expected = "balanced" if profile == "equilibre" else profile
            assert rep.get("profile") == expected and "post_fx" in rep, (profile, rep)
    assert pd.quality_report().get("character_source", "").startswith("gltf:")
    pd.release_gpu_resources(full=True)
    assert pd.gpu_memory_bytes() == 0
    print("5) vue native : render direct", round(render_ms, 2), "ms/image, scène/VRAM stables,",
          checked, "vues auditées, 4 profils OK")
else:
    assert view.pitch3d.gl_failed and view.pitch3d.fallback_reason
    view._on_3d_fallback(view.pitch3d.fallback_reason or "OpenGL indisponible")
    assert view.effective_mode == "2d"
    print("5) vue native : OpenGL indisponible, repli 2D vérifié (", view.pitch3d.fallback_reason, ")")
assert before == STATE, "la Phase 6 ne doit jamais modifier match_state"
view.close(); q.processEvents()
view.deleteLater(); q.processEvents()
assert not os.path.exists(r"C:\FM2027V2\data\error.log") or os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
print("RESULT: ALL OK")
