# -*- coding: utf-8 -*-
"""Mode « moments clés » : case à cocher dans le centre de match, le chrono
accélère entre les actions chaudes et ralentit sur les temps forts."""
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
from PySide6.QtWidgets import QApplication, QCheckBox
from PySide6.QtTest import QTest

TMP = tempfile.mkdtemp(prefix="fm_keymoments_")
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
    q = QApplication.instance() or QApplication([])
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
        w.show_page(3); QTest.qWait(140); q.processEvents()
        cb = w.match_key_moments_check
        assert isinstance(cb, QCheckBox) and cb.text() == "MOMENTS CLÉS" and not cb.isChecked()
        assert "temps forts" in cb.toolTip().lower() or "moments" in cb.toolTip().lower()
        print("1) case MOMENTS CLÉS présente, décochée par défaut")

        # 2) sans le mode : les intervalles restent ceux du curseur de vitesse
        w.match_speed_slider.setValue(1); q.processEvents()
        assert w.match_interval_ms() == 20000, w.match_interval_ms()
        w.match_speed_slider.setValue(8); q.processEvents()
        assert w.match_interval_ms() == 100, w.match_interval_ms()
        w.match_speed_slider.setValue(1); q.processEvents()

        # 3) on coche : option sauvegardée, libellé mis à jour, accélération
        w._reset_key_moment_watch()
        cb.setChecked(True); q.processEvents()
        assert w.game_options.get("match_key_moments") is True
        with open(app.OPTIONS_FILE, encoding="utf-8") as fh:
            saved = json.load(fh)
        assert saved.get("match_key_moments") is True
        assert "MOMENTS CLÉS" in cb.text() and cb.isChecked()
        assert w.match_interval_ms() == app.KEY_MOMENT_SKIP_MS, w.match_interval_ms()
        assert w.match_interval_ms() == 100
        assert "ACCÉLÉRÉ" in w.match_speed_label.text(), w.match_speed_label.text()
        print("2) décoché : vitesses du curseur ; coché : option sauvegardée et accélération (100 ms/tick)")

        # 4) tick calme (passe) : aucun ralenti, on continue d'accélérer
        orig_sim = w.simulate_event
        quiet = []
        w.simulate_event = lambda minute: quiet.append(1)
        w._reset_key_moment_watch()
        w.advance_minute(); q.processEvents()
        assert quiet and w._key_play_until == 0.0
        assert w.match_interval_ms() == app.KEY_MOMENT_SKIP_MS

        # 5) action chaude (tir, but, carton, 10 m, blessure) : ralenti puis reprise
        for cat in ("shot", "goal", "yellow_card", "red", "ten_metre", "injury"):
            w._reset_key_moment_watch()
            w.simulate_event = lambda minute, _c=cat: w.log_match_event(
                f"{w.current_match_timestamp()} — Temps fort de test ({_c}).", _c, minute)
            w.advance_minute(); q.processEvents()
            assert w._key_play_until > time.monotonic(), (cat, w._key_play_until)
            assert w.match_interval_ms() == app.KEY_MOMENT_WATCH_MS, (cat, w.match_interval_ms())
            assert "RALENTI" in w.match_speed_label.text(), (cat, w.match_speed_label.text())
            w._end_key_moment_watch(); q.processEvents()
            assert w.match_interval_ms() == app.KEY_MOMENT_SKIP_MS, (cat, w.match_interval_ms())
            assert "ACCÉLÉRÉ" in w.match_speed_label.text(), (cat, w.match_speed_label.text())
        print("3) tir, but, carton, 10 m, blessure : ralenti automatique puis reprise de l'accélération")

        # 6) un tout autre événement (passe, corner, faute, perte) ne déclenche pas le ralenti
        for cat in ("pass", "corner", "foul", "turnover"):
            w._reset_key_moment_watch(); w._key_play_until = 0.0
            w.simulate_event = lambda minute, _c=cat: w.log_match_event(
                f"{w.current_match_timestamp()} — Jeu courant ({_c}).", _c, minute)
            w.advance_minute(); q.processEvents()
            assert w._key_play_until == 0.0, cat
            assert w.match_interval_ms() == app.KEY_MOMENT_SKIP_MS, cat
        print("4) jeu courant (passe, corner, faute, perte) : pas de ralenti")

        # 7) on décoche : retour aux vitesses du curseur
        w.simulate_event = orig_sim
        cb.setChecked(False); q.processEvents()
        assert w.game_options.get("match_key_moments") is False
        assert "MOMENTS CLÉS" not in w.match_speed_label.text(), w.match_speed_label.text()
        w.match_speed_slider.setValue(4); q.processEvents()
        assert w.match_interval_ms() == 2000, w.match_interval_ms()
        assert "4×" in w.match_speed_label.text()
        assert 0 < app.KEY_MOMENT_SKIP_MS < app.KEY_MOMENT_WATCH_MS < 20000
        assert app.KEY_MOMENT_WINDOW_S >= 2.0
        w.finish_match_now(); q.processEvents()
        w.close(); q.processEvents()
    finally:
        app.QDialog.exec = old_exec
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print("5) décoché : vitesses du curseur restaurées")
print("RESULT: ALL OK")
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
