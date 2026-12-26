# -*- coding: utf-8 -*-
"""Perfectionnement du match : joueurs/spectateurs 3D, coup d'envoi instantané,
temps bloqué et remise au rond central après un but, physique des actions."""
import copy
import os
import sys
import tempfile
import time

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["FM2027_NO_AUDIO"] = "1"
sys.path.insert(0, r"C:\FM2027V2")
import app
import match_pitch3d as m3
from match_pitch2d import Pitch2DWidget

TMP = tempfile.mkdtemp(prefix="fm_polish_")
os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
app.SAVE_DIR = os.path.join(TMP, "saves")
app.DEFAULT_DB_PATH = os.path.join(TMP, "x.db")
app.DB_PATH = os.path.join(TMP, "saves", "p.db")
app.DATA_DIR = TMP
app.BASE_DIR = TMP
app.OPTIONS_FILE = os.path.join(TMP, "game_options.json")
app.active_save_path = lambda: app.DB_PATH
app.set_active_save_path = lambda p: None
app.init_db(fresh_universe=True, selected_division=2,
            identity={"name": "Horizon Futsal", "arena_name": "Arena Horizon",
                      "color1": "#2f6fed", "color2": "#14171f", "division": 2})
c = app.db()
fx = c.execute("SELECT f.id, f.fixture_date FROM fixture f WHERE (f.home_club_id=1 OR f.away_club_id=1) "
               "ORDER BY f.fixture_date LIMIT 1").fetchone()
assert fx is not None
cd = c.execute('SELECT career."current_date" cd FROM career WHERE id=1').fetchone()["cd"]
c.execute("UPDATE fixture SET played=0, fixture_date=? WHERE id=?", (cd, int(fx["id"])))
c.commit(); c.close()

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
q = QApplication.instance() or QApplication([])
q.setStyleSheet(app.style_for_theme("Nuit violette"))


def people(prefix, base):
    out = [{"id": base, "first_name": "G", "last_name": "K",
            "position": "Gardien", "shirt_number": 1, "condition": 85}]
    for i in range(4):
        out.append({"id": base + 1 + i, "first_name": "J", "last_name": f"{prefix}{i}",
                    "position": ["Défenseur", "Ailier", "Pivot", "Universel"][i],
                    "shirt_number": 2 + i, "condition": 85})
    return out


STATE = {"elapsed_seconds": 300, "hg": 0, "ag": 0, "is_home": True,
         "lineup": people("h", 100), "opponent_lineup": people("a", 200),
         "possession_side": "h", "passes": {"h": 1, "a": 0},
         "players_on": {"h": 5, "a": 5}, "conditions": {}, "opponent_conditions": {},
         "finished": False, "half_time_break": False}

# 1) Géométrie 3D : joueurs détaillés + foule nombreuse + célébration animée.
model = Pitch2DWidget()
model.reset_teams("Horizon", "Océan", "#2f6fed", "#f0a34e")
model.note_state(copy.deepcopy(STATE))
static = m3._build_static_mesh(model)
crowd = m3._crowd_layout(m3.QColor("#2f6fed"), m3.QColor("#f0a34e"))
assert len(crowd) >= 150, len(crowd)
assert any(sp["standing"] for sp in crowd) and any(sp["arms_up"] for sp in crowd)
assert len(m3._cheer_spots(m3.QColor("#2f6fed"), m3.QColor("#f0a34e"))) >= 10
assert static.vertex_count() > 30000, static.vertex_count()
dyn0, trans0 = m3._build_dynamic_mesh(model, time.monotonic(), {})
assert dyn0.vertex_count() > 6000, dyn0.vertex_count()
model.note_event("h", "goal", "J h1")
dyn1, trans1 = m3._build_dynamic_mesh(model, time.monotonic(), {})
assert dyn1.vertex_count() > dyn0.vertex_count(), (dyn0.vertex_count(), dyn1.vertex_count())
assert trans1.vertex_count() > trans0.vertex_count(), (trans0.vertex_count(), trans1.vertex_count())
print("1) 3D :", static.vertex_count(), "sommets statiques,", len(crowd),
      "spectateurs,", dyn0.vertex_count(), "sommets joueurs + célébration animée")

# 2) Coup d'envoi : phase live immédiate (plus de message d'attente) et joueurs déployés.
m = Pitch2DWidget()
m.reset_teams("Horizon", "Océan", "#2f6fed", "#f0a34e")
m.note_state(copy.deepcopy(STATE))
m.note_event("h", "kickoff")
assert m._phase == "live" and m._kickoff_side == "h"
for side in ("h", "a"):
    tlist = m._kickoff_targets[side]
    if m._side_attacks_right(side):
        assert all(x <= 0.52 for x, _y in tlist), (side, tlist)
    else:
        assert all(x >= 0.48 for x, _y in tlist), (side, tlist)
    assert min(abs(x - 0.5) + abs(y - 0.5) for x, y in tlist) < 0.03
# But : célébration puis remise au rond central pour l'équipe adverse.
m.note_state(copy.deepcopy(STATE))
m.note_event("h", "goal", "J h2")
assert m._goal_concede_side == "a" and m._goal_return_at > time.monotonic()
assert m._ball["target"][0] > 0.99
m._goal_return_at = time.monotonic() - 0.01
m._last_step_mono = time.monotonic() - 0.016
m._step()
assert m._phase == "live" and m._possession == "a" and m._kickoff_side == "a"
assert abs(m._ball["pos"][0] - 0.5) < 0.03 and abs(m._ball["pos"][1] - 0.5) < 0.03
assert m._restart_badge_until > time.monotonic()
assert all(x >= 0.48 for x, _y in m._kickoff_targets["a"])
m.release_kickoff(0.25)
assert m._kickoff_hold_until <= time.monotonic() + 0.4
# Mi-temps -> reprise : coup d'envoi au centre pour la 2e période.
m2 = Pitch2DWidget()
m2.reset_teams("Horizon", "Océan", "#2f6fed", "#f0a34e")
st = copy.deepcopy(STATE); st["elapsed_seconds"] = 1200; st["half_time_break"] = True
m2.note_state(st)
assert m2._phase == "halft"
st2 = copy.deepcopy(STATE); st2["elapsed_seconds"] = 1200; st2["possession_side"] = "a"
m2.note_state(st2)
assert m2._phase == "live" and m2._kickoff_side in ("h", "a")
assert abs(m2._ball["pos"][0] - 0.5) < 0.02
print("2) coup d'envoi : phase live immédiate, joueurs dans leur camp, but -> rond central adverse")

# 3) Physique des actions : passe avec avance, tir, plongeon + déviation, récupération.
mw = Pitch2DWidget(); mw.resize(860, 430); mw.show(); q.processEvents()
mw.reset_teams("Horizon", "Océan", "#2f6fed", "#f0a34e")
mw.note_state(copy.deepcopy(STATE))
mw.set_pace(600)
mw.note_event("h", "pass", "J h0 → J h2")
recv = mw._entity_by_name("h", "J h2")
assert recv is not None and mw._follow_ent is recv and mw._action_kind == "pass"
assert mw._carrier_hold["h"] is recv and mw._ball.get("zt", 0.0) > 0.0
recv["vx"] = 0.35
mw._last_step_mono = time.monotonic() - 0.016
mw._step()
assert mw._ball["target"][0] > recv["pos"][0] + 0.055, (mw._ball["target"], recv["pos"])
mw.note_event("h", "shot", "J h2")
shooter = mw._entity_by_name("h", "J h2")
assert mw._action_kind == "shot" and mw._strike_anim and mw._strike_anim[1] is shooter
assert mw._last_shot and mw._ball["target"][0] == 1.0
assert abs(mw._ball["target"][1] - mw._last_shot["y"]) < 1e-6
mw.note_event("a", "save", "Arrêt du gardien")
keeper = mw._keeper_entity("a")
assert mw._action_kind == "save" and mw._dive and mw._dive["ent"] is keeper
assert abs(mw._dive["y"] - mw._last_shot["y"]) < 1e-6
assert abs(mw._ball["target"][0] - keeper["pos"][0]) < 0.06
mw._save_play["deflect_at"] = time.monotonic() - 0.01
mw._last_step_mono = time.monotonic() - 0.016
mw._step()
assert mw._save_play["deflected"] is True
assert mw._ball["target"][0] < 0.9, mw._ball["target"]
assert mw._possession == "a"
mw.note_event("a", "turnover", "")
rec = mw._carrier_hold["a"]
assert rec is not None and mw._duel and mw._duel["ent"] is rec
assert mw._action_kind == "turnover" and mw._action_actor[1] is rec
assert mw._follow_ent is rec and mw._possession == "a"
mw.close(); q.processEvents()
print("3) actions : passe avec avance, frappe, plongeon/déviation, duel de récupération")

# 4) Fenêtre de match : démarrage live immédiat, gel du temps sur but et reprise.
old_exec = app.QDialog.exec
def auto_dialog(dlg, *a, **k):
    return 1 if "Avant-match" in dlg.windowTitle() else 0
app.QDialog.exec = auto_dialog
app.MainWindow.show_game_message = lambda self, *a, **k: True
try:
    w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
    w.resize(1500, 930); w.show(); q.processEvents()
    w.app_stack.setCurrentWidget(w.game_shell); w.stack.setCurrentIndex(3); q.processEvents()
    assert w._launch_match_after_confirmation() is None
    q.processEvents()
    assert w.match_state and not w.match_state.get("finished")
    assert w.timer.isActive() and w.match_interval_ms() == 20000
    mp = w.match_pitch
    wm = mp.model if hasattr(mp, "model") else mp
    assert wm._phase == "live", wm._phase
    xs = [e["pos"][0] for e in wm._teams["h"]]
    assert max(xs) - min(xs) > 0.2, xs
    assert abs(wm._ball["pos"][0] - 0.5) < 0.05
    # But : le temps se bloque, le chrono reste figé, puis le direct reprend.
    w._slow_for_goal(140)
    assert w._goal_pause_active and not w.timer.isActive()
    assert "TEMPS BLOQUÉ" in w.match_phase.text(), w.match_phase.text()
    frozen = w.clock_label.text()
    QTest.qWait(60); q.processEvents()
    assert w.clock_label.text() == frozen
    QTest.qWait(170); q.processEvents()
    assert not w._goal_pause_active and w.timer.isActive()
    assert "EN DIRECT" in w.match_phase.text(), w.match_phase.text()
    # Le coach peut aussi relancer immédiatement.
    w._slow_for_goal(5000)
    assert w._goal_pause_active and not w.timer.isActive()
    w.toggle_auto(); q.processEvents()
    assert not w._goal_pause_active and w.timer.isActive()
    w.timer.stop(); w._live_clock_timer.stop(); wm._timer.stop()
    w.close(); q.processEvents()
finally:
    app.QDialog.exec = old_exec
print("4) fenêtre match : démarrage sans attente, temps bloqué sur but, reprise auto/coach")
print("RESULT: ALL OK")
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
