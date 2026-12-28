# -*- coding: utf-8 -*-
"""Fluidité du moteur 3D façon Football Manager :

- interpolation temporelle des joueurs et du ballon entre les pas de
  simulation (positions échantillonnées à l'instant de rendu, extrapolation
  bornée, garde anti-téléportation) ;
- poses injectées dans le maillage dynamique sans jamais muter le modèle
  ni match_state ;
- qualité adaptative (frame pacing) : baisse puis remonte la finesse si la
  machine peine à tenir la cadence ;
- caméra souple : suivi anticipé du ballon/action, convergence progressive
  (jamais de saut) et zoom dynamique sous tension ;
- horloges de rendu précises (PreciseTimer) pour des frames régulières.
"""
import copy
import os
import struct
import sys
import time

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import match_pitch2d as m2
import match_pitch3d as m3
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt

q = QApplication.instance() or QApplication([])


def people(prefix):
    out = [{"id": 100 + (0 if prefix == "h" else 50), "first_name": "G", "last_name": "K",
            "position": "Gardien", "shirt_number": 1, "condition": 85, "age": 26,
            "speed": 68, "passing": 66, "dribble": 64, "positioning": 68,
            "technique": 65, "finishing": 58, "defense": 67, "stamina": 78}]
    for i in range(4):
        out.append({"id": 101 + i + (0 if prefix == "h" else 50), "first_name": "J",
                    "last_name": f"{prefix}{i}",
                    "position": ["Défenseur", "Ailier", "Pivot", "Universel"][i],
                    "shirt_number": 2 + i, "condition": 85, "age": 25,
                    "speed": 68, "passing": 66, "dribble": 64, "positioning": 68,
                    "technique": 65, "finishing": 58, "defense": 67, "stamina": 78})
    return out


STATE = {"elapsed_seconds": 300, "hg": 0, "ag": 0, "is_home": True,
         "lineup": people("h"), "opponent_lineup": people("a"),
         "possession_side": "h", "passes": {"h": 1, "a": 0},
         "players_on": {"h": 5, "a": 5}, "conditions": {}, "opponent_conditions": {},
         "finished": False, "half_time_break": False}

model = m2.Pitch2DWidget()
model.reset_teams("DOM", "EXT", "#2f6fed", "#c47220")
model.set_atmosphere(2500, 3000, ["KimoRent", "AeroFly"], "Arena Horizon",
                     arena_colors=("#2f6fed", "#14171f"), arena_level=6,
                     arena_lighting=6, arena_vip=1, arena_video=3,
                     arena_club="Horizon Futsal", arena_division=2)
model.note_state(copy.deepcopy(STATE))


def approx(a, b, tol=1e-6):
    return abs(float(a) - float(b)) <= tol


# ---------------------------------------------------------------- 1) interpolation
ent = model._teams["h"][2]
px, py = float(ent["pos"][0]), float(ent["pos"][1])
model._rx_prev_pos = {id(ent): (px - 0.20, py + 0.10)}
model._rx_t0, model._rx_t1 = 100.0, 100.016
sx, sy, svx, svy = model.sample_entity(ent, 100.008)
assert approx(sx, px - 0.10) and approx(sy, py + 0.05), (sx, sy)
# extrapolation bornée à 30 ms après le dernier pas (vitesse courante)
ent["vx"], ent["vy"] = 1.0, -0.5
ex, ey, _, _ = model.sample_entity(ent, 105.0)
assert approx(ex, min(1.0, px + 1.0 * 0.030)) and approx(ey, max(0.0, py - 0.5 * 0.030)), (ex, ey)
ent["vx"], ent["vy"] = 0.0, 0.0
# garde anti-téléportation : un saut > 0,30 unité normalisée coupe l'interpolation
model._rx_prev_pos = {id(ent): (px - 0.60, py)}
gx, gy, _, _ = model.sample_entity(ent, 100.008)
assert (gx, gy) == (px, py), (gx, gy)
model.reset_interpolation()
rx, ry, _, _ = model.sample_entity(ent, 100.008)
assert (rx, ry) == (px, py)
# ballon : même loi + extrapolation bornée
model._ball["pos"] = [0.42, 0.46]
model._ball["vx"], model._ball["vy"], model._ball["z"] = 0.9, 0.0, 0.2
model._rx_prev_ball = (0.30, 0.40, 0.0)
model._rx_t0, model._rx_t1 = 100.0, 100.016
bx, by, bz, bvx, _ = model.sample_ball(100.008)
assert approx(bx, 0.36) and approx(by, 0.43), (bx, by)
ex2, _, _, _, _ = model.sample_ball(105.0)
assert approx(ex2, 0.42 + 0.9 * 0.030), ex2
model.reset_interpolation()
model._ball_trail = []
print("1) interpolation joueurs/ballon : milieu exact, extrapolation bornée, garde téléportation")

# ---------------------------------------------------------------- 2) poses -> maillage, lecture seule
snap_ent = copy.deepcopy(ent)
snap_ball = copy.deepcopy(model._ball)
state_before = copy.deepcopy(STATE)
dyn0, trans0 = m3._build_dynamic_mesh(model, time.monotonic(), {})
assert ent == snap_ent and model._ball == snap_ball and STATE == state_before
poses = {}
for side in ("h", "a"):
    for e in model._teams[side]:
        s = model.sample_entity(e, time.monotonic())
        poses[id(e)] = (s[0] + 0.25, s[1], s[2], s[3])
dyn1, _ = m3._build_dynamic_mesh(model, time.monotonic(), {}, poses=poses)


def xs(builder):
    data = builder.data()
    vals = struct.unpack("<%df" % (len(data) // 4), data)
    return [vals[i] for i in range(0, len(vals), 10)]


assert dyn0.vertex_count() == dyn1.vertex_count() > 12000
x0, x1 = xs(dyn0), xs(dyn1)
assert len(x0) == len(x1) and max(abs(a - b) for a, b in zip(x0, x1)) > 5.0
assert ent == snap_ent and model._ball == snap_ball and STATE == state_before
print("2) poses injectées : sommets déplacés, modèle et état de match intacts")

# ---------------------------------------------------------------- 3) finesse adaptative du maillage
counts = {}
for det in (1.0, 0.80, 0.62):
    d, t = m3._build_dynamic_mesh(model, time.monotonic(), {}, detail=det)
    assert len(d.data()) % 40 == 0 and len(t.data()) % 40 == 0
    counts[det] = (d.vertex_count(), t.vertex_count())
assert counts[1.0][0] > counts[0.80][0] > counts[0.62][0] > 9000, counts
assert counts[1.0][1] >= counts[0.80][1] >= counts[0.62][1], counts
# traînée de vitesse du ballon sur les frappes (plus de sommets transparents)
model.reset_interpolation()
model._ball_trail = []
model._ball["vx"], model._ball["vy"] = 0.0, 0.0
_now = time.monotonic()
_, trans_slow = m3._build_dynamic_mesh(model, _now, {})
model._ball["vx"], model._ball["vy"] = 0.95, 0.10
_, trans_fast = m3._build_dynamic_mesh(model, _now, {})
assert trans_fast.vertex_count() > trans_slow.vertex_count(), (
    trans_slow.vertex_count(), trans_fast.vertex_count())
model._ball["vx"], model._ball["vy"] = 0.0, 0.0
print("3) détail maillage décroissant (", counts[1.0][0], "->", counts[0.62][0],
      "sommets ) + traînée de frappe")

# ---------------------------------------------------------------- 4) qualité adaptative (frame pacing)
view = m3.Pitch3DView(model)
assert model._timer.timerType() == Qt.PreciseTimer
assert view._timer.timerType() == Qt.PreciseTimer
assert view.quality_level() == 0 and view._detail == 1.0 and view.perf_ms() == 0.0
for _ in range(40):
    view._adapt_quality(22.0)
assert view.quality_level() == 1 and view._detail < 1.0 and view._perf_scale < 1.0, view.quality_level()
for _ in range(40):
    view._adapt_quality(22.0)
assert view.quality_level() == 2 and view.perf_ms() > 15.5
for _ in range(400):
    view._adapt_quality(2.0)
assert view.quality_level() == 1, view.quality_level()   # remonte par paliers, jamais d'oscillation
import inspect
paint_src = inspect.getsource(m3.Pitch3DView.paintGL)
assert "_adapt_quality" in paint_src and "vbo.write(" in inspect.getsource(m3.Pitch3DView._upload)
view.close(); view.deleteLater(); q.processEvents()
print("4) qualité adaptative : 0 -> 1 -> 2 sous charge, remontée douce, upload réutilisé")

# ---------------------------------------------------------------- 5) caméra souple façon FM
cam = m3.Pitch3DView(model)
cam.resize(800, 450)
tbase = time.monotonic()
model.reset_interpolation()
model._ball["vx"] = model._ball["vy"] = 0.0
model._ball["pos"] = [0.10, 0.5]
cam._cam_eye = None
cam._update_camera(tbase)
ex0 = cam._cam_eye.x()
cam._update_camera(tbase + 0.016)
ex1 = cam._cam_eye.x()
model._ball["pos"] = [0.90, 0.5]
cam._update_camera(tbase + 0.032)
ex2 = cam._cam_eye.x()
for k in range(3, 90):
    cam._update_camera(tbase + 0.016 * k)
ex3 = cam._cam_eye.x()
fov_tension = cam._cam_fov
assert abs(ex2 - ex1) > 0.001, "la caméra doit suivre le ballon"
assert abs(ex2 - ex1) < abs(ex3 - ex1) * 0.6, (ex1, ex2, ex3)   # convergence, pas de saut
# au centre du terrain : cadrage calme, FOV plus large que sous tension
model._ball["pos"] = [0.5, 0.5]
for k in range(90, 180):
    cam._update_camera(tbase + 0.016 * k)
assert cam._cam_fov > fov_tension + 0.4, (cam._cam_fov, fov_tension)
assert ex0 < ex3, "la caméra suit le ballon d'un bord à l'autre"
model._ball["pos"] = [0.42, 0.46]
print("5) caméra : suivi anticipé progressif, convergence sans saut, zoom sous tension")

# ---------------------------------------------------------------- 6) HUD aligné sur l'instant de rendu
model.reset_interpolation()
px, py = float(ent["pos"][0]), float(ent["pos"][1])
model._rx_prev_pos = {id(ent): (px - 0.20, py + 0.10)}
model._rx_t0, model._rx_t1 = 100.0, 100.016
cam._snapshot_poses(100.008)
wx, wy = cam.entity_world_pos(ent)
assert approx(wx, (px - 0.10 - 0.5) * 40.0, 1e-4) and approx(wy, (py + 0.05 - 0.5) * 20.0, 1e-4), (wx, wy)
model.reset_interpolation()
cam.close(); cam.deleteLater(); q.processEvents()
print("6) HUD : numéros projetés à la position interpolée de la frame")

print("RESULT: ALL OK")
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
