# -*- coding: utf-8 -*-
"""Chantier 7 — Staff & entraînement : semaines types, charge par joueur,
alertes blessure/fatigue, fiches de rôle et compte-rendu des délégations."""
import json
import os
import shutil
import sys
import tempfile
from datetime import timedelta

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["FM2027_NO_AUDIO"] = "1"
sys.path.insert(0, r"C:\FM2027V2")
import app
import staff_plus
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel

q = QApplication.instance() or QApplication([])
try:
    ACTIVE_SAVE_SNAPSHOT = open(r"C:\FM2027V2\data\active_save.txt", "rb").read()
except OSError:
    ACTIVE_SAVE_SNAPSHOT = None
TMP = tempfile.mkdtemp(prefix="fm_stafftrain_")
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
app.init_db(fresh_universe=True, selected_division=3,
            identity={"name": "Staff Training FC", "arena_name": "Halle",
                      "color1": "#2f6fed", "color2": "#14171f", "division": 3})
q.setStyleSheet(app.style_for_theme("Nuit violette"))
_msgs = []
app.MainWindow.show_game_message = lambda self, *a, **k: (_msgs.append((a, k)) or True)
w = app.MainWindow()
w.setAttribute(Qt.WA_DontShowOnScreen, True)
w.resize(1600, 950)
w.show()
q.processEvents()
w.app_stack.setCurrentWidget(w.game_shell)
w.game_options["match_view_mode"] = "2d"
if hasattr(w, "apply_match_view_mode"):
    w.apply_match_view_mode()
q.processEvents()

try:
    c = app.db()
    c.execute("UPDATE club SET budget=3000000 WHERE id=1")
    c.commit()
    players = c.execute("SELECT id,first_name,last_name,age,condition,injury_days FROM player "
                        "WHERE club_id=1 AND COALESCE(is_free_agent,0)=0 ORDER BY id LIMIT 3").fetchall()
    pids = [int(r["id"]) for r in players]
    today = app.parse_iso(w._career_day())
    monday = today + timedelta(days=(7 - today.weekday()) % 7)
    monday_iso = monday.isoformat()
    future_monday = monday + timedelta(days=14)
    future_iso = future_monday.isoformat()
    c.close()
    assert len(pids) >= 3

    # ------------------------------------------------------------ 1) semaines types (module + UI)
    assert staff_plus.validate_template_name("ab")[0] is None
    ok_name, err = staff_plus.validate_template_name("  Bloc   technique  ")
    assert ok_name == "Bloc technique" and err is None
    duplicate, err = staff_plus.validate_template_name("bloc technique", ["Bloc technique"])
    assert duplicate is None and "déjà" in err
    cleaned = staff_plus.clean_pattern([
        ("Physique", "Normale"), ("Technique", "Élevée"), ("Repos", "Élevée"),
        ("Récupération", "Normale"), ("Finition", "Normale"), ("Défense", "Faible"),
        ("Inconnu", "Normale"),
    ])
    assert cleaned[2] == ["Repos", "Faible"] and cleaned[3] == ["Récupération", "Faible"]
    assert cleaned[6] == ["", "Faible"]
    summary = staff_plus.template_summary(cleaned)
    assert summary["sessions"] == 5 and 0 < summary["load20"] <= 20, summary
    upserted, created = staff_plus.upsert_template([], "Test", cleaned)
    assert created is True and len(upserted) == 1
    upserted, replaced = staff_plus.upsert_template(upserted, "test", cleaned)
    assert replaced is False and len(upserted) == 1
    parsed = staff_plus.parse_templates(staff_plus.dump_templates(upserted))
    assert parsed[0]["name"] == "test" and len(parsed[0]["pattern"]) == 7
    removed_list, removed = staff_plus.delete_template(parsed, "TEST")
    assert removed is True and removed_list == []

    w.show_page(4)
    q.processEvents()
    assert hasattr(w, "training_templates_btn") and w.training_templates_btn.toolTip()
    assert hasattr(w, "training_indiv_alert")
    dlg0 = w._build_training_templates_dialog()
    assert dlg0.template_combo.count() == 0
    assert not dlg0.apply_btn.isEnabled() and not dlg0.delete_btn.isEnabled()
    dlg0.deleteLater()
    q.processEvents()

    pattern = [("Physique", "Normale"), ("Technique", "Élevée"), ("Repos", "Faible"),
               ("Récupération", "Faible"), ("Finition", "Normale"), ("Défense", "Faible"),
               ("Technique", "Normale")]
    w.training_selected_date = monday_iso
    w.training_pending = {(monday + timedelta(days=i)).isoformat(): pattern[i] for i in range(7)}
    assert w.save_training_week_template("Bloc technique") is True
    c = app.db()
    raw = c.execute("SELECT value FROM meta WHERE key='training_week_templates'").fetchone()["value"]
    c.close()
    stored = staff_plus.parse_templates(raw)
    assert len(stored) == 1 and stored[0]["name"] == "Bloc technique"
    assert stored[0]["pattern"][1] == ["Technique", "Élevée"]
    _msgs.clear()
    assert w.save_training_week_template("bloc technique") is False
    assert any("déjà" in str(m[0]).lower() for m in _msgs), _msgs

    # Application du modèle à une semaine future : 7 jours programmés et enregistrés.
    c = app.db()
    c.execute("DELETE FROM training_session WHERE planned_date BETWEEN ? AND ?",
              (future_iso, (future_monday + timedelta(days=6)).isoformat()))
    c.commit(); c.close()
    w.training_selected_date = future_iso
    w.refresh_training_calendar()
    applied = w.apply_training_week_template("Bloc technique")
    assert applied == 7, applied
    assert not w.training_pending
    c = app.db()
    rows = c.execute("SELECT planned_date,activity_key,intensity FROM training_session "
                     "WHERE completed=0 AND planned_date BETWEEN ? AND ? ORDER BY planned_date",
                     (future_iso, (future_monday + timedelta(days=6)).isoformat())).fetchall()
    c.close()
    assert len(rows) == 7, len(rows)
    assert rows[0]["activity_key"] == "Physique" and rows[1]["intensity"] == "Élevée"
    assert rows[2]["activity_key"] == "Repos"
    # Un jour déjà terminé n'est pas écrasé.
    c = app.db()
    done_day = (future_monday + timedelta(days=1)).isoformat()
    c.execute("UPDATE training_session SET completed=1 WHERE planned_date=?", (done_day,))
    c.commit(); c.close()
    w.training_selected_date = future_iso
    applied2 = w.apply_training_week_template("Bloc technique")
    assert applied2 == 6, applied2
    assert w.apply_training_week_template("Modèle inexistant") == 0
    dlg = w._build_training_templates_dialog()
    assert dlg.template_combo.count() == 1 and dlg.apply_btn.isEnabled()
    assert "séance(s)" in dlg.template_summary.text() and "charge" in dlg.template_summary.text()
    dlg.deleteLater(); q.processEvents()
    assert w.delete_training_week_template("Bloc technique") is True
    assert w.list_training_week_templates() == []
    print("1) semaines types : validation, sauvegarde, application 7 jours (jour terminé préservé), suppression")

    # ------------------------------------------------------------ 2) charge par joueur + alertes
    assert staff_plus.player_load_index(15, 16, 95) > staff_plus.player_load_index(15, 24, 95)
    assert staff_plus.player_load_index(15, 24, 50) > staff_plus.player_load_index(15, 24, 95)
    assert staff_plus.player_load_index(15, 24, 95, injury_days=2) == 0
    assert staff_plus.player_load_alert(0, 24, 95, injury_days=2)[0] == "BLESSÉ"
    assert staff_plus.player_load_alert(10, 24, 40)[0] == "FATIGUE"
    assert staff_plus.player_load_alert(18, 24, 60)[0] == "SURCHARGE"
    assert staff_plus.player_load_alert(10, 24, 95)[0] == "OK"
    fake = [
        {"id": 1, "first_name": "A", "last_name": "Blesse", "age": 25, "condition": 90, "injury_days": 4},
        {"id": 2, "first_name": "B", "last_name": "Fatigue", "age": 28, "condition": 40, "injury_days": 0},
        {"id": 3, "first_name": "C", "last_name": "Ok", "age": 24, "condition": 95, "injury_days": 0},
    ]
    loads = staff_plus.team_player_loads(fake, 15)
    assert loads[0]["status"] == "BLESSÉ" and loads[0]["alert"] is True
    assert loads[1]["status"] == "FATIGUE"
    assert loads[-1]["status"] == "OK" and loads[-1]["alert"] is False
    assert staff_plus.alerts_summary(loads)["count"] == 2

    c = app.db()
    c.execute("UPDATE player SET condition=40, injury_days=0 WHERE id=?", (pids[0],))
    c.execute("UPDATE player SET condition=90, injury_days=5 WHERE id=?", (pids[1],))
    c.execute("UPDATE player SET condition=96, injury_days=0 WHERE id=?", (pids[2],))
    c.commit(); c.close()
    w.training_selected_date = future_iso
    w.training_pending = {(future_monday + timedelta(days=i)).isoformat(): ("Physique", "Élevée") for i in range(7)}
    info = w.training_alerts_info()
    assert info["load20"] >= 17, info["load20"]
    assert info["count"] >= 2, info
    statuses = {r["id"]: r["status"] for r in info["loads"]}
    assert statuses[pids[0]] == "FATIGUE" and statuses[pids[1]] == "BLESSÉ", statuses
    assert "alerte" in info["text"].lower()
    w.show_page(4); q.processEvents()
    w.training_tabs.setCurrentIndex(1)
    q.processEvents()
    assert w.training_indiv_alert.text() == f"ALERTES : {info['count']}", w.training_indiv_alert.text()
    assert "#e0838f" in w.training_indiv_alert.styleSheet()
    card_labels = [lbl.text() for card in w.training_indiv_cards for lbl in card.findChildren(QLabel)]
    assert "CHARGE" in card_labels and "BLESSÉ" in card_labels and "FATIGUE" in card_labels
    assert any(t.endswith("/20") and t != "0/20" for t in card_labels)
    w.training_tabs.setCurrentIndex(0); q.processEvents()
    w.refresh_training_schedule()
    q.processEvents()
    fb = w.training_feedback.text()
    assert "Alertes entraînement" in fb and "blessé" in fb.lower(), fb
    assert "#e0838f" in w.training_feedback.styleSheet()
    print("2) charge par joueur : indice âge/forme, alertes blessé/fatigue, cartes et bandeau à jour")

    # ------------------------------------------------------------ 3) fiches de rôle + formation continue
    w.show_page(10); q.processEvents()
    assert w.staff_role_combo.count() == 8, w.staff_role_combo.count()
    assert w.staff_role_missions.text().startswith("Missions :")
    for idx in range(w.staff_role_combo.count()):
        w.staff_role_combo.setCurrentIndex(idx); q.processEvents()
        key = w.staff_role_combo.currentData()
        assert w.staff_role_title.text().startswith(app.MainWindow.STAFF_TITLES[key]), w.staff_role_title.text()
        assert "Missions :" in w.staff_role_missions.text() and len(w.staff_role_missions.text()) > 40
        assert "Effets chiffrés" in w.staff_role_effect.text() and "€/mois" in w.staff_role_effect.text()
        assert "Embauche" in w.staff_role_training.text() or "Formation continue" in w.staff_role_training.text()
    c = app.db()
    c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('preparateur_physique_hired','1')")
    c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('preparateur_physique_hired_level','1')")
    c.commit(); c.close()
    w._staff_refresh(); q.processEvents()
    idx = w.staff_role_combo.findData("preparateur_physique_hired")
    assert idx >= 0
    w.staff_role_combo.setCurrentIndex(idx); q.processEvents()
    assert "EN POSTE" in w.staff_role_title.text(), w.staff_role_title.text()
    assert "+10 %" in w.staff_role_effect.text() and "+20 %" in w.staff_role_effect.text(), w.staff_role_effect.text()
    assert "Formation continue" in w.staff_role_training.text() and "€" in w.staff_role_training.text()
    assert w.train_staff("preparateur_physique_hired", "Préparateur physique") is True
    c = app.db()
    due = c.execute("SELECT value FROM meta WHERE key='staff_training_due'").fetchone()["value"]
    c.commit(); c.close()
    c = app.db()
    w.process_staff_training(c, due)
    c.commit()
    lvl = c.execute("SELECT value FROM meta WHERE key='preparateur_physique_hired_level'").fetchone()["value"]
    done = c.execute("SELECT value FROM meta WHERE key='staff_formations_done_preparateur_physique_hired'").fetchone()["value"]
    news = c.execute("SELECT body FROM news WHERE title='Formation terminée' ORDER BY id DESC LIMIT 1").fetchone()
    c.close()
    assert int(lvl) == 2 and int(done) == 1, (lvl, done)
    assert news and "niveau 2/5" in news["body"]
    w._staff_refresh(); q.processEvents()
    w.staff_role_combo.setCurrentIndex(idx); q.processEvents()
    w._refresh_staff_role_sheet(); q.processEvents()
    assert "+20 %" in w.staff_role_effect.text(), w.staff_role_effect.text()
    assert "niveau 3 : +30 %" in w.staff_role_effect.text(), w.staff_role_effect.text()
    assert "1 formation(s) suivie(s)" in w.staff_role_training.text(), w.staff_role_training.text()
    print("3) staff : fiches de rôle (8), effets chiffrés actuel/suivant, formation continue suivie et niveau +1")

    # ------------------------------------------------------------ 4) compte-rendu hebdomadaire des délégations
    c = app.db()
    for key in ("adjoint_hired", "comptable_hired", "scout_staff_hired"):
        c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES(?, '1')", (key,))
    c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('scout_level','1')")
    c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('delegate_training','1')")
    c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('delegate_ticketing','1')")
    c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('delegate_scouting','1')")
    c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('delegate_prematch_talk','1')")
    c.execute("DELETE FROM training_session WHERE completed=0")
    c.execute("UPDATE facility SET ticket_price=7 WHERE id=1")
    c.execute("DELETE FROM shortlist")
    season = int(c.execute("SELECT season FROM club WHERE id=1").fetchone()["season"] or 1)
    opp = int(c.execute("SELECT id FROM club WHERE id<>1 ORDER BY id LIMIT 1").fetchone()["id"])
    c.execute("INSERT INTO fixture(season,matchday,fixture_date,home_club_id,away_club_id,fixture_type,played) "
              "VALUES(?,?,?,1,?,'championship',0)", (season, 77, (monday + timedelta(days=3)).isoformat(), opp))
    target = c.execute("SELECT id FROM player WHERE club_id<>1 AND COALESCE(retired,0)=0 ORDER BY id LIMIT 1").fetchone()
    c.execute("UPDATE player SET transfer_listed=1, market_value=50000 WHERE id=?", (int(target["id"]),))
    c.commit()
    monday_date = monday
    # S'assure que la date de carrière ne bloque pas les séances futures du lundi choisi.
    c.execute("UPDATE career SET \"current_date\"=? WHERE id=1", (monday_date.isoformat(),))
    c.commit()
    assert w.auto_delegate_training(c, monday_date.isoformat()) >= 7
    w.auto_delegate_ticket_price(c, monday_date.isoformat())
    assert w.auto_delegate_scouting(c, monday_date.isoformat()) is True
    c.commit()
    assert w.build_delegation_report(c, monday_date.isoformat())["lines"]
    assert w.process_delegation_weekly_report(c, monday_date.isoformat()) is True
    c.commit()
    last = c.execute("SELECT value FROM meta WHERE key='delegation_report_last'").fetchone()
    week_mark = c.execute("SELECT value FROM meta WHERE key='delegation_report_week'").fetchone()
    msg = c.execute("SELECT kind,title,body FROM manager_message WHERE title='Compte-rendu du staff' ORDER BY id DESC LIMIT 1").fetchone()
    c.close()
    report = json.loads(last["value"])
    joined = " • ".join(report["lines"])
    assert "Adjoint" in joined and "Entraînement" in joined and "Billetterie" in joined and "Veille du marché" in joined, joined
    assert week_mark and week_mark["value"].endswith("W%02d" % monday_date.isocalendar()[1])
    assert msg and msg["kind"] == "club_news" and "Semaine du" in msg["body"] and "Entraînement" in msg["body"], dict(msg) if msg else None
    c = app.db()
    assert w.process_delegation_weekly_report(c, monday_date.isoformat()) is False
    assert w.process_delegation_weekly_report(c, (monday_date + timedelta(days=1)).isoformat()) is False
    c.close()
    w.show_page(10); q.processEvents()
    w.staff_tabs.setCurrentIndex(1); q.processEvents()
    assert "Semaine du" in w.delegation_report_label.text() and "Entraînement" in w.delegation_report_label.text(), w.delegation_report_label.text()
    c = app.db()
    for key in ("delegate_training", "delegate_ticketing", "delegate_scouting", "delegate_prematch_talk"):
        c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES(?, '0')", (key,))
    c.commit()
    assert w.build_delegation_report(c, (monday_date + timedelta(days=7)).isoformat()) is None
    c.close()
    print("4) délégations : compte-rendu du lundi (adjoint, entraînement, billetterie, veille), sans doublon")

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
