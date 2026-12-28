# -*- coding: utf-8 -*-
"""Centre de match sobre : bandeau d'action compact, barre de conduite allégée,
statistiques lisibles sans troncature et terrains 2D/3D débarrassés du HUD redondant."""
import os
import shutil
import sys
import tempfile
import time

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app
import match_pitch2d as m2
import match_pitch3d as m3
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel, QSplitter, QFrame
from PySide6.QtTest import QTest

q = QApplication.instance() or QApplication([])

# ---------------------------------------------------------------- 1) bandeau compact
banner = m2.LiveMatchBanner()
banner.resize(900, 80); banner.show(); q.processEvents()
assert banner.sizeHint().height() <= 44, banner.sizeHint().height()
assert not banner._slots and banner.findChildren(QFrame, "MatchBannerSlot") == []
banner.set_colors("#2f6fed", "#f0a34e")
banner.set_teams("Horizon Futsal", "Olympique de Dublin")
banner.animate_action("h", "pass", detail="Roussel -> Niane")
assert banner.action_label.text() == "PASSE" and "Roussel" in banner.detail_label.text()
assert len(banner.entries()) == 1
banner.goal_flash("#2f6fed"); banner.stop_flash()
banner.animate_action("a", "goal", detail="Dublin")
assert banner.action_label.text() == "BUT" and banner.detail_label.text() == "Dublin"
banner.stop_animation(); assert banner.action_label.text() == "COUP DE SIFFLET FINAL"
banner.close(); banner.deleteLater(); q.processEvents()
print("1) bandeau d'action compact sur une ligne (action, détail, chrono)")

# ---------------------------------------------------------------- 2) terrains sans HUD redondant
model = m2.Pitch2DWidget()
model.reset_teams("Horizon Futsal", "Olympique de Dublin", "#2f6fed", "#f0a34e")
model.set_atmosphere(2000, 3000, ["KimoRent"], "Arena Horizon",
                     arena_colors=("#2f6fed", "#14171f"), arena_level=5,
                     arena_lighting=4, arena_vip=1, arena_video=2,
                     arena_club="Horizon Futsal", arena_division=2)
model.resize(700, 420)
called = []
model._paint_action_chip = lambda *a, **k: called.append("action")
model._paint_phase_badge = lambda *a, **k: called.append("phase")
model._paint_atmosphere_badge = lambda *a, **k: called.append("atmo")
assert not model.grab().isNull()
assert not called, called
model._last_event = ("PASSE", "h", time.monotonic() + 2.0, time.monotonic())
model._build_phase = "build_mid"; model._phase = "live"; model._arena_name = "Arena Horizon"
assert not model.grab().isNull()
assert not called, called

view = m3.Pitch3DView(model); view.resize(900, 500); view.gl_ok = True
view._update_camera(time.monotonic())
ov = m3.Pitch3DOverlay(view); ov.setAttribute(Qt.WA_DontShowOnScreen, True)
ov.resize(900, 500); ov.show(); q.processEvents()
ov_called = []
ov._paint_action_chip = lambda *a, **k: ov_called.append("action")
ov._paint_phase_badge = lambda *a, **k: ov_called.append("phase")
model._score = (1, 0); model._clock = "12:30"; model._phase = "live"
assert not ov.grab().isNull()
assert not ov_called, ov_called
ov.close(); view.close(); q.processEvents()
print("2) terrains sobres : actions/phases/ambiance portées par la page, pas par le terrain")

# ---------------------------------------------------------------- 3) page de match sobre
TMP = tempfile.mkdtemp(prefix="fm_center_sober_")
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
    c.commit(); c.close()
    q.setStyleSheet(app.style_for_theme("Nuit violette"))
    old_exec = app.QDialog.exec
    app.QDialog.exec = lambda dlg, *a, **k: 1 if "Avant-match" in dlg.windowTitle() else 0
    app.MainWindow.show_game_message = lambda self, *a, **k: True
    try:
        w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
        w.resize(1600, 900); w.show(); q.processEvents()
        w.activate_career(DB); q.processEvents()
        w.game_options["match_view_mode"] = "2d"; w.apply_match_view_mode(); q.processEvents()
        w.app_stack.setCurrentWidget(w.game_shell)
        w.stack.setCurrentIndex(3); q.processEvents()
        assert w._launch_match_after_confirmation() is None
        q.processEvents(); w.timer.stop(); w._live_clock_timer.stop()
        w.show_page(3); QTest.qWait(160); q.processEvents()
        page = w.stack.currentWidget()
        sp = page.findChild(QSplitter)
        assert sp is not None and sp.minimumHeight() >= 330
        assert w.poss_bar.isVisible() and w.poss_bar.height() <= 16, (w.poss_bar.isVisible(), w.poss_bar.height())
        assert [b.text() for b in w.match_speed_buttons.buttons()] == ["1×", "2×", "4×", "8×"]
        w.match_speed_slider.setValue(4); q.processEvents()
        assert [b.isChecked() for b in w.match_speed_buttons.buttons()] == [False, False, True, False]
        w.match_speed_slider.setValue(1); q.processEvents()
        # Cohérence des modes : rangée coach lisible + annonce de but unique.
        assert w.coach_instruction_btn.text() == "APPLIQUER", w.coach_instruction_btn.text()
        w.goal_celebration("h", "Testeur", "Horizon")
        for _ in range(3):
            w._tick_goal_celebration()
        assert not w.goal_overlay.isVisible(), "en 2D, le popup du terrain annonce le but (pas d'encadré page)"
        w.hide_goal_celebration()
        w.game_options["match_view_mode"] = "text"; w.apply_match_view_mode(); q.processEvents()
        assert w.pitch_panel.isHidden()
        w.goal_celebration("h", "Testeur", "Horizon")
        for _ in range(3):
            w._tick_goal_celebration()
        assert w.goal_overlay.isVisible(), "en mode Texte, l'encadré page annonce le but"
        w.hide_goal_celebration()
        w.game_options["match_view_mode"] = "2d"; w.apply_match_view_mode(); q.processEvents()
        page_texts = [lbl.text() for lbl in page.findChildren(QLabel)]
        for noisy in ("FLUX DU MATCH", "VITESSE", "COACH", "STATISTIQUES  •  MATCH EN DIRECT"):
            assert noisy not in page_texts, noisy
        assert w.match_banner.sizeHint().height() <= 44
        assert w.live_tab_box.count() == 3
        assert [w.live_tab_box.tabText(i) for i in range(3)] == ["FIL DU MATCH", "COMMENTAIRE", "ÉQUIPES"]
        for W, H in ((1600, 900), (1360, 900)):
            w.resize(W, H); w.show_page(3); QTest.qWait(160); q.processEvents()
            assert w.main_scroll.verticalScrollBar().maximum() == 0, (W, H)
            rp = w.match_stat_bars.parentWidget()
            assert w.match_stat_bars.geometry().bottom() <= rp.height(), (W, H)
            tiles = [fr for fr in rp.findChildren(QFrame)
                     if fr.styleSheet().startswith("QFrame{background:#0f1a2a")]
            assert len(tiles) == 4, len(tiles)
            for tile in tiles:
                assert tile.isVisible() and tile.geometry().bottom() <= rp.height() + 1, (W, H, tile.geometry(), rp.height())
                for lab in tile.findChildren(QLabel):
                    assert lab.fontMetrics().horizontalAdvance(lab.text()) <= lab.width() + 2, (lab.text(), lab.width())
            assert not w.grab().isNull()
        w.close(); q.processEvents()
    finally:
        app.QDialog.exec = old_exec
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print("3) page sobre : vitesses 1/2/4/8, stats visibles, aucune troncature en 900p")
print("RESULT: ALL OK")
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
