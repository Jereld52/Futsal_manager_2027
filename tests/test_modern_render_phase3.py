# -*- coding: utf-8 -*-
"""Moteur de rendu 3D moderne (Phase 3) : MatchFrame en lecture seule, caméras
TV, assets PBR procéduraux, personnages instanciés, vue ModernGL et repli 2D."""
import copy
import math
import os
import sys
import tempfile
import time

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.pop("QT_QPA_PLATFORM", None)
os.environ.pop("FM2027_ALLOW_3D_OFFSCREEN", None)
os.environ.pop("FM2027_LEGACY_3D", None)
sys.path.insert(0, r"C:\FM2027V2")
import app
import numpy as np

TMP = tempfile.mkdtemp(prefix="fm_modern3d_")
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
from match_render import MatchCamera, ModernPitch3DView, build_match_frame
from match_render.assets import (build_arena_meshes, make_ball_texture,
                                 make_floor_textures, make_led_texture)
from match_render.characters import InstanceWriter, build_frame_instances
from match_render.math3d import rotation_axis, orient_z_to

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


# --------------------------------------------------------------------------- 1) MatchFrame
model = build_model()
model.note_state(copy.deepcopy(STATE))
before = copy.deepcopy(STATE)
now = time.monotonic()
frame = build_match_frame(model, now)
assert len(frame.players) == 10, len(frame.players)
assert len(frame.referees) == 2 and frame.ball is not None
assert frame.arena.arena_name == "Arena Horizon"
assert len(frame.arena.sponsors) == 3 and frame.arena.lighting == 7
assert sum(1 for p in frame.players if p.side == "h") == 5
assert all(math.isfinite(p.x) and math.isfinite(p.y) for p in frame.players)
try:
    frame.ball.x = 99.0
    raise AssertionError("MatchFrame doit être immuable")
except Exception as exc:
    assert "FrozenInstance" in type(exc).__name__ or "attribute" in str(exc).lower()
frame2 = build_match_frame(model, now + 0.016)
assert frame2 is not frame and frame2.ball is not frame.ball
assert before == STATE, "build_match_frame ne doit jamais modifier match_state"
print("1) MatchFrame immuable en lecture seule : 10 joueurs, 2 arbitres, salle, état intact")

# --------------------------------------------------------------------------- 2) caméras
cam = MatchCamera()
assert tuple(cam.CAMERAS) == ("tactique", "tv", "but")
assert set(cam.EXTRA_CAMERAS) == {"panoramique", "ballon", "celebration"}
assert cam.normalize_mode("bord") == "tv"
assert cam.normalize_mode("derriere") == "but"
assert cam.normalize_mode("inconnu") == "tactique"
cam.update(frame, now, 16 / 9)
p0 = cam.project(0.0, 0.0, 0.0, 1280, 720)
assert p0 is not None, "la caméra tactique doit projeter le centre du terrain"
cam.set_camera_mode("tv", now=now)
assert cam.camera_is_transitioning(now + 0.1)
cam.update(frame, now + 0.016, 16 / 9)
p1 = cam.project(0.0, 0.0, 0.0, 1280, 720)
assert p1 is not None and p1 != p0, "la caméra TV doit déplacer la projection"
for k in range(2, 120):
    cam.update(frame, now + 0.016 * k, 16 / 9)
p2 = cam.project(0.0, 0.0, 0.0, 1280, 720)
assert p2 is not None and p2 != p1
assert not cam.camera_is_transitioning(now + 10.0)
light = cam.shadow_light_matrix()
assert light.shape == (4, 4) and np.isfinite(light).all()
# rotation_axis / orient_z_to
rot = rotation_axis((0.0, 0.0, 1.0), math.pi / 2.0)
assert np.allclose(rot[:3, :3] @ rot[:3, :3].T, np.eye(3), atol=1e-4)
assert abs(float(np.linalg.det(rot[:3, :3])) - 1.0) < 1e-4
R, ln = orient_z_to((0, 0, 0), (0, 0, 2.5))
assert abs(ln - 2.5) < 1e-5 and np.allclose(R[:, 2], (0, 0, 1), atol=1e-4)
print("2) caméras : 3 vues TV + 3 vues cinéma, transitions douces, projection et ombre")

# --------------------------------------------------------------------------- 3) assets PBR
meshes = build_arena_meshes(frame.arena)
counts = meshes["counts"]
assert counts["static"] > 800 and counts["crowd"] > 1000, counts
assert counts["net"] > 200 and counts["led"] >= 10 and counts["beams"] > 0, counts
assert meshes["static"].shape[1] == 11 and meshes["floor"].shape[1] == 11
assert meshes["beams"].shape[1] == 10 and meshes["static"].shape[0] % 3 == 0
assert np.isfinite(meshes["static"]).all() and np.isfinite(meshes["floor"]).all()
albedo, normal, rough, size = make_floor_textures(frame.arena, 256, 128)
w, h = size
assert (w, h) == (256, 128)
assert len(albedo) == w * h * 4 and len(normal) == w * h * 4 and len(rough) == w * h
assert albedo[0:3][1] > albedo[0:3][0], "le sol PBR doit être vert"
led_bytes, led_size = make_led_texture(frame.arena, 512, 32)
assert led_size == (512, 32) and len(led_bytes) == 512 * 32 * 4
ball_bytes, ball_size = make_ball_texture(128, 64)
assert ball_size == (128, 64) and len(ball_bytes) == 128 * 64 * 4
print("3) assets PBR :", counts["static"], "tri. statiques,", counts["crowd"], "public,",
      counts["led"], "LED,", counts["beams"], "faisceaux ; textures sol/LED/ballon")

# --------------------------------------------------------------------------- 4) personnages
cap = InstanceWriter(1024)
sph = InstanceWriter(640)
build_frame_instances(frame, now, cap, sph)
assert cap.count > 80 and sph.count > 100, (cap.count, sph.count)
assert len(cap.bytes()) == cap.count * 23 * 4
assert len(sph.bytes()) == sph.count * 23 * 4
arr = np.frombuffer(cap.bytes(), dtype="f4").reshape(-1, 23)
assert np.isfinite(arr).all() and float(arr[:, 12:15].min()) > 0.0
assert float(arr[:, [3, 7, 11]].min()) > -30.0 and float(arr[:, 11].max()) < 10.0
n_cap, n_sph = cap.count, sph.count
cap.reset()
assert cap.count == 0 and len(cap.bytes()) == 0
print("4) personnages :", n_cap, "capsules,", n_sph,
      "sphères (instances 23 floats, animations procédurales)")

# --------------------------------------------------------------------------- 5) vue moderne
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
assert isinstance(view.pitch3d, ModernPitch3DView), type(view.pitch3d)
assert view._modern_3d is True
assert view.pitch3d.quality_report().get("renderer") == "moderngl"
eff = view.set_view_mode("3d")
assert eff == "3d", (eff, view.fallback_reason())

# optimisation / qualité (instance non affichée, sans interférence du timer)
probe = ModernPitch3DView(model)
sizes = [probe._capped_render_size(fw, fh, ss) for fw, fh, ss in
         ((3840, 2160, 2.0), (2560, 1440, 2.0), (1920, 1080, 2.0), (800, 450, 2.0))]
for rw, rh, ss in sizes:
    if ss > 1.0:
        assert rw * rh <= probe.MAX_SS_PIXELS + 10000, (rw, rh, ss)
    assert 1.0 <= ss <= 2.0
assert sizes[-1] == (1600, 900, 2.0), sizes[-1]
events = []
probe.quality_changed.connect(events.append)
for _ in range(40):
    probe._adapt_quality(22.0)
assert probe.quality_level() == 1 and events == [1], (probe.quality_level(), events)
for _ in range(40):
    probe._adapt_quality(22.0)
assert probe.quality_level() == 2 and events[-1] == 2
for _ in range(400):
    probe._adapt_quality(2.0)
assert probe.quality_level() == 1 and events[-1] == 1
rep = probe.quality_report()
for key in ("level", "detail", "perf_scale", "perf_ms", "fps_estimate", "frames",
            "gpu_memory_bytes", "gpu_peak_bytes", "ss_size", "camera", "renderer"):
    assert key in rep, key
assert rep["detail"] < 1.0 and rep["fps_estimate"] > 0
probe.close()

QTest.qWait(900); q.processEvents()
gl_ok = bool(view.pitch3d.gl_ok)
if gl_ok:
    QTest.qWait(140); q.processEvents()
    view.pitch3d.stop(); QTest.qWait(40); q.processEvents()
    report = view.pitch3d.quality_report()
    assert report["renderer"] == "moderngl" and report["scene_builds"] >= 1, report
    assert report["gpu_memory_bytes"] > 0 and report["gpu_peak_bytes"] > 0, report
    assert isinstance(report["ss_size"], tuple) and report["ss_size"][0] > 0
    assert view.pitch3d.gpu_memory_bytes() > 0
    pm = view.grab(); img = pm.toImage()
    assert not pm.isNull() and pm.width() > 400
    colors = {}
    greenish = 0
    for y in range(0, img.height(), 12):
        for x in range(0, img.width(), 12):
            c = img.pixelColor(x, y)
            colors[(c.red() // 32, c.green() // 32, c.blue() // 32)] = 1
            if c.green() > c.red() + 12:
                greenish += 1
    assert len(colors) > 8, len(colors)
    assert greenish > 100, greenish
    cam0 = view.camera_label()
    p_before = view.pitch3d.project(0.0, 0.0, 0.0)
    assert p_before is not None
    cam1 = view.cycle_camera()
    assert cam1 == "TV" and cam1 == view.camera_label() and cam1 != cam0
    assert view.pitch3d.camera_is_transitioning()
    view.pitch3d.start(); QTest.qWait(220); q.processEvents()
    view.pitch3d.stop(); QTest.qWait(40); q.processEvents()
    p_after = view.pitch3d.project(0.0, 0.0, 0.0)
    assert p_after is not None and p_after != p_before
    view.cycle_camera(); view.cycle_camera()
    assert view.camera_label() == cam0
    assert view.set_camera_mode("bord") == "TV"
    assert view.set_camera_mode("derriere") == "DERRIÈRE LE BUT"
    assert view.set_camera_mode("n'importe quoi") == "TACTIQUE"
    for extra in ("panoramique", "ballon", "celebration", "tactique"):
        view.set_camera_mode(extra)
    assert not view.pitch3d.camera_is_transitioning(time.monotonic() + 10.0)
    ep = view.pitch3d.entity_world_pos(view.model._teams["h"][0])
    assert ep is not None and len(ep) == 2
    print("5) vue ModernGL : rendu natif OK,", len(colors), "palettes,", greenish,
          "cellules vertes,", report["gpu_memory_bytes"], "octets GPU, build",
          report["scene_build_ms"], "ms")
    print("   caméras :", cam0, "->", cam1, "| 6 modes + alias | qualité adaptative")
    view.pitch3d.release_gpu_resources(full=True)
    assert view.pitch3d.gpu_memory_bytes() == 0
else:
    assert view.pitch3d.gl_failed and view.pitch3d.fallback_reason, view.pitch3d.fallback_reason
    view._on_3d_fallback(view.pitch3d.fallback_reason or "OpenGL indisponible")
    assert view.effective_mode == "2d"
    print("5) vue ModernGL : OpenGL indisponible, repli 2D vérifié (",
          view.pitch3d.fallback_reason, ")")
assert before == STATE, "le rendu moderne ne doit jamais modifier match_state"
view.close(); q.processEvents()
view.deleteLater(); q.processEvents()
assert not os.path.exists(r"C:\FM2027V2\data\error.log") or os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
print("RESULT: ALL OK")
