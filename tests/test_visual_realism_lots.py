# -*- coding: utf-8 -*-
"""Perfectionnement visuel du moteur 3D (lots 1 à 3) : tenues/motifs/numéros/
morphologies, éclairage PBR/IBL, comportements visuels, blending + recalage au
sol + contact ballon, staff de touche, réalisateur et replay enrichis."""
import copy
import dataclasses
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

TMP = tempfile.mkdtemp(prefix="fm_visual_lots_")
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
from match_render.assets import build_arena_meshes, make_led_texture, make_number_texture
from match_render.ball_physics import BallPhysics, RADIUS
from match_render.director import TVDirector
from match_render.replay3d import build_replay_frame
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
    model.set_team_kits(None, None, "diagonal", "checker")
    model.set_atmosphere(2600, 3200, ["KimoRent", "AeroFly", "JGames"], "Arena Horizon",
                         arena_colors=("#1f6f8f", "#0d2538"), arena_level=6,
                         arena_lighting=7, arena_vip=1, arena_video=2,
                         arena_club="Horizon Futsal", arena_division=2)
    model.note_state(copy.deepcopy(STATE))
    return model


model = build_model()
frame = build_match_frame(model, time.monotonic())
assert len(frame.players) == 10
# motifs de club transmis à la 3D (et gardiens en maillot uni)
p_h = [p for p in frame.players if p.side == "h"]
assert all(p.pattern == 3 for p in p_h if not p.gk), [p.pattern for p in p_h]
assert all(p.pattern == 0 for p in p_h if p.gk)
p_a = [p for p in frame.players if p.side == "a"]
assert all(p.pattern == 4 for p in p_a if not p.gk)
assert all(p.pattern == 0 for p in p_a if p.gk)
print("1) motifs de kit : diagonale (h) / damier (a) / uni gardiens")

# --------------------------------------------------------------------------- 2) mesh anatomie & textures
proc = H.build_procedural_mesh()
assert proc.vertex_count > 2000 and proc.triangle_count > 3200, (proc.vertex_count, proc.triangle_count)
assert {10, 11}.issubset({int(m) for m in np.unique(proc.mats)}), "yeux blancs + bouche attendus"
assert np.isfinite(proc.positions).all() and abs(float(proc.positions[:, 2].min())) < 0.05
glb = H.get_character_mesh(prefer_gltf=True)
assert glb.source.startswith("gltf:") and glb.vertex_count == proc.vertex_count
num_bytes, num_size = make_number_texture(640, 64)
assert num_size == (640, 64) and len(num_bytes) == 640 * 64 * 4
led_bytes, led_size = make_led_texture(frame.arena, 2048, 128)
assert led_size == (2048, 128) and len(led_bytes) == 2048 * 128 * 4
meshes = build_arena_meshes(frame.arena)
assert float(meshes["crowd"][:, 9].min()) == 2.0 and float(meshes["crowd"][:, 9].max()) == 2.0, \
    "le public doit porter le marqueur d'animation shader (uv.x = 2)"
assert meshes["counts"]["crowd"] > 14000, meshes["counts"]["crowd"]
assert "eye" not in str(proc.mats[:1])
print("2) anatomie & assets :", proc.vertex_count, "sommets,", proc.triangle_count, "triangles,",
      "atlas numéros, LED 2048×128, marqueur public")

# --------------------------------------------------------------------------- 3) comportements visuels / morphologies
p0 = p_h[1]
p_base = dataclasses.replace(p0, action="idle", action_phase=0.0, celebrating=False, gk=False,
                             stance="idle", speed=0.0, run_intensity=0.0, run_phase=None)
# morphologies déterministes et différentes selon rôle
m_a = HA._morph_for(dataclasses.replace(p_base, role="Ailier"))
m_p = HA._morph_for(dataclasses.replace(p_base, role="Pivot"))
assert m_a != m_p and m_p[0] > m_a[0] and m_p[2] > m_a[2], (m_a, m_p)
# regard vers le ballon : la tête tourne quand le ballon est sur le côté
ball_left = SimpleNamespace(x=float(p_base.x) + 2.0 * (-math.sin(p_base.facing)),
                            y=float(p_base.y) + 2.0 * math.cos(p_base.facing),
                            z=1.0, vx=0.0, vy=0.0)
ctx = SimpleNamespace(ball=ball_left, players=frame.players, referees=frame.referees,
                      possession="h", goal_flash=None, celebrate=None, pass_fx=None,
                      receive_fx=None, duel=None, action_actor_id=0,
                      arena=frame.arena, colors=frame.colors)
ang_no, _, _ = HA._player_pose(p_base, 50.0)
ang_look, _, _ = HA._player_pose(p_base, 50.0, ctx)
assert abs(ang_look[4, 2]) > abs(ang_no[4, 2]) + 0.03, "la tête doit suivre le ballon"
# célébrations variées selon le joueur (3 variantes)
cels = []
for idx in (0, 1, 2):
    pc = dataclasses.replace(p_base, index=idx, celebrating=True, run_intensity=0.0,
                             speed=0.0, run_phase=None)
    a_c, _, _ = HA._player_pose(pc, 50.0)
    cels.append(a_c)
assert not np.allclose(cels[0], cels[1]) and not np.allclose(cels[1], cels[2])
# frustration des adversaires après un but encaissé
flash = {"side": "h", "until": 52.0, "now": 50.0}
ctx_frust = SimpleNamespace(**{**ctx.__dict__, "goal_flash": flash})
p_away = [p for p in p_a if not p.gk][0]
p_away2 = dataclasses.replace(p_away, action="idle", celebrating=False, speed=0.0,
                              run_intensity=0.0, run_phase=None, stance="idle")
a_frust, _, _ = HA._player_pose(p_away2, 50.0, ctx_frust)
a_norm, _, _ = HA._player_pose(p_away2, 50.0)
assert float(np.abs(a_frust[:3, 1].mean())) > float(np.abs(a_norm[:3, 1].mean())), "buste penché"
print("3) comportements : regards vers le ballon, morphologies par rôle, 3 célébrations, frustration")

# --------------------------------------------------------------------------- 4) blending, sol, inertie
HA.reset_pose_cache()
fr_a = SimpleNamespace(**{**ctx.__dict__, "ball": frame.ball})
def fake_shot(t_now):
    pp = dataclasses.replace(p0, action="shot", action_phase=0.4, celebrating=False,
                             speed=0.0, run_intensity=0.0, run_phase=None)
    players = (pp,) + tuple(p for p in frame.players if p is not p0)
    return SimpleNamespace(**{**fr_a.__dict__, "players": players})
now = 400.0
d_idle = HA.build_character_draws(fr_a, now)[1]
d_mid = HA.build_character_draws(fake_shot(now + 0.03), now + 0.03)[1]
d_end = HA.build_character_draws(fake_shot(now + 0.40), now + 0.40)[1]
assert not np.allclose(d_idle["bones"], d_end["bones"])
assert not np.allclose(d_mid["bones"], d_end["bones"], atol=1e-3), \
    "le crossfade doit encore être en cours juste après le changement d'action"
# recalage au sol : le pied le plus bas est ramené au sol même si la racine est haute
ang0 = np.zeros((1, H.BONE_COUNT, 3), dtype="f4")
root0 = np.array([[0.0, 0.0, 0.0, 0.0, 0.20, 0.0, 0.0, 0.0, 1.0]], dtype="f4")
Mg = HA._solve_batch(ang0, root0, np.array([True]))
Mng = HA._solve_batch(ang0, root0, None)
assert float(Mg[0, 0, 2, 3]) < float(Mng[0, 0, 2, 3]) - 0.10, "correction de hauteur attendue"
refs = np.array([[0.0, 0.14, 0.006], [0.17, 0.13, 0.006], [-0.06, 0.12, 0.006],
                 [0.0, -0.14, 0.006], [0.17, -0.13, 0.006], [-0.06, -0.12, 0.006]], dtype="f4")
minz = min(float((Mg[0, b, 2, 0] * refs[:, 0] + Mg[0, b, 2, 1] * refs[:, 1]
                  + Mg[0, b, 2, 2] * refs[:, 2] + Mg[0, b, 2, 3]).min()) for b in (13, 16))
assert abs(minz - 0.004) < 0.012, minz
HA.reset_pose_cache()
print("4) animation : crossfade d'action, recalage automatique des pieds au sol")

# --------------------------------------------------------------------------- 5) contact ballon / physique
class _Ball:
    pass
def bframe(t, x, y, z, vx, vy, players=()):
    return SimpleNamespace(now=t, ball=SimpleNamespace(x=x, y=y, z=z, vx=vx, vy=vy),
                           players=tuple(players))
bp_plain = BallPhysics()
bp_lock = BallPhysics()
x0 = -4.0
for i in range(20):
    t = i * 0.016
    x = x0 + 12.0 * t
    bp_plain.update(bframe(t, x, 1.0, RADIUS, 12.0, 0.0))
    pl = SimpleNamespace(shown=True, x=x - 0.4, y=1.0, action="pass", action_phase=0.20)
    bp_lock.update(bframe(t, x, 1.0, RADIUS, 12.0, 0.0, (pl,)))
off_plain = math.hypot(bp_plain.state.offset_x, bp_plain.state.offset_y)
off_lock = math.hypot(bp_lock.state.offset_x, bp_lock.state.offset_y)
assert off_lock < off_plain * 0.55, (off_lock, off_plain)
# fin de frappe : impulsion d'écrasement / poussière
pl2 = SimpleNamespace(shown=True, x=x - 0.4, y=1.0, action="pass", action_phase=0.5)
st = bp_lock.update(bframe(0.36, x + 0.2, 1.0, RADIUS, 12.0, 0.0, (pl2,)))
assert st.squash > 0.2, st.squash
print("5) interaction ballon : verrouillage au pied pendant l'armement, impulsion au contact")

# --------------------------------------------------------------------------- 6) staff de touche & replay enrichi
staff = HA.build_sideline_draws(frame, time.monotonic())
assert len(staff) == 8 and all(d["kind"] == "staff" for d in staff)
assert all(np.isfinite(d["bones"]).all() and d["bones"].shape == (17, 4, 4) for d in staff)
fr_goal = SimpleNamespace(**{**fr_a.__dict__, "goal_flash": {"side": "h", "until": time.monotonic() + 2.0}})
staff_goal = HA.build_sideline_draws(fr_goal, time.monotonic())
assert not np.allclose(staff[0]["bones"], staff_goal[0]["bones"], atol=1e-4), \
    "le banc doit réagir au but"
# replay : actions reconstituées (frappe/plongeon/célébration)
base = build_match_frame(model, 10.0)
frames = []
for i in range(21):
    tt = i * 0.1
    poses = []
    for j in range(10):
        ux = 0.30 + 0.40 * (tt / 2.0) + (0.01 * j if j < 5 else -0.01 * (j - 5))
        uy = 0.5 + 0.12 * math.sin(j * 1.3 + tt * 2.0) * (1 if j < 5 else -1)
        poses.append((ux, uy, True))
    frames.append((tt, 0.35 + 0.30 * (tt / 2.0), 0.5 - 0.10 * math.sin(tt * 1.5), 0.0, tuple(poses)))
clip = {"id": 4, "kind": "goal", "label": "BUT !", "frames": tuple(frames),
        "span": 2.0, "speed": 0.5}
rf = build_replay_frame(base, clip, 1.9, now=77.0)
assert any(p.celebrating and p.action == "celebrate" for p in rf.players), \
    "les joueurs doivent célébrer en fin de replay de but"
assert rf.extra.get("replay") is True
print("6) staff de touche animé (8 personnages, réaction au but), replay : célébrations reconstituées")

# --------------------------------------------------------------------------- 7) réalisateur : coupe franche
director = TVDirector()
d_frame = SimpleNamespace(ball=SimpleNamespace(x=0.0, y=0.0, z=0.115, vx=0.0, vy=0.0),
                          players=(), goal_flash=None, celebrate=None, pass_fx=None,
                          receive_fx=None, possession="h", action_actor_id=0)
cam = MatchCamera()
cam.set_camera_mode("realisation", now=100.0)
for k in range(8):
    cam.update(d_frame, 100.0 + k * 0.02, 16 / 9)
assert cam.active_shot() == "tv"
shot_frame = SimpleNamespace(ball=SimpleNamespace(x=16.0, y=0.0, z=0.115, vx=10.0, vy=0.0),
                             players=(SimpleNamespace(shown=True, action="shot", action_phase=0.3,
                                                      side="h", gk=False, x=16.0, y=0.0),),
                             goal_flash=None, celebrate=None, pass_fx=None,
                             receive_fx=None, possession="h", action_actor_id=0)
cam.update(shot_frame, 100.7, 16 / 9)
assert cam.active_shot() == "but"
fx, fy = cam._focus_point(shot_frame, 100.7)
eye_t, center_t, fov_t, _ = cam._targets(shot_frame, 100.7, fx, fy)
assert np.allclose(cam._cam_eye, eye_t, atol=1e-4), "coupe franche attendue en mode réalisation"
assert np.allclose(cam._cam_fov, fov_t, atol=1e-4)
print("7) réalisateur : coupe franche (snap) vers le nouveau plan, sans glissement")

# --------------------------------------------------------------------------- 8) cache extras & vue native
class _Uni:
    def __init__(self):
        self.value = None
class _DummyProg:
    def __init__(self):
        self.data = {}
    def __getitem__(self, name):
        return self.data.setdefault(name, _Uni())
rs = ModernRenderer.__new__(ModernRenderer)
rs._char_extra_cache = {}
prog = _DummyProg()
cols = {"secondary": (0.9, 0.2, 0.2), "pattern": 3.0}
w1 = rs._set_char_extras(prog, cols, (1.02, 0.99, 1.04), 9.0)
assert w1 == 4, w1
assert rs._set_char_extras(prog, cols, (1.02, 0.99, 1.04), 9.0) == 0
assert rs._set_char_extras(prog, cols, (1.02, 0.99, 1.04), 10.0) == 1
assert prog.data["uNumber"].value == 10.0 and prog.data["uPattern"].value == 3.0

before = copy.deepcopy(STATE)
view = MatchPitchView()
view.setAttribute(Qt.WA_DontShowOnScreen, True)
view.resize(1000, 560)
view.show(); q.processEvents()
view.reset_teams("Horizon Futsal", "Olympique Rouge", "#2f6fed", "#e0b13c")
view.set_team_kits(None, None, "diagonal", "checker")
view.set_atmosphere(2600, 3200, ["KimoRent", "AeroFly"], "Arena Horizon",
                    arena_colors=("#1f6f8f", "#0d2538"), arena_level=6, arena_lighting=7)
view.note_state(copy.deepcopy(STATE), animate=True)
assert view.set_view_mode("3d") == "3d"
QTest.qWait(900); q.processEvents()
if view.pitch3d.gl_ok:
    QTest.qWait(100); q.processEvents()
    pd = view.pitch3d
    pd.set_quality_profile("cinema")
    QTest.qWait(60); q.processEvents()
    r = pd._renderer
    assert r is not None and r.use_skinned and r._num_tex is not None
    assert r._char_extra_cache.get("uMorph") is not None
    pm = view.grab(); img = pm.toImage()
    assert not pm.isNull() and pm.width() > 400
    pal = {}
    green = 0
    for yy in range(0, img.height(), 12):
        for xx in range(0, img.width(), 12):
            c = img.pixelColor(xx, yy)
            pal[(c.red() // 32, c.green() // 32, c.blue() // 32)] = 1
            if c.green() > c.red() + 12:
                green += 1
    assert len(pal) > 8 and green > 100
    # profondeur de champ : active en plans rapprochés (ballon/célébration), coupée en tactique/performance
    view.set_camera_mode("ballon")
    QTest.qWait(120); q.processEvents()
    rep_dof = pd.quality_report().get("post_fx", {})
    assert rep_dof.get("dof", 0.0) > 0.2, rep_dof
    view.set_camera_mode("tactique")
    QTest.qWait(100); q.processEvents()
    assert pd.quality_report().get("post_fx", {}).get("dof", 0.0) == 0.0
    pd.set_quality_profile("performance")
    view.set_camera_mode("ballon")
    QTest.qWait(100); q.processEvents()
    assert pd.quality_report().get("post_fx", {}).get("dof", 0.0) == 0.0
    pd.set_quality_profile("auto")
    # personnel de touche réellement dessiné (draws supplémentaires)
    fr_live = build_match_frame(view.model, time.monotonic())
    assert len(HA.build_character_draws(fr_live, time.monotonic())) == 12
    assert len(HA.build_sideline_draws(fr_live, time.monotonic())) == 8
    pd.release_gpu_resources(full=True)
    assert pd.gpu_memory_bytes() == 0
    print("8) vue native : tenues/morphologies/numéros/IBL + staff,", len(pal), "palettes,", green,
          "cellules vertes")
else:
    assert view.pitch3d.gl_failed and view.pitch3d.fallback_reason
    view._on_3d_fallback(view.pitch3d.fallback_reason or "OpenGL indisponible")
    assert view.effective_mode == "2d"
    print("8) vue native : OpenGL indisponible, repli 2D vérifié (", view.pitch3d.fallback_reason, ")")
assert before == STATE
view.close(); q.processEvents()
view.deleteLater(); q.processEvents()
assert not os.path.exists(r"C:\FM2027V2\data\error.log") or os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
print("RESULT: ALL OK")
