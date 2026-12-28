# -*- coding: utf-8 -*-
"""Cris du bord du terrain en direct : effets immédiats (moral, momentum),
modificateurs temporaires via _tactical_profile_mods, cooldown, et garde
« perdre du temps » refusée quand on est menés de 2 buts."""
import os
import shutil
import sys
import tempfile

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest

q = QApplication.instance() or QApplication([])
TMP = tempfile.mkdtemp(prefix="fm_shouts_")
try:
    os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
    DB = os.path.join(TMP, "saves", "p.db")
    app.SAVE_DIR = os.path.join(TMP, "saves"); app.DEFAULT_DB_PATH = DB; app.DB_PATH = DB
    app.DATA_DIR = TMP; app.BASE_DIR = TMP; app.OPTIONS_FILE = os.path.join(TMP, "o.json")
    app.active_save_path = lambda: DB
    app.set_active_save_path = lambda p: None
    app.init_db(fresh_universe=True, selected_division=2,
                identity={"name": "Shout FC", "arena_name": "Halle", "color1": "#2f6fed",
                          "color2": "#14171f", "division": 2})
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
        w.show_page(3); QTest.qWait(150); q.processEvents()
        s = w.match_state
        assert s and not s.get("finished", True)

        # ------------------------------------------------------------ 1) boutons présents et actifs
        assert set(w.shout_buttons) == {"calmez", "reveillez", "moins_rythme", "plus_rythme", "gagnez_temps"}, w.shout_buttons.keys()
        assert all(b.isEnabled() for b in w.shout_buttons.values())
        print("1) cinq cris du bord du terrain présents et actifs en direct")

        # ------------------------------------------------------------ 2) effet immédiat + modificateur
        conn = app.db()
        morale_before = float(conn.execute("SELECT AVG(morale) m FROM player WHERE club_id=1").fetchone()["m"] or 70)
        conn.close()
        s["momentum"] = 0
        assert w.apply_touchline_shout("reveillez") is True
        assert s["coach_shout"] == "reveillez" and s["coach_shout_remaining"] == 3
        assert float(s["momentum"]) == 6, s["momentum"]
        conn = app.db()
        morale_after = float(conn.execute("SELECT AVG(morale) m FROM player WHERE club_id=1").fetchone()["m"] or 70)
        conn.close()
        assert abs(morale_after - morale_before - 3) < 0.6, (morale_before, morale_after)
        # modificateur tactique isolé (momentum neutralisé pour la mesure)
        s["momentum"] = 0
        att_on = w._tactical_profile_mods(s)[0]
        s["coach_shout_remaining"] = 0
        att_off = w._tactical_profile_mods(s)[0]
        s["coach_shout_remaining"] = 3
        assert att_off > 0 and abs(att_on / att_off - 1.04) < 0.01, (att_on, att_off)
        assert w.apply_touchline_shout("calmez") is False, "un second cri pendant l'effet doit être refusé"
        assert not w.shout_buttons["calmez"].isEnabled()
        print("2) RÉVEILLEZ-VOUS: momentum +6, moral +3, attaque ×1,04 pendant 3 min, exclusivité")

        # ------------------------------------------------------------ 3) expiration + cooldown
        for _ in range(3):
            w.tick_match_shout(10)
        assert s["coach_shout_remaining"] == 0 and s["coach_shout_cooldown"] == 6, (s["coach_shout_remaining"], s["coach_shout_cooldown"])
        assert w.apply_touchline_shout("calmez") is False
        assert "REPOS" in w.shout_status_label.text(), w.shout_status_label.text()
        for _ in range(6):
            w.tick_match_shout(16)
        assert s["coach_shout_cooldown"] == 0
        assert w.apply_touchline_shout("calmez") is True
        print("3) expiration -> repos 6 min -> nouveau cri possible")

        # ------------------------------------------------------------ 4) garde « perdre du temps »
        for _ in range(3):
            w.tick_match_shout(20)
        for _ in range(6):
            w.tick_match_shout(23)
        s["coach_shout"] = ""; s["coach_shout_remaining"] = 0; s["coach_shout_cooldown"] = 0
        hg0, ag0 = int(s["hg"]), int(s["ag"])
        if s.get("is_home", True):
            s["hg"], s["ag"] = 0, 2
        else:
            s["hg"], s["ag"] = 2, 0
        assert w.apply_touchline_shout("gagnez_temps") is False, "menés de 2 buts : perdre du temps n'a pas de sens"
        s["hg"], s["ag"] = hg0, ag0
        assert w.apply_touchline_shout("gagnez_temps") is True
        print("4) PERDEZ DU TEMPS refusé à −2, accepté à score favorable")

        w.close(); q.processEvents()
    finally:
        app.QDialog.exec = old_exec
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print("RESULT: ALL OK")
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
