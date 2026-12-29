# -*- coding: utf-8 -*-
"""Correctifs de test utilisateur : gel du terrain en fin de match, joueurs
mieux proportionnés, ballon collé au pied/porteur, caméra de replay qui suit
le ballon."""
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

TMP = tempfile.mkdtemp(prefix="fm_fix_end_players_")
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
from match_render import humanoid_anim as HA
from match_render.ball_physics import BallPhysics, RADIUS
from match_render.renderer import ModernRenderer

q = QApplication.instance() or QApplication([])
q.setStyleSheet(app.style_for_theme("Nuit violette"))


def people(prefix):
    out = [{"id": 100 + (0 if prefix == "h" else 50), "first_name": "G", "last_name": "K",
            "position": "Gardien", "shirt_number": 1, "condition": 88, "age": 26}]
    for i in range(4):
        out.append({"id": 101 + i + (0 if prefix == "h" else 50), "first_name": "J",
                    "last_name": f"{prefix}{i}",
                    "position": ["Défenseur", "Ailier", "Pivot", "Universel"][i],
                    "shirt_number": 2 + i, "condition": 88, "age": 25})
    return out


STATE = {"elapsed_seconds": 300, "hg": 1, "ag": 0, "is_home": True,
         "lineup": people("h"), "opponent_lineup": people("a"),
         "possession_side": "h", "passes": {"h": 1, "a": 0},
         "players_on": {"h": 5, "a": 5}, "conditions": {}, "opponent_conditions": {},
         "finished": False, "half_time_break": False}


def build_model():
    model = Pitch2DWidget()
    model.reset_teams("Horizon Futsal", "Olympique Rouge", "#2f6fed", "#e0b13c")
    model.set_atmosphere(2600, 3200, ["KimoRent", "AeroFly"], "Arena Horizon",
                         arena_colors=("#1f6f8f", "#0d2538"), arena_level=6, arena_lighting=7)
    model.note_state(copy.deepcopy(STATE))
    return model


# --------------------------------------------------------------------------- 1) gel fin de match
model = build_model()
model.set_force_animate(True)
assert model._timer.isActive(), "le modèle doit animer en 3D"
finished = copy.deepcopy(STATE)
finished["finished"] = True
finished["elapsed_seconds"] = 2400
model.note_state(finished)
assert model._frozen is True and not model._timer.isActive(), "le terrain 2D doit se figer à la fin"
model._wake()
assert not model._timer.isActive(), "aucun réveil après la fin du match"
model.set_force_animate(True)
assert not model._timer.isActive() and model._force_animate is False
model.pause_for_match_end()
assert model._frozen is True and not model._timer.isActive()
# un nouveau match (reset_teams) dégèle le terrain
model.reset_teams("Horizon Futsal", "Olympique Rouge", "#2f6fed", "#e0b13c")
assert model._frozen is False
model.set_force_animate(True)
assert model._timer.isActive()
model._timer.stop()

view = MatchPitchView()
view.setAttribute(Qt.WA_DontShowOnScreen, True)
view.resize(800, 450)
view.show(); q.processEvents()
view.reset_teams("Horizon Futsal", "Olympique Rouge", "#2f6fed", "#e0b13c")
view.note_state(copy.deepcopy(STATE), animate=False)
view.model.set_force_animate(True)
assert view.model._timer.isActive()
view.note_state(finished, animate=False)
assert view._match_frozen is True
assert view.model._frozen is True and not view.model._timer.isActive()
# même avec bascule 3D/2D ou showEvent, rien ne doit redémarrer
view.set_view_mode("3d"); q.processEvents()
assert not view.model._timer.isActive()
view.set_view_mode("2d"); q.processEvents()
assert not view.model._timer.isActive()
# nouveau match : dégel
view.reset_teams("Horizon Futsal", "Olympique Rouge", "#2f6fed", "#e0b13c")
assert view._match_frozen is False
view.note_state(copy.deepcopy(STATE), animate=True)
assert not view.model._frozen
view.close(); q.processEvents()
print("1) fin de match : terrain 2D/3D figé (timer arrêté, gel persistant, dégel nouveau match)")

# --------------------------------------------------------------------------- 2) joueurs mieux proportionnés
proc = H.build_procedural_mesh()
P = proc.positions
assert float(np.abs(P[:, 1]).max()) < 0.42, "épaules/bras affinés"
assert float(P[:, 0].min()) > -0.16 and float(P[:, 0].max()) < 0.20
assert 1.72 < float(P[:, 2].max()) < 1.90
# pivots des bras recentrés (silhouette plus fine)
assert abs(H.BONE_PIVOTS[5][1] - 0.205) < 1e-6 and abs(H.BONE_PIVOTS[8][1] + 0.205) < 1e-6
assert abs(H.BONE_PIVOTS[6][1] - 0.296) < 1e-6 and abs(H.BONE_PIVOTS[7][1] - 0.334) < 1e-6
glb = H.get_character_mesh(prefer_gltf=True)
assert glb.source.startswith("gltf:") and glb.vertex_count == proc.vertex_count
# morphologies contenues (plus de joueurs « gonflés »)
frame = build_match_frame(model, time.monotonic())
morphs = [HA._morph_for(p) for p in frame.players]
for m in morphs:
    assert 0.95 <= m[0] <= 1.055, m
    assert 0.95 <= m[1] <= 1.02, m
    assert 0.94 <= m[2] <= 1.04, m
piv = [HA._morph_for(p) for p in frame.players if p.role == "Pivot"]
ail = [HA._morph_for(p) for p in frame.players if p.role == "Ailier"]
if piv and ail:
    assert piv[0][0] / max(1e-6, ail[0][0]) < 1.075, (piv[0], ail[0])
print("2) proportions : joueurs affinés, pivots bras recentrés, morphologies contenues")

# --------------------------------------------------------------------------- 3) ballon au pied / porteur
def fake_frame(t, bx, by, bz, vx, vy, players=(), poss=None):
    return SimpleNamespace(now=t, ball=SimpleNamespace(x=bx, y=by, z=bz, vx=vx, vy=vy),
                           players=tuple(players), possession=poss,
                           action_actor_id=None, celebrate=None, goal_flash=None)

# porteur : le ballon visuel est ramené près du pied (au lieu de fuir avec l'avance)
bp = BallPhysics()
carrier = SimpleNamespace(shown=True, x=-0.8, y=-0.1, facing=0.0, action="idle",
                          action_phase=0.0, side="h", gk=False)
t = 0.0
bp.update(fake_frame(t, 0.0, 0.0, RADIUS, 2.5, 0.6, (carrier,), "h"))
for i in range(1, 40):
    t = i * 0.016
    # le porteur conduit : le ballon source reste à ~0,8 m devant lui
    bx = 0.04 * i
    by = 0.01 * i
    carrier.x = bx - 0.8
    carrier.y = by - 0.1
    st = bp.update(fake_frame(t, bx, by, RADIUS, 2.5, 0.6, (carrier,), "h"))
foot_x, foot_y = carrier.x + 0.27, carrier.y
d_src = math.hypot(bx - foot_x, by - foot_y)
d_vis = math.hypot(st.x - foot_x, st.y - foot_y)
assert d_vis < d_src - 0.15, (d_src, d_vis)
assert abs(st.pull_x) <= 0.66 and abs(st.pull_y) <= 0.66
# frappe : armement -> ballon ramené au pied, frappe -> impulsion d'écrasement
bp2 = BallPhysics()
actor = SimpleNamespace(shown=True, x=0.0, y=0.0, facing=0.0, action="pass",
                        action_phase=0.15, side="h", gk=False)
bp2.update(fake_frame(0.0, 0.55, 0.25, RADIUS, 2.0, 0.0, (actor,), "h"))
for i in range(1, 12):
    st2 = bp2.update(fake_frame(i * 0.016, 0.55 + 0.05 * i, 0.25, RADIUS, 6.0, 0.0, (actor,), "h"))
d_foot = math.hypot(st2.x - 0.30, st2.y - 0.0)
assert d_foot < 0.55, d_foot
actor2 = SimpleNamespace(shown=True, x=0.0, y=0.0, facing=0.0, action="pass",
                         action_phase=0.50, side="h", gk=False)
st3 = bp2.update(fake_frame(0.19, 1.2, 0.25, RADIUS, 10.0, 0.0, (actor2,), "h"))
assert st3.squash > 0.2, st3.squash
print("3) ballon : attiré au pied du porteur et pendant l'armement, impulsion au contact")

# --------------------------------------------------------------------------- 4) caméra de replay suit le ballon
cam = MatchCamera()
assert cam.normalize_mode("replay") == "replay"
assert cam.normalize_mode("ralenti") == "replay"
assert cam.set_camera_mode("replay", now=1.0)[0] == "REPLAY"
assert cam.is_director_mode() is False
f0 = fake_frame(1.0, 0.0, 0.0, RADIUS, 0.0, 0.0)
cam._cam_eye = None
cam.update(f0, 1.0, 16 / 9)
assert cam.active_shot() == "replay"
p0 = cam.project(0.0, 0.0, 0.115, 1280, 720)
assert p0 is not None and 200 < p0[0] < 1080 and 120 < p0[1] < 620, p0
# ballon propulsé à droite : la caméra anticipe et garde le ballon dans le cadre
fx_vals = []
for k in range(1, 90):
    bx = min(13.0, k * 0.22)
    f = fake_frame(1.0 + k * 0.016, bx, 0.0, RADIUS, 14.0, 0.0)
    cam.update(f, 1.0 + k * 0.016, 16 / 9)
    if k in (20, 45, 89):
        pr = cam.project(bx, 0.0, 0.115, 1280, 720)
        assert pr is not None, (k, bx)
        assert 40 < pr[0] < 1240 and 40 < pr[1] < 680, (k, pr)
        fx_vals.append(float(cam._cam_center[0]))
assert fx_vals[0] < fx_vals[1] < fx_vals[2], fx_vals
assert abs(float(cam._cam_center[0])) > 3.0, "la caméra doit suivre le ballon"
print("4) caméra replay : suit et anticipe le ballon, ballon toujours cadré")

# --------------------------------------------------------------------------- 5) vue native (rendu)
before = copy.deepcopy(STATE)
v2 = MatchPitchView()
v2.setAttribute(Qt.WA_DontShowOnScreen, True)
v2.resize(1000, 560)
v2.show(); q.processEvents()
v2.reset_teams("Horizon Futsal", "Olympique Rouge", "#2f6fed", "#e0b13c")
v2.set_atmosphere(2600, 3200, ["KimoRent", "AeroFly"], "Arena Horizon",
                  arena_colors=("#1f6f8f", "#0d2538"), arena_level=6, arena_lighting=7)
v2.note_state(copy.deepcopy(STATE), animate=True)
assert v2.set_view_mode("3d") == "3d"
QTest.qWait(900); q.processEvents()
if v2.pitch3d.gl_ok:
    pd = v2.pitch3d
    pd.set_quality_profile("cinema")
    QTest.qWait(60); q.processEvents()
    pm = v2.grab(); img = pm.toImage()
    assert not pm.isNull() and pm.width() > 400
    pal = {}
    for yy in range(0, img.height(), 12):
        for xx in range(0, img.width(), 12):
            c = img.pixelColor(xx, yy)
            pal[(c.red() // 32, c.green() // 32, c.blue() // 32)] = 1
    assert len(pal) > 8
    # replay natif en caméra replay
    frames = []
    for i in range(20):
        tt = i * 0.08
        poses = []
        for j in range(10):
            ux = 0.30 + 0.40 * (tt / 1.5) + (0.01 * j if j < 5 else -0.01 * (j - 5))
            uy = 0.5 + 0.10 * math.sin(j * 1.3 + tt * 2.0) * (1 if j < 5 else -1)
            poses.append((ux, uy, True))
        frames.append((tt, 0.35 + 0.30 * (tt / 1.5), 0.5 - 0.08 * math.sin(tt * 1.5), 0.0, tuple(poses)))
    clip = {"id": 11, "kind": "goal", "label": "BUT !", "frames": tuple(frames),
            "span": frames[-1][0], "speed": 0.5}
    pd.set_quality_profile("auto")
    assert v2.play_replay_3d(clip) is True
    QTest.qWait(160); q.processEvents()
    assert pd.camera._camera_mode == "replay" and pd.active_shot() == "replay"
    assert not v2.grab().isNull()
    q.wait if False else None
    v2.stop_replay_3d()
    assert not v2.replay_active()
    # fin de match native : le timer 3D et le modèle s'arrêtent
    fin = copy.deepcopy(STATE); fin["finished"] = True; fin["elapsed_seconds"] = 2400
    v2.note_state(fin, animate=False); q.processEvents()
    assert v2._match_frozen and not v2.model._timer.isActive()
    assert not pd._timer.isActive()
    pd.release_gpu_resources(full=True)
    assert pd.gpu_memory_bytes() == 0
    print("5) vue native : rendu OK, replay caméra replay, gel fin de match (3D + 2D)")
else:
    assert v2.pitch3d.gl_failed and v2.pitch3d.fallback_reason
    v2._on_3d_fallback(v2.pitch3d.fallback_reason or "OpenGL indisponible")
    assert v2.effective_mode == "2d"
    print("5) vue native : OpenGL indisponible, repli 2D vérifié (", v2.pitch3d.fallback_reason, ")")
assert before == STATE
v2.close(); q.processEvents()
v2.deleteLater(); q.processEvents()
assert not os.path.exists(r"C:\FM2027V2\data\error.log") or os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
print("RESULT: ALL OK")
