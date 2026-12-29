# -*- coding: utf-8 -*-
"""Moteur 3D moderne — Phase 5 : réalisation TV automatique, post-traitement
avancé (bloom/FXAA/grain), profils graphiques et replay 3D en ralenti."""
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

TMP = tempfile.mkdtemp(prefix="fm_modern3d_p5_")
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
from match_render.director import TVDirector
from match_render.replay3d import build_replay_frame, replay_duration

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


# --------------------------------------------------------------------------- 1) réalisateur TV
def syn_frame(ball_x=0.0, vx=0.0, action="idle", phase=0.3, goal_until=0.0,
              celebrate_until=0.0, pass_fx=None, receive_fx=None):
    players = [SimpleNamespace(shown=True,
                               action=(action if i == 4 else "idle"),
                               action_phase=(phase if i == 4 else 0.0))
               for i in range(10)]
    return SimpleNamespace(
        ball=SimpleNamespace(x=ball_x, y=0.0, z=0.115, vx=vx, vy=0.0),
        players=players, goal_flash={"side": "h", "until": goal_until} if goal_until else None,
        celebrate={"side": "h", "until": celebrate_until} if celebrate_until else None,
        pass_fx=pass_fx, receive_fx=receive_fx,
        action_actor_id=0, possession=None,
    )


d = TVDirector()
f0 = syn_frame()
t = 1000.0
assert d.observe(f0, t) == "tv"
assert d.cuts == 0 and d.current_reason() == "direct"
# tir près du but : coupe vers DERRIÈRE LE BUT (priorité supérieure)
f_shot = syn_frame(ball_x=16.0, action="shot", phase=0.4)
assert d.observe(f_shot, t + 0.8) == "but", d.snapshot(t + 0.8)
assert d.cuts == 1 and d.current_reason() == "tir"
# hystérésis : le plan « but » tient sa durée minimale même si l'action retombe
assert d.observe(syn_frame(), t + 1.0) == "but"
assert d.observe(syn_frame(), t + 2.0) == "but"
assert d.observe(syn_frame(), t + 2.6) == "tv"
# but : derrière le but puis célébration forcée
d2 = TVDirector()
t0 = 500.0
assert d2.observe(syn_frame(), t0) == "tv"
flash = syn_frame(goal_until=t0 + 2.2, celebrate_until=t0 + 3.0)
assert d2.observe(flash, t0 + 0.4) == "but"
assert d2.observe(flash, t0 + 1.3) == "celebration"
assert d2.observe(syn_frame(celebrate_until=t0 + 3.0), t0 + 1.6) == "celebration"
# duel / action → caméra ballon
d3 = TVDirector()
t1 = 200.0
assert d3.observe(syn_frame(action="duel"), t1) == "tv"
assert d3.observe(syn_frame(action="duel"), t1 + 0.75) == "ballon"
assert d3.current_reason() == "duel"
# plan d'ensemble périodique puis retour TV
d4 = TVDirector()
d4.reset(0.0)
assert d4.observe(syn_frame(), 1.0) == "tv"
assert d4.observe(syn_frame(), 25.0) == "panoramique"
assert d4.observe(syn_frame(), 26.0) == "panoramique"
assert d4.observe(syn_frame(), 28.5) == "tv"
# historique borné
snap = d4.snapshot(29.0)
for key in ("shot", "reason", "cuts", "in_shot", "history"):
    assert key in snap, key
assert snap["shot"] == "tv" and len(snap["history"]) <= 64
print("1) réalisateur TV : but → célébration, tir → but, duel → ballon, hystérésis,",
      "panoramique périodique")

# --------------------------------------------------------------------------- 2) caméra réalisateur
cam = MatchCamera()
assert cam.normalize_mode("auto") == "realisation"
assert cam.normalize_mode("réalisateur") == "realisation"
assert cam.normalize_mode("réalisation") == "realisation"
assert tuple(cam.TV_CAMERAS) == ("tactique", "tv", "but", "realisation")
assert cam.set_camera_mode("réalisateur TV", now=10.0)[0] == "RÉALISATION TV"
assert cam.is_director_mode() and cam.active_shot() == "tv"
cam.update(syn_frame(ball_x=16.0, action="shot"), 10.6, 16 / 9)
assert cam.active_shot() == "but", cam.active_shot()
rep = cam.director_report(10.6)
assert rep["shot"] == "but" and rep["active_shot"] == "but" and rep["cuts"] >= 1
assert cam.project(0.0, 0.0, 0.0, 1280, 720) is not None
assert cam.set_camera_mode("tv", now=12.0)[0] == "TV"
assert not cam.is_director_mode() and cam.active_shot() == "tv"
seq = []
for _ in range(4):
    seq.append(cam.cycle_tv_camera(now=12.0)[0])
assert seq == ["DERRIÈRE LE BUT", "RÉALISATION TV", "TACTIQUE", "TV"], seq
print("2) caméra : mode RÉALISATION TV + alias, plans actifs, cycle 4 vues")

# --------------------------------------------------------------------------- 3) replay 3D (pur)
model = build_model()
base = build_match_frame(model, 10.0)
assert len(base.players) == 10
frames = []
for i in range(21):
    tt = i * 0.1
    poses = []
    for j in range(10):
        ux = 0.30 + 0.40 * (tt / 2.0) + (0.02 * j if j < 5 else -0.02 * (j - 5))
        uy = 0.5 + 0.12 * math.sin(j * 1.3 + tt * 2.0) * (1 if j < 5 else -1)
        poses.append((ux, uy, True))
    frames.append((tt, 0.35 + 0.30 * (tt / 2.0), 0.5 - 0.10 * math.sin(tt * 1.5), 0.2, tuple(poses)))
clip = {"id": 1, "kind": "goal", "label": "BUT !", "detail": "Test", "frames": tuple(frames),
        "span": frames[-1][0], "speed": 0.5}
assert abs(replay_duration(clip) - 2.0 / 0.5) < 1e-6
mid = build_replay_frame(base, clip, 1.0, now=55.0)
assert mid.extra.get("replay") is True and mid.now == 55.0
assert abs(mid.ball.x - ((0.35 + 0.15) - 0.5) * 40.0) < 0.05, mid.ball.x
assert abs(mid.ball.y - (0.5 - 0.10 * math.sin(1.5) - 0.5) * 20.0) < 0.05
assert len(mid.players) == 10 and all(p.shown for p in mid.players)
assert all(math.isfinite(p.x) and math.isfinite(p.y) for p in mid.players)
assert any(p.speed > 1.0 for p in mid.players), "course du replay attendue"
assert len(mid.ball.trail) >= 2
assert mid.goal_flash is None and mid.celebrate is None and mid.possession is None
assert base.ball.x == build_match_frame(model, 10.0).ball.x, "frame de base non modifié"
start = build_replay_frame(base, clip, -1.0, now=55.0)
end = build_replay_frame(base, clip, 99.0, now=55.0)
assert abs(start.ball.x - ((0.35) - 0.5) * 40.0) < 0.05
assert abs(end.ball.x - ((0.65) - 0.5) * 40.0) < 0.05
short_clip = {"frames": (frames[0], frames[1]), "span": 0.1, "speed": 0.5, "kind": "highlight"}
short_frame = build_replay_frame(base, short_clip, 0.05, now=60.0)
assert short_frame.extra.get("replay") is True
print("3) replay 3D : interpolation joueurs/ballon, vitesses, traînée, bornes, frame de base intact")

# --------------------------------------------------------------------------- 4) profils qualité
model2 = build_model()
probe = ModernPitch3DView(model2)
assert probe.quality_profile() == "auto" and not probe.quality_report()["quality_locked"]
events = []
probe.quality_changed.connect(events.append)
assert probe.set_quality_profile("cinema") == "cinema"
assert probe.quality_level() == 0 and probe.quality_report()["quality_locked"] is True
for _ in range(45):
    probe._adapt_quality(25.0)
assert probe.quality_level() == 0, "profil cinema verrouillé malgré des images lentes"
assert probe.set_quality_profile("performance") == "performance"
assert probe.quality_level() == 2 and events[-1] == 2
for _ in range(300):
    probe._adapt_quality(2.0)
assert probe.quality_level() == 2, "profil performance verrouillé"
assert probe.set_quality_profile("equilibre") == "balanced"
assert probe.quality_level() == 1
assert probe.quality_report()["profile"] == "balanced"
assert probe.set_quality_profile("auto") == "auto"
assert probe.quality_report()["quality_locked"] is False
for _ in range(70):
    probe._adapt_quality(25.0)
assert probe.quality_level() == 2, "auto : remontée adaptative après déverrouillage"
assert probe.set_quality_profile("inconnu") == "auto"
probe.close()
print("4) profils graphiques : auto / cinema / equilibre / performance verrouillés et signalés")

# --------------------------------------------------------------------------- 5) vue native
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
    QTest.qWait(140); q.processEvents()
    pd = view.pitch3d
    r = pd._renderer
    assert r is not None and r.prog_bright is not None and r.prog_blur is not None
    assert r.vao_bright is not None and r.vao_blur is not None
    pd.set_quality_profile("cinema")
    QTest.qWait(60); q.processEvents()
    post = pd.quality_report().get("post_fx", {})
    assert post.get("bloom") is True and post.get("fxaa") is True
    assert abs(post.get("bloom_strength", 0.0) - 0.50) < 1e-6 and post.get("quality") == 0
    pd.set_quality_profile("performance")
    QTest.qWait(60); q.processEvents()
    post_perf = pd.quality_report().get("post_fx", {})
    assert post_perf.get("bloom") is False and post_perf.get("fxaa") is False
    assert post_perf.get("quality") == 2
    pd.grab().save(os.path.join(TMP, "p5_perf.png"))
    pd.set_quality_profile("cinema")
    QTest.qWait(60); q.processEvents()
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
    assert len(colors) > 8 and greenish > 100
    # réalisateur : cycle façade 4 vues puis mode réalisation
    labels = []
    for _ in range(3):
        labels.append(view.cycle_tv_camera())
    cur = view.camera_label()
    assert labels == ["TV", "DERRIÈRE LE BUT", "RÉALISATION TV"], labels
    assert cur == "RÉALISATION TV"
    assert view.active_shot() in ("tv", "panoramique", "ballon", "but", "celebration")
    QTest.qWait(120); q.processEvents()
    drep = view.director_report()
    assert drep["camera_mode"] == "realisation" and drep["active_shot"] == view.active_shot()
    assert drep["shot"] in ("tv", "panoramique", "ballon", "but", "celebration")
    assert not view.grab().isNull()
    # replay 3D ralenti
    frames_native = []
    for i in range(24):
        tt = i * 0.075
        poses = []
        for j in range(10):
            ux = 0.30 + 0.40 * (tt / 1.7) + (0.02 * j if j < 5 else -0.02 * (j - 5))
            uy = 0.5 + 0.12 * math.sin(j * 1.3 + tt * 2.0) * (1 if j < 5 else -1)
            poses.append((max(0.05, min(0.95, ux)), max(0.08, min(0.92, uy)), True))
        frames_native.append((tt, 0.35 + 0.30 * (tt / 1.7), 0.5 - 0.08 * math.sin(tt * 1.6), 0.0, tuple(poses)))
    clip_native = {"id": 9, "kind": "goal", "label": "BUT !", "detail": "Testeur",
                   "frames": tuple(frames_native), "span": frames_native[-1][0], "speed": 0.75}
    prev_cam = pd.camera._camera_mode
    assert view.play_replay_3d(clip_native) is True
    assert view.replay_active() is True and pd.replay_label() == "BUT !"
    assert pd.camera._camera_mode == "celebration"
    QTest.qWait(140); q.processEvents()
    assert view.replay_active() is True
    prog = pd.replay_progress()
    assert prog is not None and 0.0 <= prog <= 1.0, prog
    assert not view.grab().isNull(), "grab avec incrustation RALENTI"
    view.stop_replay_3d()
    assert view.replay_active() is False
    assert pd.camera._camera_mode == prev_cam and view.camera_label() == cur
    # fin automatique d'un replay très court
    tiny = {"id": 10, "kind": "highlight", "label": "OCCASION", "frames": tuple(frames_native[:4]),
            "span": 0.1, "speed": 2.0}
    assert view.play_replay_3d(tiny) is True
    assert view.replay_active() is True
    QTest.qWait(260); q.processEvents()
    assert view.replay_active() is False, "le replay 3D doit se terminer seul"
    # changer de mode coupe le replay
    assert view.play_replay_3d(clip_native) is True
    view.set_view_mode("2d"); q.processEvents()
    assert view.replay_active() is False
    assert view.set_view_mode("3d") == "3d"
    QTest.qWait(80); q.processEvents()
    report = pd.quality_report()
    assert report["skinned"] is True and report["renderer"] == "moderngl"
    pd.release_gpu_resources(full=True)
    assert pd.gpu_memory_bytes() == 0
    print("5) vue native : bloom/FXAA + profils, réalisateur 4 vues, replay 3D ralenti",
          "avec incrustation, arrêt auto/manuel,", len(colors), "palettes")
else:
    assert view.pitch3d.gl_failed and view.pitch3d.fallback_reason
    view._on_3d_fallback(view.pitch3d.fallback_reason or "OpenGL indisponible")
    assert view.effective_mode == "2d"
    assert view.play_replay_3d({"frames": (), "span": 1.0}) is False
    assert view.replay_active() is False
    print("5) vue native : OpenGL indisponible, repli 2D vérifié (", view.pitch3d.fallback_reason, ")")
assert before == STATE, "la Phase 5 ne doit jamais modifier match_state"
view.close(); q.processEvents()
view.deleteLater(); q.processEvents()
assert not os.path.exists(r"C:\FM2027V2\data\error.log") or os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
print("RESULT: ALL OK")
