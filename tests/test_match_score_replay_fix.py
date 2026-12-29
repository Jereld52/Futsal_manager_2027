# -*- coding: utf-8 -*-
"""Correctifs centre de match : score 3D orienté coach (club du joueur à
l'extérieur), ralentis des buts à ×0,5 et transitions douces live ↔ replay."""
import copy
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

TMP = tempfile.mkdtemp(prefix="fm_score_replay_fix_")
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
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
import match_pitch2d as m2
import match_pitch3d as m3
from match_pitch2d import Pitch2DWidget
from match_pitch3d import MatchPitchView, _scoreboard_data
from match_render import ModernPitch3DView, build_match_frame
from match_render.replay3d import DEFAULT_REPLAY_SPEED, replay_duration
from match_render.view import REPLAY_FADE_S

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


STATE = {"elapsed_seconds": 300, "hg": 0, "ag": 0, "is_home": True,
         "lineup": people("h"), "opponent_lineup": people("a"),
         "possession_side": "h", "passes": {"h": 1, "a": 0},
         "players_on": {"h": 5, "a": 5}, "conditions": {}, "opponent_conditions": {},
         "finished": False, "half_time_break": False}


def make_state(is_home=True, hg=0, ag=0, elapsed=300):
    st = copy.deepcopy(STATE)
    st.update({"is_home": bool(is_home), "hg": int(hg), "ag": int(ag),
               "elapsed_seconds": int(elapsed)})
    return st


# --------------------------------------------------------------------------- 1) score 3D orienté coach
model = Pitch2DWidget()
model.reset_teams("AF", "AP", "#2f6fed", "#e0b13c")

# Domicile : AF reçoit AP et gagne 2-1 (hg=2, ag=1)
model.note_state(make_state(True, 2, 1, 754))
data = _scoreboard_data(model)
assert data["names"] == ("AF", "AP"), data["names"]
assert data["goals"] == (2, 1), data["goals"]
assert data["clock"] == "12:34", data["clock"]
assert data["is_home"] is True
assert model.coach_score() == (2, 1)
assert QColor(data["colors"][0]).name().lower() == QColor("#2f6fed").name()
assert QColor(data["colors"][1]).name().lower() == QColor("#e0b13c").name()

# Extérieur : AP reçoit AF ; score moteur brut hg=1 (AP), ag=7 (AF).
# L'affichage coach doit montrer AF 7 — 1 AP (et non AF 1 — 7 AP).
model.note_state(make_state(False, 1, 7, 1900))
data = _scoreboard_data(model)
assert data["names"] == ("AF", "AP"), data["names"]
assert data["goals"] == (7, 1), data["goals"]
assert data["is_home"] is False
assert model.coach_score() == (7, 1)
assert model._score == (1, 7), "le score brut moteur du modèle reste inchangé"
# Les buts affichés correspondent bien aux slots coach (AF = h = index 0)
assert model._is_home is False

# Modèle sans note_state : comportement domicile par défaut conservé
m_plain = Pitch2DWidget()
m_plain.reset_teams("AF", "AP", "#2f6fed", "#e0b13c")
m_plain._score = (3, 2)
assert _scoreboard_data(m_plain)["goals"] == (3, 2)
assert m_plain.coach_score() == (3, 2)
print("1) score 3D orienté coach : domicile 2-1, extérieur AF 7 — 1 AP (brut hg=1, ag=7)")

# --------------------------------------------------------------------------- 2) ralenti ×0,5
assert m2.REPLAY_SPEED == 0.5, m2.REPLAY_SPEED
assert DEFAULT_REPLAY_SPEED == 0.5
mrep = Pitch2DWidget()
mrep.reset_teams("AF", "AP", "#2f6fed", "#e0b13c")
mrep.note_state(make_state(False, 1, 7))
mrep.clear_replay_history()
base = time.monotonic() - 2.6
for i in range(220):
    mrep._record_replay_frame(base + i * 0.016)
clip_goal = mrep.capture_replay("goal", "Testeur")
assert clip_goal and clip_goal["kind"] == "goal" and clip_goal["label"] == "BUT"
assert abs(clip_goal["speed"] - 0.5) < 1e-9, clip_goal["speed"]
assert abs(replay_duration(clip_goal) - clip_goal["span"] / 0.5) < 1e-6
clip_shot = mrep.capture_replay("shot", "Tir cadré")
assert abs(clip_shot["speed"] - 0.5) < 1e-9
# ancien clip sans clé speed : repli sur 0.5 (et non 0.55)
old_clip = {"frames": clip_goal["frames"], "span": 2.0}
assert abs(replay_duration(old_clip) - 4.0) < 1e-6
print("2) ralenti : vitesse ×0,5 (buts et temps forts), durée = span / 0,5")

# --------------------------------------------------------------------------- 3) fondu replay 3D (pur)
probe = ModernPitch3DView(model)
assert probe.replay_veil_alpha(100.0) == 0.0
probe._replay_active = True
probe._replay_clip = {"label": "BUT !", "frames": clip_goal["frames"], "span": 2.0, "speed": 0.5}
probe._replay_started = 100.0
probe._replay_duration = 4.0
assert probe.replay_speed() == 0.5
assert abs(probe.replay_veil_alpha(100.0) - 1.0) < 1e-6
assert 0.35 < probe.replay_veil_alpha(100.0 + REPLAY_FADE_S * 0.5) < 0.65
assert probe.replay_veil_alpha(100.0 + REPLAY_FADE_S + 0.01) == 0.0
assert probe.replay_veil_alpha(102.0) == 0.0, "pas de voile au milieu du replay"
assert probe.replay_veil_alpha(104.0 - REPLAY_FADE_S * 0.5) > 0.35
assert probe.replay_veil_alpha(103.99) > 0.9, "fondu de sortie avant le retour au direct"
# retour au direct : voile qui s'efface progressivement
probe._replay_active = False
probe._replay_clip = None
probe._live_fade_start = 200.0
probe._live_fade_until = 200.0 + REPLAY_FADE_S
assert abs(probe.replay_veil_alpha(200.0) - 1.0) < 1e-6
mid = probe.replay_veil_alpha(200.0 + REPLAY_FADE_S * 0.5)
assert 0.3 < mid < 0.7, mid
assert probe.replay_veil_alpha(200.0 + REPLAY_FADE_S + 0.01) == 0.0
probe.close()
print("3) fondu replay 3D : voile noir d'entrée, d'effacement du ralenti et de retour au direct")

# --------------------------------------------------------------------------- 4) vue native
before = copy.deepcopy(STATE)
view = MatchPitchView()
view.setAttribute(Qt.WA_DontShowOnScreen, True)
view.resize(1000, 560)
view.show(); q.processEvents()
view.reset_teams("AF", "AP", "#2f6fed", "#e0b13c")
view.set_atmosphere(2600, 3200, ["KimoRent", "AeroFly"], "Arena Horizon",
                    arena_colors=("#1f6f8f", "#0d2538"), arena_level=6, arena_lighting=7)
view.note_state(make_state(False, 1, 7), animate=True)
assert view.set_view_mode("3d") == "3d"
QTest.qWait(900); q.processEvents()
if view.pitch3d.gl_ok:
    pd = view.pitch3d
    model_v = view.model
    assert _scoreboard_data(model_v)["goals"] == (7, 1)

    def crop_scoreboard():
        try:
            model_v._goal_flash = None
            model_v._goal_info = None
        except Exception:
            pass
        view.overlay3d.repaint(); q.processEvents()
        img = view.overlay3d.grab().toImage().convertToFormat(QImage.Format_RGBA8888)
        w, h = img.width(), img.height()
        cw = min(w, 260); ch = min(h, 82)
        x0 = max(0, (w - cw) // 2)
        arr = np.frombuffer(img.constBits(), dtype=np.uint8)
        arr = arr.reshape(h, img.bytesPerLine())[:ch, x0 * 4:(x0 + cw) * 4].copy()
        return arr

    # Même score brut (hg=1, ag=7) : à domicile l'affichage doit différer de l'extérieur
    view.note_state(make_state(True, 1, 7), animate=False)
    QTest.qWait(30); q.processEvents()
    shot_home = crop_scoreboard()
    assert _scoreboard_data(model_v)["goals"] == (1, 7)
    view.note_state(make_state(False, 1, 7), animate=False)
    QTest.qWait(30); q.processEvents()
    shot_away = crop_scoreboard()
    assert _scoreboard_data(model_v)["goals"] == (7, 1)
    assert not np.array_equal(shot_home, shot_away), \
        "le mini-score 3D doit inverser les buts quand le club du joueur est à l'extérieur"
    # Et deux états donnant le même affichage coach (AF 7-1 AP) doivent se ressembler
    view.note_state(make_state(True, 7, 1), animate=False)
    QTest.qWait(30); q.processEvents()
    shot_home_win = crop_scoreboard()
    view.note_state(make_state(False, 1, 7), animate=False)
    QTest.qWait(30); q.processEvents()
    shot_away_win = crop_scoreboard()
    assert np.array_equal(shot_home_win, shot_away_win), \
        "AF 7-1 AP doit s'afficher pareil à domicile et à l'extérieur"

    # Replay 3D : clip but ×0,5, fondu d'entrée puis retour au direct adouci
    pd.play_replay(clip_goal, now=time.monotonic())
    assert pd.replay_active() is True
    assert abs(pd.replay_speed() - 0.5) < 1e-9
    assert pd.replay_veil_alpha() > 0.8, "voile d'entrée attendu au démarrage du replay"
    QTest.qWait(120); q.processEvents()
    assert pd.replay_active() is True
    assert not view.grab().isNull()
    QTest.qWait(280); q.processEvents()
    assert pd.replay_veil_alpha() < 0.2, "le voile doit se dissiper après le fondu d'entrée"
    assert not view.grab().isNull()
    t_stop = time.monotonic()
    pd.stop_replay(now=t_stop)
    assert pd.replay_active() is False
    assert 0.3 < pd.replay_veil_alpha(t_stop + REPLAY_FADE_S * 0.5) < 0.7
    assert pd.replay_veil_alpha(t_stop + REPLAY_FADE_S + 0.01) == 0.0
    QTest.qWait(60); q.processEvents()
    assert not view.grab().isNull()
    pd.release_gpu_resources(full=True)
    assert pd.gpu_memory_bytes() == 0
    print("4) vue native : score 3D inversé à l'extérieur vérifié au pixel, replay ×0,5 + fondus")
else:
    assert view.pitch3d.gl_failed and view.pitch3d.fallback_reason
    view._on_3d_fallback(view.pitch3d.fallback_reason or "OpenGL indisponible")
    assert view.effective_mode == "2d"
    assert view.play_replay_3d({"frames": (), "span": 1.0}) is False
    print("4) vue native : OpenGL indisponible, repli 2D vérifié (", view.pitch3d.fallback_reason, ")")
assert before == STATE, "les correctifs ne doivent jamais modifier match_state"
view.close(); q.processEvents()
view.deleteLater(); q.processEvents()
assert not os.path.exists(r"C:\FM2027V2\data\error.log") or os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
print("RESULT: ALL OK")
