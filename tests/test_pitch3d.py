# -*- coding: utf-8 -*-
"""Terrain 3D OpenGL : scène, caméras, modes Texte/2D/3D et repli 2D."""
import copy
import hashlib
import os
import sys
import tempfile
import time

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.pop("QT_QPA_PLATFORM", None)
os.environ.pop("FM2027_ALLOW_3D_OFFSCREEN", None)
sys.path.insert(0, r"C:\FM2027V2")
import app
import match_pitch3d as m3
from match_pitch2d import Pitch2DWidget

TMP = tempfile.mkdtemp(prefix="fm_pitch3d_")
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
            identity={"name": "OpenGL FC", "arena_name": "Halle", "color1": "#2f6fed",
                      "color2": "#14171f", "division": 2})

from PySide6.QtWidgets import QApplication, QTabWidget
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
q = QApplication.instance() or QApplication([])
q.setStyleSheet(app.style_for_theme("Nuit violette"))
app.MainWindow.show_game_message = lambda self, *a, **k: True


def people(prefix):
    out = [{"id": 100 + (0 if prefix == "h" else 50), "first_name": "G", "last_name": "K",
            "position": "Gardien", "shirt_number": 1, "condition": 85}]
    for i in range(4):
        out.append({"id": 101 + i + (0 if prefix == "h" else 50), "first_name": "J",
                    "last_name": f"{prefix}{i}",
                    "position": ["Défenseur", "Ailier", "Pivot", "Universel"][i],
                    "shirt_number": 2 + i, "condition": 85})
    return out


STATE = {"elapsed_seconds": 300, "hg": 0, "ag": 0, "is_home": True,
         "lineup": people("h"), "opponent_lineup": people("a"),
         "possession_side": "h", "passes": {"h": 1, "a": 0},
         "players_on": {"h": 5, "a": 5}, "conditions": {}, "opponent_conditions": {},
         "finished": False, "half_time_break": False}

# 1) Géométrie pure : scène statique et dynamique non vides et colorées.
model = Pitch2DWidget()
model.reset_teams("DOM", "EXT", "#2f6fed", "#c47220")
model.note_state(copy.deepcopy(STATE))
static = m3._build_static_mesh(model)
assert static.vertex_count() > 800, static.vertex_count()
assert len(static.data()) % 40 == 0
palette_cache = {}
dyn, trans = m3._build_dynamic_mesh(model, time.monotonic(), palette_cache)
assert dyn.vertex_count() > 500 and trans.vertex_count() > 50, (dyn.vertex_count(), trans.vertex_count())
assert len(dyn.data()) % 40 == 0 and len(trans.data()) % 40 == 0
print("1) géométrie :", static.vertex_count(), "sommets statiques |", dyn.vertex_count(), "dynamiques")
# 1b) Caméra fluide : la transition ne saute pas instantanément sur la nouvelle vue.
probe = m3.Pitch3DView(model); probe.resize(800, 450)
base_t = time.monotonic()
probe._cam_eye = None; probe._update_camera(base_t)
e0 = (probe._cam_eye.x(), probe._cam_eye.y(), probe._cam_eye.z())
probe.set_camera_mode("bord"); probe._update_camera(base_t + 0.02)
e1 = (probe._cam_eye.x(), probe._cam_eye.y(), probe._cam_eye.z())
assert e1 != e0, "la caméra doit interpoler au lieu de sauter"
for _ in range(60):
    base_t += 0.02; probe._update_camera(base_t)
e2 = (probe._cam_eye.x(), probe._cam_eye.y(), probe._cam_eye.z())
assert e2 != e1, "la caméra doit continuer à converger vers la cible"
print("1b) caméra fluide : interpolation progressive entre les vues")

# 2) Options : choix Texte / 2D / 3D présent dans le dialogue.
defaults = app.load_game_options()
assert defaults.get("match_view_mode") == "3d", defaults.get("match_view_mode")
dlg = app.GameOptionsDialog(dict(defaults), None)
tabs = dlg.findChild(QTabWidget); labels = [tabs.tabText(i) for i in range(tabs.count())]
tabs.setCurrentIndex(labels.index("APPARENCE")); q.processEvents()
assert hasattr(dlg, "match_view_mode") and dlg.match_view_mode.count() == 3
choices = [dlg.match_view_mode.itemData(i) for i in range(dlg.match_view_mode.count())]
assert choices == ["text", "2d", "3d"], choices
dlg.match_view_mode.setCurrentIndex(dlg.match_view_mode.findData("text"))
assert dlg.values()["match_view_mode"] == "text"
dlg.close(); dlg.deleteLater(); q.processEvents()
print("2) options : match en texte / 2D / 3D, défaut 3D")

# 3) Rendu 3D réel : OpenGL activé, image non vide, caméras et lecture seule.
view = m3.MatchPitchView()
view.setAttribute(Qt.WA_DontShowOnScreen, True)
view.resize(920, 520); view.show(); q.processEvents()
view.reset_teams("DOM", "EXT", "#2f6fed", "#c47220")
before = copy.deepcopy(STATE)
view.note_state(STATE, animate=True)
eff = view.set_view_mode("3d")
assert eff == "3d", (eff, view.fallback_reason())
QTest.qWait(900); q.processEvents()
gl_ok = bool(view.pitch3d.gl_ok)
if gl_ok:
    QTest.qWait(120); q.processEvents()
    view.pitch3d.stop()
    QTest.qWait(40); q.processEvents()
    pm = view.grab(); img = pm.toImage()
    assert not pm.isNull() and pm.width() > 400
    colors = {}
    for y in range(0, img.height(), 12):
        for x in range(0, img.width(), 12):
            c = img.pixelColor(x, y)
            colors[(c.red() // 32, c.green() // 32, c.blue() // 32)] = 1
    assert len(colors) > 8, len(colors)
    greenish = sum(1 for y in range(0, img.height(), 10) for x in range(0, img.width(), 10)
                   if img.pixelColor(x, y).green() > img.pixelColor(x, y).red() + 12)
    assert greenish > 200, greenish
    cam0 = view.camera_label()
    p_before = view.pitch3d.project(0.0, 0.0, 0.0)
    assert p_before is not None
    view.pitch3d.start()
    cam1 = view.cycle_camera(); QTest.qWait(180); q.processEvents()
    assert cam1 != cam0 and cam1 == view.camera_label()
    view.pitch3d.stop(); QTest.qWait(50); q.processEvents()
    p_after = view.pitch3d.project(0.0, 0.0, 0.0)
    assert p_after is not None and p_after != p_before, "la caméra doit changer la projection"
    view.cycle_camera(); view.cycle_camera(); QTest.qWait(120); q.processEvents()
    assert view.camera_label() == cam0
    print("4) rendu 3D : OpenGL OK,", len(colors), "palettes, caméra", cam0, "->", cam1)
else:
    assert view.pitch3d.gl_failed
    view._on_3d_fallback(view.pitch3d.fallback_reason or "test")
    assert view.effective_mode == "2d"
    print("4) rendu 3D : OpenGL indisponible, repli 2D vérifié (", view.pitch3d.fallback_reason, ")")
assert before == STATE, "le rendu 3D ne doit jamais modifier match_state"
view.close(); q.processEvents()
view.deleteLater(); q.processEvents()

# 5) Repli forcé : verrouillage sur la 2D, pas de boucle de retry.
fb = m3.MatchPitchView()
fb.setAttribute(Qt.WA_DontShowOnScreen, True); fb.resize(800, 420); fb.show(); q.processEvents()
fb._on_3d_fallback("test de panne")
assert fb.effective_mode == "2d" and fb.fallback_reason() == "test de panne"
assert fb.set_view_mode("3d") == "2d"
fb.close(); q.processEvents()
print("5) repli forcé : bascule 2D définitive sans boucle")

# 6) Fenêtre principale : en mode hors écran, repli 2D propre et modes rapides.
old_platform = os.environ.get("QT_QPA_PLATFORM")
os.environ["QT_QPA_PLATFORM"] = "offscreen"
try:
    w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
    w.resize(1440, 900); w.show(); q.processEvents()
    w.app_stack.setCurrentWidget(w.game_shell); w.stack.setCurrentIndex(3); q.processEvents()
    mp = w.match_pitch
    assert isinstance(mp, m3.MatchPitchView)
    assert mp.effective_mode == "2d" and mp.fallback_reason(), (mp.effective_mode, mp.fallback_reason())
    assert "REPLI AUTOMATIQUE" in w.pitch_caption.text(), w.pitch_caption.text()
    assert w.match_camera_btn.isHidden()
    assert w.pitch_panel.isAncestorOf(w.match_view_combo)
    assert w.pitch_panel.isAncestorOf(w.match_camera_btn)
    w.game_options["match_view_mode"] = "2d"; w.apply_match_view_mode(); q.processEvents()
    assert mp.effective_mode == "2d" and not w.pitch_panel.isHidden()
    assert "VUE 2D" in w.pitch_caption.text()
    w.game_options["match_view_mode"] = "text"; w.apply_match_view_mode(); q.processEvents()
    assert mp.effective_mode == "text" and w.pitch_panel.isHidden()
    w.game_options["match_view_mode"] = "2d"; w.apply_match_view_mode(); q.processEvents()
    assert not w.pitch_panel.isHidden()
    # API historique déléguée au modèle de simulation
    mp.note_state(STATE)
    mp.note_event("h", "shot", "J h1")
    assert "pos" in mp._ball and mp._teams and mp._phase in ("live", "prematch", "halft", "fullt")
    w.close(); q.processEvents()
finally:
    if old_platform is None:
        os.environ.pop("QT_QPA_PLATFORM", None)
    else:
        os.environ["QT_QPA_PLATFORM"] = old_platform
print("6) modes : texte masque le terrain, 2D l'affiche, 3D hors écran -> repli 2D")
print("RESULT: ALL OK")
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
