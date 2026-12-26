# -*- coding: utf-8 -*-
"""Immersion : fenêtre sans cadre, listes personnalisées, logos et couleurs."""
import hashlib
import os
import sys
import tempfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["FM2027_NO_AUDIO"] = "1"
sys.path.insert(0, r"C:\FM2027V2")
import app
import ui_components as ui

TMP = tempfile.mkdtemp(prefix="fm_immersion_ui_")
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
            identity={"name": "Immersion FC", "arena_name": "Halle", "color1": "#2f6fed",
                      "color2": "#14171f", "division": 2})

from PySide6.QtWidgets import QApplication, QListView, QComboBox as BaseCombo
from PySide6.QtGui import QPixmap, QPainter, QColor
from PySide6.QtCore import Qt, QRectF
from PySide6.QtTest import QTest
q = QApplication.instance() or QApplication([])
q.setStyleSheet(app.style_for_theme("Nuit violette"))
app.MainWindow.show_game_message = lambda self, *a, **k: True
w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
w.resize(1440, 900); w.show(); q.processEvents()
w.app_stack.setCurrentWidget(w.game_shell); w.show_page(2); q.processEvents(); QTest.qWait(120); q.processEvents()

# 1) Fenêtre sans cadre Windows + contrôles dessinés dans le jeu.
assert bool(w.windowFlags() & Qt.FramelessWindowHint)
assert w._window_controls is not None and len(w._resize_handles) == 8
ctrl = w._window_controls
assert ctrl.isVisible() and ctrl.width() >= 100
assert ctrl.x() + ctrl.width() <= w.width() + 1 and ctrl.y() >= 0
for btn_name in ("min_btn", "max_btn", "close_btn"):
    assert hasattr(ctrl, btn_name), btn_name
assert w.global_header.property("windowDragArea") is True
w.showMaximized(); q.processEvents()
assert ctrl.max_btn.kind in ("restore", "max")
w.showNormal(); q.processEvents()
assert ctrl.max_btn.kind in ("max", "restore")
print("1) fenêtre : sans cadre, contrôles vectoriels et 8 poignées de redimensionnement")

# 2) Listes déroulantes : toutes personnalisées, popup arrondi sans cadre.
combo = w.formation
assert isinstance(combo, ui.GameComboBox) and isinstance(combo, BaseCombo)
combo.showPopup(); q.processEvents(); QTest.qWait(80); q.processEvents()
view = combo.view(); assert isinstance(view, QListView)
popup = view.window(); flags = popup.windowFlags()
assert bool(flags & Qt.FramelessWindowHint) and bool(flags & Qt.NoDropShadowWindowHint), int(flags)
assert popup.testAttribute(Qt.WA_TranslucentBackground)
assert "border-radius" in view.styleSheet()
combo.hidePopup(); q.processEvents()
all_combos = w.findChildren(BaseCombo)
assert len(all_combos) >= 10 and all(isinstance(c, ui.GameComboBox) for c in all_combos), len(all_combos)
print("2) listes :", len(all_combos), "QComboBox personnalisés, popup arrondi sans cadre")

# 3) Logos de clubs : diversité visuelle et couleurs riches.
def badge_digest(initials, c1, c2, pattern="shield"):
    pm = w.draw_badge(initials, 96, c1, c2, pattern)
    assert not pm.isNull()
    return hashlib.md5(bytes(pm.toImage().constBits())).hexdigest(), pm

names = ("FC", "HF", "AV", "AS", "SL", "US", "ED", "GC", "RD", "SR", "AL", "EN")
colors = ("#2f6fed", "#b33232", "#1f8a4d", "#c47220", "#6a4fb3", "#159a9c",
          "#d9a83c", "#202020", "#e7edf5", "#d1495b", "#0f4c81", "#7a4a24")
seen = set()
for i, initials in enumerate(names):
    digest, pm = badge_digest(initials, colors[i], colors[(i * 5 + 3) % len(colors)])
    assert digest not in seen, initials
    seen.add(digest)
# Les 16 emblèmes se dessinent sans exception.
for kind in range(16):
    pm = QPixmap(96, 96); pm.fill(QColor(0, 0, 0, 0))
    p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
    ui._draw_crest_emblem(p, 48, 48, 26, kind, QColor("#ffd166")); p.end()
    assert not pm.isNull()
# Le cadre à points ne doit pas laver le blason (régression fond blanc).
pm = QPixmap(128, 128); pm.fill(QColor(0, 0, 0, 0))
p = QPainter(pm); p.setRenderHint(QPainter.Antialiasing)
ui.paint_crest(p, QRectF(6, 5, 116, 118), "#2f6fed", "#14171f", "HF", "shield"); p.end()
pixel = pm.toImage().pixelColor(24, 50)
assert pixel.alpha() > 200 and pixel.blue() > pixel.red() + 25, (pixel.name(), pixel.alpha())
print("3) logos : 12 blasons uniques, 16 emblèmes, couleurs préservées")

# 4) Sélecteur de couleur entièrement intégré (sans dialogue Windows).
col = ui.ColorNuancier("#2f6cb3", w, "Couleur du club")
assert hasattr(col, "hue_slider") and hasattr(col, "sat_slider") and hasattr(col, "val_slider")
before = col.hex_label.text()
col.hue_slider.setValue((col.hue_slider.value() + 80) % 360); q.processEvents()
assert col.hex_label.text() != before
expected = col._custom_color().name().upper()
col._pick_custom(); q.processEvents()
assert col.chosen is not None and col.chosen.name().upper() == expected
# Dialogues principaux sans cadre natif.
dlg = app.ClubSetupDialog(w, app.LEAGUE_DEFINITIONS, app.facility_capacity)
assert bool(dlg.windowFlags() & Qt.FramelessWindowHint)
dlg.setAttribute(Qt.WA_DontShowOnScreen, True); dlg.show(); q.processEvents()
assert getattr(dlg, "_dialog_drag_installed", False)
dlg.close()
opt = app.GameOptionsDialog(dict(app.load_game_options()), None)
assert bool(opt.windowFlags() & Qt.FramelessWindowHint)
opt.close()
for extra in (app.AcademyDevDialog(w), app.MarketColumnsDialog(w), app.AcademyTrialDialog(w, [])):
    assert bool(extra.windowFlags() & Qt.FramelessWindowHint), type(extra).__name__
    extra.close()
print("4) couleur : nuancier + teinte/saturation/lumière intégrés, dialogues sans cadre")

w.close(); q.processEvents()
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
print("RESULT: ALL OK")
