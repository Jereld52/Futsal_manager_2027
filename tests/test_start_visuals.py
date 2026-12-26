# -*- coding: utf-8 -*-
"""Démarrage, ouverture et création de club : immersion visuelle."""
import hashlib
import os
import sys
import tempfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["FM2027_NO_AUDIO"] = "1"
sys.path.insert(0, r"C:\FM2027V2")
import app

TMP = tempfile.mkdtemp(prefix="fm_startvis_")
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
            identity={"name": "Start Visuel FC", "arena_name": "Arena Horizon",
                      "color1": "#2f6fed", "color2": "#14171f", "division": 2})

from PySide6.QtWidgets import QApplication, QLabel
from PySide6.QtGui import QPixmap, QColor
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
q = QApplication.instance() or QApplication([])
q.setStyleSheet(app.style_for_theme("Nuit violette"))

# 1) Ouverture immersive : légendes, progression, calque et pilule d'aide.
p1 = os.path.join(TMP, "jgames.png"); p2 = os.path.join(TMP, "intro1.png")
for path, color in ((p1, "#102030"), (p2, "#1f5a3d")):
    pix = QPixmap(480, 270); pix.fill(QColor(color)); pix.save(path)
sp = app.SplashWindow([p1, p2]); sp.resize(800, 450); sp.show(); q.processEvents()
QTest.qWait(650)
assert sp.overlay is not None and sp.overlay.isVisible()
assert sp._caption_for(0)[0] == "JGames"
assert sp._caption_for(1)[0] == "Futsal Manager 2027"
assert "PASSER" in sp.hint.text(), sp.hint.text()
assert abs(sp.progress() - 0.5) < 1e-6, sp.progress()
assert not sp.grab().isNull()
assert sp._pulse_timer.isActive()
sp.advance(); QTest.qWait(1000)
assert sp._index == 1 and abs(sp.progress() - 1.0) < 1e-6, (sp._index, sp.progress())
sp._auto_timer.stop(); sp.close(); q.processEvents()
assert not sp._pulse_timer.isActive()
print("1) ouverture : légendes, progression 1/2 -> 2/2, calque et aide visibles")

# 2) Écran de démarrage : fond vivant + bandeau de promesses.
app.MainWindow.show_game_message = lambda self, *a, **k: True
w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
w.resize(1600, 1000); w.show(); q.processEvents()
w.app_stack.setCurrentWidget(w.start_screen); w.refresh_save_catalog(); q.processEvents()
screen = w.start_screen
assert isinstance(screen, app.StartBackdrop)
assert len(getattr(screen, "_bokeh", [])) >= 24
phase0 = screen.phase; screen.tick(); assert screen.phase != phase0
assert hasattr(w, "start_feature_strip") and len(w.start_feature_chips) == 4
chips_text = " ".join(lbl.text() for chip in w.start_feature_chips for lbl in chip.findChildren(QLabel))
for token in ("5v5", "MERCATO", "CAMPUS", "SAUVEGARDE"):
    assert token in chips_text, (token, chips_text)
assert "START VISUEL FC" in w.start_hero_club.text().upper()
assert not screen.grab().isNull()
print("2) accueil : poussières lumineuses, terrain en perspective et 4 promesses")

# 3) Création de club : étapes, objectif vivant, aperçu réactif, aléatoire et inversion.
dlg = app.ClubSetupDialog(w, app.LEAGUE_DEFINITIONS, app.facility_capacity)
dlg.setAttribute(Qt.WA_DontShowOnScreen, True); dlg.show(); q.processEvents()
assert hasattr(dlg, "swap_colors_btn") and hasattr(dlg, "randomize_btn")
assert dlg.summary_objective.text().startswith("Objectif"), dlg.summary_objective.text()
labels = [lbl.text() for lbl in dlg.findChildren(QLabel)]
assert any("PROJET DE CLUB" in t for t in labels) and any("IDENTITÉ" in t for t in labels)
# Aperçu réactif aux couleurs.
dlg.color1.setCurrentIndex(dlg.color1.findData("#1f8a4d"))
dlg.color2.setCurrentIndex(dlg.color2.findData("#202020"))
dlg.update_preview(); q.processEvents()
pm_a = dlg.preview.grab(); assert not pm_a.isNull()
digest_a = hashlib.md5(bytes(pm_a.toImage().constBits())).hexdigest()
dlg.color1.setCurrentIndex(dlg.color1.findData("#b33232"))
dlg.update_preview(); q.processEvents()
pm_b = dlg.preview.grab()
digest_b = hashlib.md5(bytes(pm_b.toImage().constBits())).hexdigest()
assert digest_a != digest_b
# Inversion des couleurs.
dlg.color1.setCurrentIndex(dlg.color1.findData("#1f8a4d"))
dlg.color2.setCurrentIndex(dlg.color2.findData("#b33232"))
dlg.swap_colors(); q.processEvents()
assert dlg.color1.currentData() == "#b33232" and dlg.color2.currentData() == "#1f8a4d"
# Identité aléatoire.
dlg.name_input.setText(""); dlg.arena_name.setText("")
dlg.randomize_identity(); q.processEvents()
vals = dlg.values()
assert vals["name"] and vals["arena_name"] and vals["color1"] and vals["color2"]
assert vals["kit_pattern"] in ("vertical", "horizontal", "diagonal", "checker", "gradient")
assert vals["division"] in [d[0] for d in app.LEAGUE_DEFINITIONS]
assert dlg.summary_name.text() == vals["name"].upper()
assert dlg.summary_details.text()
# Le message d'objectif suit la difficulté.
dlg.difficulty_box.setCurrentIndex(dlg.difficulty_box.findData("Difficile")); q.processEvents()
assert "chaque point comptera" in dlg.summary_objective.text()
assert not dlg.grab().isNull()
dlg.close(); q.processEvents()
print("3) création : étapes, objectif, aperçu réactif, inversion et identité aléatoire")

w.close(); q.processEvents()
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
print("RESULT: ALL OK")
