# -*- coding: utf-8 -*-
"""Moteur 3D moderne — Phase 4 : personnages humanoïdes squelettés (GLB/glTF,
17 os, skinning GPU), animations procédurales, physique visuelle du ballon."""
import copy
import dataclasses
import json
import math
import os
import struct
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

TMP = tempfile.mkdtemp(prefix="fm_modern3d_p4_")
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
from match_render import MatchFrame, build_match_frame
from match_render import humanoid as H
from match_render import humanoid_anim as HA
from match_render.ball_physics import (BallPhysics, GRAVITY, RESTITUTION, RADIUS,
                                       ballistic_height, bounce_apex, integrate_bounce)
from match_render.gltf import load_character_glb, write_character_glb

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


# --------------------------------------------------------------------------- 1) glTF / GLB
proc = H.build_procedural_mesh()
assert proc.vertex_count > 1200, proc.vertex_count
assert proc.triangle_count > 2000, proc.triangle_count
P = proc.positions
assert abs(float(P[:, 2].min())) < 0.05, float(P[:, 2].min())
assert 1.72 < float(P[:, 2].max()) < 1.90, float(P[:, 2].max())
assert 0.30 < float(np.abs(P[:, 1]).max()) < 0.60
assert float(P[:, 0].max()) > 0.12 and float(P[:, 0].min()) < -0.08
nlen = np.linalg.norm(proc.normals, axis=1)
assert np.allclose(nlen, 1.0, atol=1e-3), (nlen.min(), nlen.max())
mats_present = {int(m) for m in np.unique(proc.mats)}
for required in (0, 1, 2, 3, 4, 5, 6, 7, 9):
    assert required in mats_present, (required, mats_present)
assert float(proc.weights.sum(axis=1).min()) > 0.999
assert float(proc.weights.sum(axis=1).max()) < 1.001
assert float(proc.joints.min()) >= 0.0 and float(proc.joints.max()) < H.BONE_COUNT
assert len(proc.interleaved()) == proc.vertex_count * 15 * 4, "layout GPU = 15 floats/sommet"
assert H.BONE_COUNT == 17 and len(H.BONE_PARENT) == 17 and len(H.BONE_PIVOTS) == 17

assert os.path.isfile(H.DEFAULT_GLB_PATH), H.DEFAULT_GLB_PATH
glb_size = os.path.getsize(H.DEFAULT_GLB_PATH)
assert glb_size > 50000, glb_size
with open(H.DEFAULT_GLB_PATH, "rb") as fh:
    head = fh.read(12)
magic, version, total = struct.unpack("<III", head)
assert magic == 0x46546C67 and version == 2 and total == glb_size
glb_mesh = load_character_glb(H.DEFAULT_GLB_PATH, H.BONE_NAMES)
assert glb_mesh.source.startswith("gltf:") and glb_mesh.vertex_count == proc.vertex_count
assert np.allclose(glb_mesh.positions, proc.positions, atol=1e-5)
assert np.allclose(glb_mesh.normals, proc.normals, atol=1e-5)
assert np.allclose(glb_mesh.mats, proc.mats)
assert np.allclose(glb_mesh.joints, proc.joints)
assert np.allclose(glb_mesh.weights, proc.weights, atol=1e-5)
assert np.array_equal(glb_mesh.indices, proc.indices)
assert len(glb_mesh.interleaved()) == glb_mesh.vertex_count * 15 * 4
# en-tête JSON conforme (skin 17 os + inverseBindMatrices + attributs skinnés)
with open(H.DEFAULT_GLB_PATH, "rb") as fh:
    raw = fh.read()
jlen, jtype = struct.unpack_from("<II", raw, 12)
assert jtype == 0x4E4F534A
gltf_doc = json.loads(raw[20:20 + jlen].decode("utf-8").rstrip("\x00 "))
assert len(gltf_doc["skins"][0]["joints"]) == 17
assert "inverseBindMatrices" in gltf_doc["skins"][0]
attrs = gltf_doc["meshes"][0]["primitives"][0]["attributes"]
for key in ("POSITION", "NORMAL", "JOINTS_0", "WEIGHTS_0", "TEXCOORD_0"):
    assert key in attrs, attrs
# cache / repli / erreurs
assert H.get_character_mesh(prefer_gltf=True).source.startswith("gltf:")
assert H.get_character_mesh(prefer_gltf=True, glb_path=os.path.join(TMP, "absent.glb")).source == "procedural"
assert H.get_character_mesh(prefer_gltf=False).source == "procedural"
tmp_glb = os.path.join(TMP, "humanoid_roundtrip.glb")
H.export_humanoid_glb(tmp_glb)
reloaded = load_character_glb(tmp_glb, H.BONE_NAMES)
assert reloaded.vertex_count == proc.vertex_count and np.allclose(reloaded.positions, proc.positions, atol=1e-5)
bad = os.path.join(TMP, "bad.glb")
with open(bad, "wb") as fh:
    fh.write(b"not a glb file at all")
try:
    load_character_glb(bad, H.BONE_NAMES)
    raise AssertionError("un GLB invalide doit être rejeté")
except ValueError:
    pass
try:
    load_character_glb(tmp_glb, ("os_inexistant",))
    raise AssertionError("un squelette incomplet doit être rejeté")
except ValueError:
    pass
print("1) glTF/GLB :", proc.vertex_count, "sommets,", proc.triangle_count, "triangles,",
      glb_size, "octets, 17 os, 4 influences, aller-retour exact")

# --------------------------------------------------------------------------- 2) animation
model = build_model()
model.note_state(copy.deepcopy(STATE))
before = copy.deepcopy(STATE)
now = time.monotonic()
frame = build_match_frame(model, now)
assert isinstance(frame, MatchFrame)
draws = H.build_character_draws(frame, now)
assert len(draws) == 12, len(draws)
assert sum(1 for d in draws if d["kind"] == "referee") == 2
ph = np.concatenate([glb_mesh.positions, np.ones((glb_mesh.vertex_count, 1), "f4")], axis=1)
jj = glb_mesh.joints.astype(int)
ww = glb_mesh.weights
shown_players = [p for p in frame.players if p.shown]
for i, d in enumerate(draws[:len(shown_players)]):
    B = d["bones"]
    assert B.shape == (17, 4, 4) and np.isfinite(B).all()
    assert np.allclose(B[:, 3, :], np.tile([0.0, 0.0, 0.0, 1.0], (17, 1)), atol=1e-5)
    assert len(d["bone_bytes"]) == 17 * 16 * 4
    assert d["bone_bytes"] == np.ascontiguousarray(B.transpose(0, 2, 1), dtype="f4").tobytes()
    for key in ("primary", "shorts", "trim", "socks", "skin", "hair", "shoe", "glove", "sole", "band"):
        assert key in d["colors"], key
    sk = np.zeros((glb_mesh.vertex_count, 3), dtype="f4")
    for k in range(4):
        M = B[jj[:, k]]
        sk += np.einsum("nij,nj->ni", M, ph)[:, :3] * ww[:, k:k + 1]
    assert np.isfinite(sk).all()
    p = shown_players[i]
    assert abs(float(sk[:, 0].mean()) - p.x) < 1.2 and abs(float(sk[:, 1].mean()) - p.y) < 1.2
    assert float(sk[:, 2].min()) > -0.4 and float(sk[:, 2].max()) < 2.7, (sk[:, 2].min(), sk[:, 2].max())
    assert float(sk[:, 2].max() - sk[:, 2].min()) > 0.9

# pose batch : identité + pivots
ang0 = np.zeros((1, H.BONE_COUNT, 3), dtype="f4")
mats0 = HA.solve_pose_matrices(ang0, np.array([[2.0, 3.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 1.0]], dtype="f4"))[0]
for b in range(H.BONE_COUNT):
    pv = np.array(list(H.BONE_PIVOTS[b]) + [1.0], dtype="f4")
    got = (mats0[b] @ pv)[:3]
    assert np.allclose(got, (2.0, 3.0, 0.0) + np.array(H.BONE_PIVOTS[b]), atol=1e-4), b

# animations distinctes : repos / course / frappe / plongeon / célébration
p0 = shown_players[1]
p_idle = dataclasses.replace(p0, action="idle", action_phase=0.0, celebrating=False, gk=False,
                             stance="idle", speed=0.0, run_intensity=0.0, run_phase=None)
p_run_a = dataclasses.replace(p0, action="idle", action_phase=0.0, celebrating=False, gk=False,
                              stance="run", speed=7.0, run_intensity=1.0, run_phase=0.4)
p_run_b = dataclasses.replace(p_run_a, run_phase=1.9)
p_kick = dataclasses.replace(p0, action="shot", action_phase=0.65, celebrating=False, gk=False,
                             stance="idle", speed=0.0, run_intensity=0.0, run_phase=None)
p_dive = dataclasses.replace(p0, action="dive", action_phase=1.0, celebrating=False, gk=True,
                             role="Gardien", stance="gk_move", speed=0.0, run_intensity=0.0,
                             run_phase=None, dive_dir=1.0)
p_cel = dataclasses.replace(p0, action="celebrate", action_phase=0.5, celebrating=True, gk=False,
                            stance="idle", speed=0.0, run_intensity=0.0, run_phase=None)


def pose_matrix(pl):
    ang, root, _cols = HA._player_pose(pl, now)
    return HA.solve_pose_matrices(ang[None], np.asarray([root], dtype="f4"))[0]


M_idle = pose_matrix(p_idle)
M_run_a = pose_matrix(p_run_a)
M_run_b = pose_matrix(p_run_b)
M_kick = pose_matrix(p_kick)
M_dive = pose_matrix(p_dive)
M_cel = pose_matrix(p_cel)
assert not np.allclose(M_idle, M_run_a)
assert not np.allclose(M_run_a, M_run_b, atol=1e-3)


def pivot_world(M, bone):
    pv = np.array(list(H.BONE_PIVOTS[bone]) + [1.0], dtype="f4")
    return (M[bone] @ pv)[:3]


assert pivot_world(M_cel, 10)[2] > pivot_world(M_cel, 4)[2] + 0.15, "célébration : mains levées"
assert pivot_world(M_idle, 10)[2] < 1.25, "repos : mains basses"
assert pivot_world(M_dive, 0)[2] < 0.72, "plongeon : corps abaissé"
assert abs(pivot_world(M_dive, 4)[1] - pivot_world(M_dive, 0)[1]) > 0.30, "plongeon : corps incliné"
assert abs(pivot_world(M_kick, 13)[0] - pivot_world(M_kick, 16)[0]) > 0.18, "frappe : jambe armée"
assert abs(pivot_world(M_run_a, 13)[0] - pivot_world(M_run_a, 16)[0]) > 0.15, "course : foulée"

# budget CPU de l'animation (10 joueurs + 2 arbitres)
t0 = time.perf_counter()
for _ in range(20):
    draws = H.build_character_draws(frame, now)
dt_ms = (time.perf_counter() - t0) / 20.0 * 1000.0
assert dt_ms < 8.0, round(dt_ms, 2)
assert before == STATE, "l'animation ne doit jamais modifier match_state"
print("2) animation squelettique : 12 personnages, 17 os, repos/course/frappe/plongeon/",
      "célébration distincts,", round(dt_ms, 2), "ms/image")

# --------------------------------------------------------------------------- 3) physique ballon
assert abs(ballistic_height(5.0, 0.0)) < 1e-9
apex_t = 5.0 / GRAVITY
assert abs(ballistic_height(5.0, apex_t) - (5.0 * apex_t - 0.5 * GRAVITY * apex_t * apex_t)) < 1e-6
assert ballistic_height(5.0, apex_t) > ballistic_height(5.0, apex_t + 0.1)
assert abs(bounce_apex(5.0) - (5.0 * RESTITUTION) ** 2 / (2 * GRAVITY)) < 1e-6
assert bounce_apex(5.0) < bounce_apex(5.0, restitution=0.8)
h, vz, imp = integrate_bounce(0.01, -1.0, 0.016)
assert h == 0.0 and vz == 0.0 and imp > 0.0
h, vz, imp = integrate_bounce(0.8, 0.0, 0.016)
assert 0.7 < h < 0.8 and vz < 0.0 and imp == 0.0


def mk_bframe(t, x, y, z, vx, vy):
    return SimpleNamespace(now=t, ball=SimpleNamespace(x=x, y=y, z=z, vx=vx, vy=vy))


bp = BallPhysics()
z = 1.2; vz_src = -2.0
bp.update(mk_bframe(0.0, 0.4, 0.2, z, 0.0, 0.0))
saw_bounce = False
for i in range(1, 40):
    t = i * 0.016
    z = max(RADIUS, z + vz_src * 0.016)
    if z <= RADIUS and vz_src < 0:
        vz_src = -vz_src * 0.5
    st = bp.update(mk_bframe(t, 0.4, 0.2, z, 0.0, 0.0))
    assert 0.0 <= st.squash <= 1.0
    assert math.isfinite(st.x) and math.isfinite(st.z)
    if st.bounces == 1:
        saw_bounce = True
    if saw_bounce and i > 36:
        break
assert saw_bounce and st.bounces == 1, "un impact au sol doit déclencher un rebond visuel"
assert max(len(st.trail), 1) <= 14
assert st.z >= RADIUS - 0.05

bp2 = BallPhysics()
x = -10.0
max_dev = 0.0
last = None
for i in range(60):
    t = i * 0.016
    x = -10.0 + 15.0 * t
    last = bp2.update(mk_bframe(t, x, 2.0, RADIUS, 15.0, 0.0))
    if i > 0:
        dev = math.hypot(last.x - x, last.y - 2.0)
        max_dev = max(max_dev, dev)
assert max_dev <= 0.32, max_dev
assert 1 <= len(last.trail) <= 14 and last.speed > 10.0
assert abs(last.offset_x) > 0.05, "avance prédictive attendue sur un ballon rapide"
# téléportation : remise à zéro propre
tp = bp2.update(mk_bframe(2.0, 5.0, -5.0, RADIUS, 0.0, 0.0))
assert abs(tp.x - 5.0) < 1e-4 and abs(tp.y + 5.0) < 1e-4
assert abs(tp.offset_x) < 1e-4 and len(tp.trail) == 1 and tp.bounces == 0
# ballon lent : pas d'avance parasite
bp3 = BallPhysics()
st = bp3.update(mk_bframe(0.0, 1.0, 1.0, RADIUS, 0.0, 0.0))
for i in range(1, 30):
    st = bp3.update(mk_bframe(i * 0.016, 1.0, 1.0, RADIUS, 0.0, 0.0))
assert abs(st.x - 1.0) < 1e-3 and abs(st.y - 1.0) < 1e-3
print("3) physique ballon : gravité/rebond amorti (x", round(RESTITUTION, 2),
      "), avance bornée", round(max_dev, 3), "m, traînée, téléportation propre")

# --------------------------------------------------------------------------- 4) vue native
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
    QTest.qWait(140); q.processEvents()
    view.pitch3d.stop(); QTest.qWait(40); q.processEvents()
    r = view.pitch3d._renderer
    assert r is not None and r.use_skinned is True
    assert r._char_source.startswith("gltf:"), r._char_source
    assert r._char_mesh.triangle_count > 2000 and r._char_mesh.source.startswith("gltf:")
    assert r._char_vbo is not None and r._char_ibo is not None
    assert r._ball_phys is not None
    report = view.pitch3d.quality_report()
    assert report["renderer"] == "moderngl" and report["gpu_memory_bytes"] > 0, report
    st = r._ball_phys.state
    assert math.isfinite(st.x) and math.isfinite(st.y) and math.isfinite(st.z)
    frame_now = build_match_frame(view.model, time.monotonic())
    st = r._ball_phys.update(frame_now)
    bm = r._ball_model(frame_now, st)
    assert bm.shape == (4, 4) and np.isfinite(bm).all()
    pm = view.grab(); img = pm.toImage()
    assert not pm.isNull() and pm.width() > 400
    colors = {}
    greenish = 0
    for yy in range(0, img.height(), 12):
        for xx in range(0, img.width(), 12):
            c = img.pixelColor(xx, yy)
            colors[(c.red() // 32, c.green() // 32, c.blue() // 32)] = 1
            if c.green() > c.red() + 12:
                greenish += 1
    assert len(colors) > 8, len(colors)
    assert greenish > 100, greenish
    assert view.pitch3d.project(0.0, 0.0, 0.0) is not None
    view.pitch3d.release_gpu_resources(full=True)
    assert view.pitch3d.gpu_memory_bytes() == 0
    print("4) vue native : personnages GLB skinnés (", r._char_source, "), physique ballon,",
          len(colors), "palettes,", greenish, "cellules vertes")
else:
    assert view.pitch3d.gl_failed and view.pitch3d.fallback_reason
    view._on_3d_fallback(view.pitch3d.fallback_reason or "OpenGL indisponible")
    assert view.effective_mode == "2d"
    print("4) vue native : OpenGL indisponible, repli 2D vérifié (", view.pitch3d.fallback_reason, ")")
assert before == STATE, "le rendu Phase 4 ne doit jamais modifier match_state"
view.close(); q.processEvents()
view.deleteLater(); q.processEvents()
assert not os.path.exists(r"C:\FM2027V2\data\error.log") or os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
print("RESULT: ALL OK")
