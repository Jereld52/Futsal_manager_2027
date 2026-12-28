# -*- coding: utf-8 -*-
"""Finitions : match sans défilement en 900p, tuiles tactiques adaptatives,
légende tribunes jamais tronquée, KPI Direction sportive lisibles, tempo/possession."""
import os
import shutil
import sys
import tempfile

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app
import match_engine as me
from ui_components import PitchZone
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel, QSplitter
from PySide6.QtGui import QFontMetrics
from PySide6.QtTest import QTest
q = QApplication.instance() or QApplication([])

# ---------------------------------------------------------------- 1) moteur : possession / tempo
def _w(style="equilibre", tempo="Normal"):
    return me._possession_weight({"style": style, "tempo": tempo, "pressing": "Médian",
                                  "passing": 55.0, "fatigue": 0.0, "momentum": 0.0,
                                  "form": 1.0, "is_home": False, "players_on": 5})
assert _w("possession", "Patient") / _w("equilibre", "Normal") >= 1.09
assert _w("equilibre", "Patient") > _w("equilibre", "Rapide")
assert _w("contre", "Rapide") / _w("equilibre", "Normal") <= 0.90
print("1) moteur : style Possession + tempo Patient contrôlent le ballon, Contre laisse le ballon")

# ---------------------------------------------------------------- 2) tuiles tactiques adaptatives
z = PitchZone("Pivot")
z.player_label = "Manolis Karagiannis"; z.player_rating = 17.1; z.player_form = 19
name, f_name, fm_name, note, rest, f_note, fm_note = z._fit_player_tile(65.5, 0.2)
assert name.startswith("M."), name
assert 8 <= f_name.pixelSize() <= 10
name2, f_name2, fm_name2, note2, rest2, f_note2, fm_note2 = z._fit_player_tile(220.0, 0.6)
assert name2 == "Manolis Karagiannis", name2
assert fm_name2.horizontalAdvance(name2) <= 220
assert fm_note2.horizontalAdvance(note2 + rest2) <= 220
print("2) tuile tactique : nom raccourci/ajusté et ligne note · forme contenues dans la largeur")

# ---------------------------------------------------------------- 3) légende tribunes adaptative
av = app.FacilityArenaView()
label, font, avail = av.arena_caption(6, 4, 5, 900, 430)
assert "NIVEAU 6/8" in label and font.pointSize() <= 12
assert QFontMetrics(font).horizontalAdvance(label) <= avail + 1, (label, avail)
print("3) légende tribunes : police ajustée pour ne jamais être tronquée")

# ---------------------------------------------------------------- 3b) 3D : faisceaux volumétriques
import match_pitch3d as m3
from PySide6.QtGui import QColor
_beam = m3._MeshBuilder()
m3._add_light_beam(_beam, 0.0, 20.0, 10.0, 0.0, 4.0, QColor("#fff0c8"), 0.03)
assert _beam.triangles == 8 and _beam.vertex_count() == 24
print("3b) 3D : faisceaux de projecteurs et architecture enrichie")

# ---------------------------------------------------------------- 4) fenêtre principale
TMP = tempfile.mkdtemp(prefix="fm_final_audit_")
try:
    os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
    DB = os.path.join(TMP, "saves", "p.db")
    app.SAVE_DIR = os.path.join(TMP, "saves"); app.DEFAULT_DB_PATH = DB; app.DB_PATH = DB
    app.DATA_DIR = TMP; app.BASE_DIR = TMP; app.OPTIONS_FILE = os.path.join(TMP, "o.json")
    app.active_save_path = lambda: DB
    app.set_active_save_path = lambda p: None
    app.init_db(fresh_universe=True, selected_division=2,
                identity={"name": "Horizon Futsal", "arena_name": "Arena Horizon",
                          "color1": "#2f6fed", "color2": "#14171f", "division": 2})
    c = app.db()
    fx = c.execute("SELECT id FROM fixture WHERE home_club_id=1 ORDER BY fixture_date LIMIT 1").fetchone()
    cd = c.execute('SELECT career."current_date" cd FROM career WHERE id=1').fetchone()["cd"]
    c.execute("UPDATE fixture SET played=0, fixture_date=? WHERE id=?", (cd, int(fx["id"])))
    c.execute("UPDATE facility SET arena_level=6,medical_level=5,youth_level=5,marketing_level=6,lighting_level=5,parking_level=4,has_bar=1,has_shop=1,has_vip=1,has_fan_zone=1,video_level=3,volunteer_level=3,restaurant_level=3 WHERE id=1")
    c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('sponsor_deal',?)",
              ('{"name":"KimoRent","profile":"stable","weekly":5000,"win_bonus":1000,"season":1}',))
    c.commit(); c.close()
    q.setStyleSheet(app.style_for_theme("Nuit violette"))
    old_exec = app.QDialog.exec
    app.QDialog.exec = lambda dlg, *a, **k: 1 if "Avant-match" in dlg.windowTitle() else 0
    app.MainWindow.show_game_message = lambda self, *a, **k: True
    w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
    w.resize(1360, 900); w.show(); q.processEvents()
    w.activate_career(DB); q.processEvents()
    w.game_options["match_view_mode"] = "2d"; w.apply_match_view_mode(); q.processEvents()

    # KPI Direction sportive : largeurs suffisantes pour le bilan et l'effectif en 1360×900.
    w.show_page(0); QTest.qWait(140); q.processEvents()
    _ws = {name: box.findChild(QLabel, "BigNumber").width()
           for name, box in (("budget", w.stat_budget), ("points", w.stat_points),
                             ("record", w.stat_record), ("players", w.stat_players))}
    assert _ws["record"] >= 90 and _ws["budget"] >= 80, _ws
    assert _ws["points"] >= 40 and _ws["players"] >= 40, _ws
    assert w.dashboard_complex_card.width() >= 430
    print("4) Direction sportive 1360×900 : KPI budget/points/bilan/effectif dimensionnés sans troncature")

    # Centre de match : aucun défilement en 900p, splitter préservé et scroll propre en 768p.
    w.app_stack.setCurrentWidget(w.game_shell); w.stack.setCurrentIndex(3); q.processEvents()
    assert w._launch_match_after_confirmation() is None
    q.processEvents(); w.timer.stop(); w._live_clock_timer.stop()
    page = w.stack.currentWidget(); sp = page.findChild(QSplitter)
    for W, H in ((1600, 900), (1360, 900)):
        w.resize(W, H); w.show_page(3); QTest.qWait(160); q.processEvents()
        assert w.main_scroll.verticalScrollBar().maximum() == 0, (W, H, w.main_scroll.verticalScrollBar().maximum())
        assert sp.height() >= 320, sp.height()
    w.resize(1360, 768); w.show_page(3); QTest.qWait(160); q.processEvents()
    assert w.main_scroll.verticalScrollBar().maximum() > 10
    assert sp.height() >= 320, sp.height()
    assert w.match_home_badge.width() == 66 and w.match_away_badge.width() == 66
    print("5) Centre de match : aucun défilement en 1600×900 et 1360×900, scroll propre et lisible en 1360×768")
    w.close(); q.processEvents()
    app.QDialog.exec = old_exec
finally:
    shutil.rmtree(TMP, ignore_errors=True)

print("OK finitions : match compact, tuiles et légendes adaptatives, KPI lisibles")
print("RESULT: ALL OK")
