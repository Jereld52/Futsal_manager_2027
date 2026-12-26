# -*- coding: utf-8 -*-
"""Réalisme 3D & interface match : foule liée à l'affluence, sponsors dans la
salle, arbitres, tableau de bord live (dynamique, barres, tactique, pause)."""
import copy
import json
import os
import sys
import tempfile
import time

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["FM2027_NO_AUDIO"] = "1"
sys.path.insert(0, r"C:\FM2027V2")
import app
import match_pitch3d as m3
from match_pitch2d import Pitch2DWidget, MomentumBar, MatchStatBars

TMP = tempfile.mkdtemp(prefix="fm_realism_")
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
fx = c.execute("SELECT f.id, f.home_club_id, f.away_club_id FROM fixture f "
               "WHERE (f.home_club_id=1 OR f.away_club_id=1) ORDER BY f.fixture_date LIMIT 1").fetchone()
assert fx is not None
cd = c.execute('SELECT career."current_date" cd FROM career WHERE id=1').fetchone()["cd"]
c.execute("UPDATE fixture SET played=0, fixture_date=? WHERE id=?", (cd, int(fx["id"])))
c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('sponsor_deal',?)",
          (json.dumps({"name": "KimoRent", "profile": "stable", "weekly": 5000,
                       "win_bonus": 1000, "season": 1}),))
c.commit(); c.close()

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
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

home = QColor("#2f6fed"); away = QColor("#f0a34e")
# 1) Lien public visible <-> affluence attendue.
low = m3._crowd_layout(home, away, 0.15)
mid = m3._crowd_layout(home, away, 0.60)
high = m3._crowd_layout(home, away, 0.95)
assert len(low) < len(mid) < len(high), (len(low), len(mid), len(high))
assert len(high) > len(low) * 2.5 and len(high) >= 170 and len(low) <= 75
assert m3._crowd_layout(home, away, 0.15) is low, "cache foule déterministe"
m = Pitch2DWidget()
m.reset_teams("Horizon", "Océan", "#2f6fed", "#f0a34e")
m.set_atmosphere(300, 2000, ["KimoRent", "AeroFly"], "Arena Horizon")
small = m3._build_static_mesh(m)
m.set_atmosphere(1950, 2000, ["KimoRent", "AeroFly"], "Arena Horizon")
full = m3._build_static_mesh(m)
assert full.vertex_count() > small.vertex_count() + 1500, (small.vertex_count(), full.vertex_count())
print("1) affluence -> public 3D :", len(low), "/", len(mid), "/", len(high),
      "spectateurs (15/60/95 %) |", small.vertex_count(), "->", full.vertex_count(), "sommets")

# 2) Sponsors affichés dans la salle (couleurs LED, bannières, géométrie 3D).
assert m3._led_board_color(m, home, away, 8.0, 11.7).name() == m3._sponsor_color("AeroFly", 3).name()
assert m3._banner_color(m, home, away, -15.5).name() == m3._sponsor_color("AeroFly", 2).name()
m.note_state(copy.deepcopy(STATE))
dyn, trans = m3._build_dynamic_mesh(m, time.monotonic(), {})
assert dyn.vertex_count() > 7600 and trans.vertex_count() > 500, (dyn.vertex_count(), trans.vertex_count())
# Arbitres sur les lignes de touche, qui suivent le ballon.
ref0 = m3._referee_positions(m)
m._ball["pos"] = [0.90, 0.5]
ref1 = m3._referee_positions(m)
assert len(ref0) == 2 and all(abs(y) > 10 for _x, y in ref1)
assert ref1[0][0] > ref0[0][0]
# Widget d'interface : pas d'exception de rendu.
mb = MomentumBar(); mb.resize(180, 12); mb.set_values(14, "#2f6fed", "#f0a34e")
assert not mb.grab().isNull()
sb = MatchStatBars(); sb.resize(380, 58)
sb.set_stats([("Tirs", 3, 1), ("Tirs cadrés", 2, 0),
              ("Passes réussies", 15, 12), ("Interceptions", 4, 3)], "#2f6fed", "#f0a34e")
assert not sb.grab().isNull()
print("2) sponsors & arbitres : LED/bannières aux couleurs des marques, 2 arbitres, widgets live OK")

# 3) Fenêtre de match : ambiance, sponsors, tableau de bord et pause.
old_exec = app.QDialog.exec
app.QDialog.exec = lambda dlg, *a, **k: 1 if "Avant-match" in dlg.windowTitle() else 0
app.MainWindow.show_game_message = lambda self, *a, **k: True
try:
    w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
    w.resize(1600, 1000); w.show(); q.processEvents()
    w.app_stack.setCurrentWidget(w.game_shell); w.stack.setCurrentIndex(3); q.processEvents()
    assert w._launch_match_after_confirmation() is None
    q.processEvents()
    atmo = w._match_atmosphere
    assert atmo["attendance"] > 0 and atmo["capacity"] > 0
    assert atmo["sponsors"] and atmo["sponsors"][0] == "KimoRent", atmo["sponsors"]
    assert atmo["arena_name"], atmo
    assert w.match_state["attendance_expected"] == atmo["attendance"]
    assert w.match_state["arena_capacity"] == atmo["capacity"]
    assert w.match_state["sponsor_names"] == atmo["sponsors"]
    wm = w.match_pitch.model
    assert wm._attendance == atmo["attendance"] and wm._capacity == atmo["capacity"]
    assert wm._sponsors == atmo["sponsors"] and wm._arena_name == atmo["arena_name"]
    assert "AFFLUENCE" in w.match_attendance_label.text() and "KIMORENT" in w.match_sponsor_label.text()
    assert w.match_live_tactic_label.text().startswith("PLAN")
    w.advance_minute(); q.processEvents()
    assert len(w.match_stat_bars._rows) == 4
    assert w.match_live_tactic_label.text().startswith("PLAN")
    w.toggle_auto(); q.processEvents()
    assert wm._paused is True and not w.timer.isActive()
    w.toggle_auto(); q.processEvents()
    assert wm._paused is False and w.timer.isActive()
    wm.set_paused(True); assert not wm.grab().isNull(); wm.set_paused(False)
    assert w._prematch_atmo.get("capacity", 0) > 0 and "sponsor" in w._prematch_atmo
    w.timer.stop(); w._live_clock_timer.stop(); wm._timer.stop()
    w.close(); q.processEvents()
finally:
    app.QDialog.exec = old_exec
print("3) centre de match : affluence/capacité/salle, sponsors, dynamique, barres, plan et pause")
print("RESULT: ALL OK")
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
