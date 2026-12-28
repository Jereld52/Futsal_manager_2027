# -*- coding: utf-8 -*-
"""Chantier 6 — Académie & formation : parcours des jeunes, promotions
narratives, projections lisibles et enveloppe de maintien des promus."""
import json
import os
import random
import shutil
import sys
import tempfile
from datetime import timedelta
from unittest import mock

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["FM2027_NO_AUDIO"] = "1"
sys.path.insert(0, r"C:\FM2027V2")
import app
import academy_plus
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

q = QApplication.instance() or QApplication([])
try:
    ACTIVE_SAVE_SNAPSHOT = open(r"C:\FM2027V2\data\active_save.txt", "rb").read()
except OSError:
    ACTIVE_SAVE_SNAPSHOT = None
TMP = tempfile.mkdtemp(prefix="fm_acadpath_")
os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
DB = os.path.join(TMP, "saves", "p.db")
app.SAVE_DIR = os.path.join(TMP, "saves")
app.DEFAULT_DB_PATH = DB
app.DB_PATH = DB
app.DATA_DIR = TMP
app.BASE_DIR = TMP
app.ERROR_LOG = os.path.join(TMP, "error.log")
app.OPTIONS_FILE = os.path.join(TMP, "game_options.json")
app.ROSTER_COLS_FILE = os.path.join(TMP, "roster_columns.json")
app.active_save_path = lambda: DB
app.set_active_save_path = lambda p: None
app.init_db(fresh_universe=True, selected_division=6,
            identity={"name": "Academy Path FC", "arena_name": "Halle",
                      "color1": "#2f6fed", "color2": "#14171f", "division": 6})
q.setStyleSheet(app.style_for_theme("Nuit violette"))
_msgs = []
app.MainWindow.show_game_message = lambda self, *a, **k: (_msgs.append((a, k)) or True)
w = app.MainWindow()
w.setAttribute(Qt.WA_DontShowOnScreen, True)
w.resize(1520, 940)
w.show()
q.processEvents()
w.app_stack.setCurrentWidget(w.game_shell)
q.processEvents()

ATTRS = ("technique", "passing", "finishing", "defense", "goalkeeper", "stamina",
         "dribble", "speed", "positioning")


def add_player(first, last, age, position, potential, base=35, club=1):
    c = app.db()
    shirt = int(c.execute("SELECT COALESCE(MAX(shirt_number),0) v FROM player WHERE club_id=?",
                          (int(club),)).fetchone()["v"] or 0) + 1
    vals = {k: base for k in ATTRS}
    if position == "Gardien":
        vals["goalkeeper"] = min(60, max(base, 50))
    c.execute("""INSERT INTO player(club_id,first_name,last_name,age,position,technique,passing,finishing,
                 defense,goalkeeper,stamina,condition,morale,nationality,salary,contract_years,
                 market_value,is_free_agent,shirt_number,dribble,speed,positioning,potential_fixed)
                 VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0,?,?,?,?,?)""",
              (int(club), first, last, int(age), position, vals["technique"], vals["passing"],
               vals["finishing"], vals["defense"], vals["goalkeeper"], vals["stamina"],
               100, 72, "Française", max(800, int(base) * 30), 3, 20000, shirt,
               vals["dribble"], vals["speed"], vals["positioning"], int(potential)))
    c.commit()
    pid = int(c.execute("SELECT id FROM player ORDER BY id DESC LIMIT 1").fetchone()["id"])
    c.close()
    return pid


def reset_progress(pid, base):
    c = app.db()
    for k in ATTRS:
        c.execute(f"UPDATE player SET {k}=? WHERE id=?", (base, int(pid)))
    try:
        c.execute("DELETE FROM player_dev_progress WHERE player_id=?", (int(pid),))
    except Exception:
        pass
    c.execute("DELETE FROM player_training_log WHERE player_id=?", (int(pid),))
    c.commit()
    c.close()


def progress_metric(pid, base):
    c = app.db()
    row = c.execute("SELECT * FROM player WHERE id=?", (int(pid),)).fetchone()
    prog = c.execute("SELECT points FROM player_dev_progress WHERE player_id=?", (int(pid),)).fetchone()
    c.close()
    gained = sum(int(row[k] or 0) - int(base) for k in ATTRS)
    return gained + (float(prog["points"] or 0.0) if prog else 0.0)


try:
    c = app.db()
    c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('academy_unlocked','1')")
    c.execute("UPDATE facility SET youth_level=4, medical_level=2 WHERE id=1")
    c.execute("UPDATE club SET budget=5000000 WHERE id=1")
    c.commit()
    c.close()

    # ------------------------------------------------------------ 1) parcours jeune : plan, tuteur, fiche
    youth_id = add_player("Jeune", "Parcours", 16, "Ailier", 16, base=35)
    mentor_id = add_player("Grand", "Frère", 28, "Ailier", 15, base=60)
    other_young = add_player("Autre", "Jeune", 17, "Pivot", 14, base=32)
    c = app.db()
    app.record_player_history(c, youth_id, 1, "formation", "Formation — Ailier, précoce, promotion 1")
    c.commit()
    prof0 = app.academy_youth_pathway_profile(c, youth_id)
    assert prof0 and prof0["plan_key"] == "equilibre" and prof0["tutor_valid"] is False
    assert prof0["stage"] == "DÉCOUVERTE" and prof0["growth_bonus"] == 0.0
    assert app.MainWindow.save_youth_pathway(w, youth_id, mentor_id, "technique") is True
    prof1 = app.academy_youth_pathway_profile(c, youth_id)
    assert prof1["plan_key"] == "technique" and prof1["tutor_id"] == mentor_id
    assert prof1["tutor_valid"] is True and "Frère" in prof1["tutor_name"]
    assert abs(prof1["growth_bonus"] - (0.03 + 0.04)) < 1e-9, prof1
    # Un jeune ne peut pas être tuteur d'un autre jeune.
    assert app.MainWindow.save_youth_pathway(w, youth_id, other_young, "technique") is True
    prof2 = app.academy_youth_pathway_profile(c, youth_id)
    assert prof2["tutor_valid"] is False and prof2["tutor_id"] == 0
    c.close()
    assert w.save_youth_pathway(youth_id, mentor_id, "technique") is True
    assert w.save_youth_pathway(youth_id, mentor_id, "inconnu") is True
    c = app.db()
    assert app.academy_youth_pathway_profile(c, youth_id)["plan_key"] == "equilibre"
    c.close()
    assert w.save_youth_pathway(youth_id, mentor_id, "technique") is True

    dlg = w._build_youth_pathway_dialog(youth_id)
    assert dlg is not None and dlg.windowTitle().startswith("Parcours du jeune")
    assert dlg.youth_tutor_combo.currentData() == mentor_id, dlg.youth_tutor_combo.currentData()
    assert dlg.youth_plan_combo.currentData() == "technique"
    assert "+3" in dlg.youth_plan_hint.text(), dlg.youth_plan_hint.text()
    assert "DÉCOUVERTE" in dlg.youth_stage_label.text()
    assert dlg.youth_loan_btn.isEnabled(), dlg.youth_loan_status.text()
    assert "Éligible" in dlg.youth_loan_status.text()
    captured = []
    orig_loan = w.open_loan_out_dialog
    w.open_loan_out_dialog = lambda pid: (captured.append(int(pid)) or True)
    try:
        dlg.youth_loan_btn.click()
        q.processEvents()
    finally:
        w.open_loan_out_dialog = orig_loan
    assert captured == [youth_id], captured
    dlg.deleteLater()
    q.processEvents()
    print("1) parcours jeune : plan, tuteur validé, fiche dédiée et prêt formateur accessible")

    # ------------------------------------------------------------ 2) effet réel sur le développement
    c = app.db()
    c.execute("DELETE FROM meta WHERE key IN (?,?)", (f"youth_plan_{youth_id}", f"youth_tutor_{youth_id}"))
    c.commit(); c.close()
    reset_progress(youth_id, 35)
    c = app.db()
    with mock.patch.object(app.random, "uniform", return_value=1.0):
        w.process_player_development(c, "2026-08-03")
    c.commit(); c.close()
    base_metric = progress_metric(youth_id, 35)
    reset_progress(youth_id, 35)
    assert w.save_youth_pathway(youth_id, mentor_id, "technique")
    c = app.db()
    with mock.patch.object(app.random, "uniform", return_value=1.0):
        w.process_player_development(c, "2026-08-03")
    c.commit(); c.close()
    bonus_metric = progress_metric(youth_id, 35)
    assert bonus_metric > base_metric + 0.04, (base_metric, bonus_metric)
    print("2) développement : plan technique + tuteur accélèrent réellement la progression",
          round(base_metric, 3), "→", round(bonus_metric, 3))

    # ------------------------------------------------------------ 3) promotions narratives + comparaison attentes
    c = app.db()
    max_before = int(c.execute("SELECT COALESCE(MAX(id),0) m FROM player").fetchone()["m"])
    c.close()
    random.seed(20261228)
    c = app.db()
    w.process_academy_intake(c, 2)
    c.commit()
    new_rows = c.execute("SELECT * FROM player WHERE id>? ORDER BY id", (max_before,)).fetchall()
    report_row = c.execute("SELECT value FROM meta WHERE key='academy_promo_report_2'").fetchone()
    news_row = c.execute("SELECT body FROM news WHERE title='Centre de formation' ORDER BY id DESC LIMIT 1").fetchone()
    narratives = app.academy_promotion_narratives(c, limit=4)
    report = json.loads(report_row["value"]) if report_row else {}
    c.close()
    assert 1 <= len(new_rows) <= 5, len(new_rows)
    assert report_row is not None and len(report.get("players") or []) == len(new_rows), report
    assert report.get("mood") in ("Année faste", "Année creuse", "Génération équilibrée"), report
    assert 0.0 <= float(report.get("expected_talent") or 0) <= 1.0
    assert news_row and "Promotion 2" in news_row["body"] and "15-16 ans" in news_row["body"]
    assert "contrat 8 ans" in news_row["body"] and "attendu" in news_row["body"] and "observé" in news_row["body"]
    n2 = next((n for n in narratives if n["season"] == 2), None)
    assert n2 is not None, narratives
    pots = [int(p["potential"]) for p in report["players"]]
    assert n2["actual_talents"] == sum(1 for x in pots if x >= 17), (n2, pots)
    assert n2["count"] == len(new_rows)
    assert "Promotion 2" in n2["narrative"] and "attendu" in n2["narrative"]
    assert n2["status"] in ("Pépite confirmée", "Réussite", "En formation", "Départ / échec", "Promotion dispersée")
    assert academy_plus.promotion_status([{"age": 21}], 0, 17.0, 18)[0] == "Pépite confirmée"
    assert academy_plus.promotion_status([], 0, 0, 0)[0] == "Promotion dispersée"
    assert academy_plus.promotion_status([{"age": 16}], 1, 8.0, 15)[0] == "En formation"
    w.show_page(13)
    q.processEvents()
    w._refresh_academy_page()
    q.processEvents()
    assert not w.academy_promo_panel.isHidden(), "panneau promotions caché malgré un rapport narratif"
    promo_txt = w.academy_promo_narrative.text()
    assert "Promotion 2" in promo_txt and "attendu" in promo_txt and "encore au club" in promo_txt, promo_txt
    print("3) promotions : narration (année faste/creuse), attentes vs observé et statut affichés")

    # ------------------------------------------------------------ 4) projections et effets par niveau
    c = app.db()
    table = app.academy_projection_table(c)
    c.close()
    assert len(table) == 8 and table[0]["level"] == 1 and table[-1]["level"] == 8
    notes = [r["note"] for r in table]
    talents = [r["talent_pct"] for r in table]
    assert notes == sorted(notes) and notes[-1] >= notes[0] + 20, notes
    assert talents == sorted(talents), talents
    assert table[-1]["academy_factor"] > table[0]["academy_factor"]
    assert table[-1]["u18_factor"] >= table[0]["u18_factor"]
    w.show_page(13); q.processEvents(); w._refresh_academy_page(); q.processEvents()
    proj_txt = w.academy_projection_label.text()
    assert "PROJECTION" in proj_txt and "niveau" in proj_txt and "17+" in proj_txt and "plafond" in proj_txt, proj_txt
    bonus_txt = w.academy_dev_bonus_label.text()
    assert "progression des jeunes" in bonus_txt and "détection" in bonus_txt, bonus_txt
    c = app.db()
    c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('academy_dev_school','1')")
    c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('academy_dev_edu_mental','1')")
    c.commit(); c.close()
    w._refresh_academy_page(); q.processEvents()
    bonus_txt2 = w.academy_dev_bonus_label.text()
    assert "École de football niv. 1/3" in bonus_txt2 and "Éducateur mental niv. 1/3" in bonus_txt2, bonus_txt2
    print("4) centre : projection 1→8 niveaux, effet par niveau et bonus de projets lisibles")

    # ------------------------------------------------------------ 5) enveloppe de maintien des promus
    assert all(app.PROMOTION_STABILITY_AIDE[d] > 0 for d in (2, 3, 4, 5, 6))
    assert app.PROMOTION_STABILITY_AIDE[6] < app.PROMOTION_STABILITY_AIDE[5] < app.PROMOTION_STABILITY_AIDE[4]
    c = app.db()
    c.execute("UPDATE club SET budget=100000 WHERE id=1")
    ai = c.execute("SELECT id,budget FROM club WHERE id<>1 ORDER BY id LIMIT 1").fetchone()
    ai_id, ai_budget = int(ai["id"]), int(ai["budget"] or 0)
    c.commit()
    aid = w.award_promotion_stability(c, 1, 6, 5, 2)
    c.commit()
    our_budget = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"])
    tx = c.execute("SELECT label,amount FROM finance_tx WHERE club_id=1 ORDER BY id DESC LIMIT 1").fetchone()
    meta = c.execute("SELECT value FROM meta WHERE key='promotion_stability_1'").fetchone()
    news = c.execute("SELECT body FROM news WHERE title='Fin de saison' ORDER BY id DESC LIMIT 1").fetchone()
    ai_aid = w.award_promotion_stability(c, ai_id, 5, 4, 2)
    c.commit()
    ai_after = int(c.execute("SELECT budget FROM club WHERE id=?", (ai_id,)).fetchone()["budget"])
    c.close()
    assert aid == app.PROMOTION_STABILITY_AIDE[6] == 110000, aid
    assert our_budget == 100000 + aid, our_budget
    assert tx and "Enveloppe de maintien" in tx["label"] and int(tx["amount"]) == aid, dict(tx) if tx else None
    assert meta and meta["value"] == "2"
    assert news and "Enveloppe de maintien" in news["body"]
    assert ai_aid == app.PROMOTION_STABILITY_AIDE[5] and ai_after == ai_budget + ai_aid
    print("5) équilibre : enveloppe de maintien versée aux promus (club 1 et IA), budget et journal tracés")

    # ------------------------------------------------------------ 6) mini-simulation ciblée de progression
    c = app.db()
    start_level = app.player_level_from_row(c.execute("SELECT * FROM player WHERE id=?", (youth_id,)).fetchone())
    pot_y = int(c.execute("SELECT potential_fixed FROM player WHERE id=?", (youth_id,)).fetchone()["potential_fixed"] or 15)
    c.close()
    random.seed(77)
    day0 = app.parse_iso("2026-08-03")
    for wk in range(18):
        c = app.db()
        w.process_player_development(c, (day0 + timedelta(days=7 * wk)).isoformat())
        c.commit(); c.close()
    c = app.db()
    yrow = c.execute("SELECT * FROM player WHERE id=?", (youth_id,)).fetchone()
    end_level = app.player_level_from_row(yrow)
    cap = pot_y * 5
    over = [k for k in ATTRS if int(yrow[k] or 0) > cap]
    c.close()
    assert end_level > start_level, (start_level, end_level)
    assert end_level <= pot_y + 0.01, (end_level, pot_y)
    assert not over, over
    print("6) mini-simulation : jeune encadré progresse sur 18 semaines sans dépasser son plafond")

    w.close(); q.processEvents()
    assert not os.path.exists(app.ERROR_LOG) or os.path.getsize(app.ERROR_LOG) == 0
    assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
    try:
        now_active = open(r"C:\FM2027V2\data\active_save.txt", "rb").read()
    except OSError:
        now_active = None
    assert now_active == ACTIVE_SAVE_SNAPSHOT, "data/active_save.txt modifié"
    print("RESULT: ALL OK")
finally:
    shutil.rmtree(TMP, ignore_errors=True)
