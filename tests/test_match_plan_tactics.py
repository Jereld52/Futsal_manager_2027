# -*- coding: utf-8 -*-
"""Chantier 3 — Tactiques et plan de match.

Couvre :
- l'analyse de l'adversaire (style, formation, pressing, tempo, forme, arme
  principale) et le plan conseillé selon chaque style ;
- le dialogue PLAN DE MATCH (plan de départ, conseil applicable en un clic,
  ajustements automatiques par scénario) et sa persistance dans la carrière ;
- la présence du plan dans la page Tactiques, l'avant-match et le rapport ;
- l'exécution automatique en direct : menés / en tête / fin serrée, une seule
  fois par scénario, sans écraser une consigne manuelle, avec feedback terrain ;
- la non-régression des réglages et du moteur (config auto désactivée par défaut).
"""
import copy
import json
import os
import shutil
import sys
import tempfile

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QComboBox, QLabel, QPushButton
from PySide6.QtTest import QTest

q = QApplication.instance() or QApplication([])

# ---------------------------------------------------------------- 1) analyse / recommandations
assert app.MATCH_PLAN_DEFAULT == {"auto": False, "reaction": "pressing",
                                  "protect": "counter", "final_push": "powerplay"}
assert set(app.TACTICAL_PRESETS) == {"equilibre", "possession", "contre", "pressing", "powerplay"}
for style in ("possession", "pressing", "contre", "equilibre", "inconnu"):
    rec = app.recommended_plan_for_style(style)
    assert rec["recommended_preset"] in app.TACTICAL_PRESETS, (style, rec)
    assert rec["recommended_title"] and rec["summary"] and rec["advice"], rec
    assert rec["style_label"]
assert app.recommended_plan_for_style("possession")["recommended_preset"] == "pressing"
assert app.recommended_plan_for_style("pressing")["recommended_preset"] == "possession"
assert app.recommended_plan_for_style("contre")["recommended_preset"] == "possession"
assert app.recommended_plan_for_style("inconnu")["style"] == "equilibre"
cfg0 = app.normalize_match_plan_config({})
assert cfg0 == app.MATCH_PLAN_DEFAULT and cfg0["auto"] is False
cfg_bad = app.normalize_match_plan_config('{"auto": 1, "reaction": "bidon", "protect": "none"}')
assert cfg_bad["auto"] is True and cfg_bad["reaction"] == "pressing" and cfg_bad["protect"] == "none"
assert cfg_bad["final_push"] == "powerplay"
print("1) plan conseillé : 4 styles couverts, config normalisée et auto désactivée par défaut")

# ---------------------------------------------------------------- 2) dialogue / persistance / avant-match
TMP = tempfile.mkdtemp(prefix="fm_match_plan_")
try:
    os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
    DB = os.path.join(TMP, "saves", "p.db")
    app.SAVE_DIR = os.path.join(TMP, "saves"); app.DEFAULT_DB_PATH = DB; app.DB_PATH = DB
    app.DATA_DIR = TMP; app.BASE_DIR = TMP; app.OPTIONS_FILE = os.path.join(TMP, "o.json")
    app.ERROR_LOG = os.path.join(TMP, "error.log")
    app.ROSTER_COLS_FILE = os.path.join(TMP, "roster_cols.json")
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
    base_dialog_exec = lambda dlg, *a, **k: 1 if "Avant-match" in dlg.windowTitle() else 0
    app.QDialog.exec = base_dialog_exec
    app.MainWindow.show_game_message = lambda self, *a, **k: True
    w = None
    try:
        w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
        w.resize(1600, 900); w.show(); q.processEvents()
        w.activate_career(DB); q.processEvents()
        w.game_options["match_view_mode"] = "2d"; w.apply_match_view_mode(); q.processEvents()
        w.app_stack.setCurrentWidget(w.game_shell); q.processEvents()

        # 2a) Page Tactiques : bouton PLAN DE MATCH + analyse du prochain match.
        w.show_page(2); QTest.qWait(120); q.processEvents()
        assert hasattr(w, "match_plan_btn") and w.match_plan_btn.isVisible()
        assert "plan de match" in w.match_plan_btn.toolTip().lower()
        assert w.match_plan_btn.text() == "PLAN DE MATCH", w.match_plan_btn.text()
        report = w.opponent_match_plan_report()
        assert report["available"] is True, report
        for key in ("opponent", "style_label", "formation", "pressing", "tempo",
                    "form", "recommended_preset", "recommended_title", "summary",
                    "advice", "summary_line", "plan", "level"):
            assert key in report, key
        assert report["recommended_preset"] in app.TACTICAL_PRESETS
        assert "Plan conseillé" in report["summary_line"]
        assert "Plan conseillé" in w.match_plan_btn.toolTip()
        print("2) page Tactiques : bouton PLAN DE MATCH, analyse adverse", report["summary_line"])

        # 2b) Dialogue : widgets, conseil applicable, sauvegarde et persistance.
        dlg = w._build_match_plan_dialog()
        assert dlg.windowTitle() == "Plan de match"
        assert dlg.plan_auto_check.isChecked() is False
        assert set(dlg.plan_scenario_combos) == {"reaction", "protect", "final_push"}
        assert [dlg.plan_scenario_combos[k].currentData() for k in ("reaction", "protect", "final_push")] == \
               ["pressing", "counter", "powerplay"]
        rec_key = report["recommended_preset"]
        dlg.plan_recommended_btn.click(); q.processEvents()
        assert w._current_tactics_preset_key() == rec_key, (w._current_tactics_preset_key(), rec_key)
        assert dlg.plan_start_combo.currentData() == rec_key
        assert "Plan conseillé appliqué" in " ".join(
            lbl.text() for lbl in dlg.findChildren(QLabel))
        dlg.plan_auto_check.setChecked(True)
        dlg.plan_scenario_combos["reaction"].setCurrentIndex(
            dlg.plan_scenario_combos["reaction"].findData("wings"))
        dlg.plan_scenario_combos["protect"].setCurrentIndex(
            dlg.plan_scenario_combos["protect"].findData("possession"))
        dlg.plan_scenario_combos["final_push"].setCurrentIndex(
            dlg.plan_scenario_combos["final_push"].findData("powerplay"))
        # Plan de départ différent du conseil : c'est celui choisi qui s'applique.
        dlg.plan_start_combo.setCurrentIndex(dlg.plan_start_combo.findData("possession"))
        saved = w._save_match_plan_from_dialog(dlg)
        assert saved == {"auto": True, "reaction": "wings", "protect": "possession",
                         "final_push": "powerplay"}, saved
        assert w.active_tactic_preset == "possession"
        assert w.formation.currentText().startswith("4-0")
        c = app.db(); meta = c.execute("SELECT value FROM meta WHERE key='match_plan_config'").fetchone(); c.close()
        assert meta and json.loads(meta["value"]) == saved
        assert w.get_match_plan_config() == saved
        assert "AUTO" in w.match_plan_btn.text() and "Menés au score → Attaquer les ailes" in w.match_plan_btn.toolTip()
        assert "PLAN DE MATCH ENREGISTRÉ" in w.tactic_feedback.text()
        dlg.deleteLater(); q.processEvents()

        # 2c) Wrapper open_match_plan_dialog : acceptation -> sauvegarde.
        app.QDialog.exec = lambda dlg2, *a, **k: (app.QDialog.Accepted if dlg2.windowTitle() == "Plan de match" else 0)
        assert w.open_match_plan_dialog() is True
        app.QDialog.exec = base_dialog_exec
        assert w.get_match_plan_config()["auto"] is True

        # 2d) Avant-match : le PLAN DE MATCH et son bouton sont visibles.
        captured = {"labels": [], "buttons": []}
        def capture_prematch(dlg3, *a, **k):
            if "Avant-match" in dlg3.windowTitle():
                captured["labels"] = [lbl.text() for lbl in dlg3.findChildren(QLabel)]
                captured["buttons"] = [b.text() for b in dlg3.findChildren(QPushButton)]
                return app.QDialog.Rejected
            return 0
        app.QDialog.exec = capture_prematch
        try:
            w.start_match()
        finally:
            app.QDialog.exec = base_dialog_exec
        assert any("PLAN DE MATCH" in t for t in captured["buttons"]), captured["buttons"]
        assert any("Plan conseillé" in t for t in captured["labels"]), captured["labels"][:8]
        print("3) dialogue : conseil 1 clic, auto + scénarios, persistance, avant-match informé")

        # 3) Exécution automatique en direct (une fois par scénario, sans écraser le coach).
        s = None
        assert w._launch_match_after_confirmation() is None
        q.processEvents(); w.timer.stop(); w._live_clock_timer.stop()
        s = w.match_state
        assert w._match_plan_runtime["config"]["auto"] is True
        w.simulate_event = lambda minute: None

        def set_score(ours, theirs):
            is_home = bool(s.get("is_home", True))
            if is_home:
                s["hg"], s["ag"] = int(ours), int(theirs)
            else:
                s["hg"], s["ag"] = int(theirs), int(ours)

        # Menés 0-1 à la 25e minute -> consigne "Attaquer les ailes" (règle reaction).
        set_score(0, 1)
        s["elapsed_seconds"] = 1480; s["minute"] = 24
        w.advance_minute(); q.processEvents()
        assert s["coach_instruction"] == "Attaquer les ailes", s["coach_instruction"]
        assert s["coach_instruction_remaining"] == 5 and s["coach_instruction_source"] == "plan"
        used = w._match_plan_runtime["used"]
        assert used and used[-1]["scenario"] == "reaction" and used[-1]["instruction"] == "wings"
        assert "PLAN AUTO" in w.coach_status_label.text() and "MENÉS AU SCORE" in w.coach_status_label.text().upper()
        assert "Plan de match (Menés au score)" in w.event_log.toPlainText()
        model = w.match_pitch.model
        assert model._team_pulse is not None and model._team_pulse[0] == "h"
        assert w.match_banner.action_label.text() == "CONSIGNE"
        # Pas de second déclenchement pendant la consigne en cours.
        assert w._evaluate_match_plan() is None
        w._restore_match_instruction(s, announce=False)
        assert s["coach_instruction_remaining"] == 0

        # En tête 1-0 à la 30e minute -> "Conserver le ballon" (règle protect).
        w._match_plan_runtime["triggered"] = set()
        set_score(1, 0)
        s["elapsed_seconds"] = 1780; s["minute"] = 29
        w.advance_minute(); q.processEvents()
        assert s["coach_instruction"] == "Conserver le ballon", s["coach_instruction"]
        assert w._match_plan_runtime["used"][-1]["scenario"] == "protect"
        w._restore_match_instruction(s, announce=False)

        # Fin de match serrée (34e, 1-1) -> "Gardien volant" (règle final_push).
        w._match_plan_runtime["triggered"] = set()
        set_score(1, 1)
        s["elapsed_seconds"] = 2020; s["minute"] = 33
        w.advance_minute(); q.processEvents()
        assert s["coach_instruction"] == "Gardien volant", s["coach_instruction"]
        assert w._match_plan_runtime["used"][-1]["scenario"] == "final_push"
        w._restore_match_instruction(s, announce=False)
        n_used = len(w._match_plan_runtime["used"])
        s["elapsed_seconds"] = 2100
        assert w._evaluate_match_plan() is None and len(w._match_plan_runtime["used"]) == n_used

        # Une consigne manuelle en cours n'est jamais écrasée.
        w._match_plan_runtime["triggered"] = set()
        s["coach_instruction_remaining"] = 3
        assert w._evaluate_match_plan() is None
        s["coach_instruction_remaining"] = 0

        # Le rapport de match mentionne les ajustements automatiques déclenchés.
        report_data = w.build_match_report(s)
        assert report_data.get("match_plan"), report_data.get("match_plan")
        report_text = w.match_report_text(report_data)
        assert "AJUSTEMENTS AUTO :" in report_text and "Gardien volant" in report_text
        print("4) plan en direct : menés / en tête / fin serrée déclenchés une fois, rapport à jour")

        # Auto désactivé : aucun déclenchement.
        w.save_match_plan_config({"auto": False, "reaction": "pressing",
                                  "protect": "counter", "final_push": "powerplay"})
        w._match_plan_runtime = {"config": w.get_match_plan_config(),
                                 "triggered": set(), "active": None, "used": []}
        set_score(0, 2); s["elapsed_seconds"] = 1600
        assert w._evaluate_match_plan() is None

        w.timer.stop(); w._live_clock_timer.stop()
        if getattr(w, "_goal_slow_timer", None):
            w._goal_slow_timer.stop()
        w.finish_match_now(); q.processEvents()
        w.close(); q.processEvents()
        w = None
        assert not os.path.exists(app.ERROR_LOG) or os.path.getsize(app.ERROR_LOG) == 0
    finally:
        app.QDialog.exec = old_exec
        if w is not None:
            try:
                w.timer.stop()
                w.close()
            except Exception:
                pass
finally:
    shutil.rmtree(TMP, ignore_errors=True)

print("RESULT: ALL OK")
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
