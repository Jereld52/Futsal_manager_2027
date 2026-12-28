# -*- coding: utf-8 -*-
"""Portail 3D du centre de match : la vue 3D n'est utilisée qu'aux vitesses
1×/2× (ou pendant les temps forts du mode MOMENTS CLÉS), s'affiche toujours
sur un but (temps bloqué) puis revient en 2D, et respecte les modes Texte/2D."""
import json
import os
import shutil
import sys
import tempfile
import time

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest

q = QApplication.instance() or QApplication([])
TMP = tempfile.mkdtemp(prefix="fm_3d_gate_")
try:
    os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
    DB = os.path.join(TMP, "saves", "p.db")
    app.SAVE_DIR = os.path.join(TMP, "saves"); app.DEFAULT_DB_PATH = DB; app.DB_PATH = DB
    app.DATA_DIR = TMP; app.BASE_DIR = TMP; app.OPTIONS_FILE = os.path.join(TMP, "game_options.json")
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
        w.app_stack.setCurrentWidget(w.game_shell); w.stack.setCurrentIndex(3); q.processEvents()
        assert w._launch_match_after_confirmation() is None
        q.processEvents(); w.show_page(3); QTest.qWait(80); q.processEvents()
        w.timer.stop(); w._live_clock_timer.stop()
        if getattr(w, "_goal_slow_timer", None):
            w._goal_slow_timer.stop()
        assert w.match_state and not w.match_state.get("finished")

        # Faux backend (hors écran = repli 2D réel) pour observer les bascules demandées
        requests = []
        pitch = w.match_pitch
        pitch.fallback_reason = lambda: ""
        def fake_view(mode):
            requests.append(mode)
            pitch.effective_mode = mode
            return mode
        pitch.set_view_mode = fake_view
        w.match_key_moments_check.setChecked(False); q.processEvents()
        w.game_options["match_view_mode"] = "3d"
        w.match_speed_slider.blockSignals(True)
        w.match_speed_slider.setValue(1); w.match_speed_slider.blockSignals(False)
        w.apply_match_view_mode(); q.processEvents()
        assert pitch.effective_mode == "3d" and requests[-1] == "3d"
        assert "VUE 3D" in w.pitch_caption.text(), w.pitch_caption.text()
        assert not w.match_camera_btn.isHidden()
        print("1) 1× en mode 3D : vue 3D active")

        # 2× : encore autorisée
        w.update_simulation_speed(2); q.processEvents()
        assert pitch.effective_mode == "3d" and "VUE 3D" in w.pitch_caption.text()
        print("2) 2× : la 3D reste autorisée")

        # 4× et 8× : bascule automatique en 2D (sans faux repli)
        for spd in (4, 8):
            w.update_simulation_speed(spd); q.processEvents()
            assert pitch.effective_mode == "2d", (spd, pitch.effective_mode)
            assert requests[-1] == "2d"
            assert w._match_view_gated is True
            assert "3D RÉSERVÉE À 1×/2×" in w.pitch_caption.text(), w.pitch_caption.text()
            assert "REPLI" not in w.pitch_caption.text()
            assert w.match_camera_btn.isHidden()
            assert not w.pitch_panel.isHidden()
            print("   %d× : vue 2D (3D réservée à 1×/2×)" % spd)

        # Retour en 2× : la 3D revient
        w.update_simulation_speed(2); q.processEvents()
        assert pitch.effective_mode == "3d" and requests[-1] == "3d"
        assert w._match_view_gated is False
        print("3) 4×/8× -> 2D, retour en 2× -> 3D")

        # Un but en 8× : la 3D s'affiche pendant le temps bloqué puis on revient en 2D
        w.update_simulation_speed(8); q.processEvents()
        assert pitch.effective_mode == "2d"
        w._slow_for_goal(140); q.processEvents()
        assert w._goal_pause_active is True
        assert pitch.effective_mode == "3d" and requests[-1] == "3d", requests[-3:]
        assert "VUE 3D" in w.pitch_caption.text(), w.pitch_caption.text()
        QTest.qWait(230); q.processEvents()
        assert w._goal_pause_active is False
        assert pitch.effective_mode == "2d", pitch.effective_mode
        assert "3D RÉSERVÉE À 1×/2×" in w.pitch_caption.text(), w.pitch_caption.text()
        print("4) but en 8× : passage en 3D pendant la célébration, retour 2D ensuite")

        # Mode MOMENTS CLÉS : 3D uniquement pendant les temps forts (et les buts)
        w.match_key_moments_check.setChecked(True); q.processEvents()
        assert pitch.effective_mode == "2d" and requests[-1] == "2d"
        assert "MOMENTS CLÉS (3D SUR LES TEMPS FORTS)" in w.pitch_caption.text(), w.pitch_caption.text()
        with open(app.OPTIONS_FILE, encoding="utf-8") as fh:
            assert json.load(fh).get("match_key_moments") is True
        w._activate_key_moment_watch(); q.processEvents()
        assert time.monotonic() < w._key_play_until
        assert pitch.effective_mode == "3d" and requests[-1] == "3d", requests[-3:]
        assert "VUE 3D" in w.pitch_caption.text()
        w._end_key_moment_watch(); q.processEvents()
        assert pitch.effective_mode == "2d" and requests[-1] == "2d"
        assert "MOMENTS CLÉS (3D SUR LES TEMPS FORTS)" in w.pitch_caption.text()
        w._slow_for_goal(130); q.processEvents()
        assert pitch.effective_mode == "3d" and "VUE 3D" in w.pitch_caption.text()
        QTest.qWait(220); q.processEvents()
        assert not w._goal_pause_active
        assert pitch.effective_mode == "2d" and "MOMENTS CLÉS (3D SUR LES TEMPS FORTS)" in w.pitch_caption.text()
        print("5) moments clés : 3D sur les temps forts et les buts, 2D sinon")

        # Modes 2D / Texte : le portail n'impose jamais la 3D
        w.match_key_moments_check.setChecked(False); q.processEvents()
        w.game_options["match_view_mode"] = "2d"; w.apply_match_view_mode(); q.processEvents()
        assert pitch.effective_mode == "2d" and "VUE 2D" in w.pitch_caption.text()
        requests.clear()
        for spd in (1, 2):
            w.update_simulation_speed(spd); q.processEvents()
            assert "3d" not in requests, requests
        w.update_simulation_speed(8); q.processEvents()
        assert "3d" not in requests, requests
        w.game_options["match_view_mode"] = "text"; w.apply_match_view_mode(); q.processEvents()
        assert w.pitch_panel.isHidden() and "MODE TEXTE" in w.pitch_caption.text()
        w.update_simulation_speed(1); q.processEvents()
        assert "3d" not in requests, requests
        assert not w.grab().isNull()
        print("6) mode 2D/Texte : aucune bascule 3D parasite")

        w.finish_match_now(); q.processEvents()
        w.timer.stop(); w._live_clock_timer.stop(); w._stop_key_moment_watch()
        w.close(); q.processEvents()
    finally:
        app.QDialog.exec = old_exec
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print("RESULT: ALL OK")
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
