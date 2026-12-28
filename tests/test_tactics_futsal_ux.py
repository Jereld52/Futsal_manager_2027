# -*- coding: utf-8 -*-
"""Page Tactiques : ergonomie + cohérence futsal 5v5 (rôles Fixo/Ala/Pivot/
Universel, systèmes exacts, terrain aux lignes du futsal, réglages avancés
sans écraser le terrain, et bons réglages transmis au moteur de match)."""
import os
import shutil
import sys
import tempfile

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

q = QApplication.instance() or QApplication([])
CAPS = r"C:\FM2027V2\tests\captures"
os.makedirs(CAPS, exist_ok=True)
TMP = tempfile.mkdtemp(prefix="fm_tactics_futsal_")
try:
    os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
    DB = os.path.join(TMP, "saves", "p.db")
    app.SAVE_DIR = os.path.join(TMP, "saves"); app.DEFAULT_DB_PATH = DB; app.DB_PATH = DB
    app.DATA_DIR = TMP; app.BASE_DIR = TMP; app.OPTIONS_FILE = os.path.join(TMP, "game_options.json")
    app.active_save_path = lambda: DB
    app.set_active_save_path = lambda p: None
    app.init_db(fresh_universe=True, selected_division=2,
                identity={"name": "Futsal Tactique", "arena_name": "Halle",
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
        w.app_stack.setCurrentWidget(w.game_shell); w.show_page(2); QTest.qWait(220); q.processEvents()
        w.auto_pick_lineup(); q.processEvents()
        w.refresh_tactical_bench(); w.update_formation_layout(); q.processEvents()

        # ------------------------------------------------------------ 1) terrain futsal
        court = w.pitch.court_rect()
        assert w.pitch.COURT_LENGTH_M == 40.0 and w.pitch.COURT_WIDTH_M == 20.0
        assert w.pitch.GOAL_WIDTH_M == 3.0 and w.pitch.CENTER_CIRCLE_RADIUS_M == 3.0
        assert w.pitch.PENALTY_AREA_RADIUS_M == 6.0 and w.pitch.TEN_METRE_DISTANCE_M == 10.0
        assert court.width() > court.height() * 1.8
        assert not w.pitch.grab().isNull()
        texts = [l.text() for l in w.tactics_court_panel.findChildren(QLabel)]
        assert "TERRAIN • CINQ" in texts and "FUTSAL 5v5" in texts, texts
        assert any("FUTSAL 5v5" in t for t in [l.text() for l in w.stack.widget(2).findChildren(QLabel)] if t)
        assert "Futsal 5v5" in w.pitch_help.text() and "FIXO" in w.pitch_help.text().upper()
        assert w.pitch_help.toolTip() and ("Fixo" in w.pitch_help.toolTip() or "FIXO" in w.pitch_help.toolTip())
        print("1) terrain futsal : 40×20 m, but 3 m, surface 6 m, point de 10 m, cercle 3 m, badge FUTSAL 5v5")

        # ------------------------------------------------------------ 2) systèmes futsal exacts
        expected = {
            "3-1 · Pivot": {"GARDIEN", "FIXO G", "FIXO", "FIXO D", "PIVOT"},
            "2-2 · Largeur": {"GARDIEN", "FIXO G", "FIXO D", "ALA G", "ALA D"},
            "4-0 · Mouvement": {"GARDIEN", "ALA G", "UNIVERSEL G", "UNIVERSEL D", "ALA D"},
            "1-2-1 · Losange": {"GARDIEN", "FIXO", "ALA G", "ALA D", "PIVOT"},
            "1-1-2 · Attaque": {"GARDIEN", "FIXO", "UNIVERSEL", "PIVOT G", "PIVOT D"},
            "Gardien volant · Risqué": {"GARDIEN" if False else "GK VOLANT", "FIXO G", "FIXO D", "ALA G", "ALA D"},
        }
        roles_ok = {"Gardien", "Fixo", "Ala", "Pivot", "Universel"}
        for item, labels in expected.items():
            idx = w.formation.findText(item)
            assert idx >= 0, item
            w.formation.setCurrentIndex(idx); q.processEvents()
            got = {z.position_label for z in w.pitch_zones.values()}
            assert got == labels, (item, got, labels)
            assert all(z.rating_role in roles_ok for z in w.pitch_zones.values()), item
            zones = list(w.pitch_zones.values())
            for i in range(len(zones)):
                for j in range(i + 1, len(zones)):
                    assert not zones[i].geometry().intersects(zones[j].geometry()), (item, zones[i].position_label, zones[j].position_label)
            assert w.pitch_help.text().startswith("Futsal 5v5 — "), w.pitch_help.text()
            if item.startswith("3-1"):
                assert "FIXO G" in w.pitch_help.text() and "PIVOT" in w.pitch_help.text()
        print("2) 6 systèmes futsal : rôles Fixo/Ala/Pivot/Universel fidèles, tuiles jamais superposées")

        # ------------------------------------------------------------ 3) composition auto selon le système
        w.formation.setCurrentIndex(w.formation.findText("3-1 · Pivot")); q.processEvents()
        w.auto_pick_lineup(); q.processEvents()
        assert w.lineup_counter.text() == "5/5 TITULAIRES", w.lineup_counter.text()
        filled = [z for z in w.pitch_zones.values() if z.player_id is not None]
        assert len(filled) == 5 and len({z.player_id for z in filled}) == 5
        gk_zone = w.pitch_zones["Gardien"]
        c = app.db(); gk_row = c.execute("SELECT position FROM player WHERE id=?", (gk_zone.player_id,)).fetchone(); c.close()
        assert gk_row and gk_row["position"] == "Gardien"
        assert sum(1 for z in w.pitch_zones.values() if z.rating_role == "Fixo") == 3
        assert sum(1 for z in w.pitch_zones.values() if z.rating_role == "Pivot") == 1
        w.formation.setCurrentIndex(w.formation.findText("2-2 · Largeur")); q.processEvents()
        w.auto_pick_lineup(); q.processEvents()
        assert sum(1 for z in w.pitch_zones.values() if z.rating_role == "Ala") == 2
        assert sum(1 for z in w.pitch_zones.values() if z.rating_role == "Fixo") == 2
        print("3) composition auto : 3-1 = 3 fixos + pivot ; 2-2 = 2 fixos + 2 alae ; gardien conservé")

        # ------------------------------------------------------------ 4) ergonomie des réglages
        w.formation.setCurrentIndex(w.formation.findText("3-1 · Pivot")); q.processEvents()
        w.auto_pick_lineup(); q.processEvents(); w.update_formation_layout(); q.processEvents()
        w.grab().save(os.path.join(CAPS, "tactics_futsal_1600.png"))
        assert [w.mentality.itemText(i) for i in range(w.mentality.count())] == ["Équilibrée", "Prudente", "Offensive"]
        assert "&" not in w.tactical_board_btn.text() and "COUPS DE PIED" in w.tactical_board_btn.text()
        assert not w.tactical_advanced_panel.isVisible()
        w.advanced_settings_btn.click(); q.processEvents(); QTest.qWait(140); q.processEvents()
        assert w.tactical_advanced_panel.isVisible()
        for control in (w.press_intensity, w.block_height, w.attack_width, w.attack_focus,
                        w.rotation_style, w.goalkeeper_distribution):
            assert control.isVisible(), control
        zone = next(iter(w.pitch_zones.values()))
        assert zone.width() >= 118 and zone.height() >= 52, (zone.width(), zone.height())
        assert w.main_scroll.verticalScrollBar().maximum() >= 0
        w.advanced_settings_btn.click(); q.processEvents(); QTest.qWait(120); q.processEvents()
        assert not w.tactical_advanced_panel.isVisible()
        w.tactic_preset_buttons["pressing"].click(); q.processEvents()
        assert w.press_intensity.currentText() == "Haut" and w.block_height.currentText() == "Haut"
        assert w.mentality.currentText() == "Équilibrée", w.mentality.currentText()
        w.tactic_preset_buttons["powerplay"].click(); q.processEvents()
        assert w.formation.currentText().startswith("Gardien volant")
        assert "Élevé" in w.tactic_risk_label.text(), w.tactic_risk_label.text()
        w.tactic_preset_buttons["equilibre"].click(); q.processEvents()
        print("4) ergonomie : réglages avancés sans écraser le terrain (tuile %dx%d), mentalité sans doublon, préréglages cohérents" %
              (zone.width(), zone.height()))

        # ------------------------------------------------------------ 5) transmission fidèle au moteur
        w.formation.setCurrentIndex(w.formation.findText("2-2 · Largeur"))
        w.attack_width.setCurrentText("Étroit")
        w.attack_focus.setCurrentText("Axe central")
        w.mentality.setCurrentText("Prudente")
        w.press_intensity.setCurrentText("Haut")
        w.block_height.setCurrentText("Bas")
        w.tempo.setCurrentText("Rapide")
        q.processEvents()
        payload = w._tactics_2d_payload()
        assert payload["width"] == "Étroite", payload
        assert payload["focus"] == "Axe", payload
        assert payload["mentality"] == 0, payload
        assert payload["pressing"] == 2 and payload["block"] == "Bas" and payload["tempo"] == "Rapide"
        assert payload["formation"].startswith("2-2"), payload
        w.mentality.setCurrentText("Offensive"); assert w._tactics_2d_payload()["mentality"] == 2
        w.mentality.setCurrentText("Équilibrée"); assert w._tactics_2d_payload()["mentality"] == 1
        w.mentality.setCurrentText("Prudente"); q.processEvents()
        w.auto_pick_lineup(); q.processEvents()
        w.stack.setCurrentIndex(3); q.processEvents()
        assert w._launch_match_after_confirmation() is None
        q.processEvents(); w.timer.stop(); w._live_clock_timer.stop()
        model = w.match_pitch.model
        tac = model._tactics["h"]
        assert tac.get("width") == "Étroite", tac
        assert tac.get("focus") == "Axe", tac
        assert tac.get("mentality") == 0, tac
        assert tac.get("pressing") == 2 and tac.get("block") == "Bas" and tac.get("tempo") == "Rapide", tac
        print("5) moteur : largeur Étroit->Étroite, Axe central->Axe, Prudente->0, pressing 2, bloc Bas transmis au terrain")
        w.finish_match_now(); q.processEvents()
        w.timer.stop(); w._live_clock_timer.stop(); w._stop_key_moment_watch()
        w.close(); q.processEvents()
    finally:
        app.QDialog.exec = old_exec
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print("RESULT: ALL OK")
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
