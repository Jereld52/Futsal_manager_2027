# -*- coding: utf-8 -*-
"""Optimisation & rendu immersif : fond ambiant sur toutes les pages, cache
d'icônes, Effectif/Tactiques enrichis, HUD 3D du match (scoreboard + polices)."""
import copy
import hashlib
import os
import shutil
import sys
import tempfile
import time

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app
import ui_components
import match_pitch3d as m3
from match_pitch2d import Pitch2DWidget, LiveMatchBanner

TMP = tempfile.mkdtemp(prefix="fm_immpolish_")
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
    from PySide6.QtCore import Qt, QPoint
    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QApplication
    from PySide6.QtTest import QTest
    q = QApplication.instance() or QApplication([])
    q.setStyleSheet(app.style_for_theme("Nuit violette"))
    app.MainWindow.show_game_message = lambda self, *a, **k: True
    w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
    w.resize(1600, 900); w.show(); q.processEvents()
    w.activate_career(DB); q.processEvents()
    w.game_options["match_view_mode"] = "2d"; w.apply_match_view_mode(); q.processEvents()

    # ---------------------------------------------------------------- 1) cache d'icônes + fond ambiant
    app._ICON_PIXMAP_CACHE.clear()
    i1 = w._make_icon(5, 31, "#dbe9ff")
    n1 = len(app._ICON_PIXMAP_CACHE)
    i2 = w._make_icon(5, 31, "#dbe9ff")
    assert not i1.isNull() and not i2.isNull()
    assert n1 == 1 and len(app._ICON_PIXMAP_CACHE) == n1
    assert i2.cacheKey() == i2.cacheKey()
    for _ in range(5):
        w._make_icon(5, 31, "#dbe9ff")
    assert len(app._ICON_PIXMAP_CACHE) == 1
    content = w.main_scroll.widget()
    assert isinstance(content, app.ResponsiveScrollContent)
    bg1 = content._backdrop_pixmap(640, 400)
    assert not bg1.isNull() and content._backdrop_pixmap(640, 400) is bg1
    assert app.ResponsiveScrollContent.__dict__.get("paintEvent") is not None
    print("1) optimisation : icônes vectorielles en cache, fond ambiant pixmap en cache")

    # ---------------------------------------------------------------- 2) toutes les pages : racine transparente + hero enrichi
    for idx in range(14):
        w.show_page(idx); QTest.qWait(25); q.processEvents()
        page = w.pages[idx]
        assert page.objectName() == "PageRoot", (idx, page.objectName())
    assert "QWidget#PageRoot" in app.STYLE
    assert "stop:0 #1b2d46" in app.STYLE and "stop:0 #172331" in app.STYLE
    print("2) 14 pages : fond ambiant visible, bandeaux et panneaux en dégradé")

    # ---------------------------------------------------------------- 3) Effectif
    w.show_page(1); QTest.qWait(80); q.processEvents(); w.refresh_all(); q.processEvents()
    role_styles = [w.roster_role_labels[r].styleSheet() for r in ("Gardien", "Défenseur", "Ailier", "Pivot", "Universel")]
    assert all("qlineargradient" in st for st in role_styles)
    assert len(set(role_styles)) == 5, "chaque poste a sa couleur"
    assert w.player_panel.objectName() == "PlayerPanel" and "qlineargradient" in w.player_panel.styleSheet()
    assert w.player_avatar.width() >= 56
    assert w.roster_table.updatesEnabled() and w.roster_table.isSortingEnabled()
    # Refonte Effectif : plus de barres de stats au-dessus du menu ; une barre
    # compacte SOUS le tableau affiche niveau + potentiel en étoiles.
    assert not getattr(w, "player_bars", {}), "anciennes barres de stats encore présentes"
    page = w.stack.currentWidget()
    assert w.player_panel.mapTo(page, QPoint(0, 0)).y() > w.roster_table.mapTo(page, QPoint(0, 0)).y()
    lvl_stars = set(); pot_stars = set()
    for row in range(min(6, w.roster_table.rowCount())):
        w.roster_table.setCurrentCell(row, 2); w.update_player_panel(row); q.processEvents()
        lvl_stars.add(w.player_stars._stars); pot_stars.add(w.player_potential_stars._stars)
        assert not w.player_panel.findChildren(app.QProgressBar)
    assert len(lvl_stars) >= 2 and len(pot_stars) >= 2, (lvl_stars, pot_stars)
    print("3) Effectif : puces de poste colorées, barre de sélection sous le tableau, étoiles NIV/POT dynamiques")

    # ---------------------------------------------------------------- 4) Tactiques
    w.show_page(2); QTest.qWait(80); q.processEvents()
    w.auto_pick_lineup(); q.processEvents(); w.refresh_tactical_bench(); w.update_formation_layout(); q.processEvents()
    img = w.pitch.grab().toImage()
    assert not img.isNull() and img.width() > 650, img.width()
    cols = set(); green = 0; total = 0
    for y in range(0, img.height(), 14):
        for x in range(0, img.width(), 14):
            c = img.pixelColor(x, y); cols.add(c.rgb()); total += 1
            if c.green() > c.red() + 10 and c.green() > c.blue() + 4:
                green += 1
    assert len(cols) >= 24 and green > total * 0.25, (len(cols), green, total)
    for zone in w.pitch_zones.values():
        assert zone.width() >= 130 and not zone.grab().isNull()
    assert ui_components.BenchItemDelegate.HEIGHT >= 70
    print("4) Tactiques : terrain à dégradé, éclairage, filets/arcs et tuiles en relief")

    # ---------------------------------------------------------------- 5) Match 3D : bandeau compact + scoreboard + polices
    banner = LiveMatchBanner(); banner.resize(900, 80); banner.show(); q.processEvents()
    assert banner.sizeHint().height() <= 96, banner.sizeHint().height()
    model = Pitch2DWidget()
    model.reset_teams("Horizon Futsal", "Olympique Rouge", "#2f6fed", "#c0392b")
    model.set_atmosphere(2000, 3000, ["KimoRent"], "Arena Horizon",
                         arena_colors=("#2f6fed", "#14171f"), arena_level=5,
                         arena_lighting=4, arena_vip=1, arena_video=2,
                         arena_club="Horizon Futsal", arena_division=2)
    th1 = m3._arena_theme(model, QColor("#2f6fed"), QColor("#c0392b"))
    th2 = m3._arena_theme(model, QColor("#2f6fed"), QColor("#c0392b"))
    assert th1 is th2, "thème d'arène en cache"
    model.set_atmosphere(2000, 3000, ["KimoRent"], "Arena Horizon",
                         arena_colors=("#2f6fed", "#14171f"), arena_level=6,
                         arena_lighting=4, arena_vip=1, arena_video=2,
                         arena_club="Horizon Futsal", arena_division=2)
    assert m3._arena_theme(model, QColor("#2f6fed"), QColor("#c0392b")) is not th1
    model._score = (1, 0); model._clock = "12:30"; model._phase = "live"
    view = m3.Pitch3DView(model); view.resize(900, 500); view.gl_ok = True
    view._update_camera(time.monotonic())
    ov = m3.Pitch3DOverlay(view); ov.setAttribute(Qt.WA_DontShowOnScreen, True); ov.resize(900, 500)
    ov.show(); q.processEvents()

    def ov_digest():
        pix = ov.grab(); assert not pix.isNull()
        im = pix.toImage()
        return hashlib.md5(bytes(im.constBits())).hexdigest()

    d1 = ov_digest()
    assert len(ov._font_cache) >= 2, "polices du HUD mises en cache"
    model._score = (3, 2); model._clock = "19:45"
    d2 = ov_digest()
    assert d1 != d2, "le scoreboard 3D suit le score et le chrono"
    ov.close(); view.close(); q.processEvents()
    print("5) Match 3D : bandeau compact, scoreboard intégré, thème et polices en cache")
    w.close(); q.processEvents()
finally:
    shutil.rmtree(TMP, ignore_errors=True)

print("OK optimisation & rendu immersif (pages, Effectif, Tactiques, Match 3D)")
print("RESULT: ALL OK")
