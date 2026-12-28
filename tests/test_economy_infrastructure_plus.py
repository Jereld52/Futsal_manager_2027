# -*- coding: utf-8 -*-
"""Chantier 8 — Économie & infrastructures : tableau de bord mensuel,
budget prévisionnel, alertes, leviers d'exploitation et plan de chantiers."""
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
import economy_plus
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel

q = QApplication.instance() or QApplication([])
try:
    ACTIVE_SAVE_SNAPSHOT = open(r"C:\FM2027V2\data\active_save.txt", "rb").read()
except OSError:
    ACTIVE_SAVE_SNAPSHOT = None
TMP = tempfile.mkdtemp(prefix="fm_econinfra_")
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
            identity={"name": "Economy Infra FC", "arena_name": "Halle",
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
    # ------------------------------------------------------------ 1) module pur
    rows = [
        {"created_at": "2026-09-05", "amount": 12000, "category": "Billetterie"},
        {"created_at": "2026-09-10", "amount": -4000, "category": "Salaire"},
        {"created_at": "2026-10-01", "amount": 5000, "category": "Sponsoring"},
        {"created_at": "2026-10-03", "amount": -7000, "category": "Infrastructure"},
        {"created_at": "2026-11-02", "amount": 3000, "category": "Abonnements"},
    ]
    months = economy_plus.monthly_breakdown(rows, limit=2)
    assert [m["month"] for m in months] == ["2026-10", "2026-11"], months
    assert months[0]["income"] == 5000 and months[0]["expense"] == 7000 and months[0]["net"] == -2000
    assert months[1]["net"] == 3000 and months[1]["categories"]["Abonnements"] == 3000
    assert economy_plus.month_label("2026-10") == "oct. 2026"
    assert economy_plus.months_to_season_end("2026-07-01") == 11
    assert economy_plus.months_to_season_end("2026-06-15") == 0
    forecast = economy_plus.budget_forecast(100000, -5000, 6)
    assert forecast["end_budget"] == 70000 and forecast["delta"] == -30000, forecast
    assert economy_plus.budget_forecast(100000, -5000, -3)["months_left"] == 0
    healthy = {"income": 50000, "expense": 40000, "net": 10000, "payroll": 15000,
               "staff": 4000, "runway": 99}
    assert economy_plus.finance_alerts(healthy, 200000, 6) == []
    neg = economy_plus.finance_alerts(dict(healthy, net=-20000, runway=2.5), -1000, 6)
    assert any(a["code"] == "negative" and a["level"] == "critical" for a in neg), neg
    runway = economy_plus.finance_alerts(dict(healthy, net=-20000, runway=2.5), 50000, 6)
    assert any(a["code"] == "runway" for a in runway), runway
    payroll = economy_plus.finance_alerts({"income": 10000, "expense": 6000, "net": 4000,
                                           "payroll": 7000, "staff": 1500, "runway": 99}, 50000, 6)
    assert any(a["code"] == "payroll" for a in payroll), payroll
    fc = economy_plus.finance_alerts({"income": 10000, "expense": 13000, "net": -3000,
                                      "payroll": 4000, "staff": 1000, "runway": 10}, 10000, 6)
    assert any(a["code"] == "forecast" for a in fc), fc
    assert economy_plus.online_shop_weekly(1, 20) < economy_plus.online_shop_weekly(4, 60)
    assert economy_plus.online_shop_weekly(3, 40) % 50 == 0
    assert economy_plus.division_cost(30000, 6) < economy_plus.division_cost(30000, 1)
    assert economy_plus.division_cost(30000, 3) == 25000
    p_low = economy_plus.suggested_season_ticket_price(3000, 20, 1)
    p_high = economy_plus.suggested_season_ticket_price(6000, 70, 5)
    assert p_high > p_low, (p_low, p_high)
    offer = economy_plus.season_ticket_offer(4000, 55, 70, 4, p_high)
    assert offer["holders"] > 0 and offer["revenue"] == offer["holders"] * p_high, offer
    offer_bad = economy_plus.season_ticket_offer(4000, 55, 70, 4, 260)
    offer_good = economy_plus.season_ticket_offer(4000, 55, 70, 4, p_low)
    assert offer_good["holders"] > offer_bad["holders"], (offer_good, offer_bad)
    g1 = economy_plus.events_gala_offer(1, 1, 20)
    g2 = economy_plus.events_gala_offer(4, 3, 60)
    assert g1["net"] > 0 and g2["net"] > g1["net"] and g2["gross"] - g2["cost"] == g2["net"]
    assert economy_plus.dynamic_ticket_price(15, 40, 60) == 17
    assert economy_plus.dynamic_ticket_price(15, 40, 20) == 14
    assert economy_plus.dynamic_ticket_price(15, 40, 20, is_derby=True) == 18
    assert economy_plus.dynamic_ticket_price(40, 40, 40, is_derby=True) == 40
    assert economy_plus.dynamic_ticket_price(5, 40, 5) == 5
    plan = economy_plus.parse_facility_plan("")
    assert plan == []
    plan, added = economy_plus.facility_plan_add(plan, "arena_level", "Tribunes niv. 2", 2)
    assert added is True and len(plan) == 1
    plan, added = economy_plus.facility_plan_add(plan, "arena_level", "Tribunes niv. 2", 2)
    assert added is False and len(plan) == 1
    plan, added = economy_plus.facility_plan_add(plan, "medical_level", "Pôle médical niv. 2", 2)
    plan = economy_plus.facility_plan_move(plan, 1, -1)
    assert [x["key"] for x in plan] == ["medical_level", "arena_level"]
    plan = economy_plus.facility_plan_remove(plan, 0)
    assert [x["key"] for x in plan] == ["arena_level"]
    many = []
    for i in range(economy_plus.FACILITY_PLAN_LIMIT + 1):
        many, ok = economy_plus.facility_plan_add(many, f"k{i}", f"L{i}", i + 1)
    assert ok is None and len(many) == economy_plus.FACILITY_PLAN_LIMIT
    print("1) module économie : mensuel, prévisionnel, alertes, abonnements, boutique, gala, prix dynamique, plan")

    # ------------------------------------------------------------ 2) tableau de bord financier
    today = app.parse_iso(w._career_day())
    today_iso = today.isoformat()
    c = app.db()
    c.execute("UPDATE club SET budget=3000000 WHERE id=1")
    c.execute("INSERT INTO finance_tx(club_id,label,amount,created_at,category) VALUES(1,'Test recette','50000',?,'Billetterie')", (today_iso,))
    c.execute("INSERT INTO finance_tx(club_id,label,amount,created_at,category) VALUES(1,'Test depense','-12000',?,'Salaire')", (today_iso,))
    c.execute("UPDATE club SET budget=budget+38000 WHERE id=1")
    c.commit(); c.close()
    w.show_page(9); q.processEvents()
    w.finance_tabs.setCurrentIndex(0); q.processEvents()
    assert w.finance_tabs.count() == 4
    assert hasattr(w, "finance_dashboard_btn") and hasattr(w, "finance_alert_badge")
    assert w.finance_alert_badge.text(), "badge d'alerte vide"
    data = w.finance_dashboard_data()
    assert data["months"] and data["forecast"]["months_left"] >= 0, data
    assert data["forecast"]["end_budget"] == data["budget"] + int(round(data["estimate"]["net"])) * data["forecast"]["months_left"]
    dlg = w._build_finance_dashboard_dialog()
    assert "Projection fin de saison" in dlg.dashboard_summary.text()
    assert dlg.dashboard_table.rowCount() >= 1
    assert dlg.dashboard_table.horizontalHeaderItem(1).text() == "RECETTES"
    assert dlg.dashboard_table.item(0, 0).text(), "tableau mensuel vide"
    assert "Aucune alerte" in dlg.dashboard_alerts.text() or "ATTENTION" in dlg.dashboard_alerts.text() or "CRITIQUE" in dlg.dashboard_alerts.text()
    dlg.deleteLater(); q.processEvents()
    c = app.db(); c.execute("UPDATE club SET budget=-50000 WHERE id=1"); c.commit()
    club_neg = c.execute("SELECT * FROM club WHERE id=1").fetchone(); c.close()
    w.refresh_finance_visuals([], club_neg); q.processEvents()
    assert "CRITIQUE" in w.finance_alert_badge.text() and "Trésorerie négative" in w.finance_alert_badge.text(), w.finance_alert_badge.text()
    dlg2 = w._build_finance_dashboard_dialog()
    assert "Trésorerie négative" in dlg2.dashboard_alerts.text() and "CRITIQUE" in dlg2.dashboard_alerts.text()
    dlg2.deleteLater(); q.processEvents()
    c = app.db(); c.execute("UPDATE club SET budget=3000000 WHERE id=1"); c.commit()
    club_ok = c.execute("SELECT * FROM club WHERE id=1").fetchone(); c.close()
    w.refresh_finance_visuals([], club_ok); q.processEvents()
    print("2) tableau de bord : bouton, badge d'alerte (trésorerie négative), mois, prévisionnel")

    # ------------------------------------------------------------ 3) billetterie dynamique
    c = app.db()
    club = c.execute("SELECT * FROM club WHERE id=1").fetchone()
    fac = c.execute("SELECT * FROM facility WHERE id=1").fetchone()
    c.execute("UPDATE club SET reputation=40 WHERE id=1")
    opp = c.execute("SELECT id FROM club WHERE id<>1 AND division=3 ORDER BY id LIMIT 1").fetchone()
    opp_id = int(opp["id"])
    c.execute("UPDATE club SET reputation=95 WHERE id=?", (opp_id,))
    fixture_date = (today + timedelta(days=4)).isoformat()
    season = int(club["season"] or 1)
    c.execute("DELETE FROM fixture WHERE home_club_id=1 AND played=0 AND fixture_date>=?", (today_iso,))
    c.execute("INSERT INTO fixture(season,matchday,fixture_date,home_club_id,away_club_id,fixture_type,played) "
              "VALUES(?,?,?,1,?,'championship',0)", (season, 88, fixture_date, opp_id))
    c.commit(); c.close()
    base_static = max(5, min(35, 10 + 40 // 16 + int(fac["marketing_level"] or 1) // 2))
    expected_dyn = economy_plus.dynamic_ticket_price(base_static, 40, 95, False)
    assert w.toggle_dynamic_ticket_pricing() is True
    c = app.db()
    mark = c.execute("SELECT value FROM meta WHERE key='dynamic_ticket_pricing'").fetchone()
    c.commit(); c.close()
    assert mark and mark["value"] == "1"
    c = app.db()
    price_now = int(c.execute("SELECT ticket_price FROM facility WHERE id=1").fetchone()["ticket_price"] or 0)
    c.close()
    assert price_now == expected_dyn, (price_now, expected_dyn)
    # Rejoue l'application sur la même affiche après remise à zéro du marqueur.
    c = app.db()
    c.execute("UPDATE facility SET ticket_price=7 WHERE id=1")
    c.execute("DELETE FROM meta WHERE key='dynamic_price_fixture'")
    c.commit()
    changed = w.apply_dynamic_ticket_price(c, today_iso)
    c.commit()
    price_now = int(c.execute("SELECT ticket_price FROM facility WHERE id=1").fetchone()["ticket_price"] or 0)
    c.close()
    assert changed is True and price_now == expected_dyn, (changed, price_now, expected_dyn)
    c = app.db()
    assert w.apply_dynamic_ticket_price(c, today_iso) is False
    c.close()
    w.refresh_finance_exploitation(); q.processEvents()
    assert w.fin_dynamic_btn.text() == "PRIX DYNAMIQUE : ON", w.fin_dynamic_btn.text()
    assert w.toggle_dynamic_ticket_pricing() is False
    c = app.db()
    assert w.apply_dynamic_ticket_price(c, today_iso) is False
    c.close()
    w.refresh_finance_exploitation(); q.processEvents()
    assert w.fin_dynamic_btn.text() == "PRIX DYNAMIQUE : OFF"
    print("3) billetterie dynamique : bascule persistée, tarif ajusté à l'affiche, marqueur par rencontre")

    # ------------------------------------------------------------ 4) abonnements, boutique en ligne, gala
    c = app.db()
    c.execute("UPDATE facility SET has_bar=1,has_shop=1,has_vip=1,restaurant_level=1,has_events_hall=0,has_rental_courts=0 WHERE id=1")
    c.execute("UPDATE club SET reputation=55 WHERE id=1")
    c.commit()
    club = c.execute("SELECT * FROM club WHERE id=1").fetchone()
    fac = c.execute("SELECT * FROM facility WHERE id=1").fetchone()
    c.close()
    w.show_page(9); q.processEvents()
    w.finance_tabs.setCurrentIndex(1); q.processEvents()
    w.refresh_finance_exploitation(); q.processEvents()
    assert hasattr(w, "fin_season_ticket_spin") and hasattr(w, "fin_shop_online_btn") and hasattr(w, "fin_gala_btn")
    assert "abonné" in w.fin_season_ticket_preview.text().lower(), w.fin_season_ticket_preview.text()
    capacity = app.facility_capacity(int(fac["arena_level"] or 1), 55)
    marketing = int(fac["marketing_level"] or 1)
    suggested = economy_plus.suggested_season_ticket_price(capacity, 55, marketing)
    w.fin_season_ticket_spin.setValue(suggested); q.processEvents()
    c = app.db()
    fan_before = int((c.execute("SELECT value FROM meta WHERE key='fan_confidence'").fetchone() or {"value": 55})["value"] or 55)
    budget_before = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"] or 0)
    c.close()
    expected_offer = economy_plus.season_ticket_offer(capacity, 55, fan_before, marketing, suggested)
    assert w.launch_season_ticket_campaign() is True
    c = app.db()
    budget_ab = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"] or 0)
    tx_ab = c.execute("SELECT amount,category FROM finance_tx WHERE club_id=1 AND category='Abonnements' ORDER BY id DESC LIMIT 1").fetchone()
    meta_ab = {str(r["key"]): str(r["value"]) for r in c.execute("SELECT key,value FROM meta WHERE key LIKE 'season_ticket_%'").fetchall()}
    fan_after = int(c.execute("SELECT value FROM meta WHERE key='fan_confidence'").fetchone()["value"] or 0)
    c.close()
    assert tx_ab and int(tx_ab["amount"]) == expected_offer["revenue"], (dict(tx_ab) if tx_ab else None, expected_offer)
    assert budget_ab - budget_before == expected_offer["revenue"]
    assert meta_ab.get("season_ticket_season") == str(season)
    assert int(meta_ab.get("season_ticket_holders") or 0) == expected_offer["holders"]
    assert fan_after == min(100, fan_before + 5), (fan_before, fan_after)
    assert w.launch_season_ticket_campaign() is False
    w.refresh_finance_exploitation(); q.processEvents()
    assert not w.fin_season_ticket_btn.isEnabled() and "Campagne terminée" in w.fin_season_ticket_preview.text(), w.fin_season_ticket_preview.text()
    print("4) abonnements : campagne unique par saison, recette encaissée, supporters +5")

    # Boutique en ligne : d'abord budget insuffisant ou hors ligne, puis ouverture.
    assert w.fin_shop_online_btn.isEnabled()
    cost = economy_plus.division_cost(economy_plus.ONLINE_SHOP_SETUP_COST, 3)
    c = app.db()
    budget_before = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"] or 0)
    c.close()
    assert w.open_online_shop() is True
    c = app.db()
    budget_online = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"] or 0)
    tx_online = c.execute("SELECT amount,category FROM finance_tx WHERE club_id=1 AND label LIKE 'Boutique en ligne%' ORDER BY id DESC LIMIT 1").fetchone()
    meta_online = c.execute("SELECT value FROM meta WHERE key='shop_online'").fetchone()
    c.commit(); c.close()
    assert budget_online - budget_before == -cost, (budget_online - budget_before, cost)
    assert tx_online and int(tx_online["amount"]) == -cost and tx_online["category"] == "Infrastructure"
    assert meta_online and meta_online["value"] == "1"
    assert w.open_online_shop() is False
    w.refresh_finance_exploitation(); q.processEvents()
    assert not w.fin_shop_online_btn.isEnabled() and "En ligne" in w.fin_shop_online_status.text(), w.fin_shop_online_status.text()
    weekly = economy_plus.online_shop_weekly(marketing, 55)
    c = app.db()
    c.execute("UPDATE facility SET has_events_hall=0,has_rental_courts=0 WHERE id=1")
    budget_before = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"] or 0)
    monday = today + timedelta(days=(7 - today.weekday()) % 7)
    w.process_facility_revenue(c, monday.isoformat())
    c.commit()
    budget_after = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"] or 0)
    tx_week = c.execute("SELECT amount,label FROM finance_tx WHERE club_id=1 AND category='Infrastructure' ORDER BY id DESC LIMIT 1").fetchone()
    fac_row = c.execute("SELECT * FROM facility WHERE id=1").fetchone()
    est = w.estimate_monthly_finance(c, c.execute("SELECT * FROM club WHERE id=1").fetchone(), fac_row)
    c.close()
    assert budget_after - budget_before == weekly, (budget_after - budget_before, weekly)
    assert tx_week and int(tx_week["amount"]) == weekly and "Boutique en ligne" in tx_week["label"], dict(tx_week) if tx_week else None
    assert est["facility"] >= int(weekly * 4.33), est
    print("5) boutique en ligne : lancement payé, ventes hebdomadaires créditées, estimation mensuelle incluse")

    # Gala salle : indisponible sans salle, puis unique par saison.
    assert not w.fin_gala_btn.isEnabled(), "gala doit être bloqué sans salle d'événements"
    c = app.db(); c.execute("UPDATE facility SET has_events_hall=1 WHERE id=1"); c.commit()
    club = c.execute("SELECT * FROM club WHERE id=1").fetchone()
    fac = c.execute("SELECT * FROM facility WHERE id=1").fetchone()
    budget_before = int(club["budget"] or 0)
    c.close()
    w.refresh_finance_exploitation(); q.processEvents()
    assert w.fin_gala_btn.isEnabled() and "Gala" in w.fin_gala_status.text(), w.fin_gala_status.text()
    expected_gala = economy_plus.events_gala_offer(int(fac["arena_level"] or 1), int(fac["marketing_level"] or 1), int(club["reputation"] or 20))
    assert w.organize_events_gala() is True
    c = app.db()
    budget_after = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"] or 0)
    tx_gala = c.execute("SELECT amount,category FROM finance_tx WHERE club_id=1 AND category='Événements' ORDER BY id DESC LIMIT 1").fetchone()
    gala_season = c.execute("SELECT value FROM meta WHERE key='events_gala_season'").fetchone()
    c.close()
    assert budget_after - budget_before == expected_gala["net"]
    assert tx_gala and int(tx_gala["amount"]) == expected_gala["net"] and tx_gala["category"] == "Événements"
    assert gala_season and gala_season["value"] == str(season)
    assert w.organize_events_gala() is False
    w.refresh_finance_exploitation(); q.processEvents()
    assert not w.fin_gala_btn.isEnabled() and "déjà" in w.fin_gala_status.text().lower(), w.fin_gala_status.text()
    print("6) événement salle : gala payé au net, unique par saison, recette et journal tracés")

    # ------------------------------------------------------------ 5) plan des chantiers
    w.show_page(5); q.processEvents()
    w.facility_tabs.setCurrentIndex(1); q.processEvents()
    assert hasattr(w, "facility_plan_btn") and w.facility_plan_btn.text().startswith("PLAN •")
    impact = w._facility_impact_details("arena_level", 1, 40)
    assert "Sportif" in impact and "Recettes" in impact and "places" in impact, impact
    assert "Recettes" in w._facility_impact_details("has_shop", 0)
    catalog = w._facility_upgrade_catalog()
    keys = {item["key"] for item in catalog}
    assert {"arena_level", "medical_level", "has_shop", "has_events_hall"}.issubset(keys), keys
    c = app.db()
    c.execute("UPDATE club SET budget=5000000 WHERE id=1")
    c.execute("UPDATE facility SET medical_level=1,arena_level=1 WHERE id=1")
    c.execute("UPDATE facility_project SET status='completed' WHERE status='in_progress'")
    c.execute("DELETE FROM meta WHERE key IN ('facility_plan','architecte_hired')")
    c.commit(); c.close()
    assert w.add_facility_plan_item("arena_level") is True
    assert w.add_facility_plan_item("medical_level") is True
    assert w.add_facility_plan_item("arena_level") is False
    items = w.facility_plan_items()
    assert [x["key"] for x in items] == ["arena_level", "medical_level"], items
    assert w.move_facility_plan_item(1, -1) is True
    assert [x["key"] for x in w.facility_plan_items()] == ["medical_level", "arena_level"]
    dlg_plan = w._build_facility_plan_dialog()
    assert dlg_plan.add_combo.count() > 0 and dlg_plan.plan_layout.count() == 2 and dlg_plan.plan_empty.isHidden()
    impacts = [lbl.text() for lbl in dlg_plan.plan_holder.findChildren(QLabel)]
    assert any("Sportif" in t or "Recettes" in t for t in impacts), impacts[:5]
    dlg_plan.deleteLater(); q.processEvents()
    # Auto-lancement : une seule place, priorité médicale d'abord.
    c = app.db()
    started = w.auto_start_planned_projects(c, today_iso)
    c.commit()
    active = {r["facility_key"]: dict(r) for r in c.execute("SELECT * FROM facility_project WHERE status='in_progress'").fetchall()}
    c.close()
    assert started == 1 and "medical_level" in active and "arena_level" not in active, (started, active)
    assert [x["key"] for x in w.facility_plan_items()] == ["arena_level"]
    c = app.db()
    assert w.auto_start_planned_projects(c, today_iso) == 0
    c.close()
    # Le chantier prioritaire suivant démarre dès qu'une place se libère.
    c = app.db()
    c.execute("UPDATE facility_project SET status='completed' WHERE facility_key='medical_level' AND status='in_progress'")
    c.execute("UPDATE facility SET medical_level=2 WHERE id=1")
    c.commit()
    started2 = w.auto_start_planned_projects(c, today_iso)
    c.commit()
    active2 = c.execute("SELECT COUNT(*) n FROM facility_project WHERE facility_key='arena_level' AND status='in_progress'").fetchone()["n"]
    c.close()
    assert started2 == 1 and int(active2) == 1 and w.facility_plan_items() == []
    # Budget insuffisant : le plan reste en attente, aucun chantier fantôme.
    c = app.db()
    c.execute("UPDATE facility_project SET status='completed' WHERE status='in_progress'")
    c.execute("UPDATE club SET budget=0 WHERE id=1")
    c.commit(); c.close()
    assert w.add_facility_plan_item("arena_level") is True
    c = app.db()
    started3 = w.auto_start_planned_projects(c, today_iso)
    c.commit()
    active3 = c.execute("SELECT COUNT(*) n FROM facility_project WHERE facility_key='arena_level' AND status='in_progress'").fetchone()["n"]
    c.close()
    assert started3 == 0 and int(active3) == 0 and len(w.facility_plan_items()) == 1
    # Entrée périmée (niveau déjà atteint) retirée sans lancer de chantier.
    c = app.db()
    c.execute("UPDATE club SET budget=5000000 WHERE id=1")
    c.execute("UPDATE facility SET arena_level=8 WHERE id=1")
    c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('facility_plan',?)",
              (economy_plus.dump_facility_plan([{"key": "arena_level", "label": "Tribunes", "target_level": 2}]),))
    c.commit()
    started4 = w.auto_start_planned_projects(c, today_iso)
    c.commit(); c.close()
    assert started4 == 0 and w.facility_plan_items() == []
    # Intégration : process_facility_projects livre puis lance le plan automatiquement.
    c = app.db()
    c.execute("UPDATE facility SET has_bar=0,parking_level=1 WHERE id=1")
    c.execute("DELETE FROM meta WHERE key='facility_max_parking_level'")
    c.execute("UPDATE facility_project SET status='completed' WHERE status='in_progress'")
    c.execute("INSERT INTO facility_project(facility_key,label,target_level,cost,duration_days,start_date,due_date,status) "
              "VALUES('has_bar','Bar supporters',1,90000,14,?,?, 'in_progress')",
              ((today - timedelta(days=20)).isoformat(), (today - timedelta(days=1)).isoformat()))
    c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('facility_plan',?)",
              (economy_plus.dump_facility_plan([{"key": "parking_level", "label": "Parking & accès niv. 2", "target_level": 2}]),))
    c.commit()
    w.process_facility_projects(c, today_iso)
    c.commit()
    has_bar = int(c.execute("SELECT has_bar FROM facility WHERE id=1").fetchone()["has_bar"] or 0)
    med_active = c.execute("SELECT COUNT(*) n FROM facility_project WHERE facility_key='parking_level' AND status='in_progress'").fetchone()["n"]
    c.close()
    assert has_bar == 1 and int(med_active) == 1, (has_bar, med_active)
    print("7) plan des chantiers : ajout/priorités/dialogue, auto-lancement, place libérée, budget, entrée périmée, livraison")

    w.close(); q.processEvents()
    assert not os.path.exists(app.ERROR_LOG) or os.path.getsize(app.ERROR_LOG) == 0, (
        open(app.ERROR_LOG, encoding="utf-8", errors="replace").read() if os.path.exists(app.ERROR_LOG) else "")
    assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
    try:
        now_active = open(r"C:\FM2027V2\data\active_save.txt", "rb").read()
    except OSError:
        now_active = None
    assert now_active == ACTIVE_SAVE_SNAPSHOT, "data/active_save.txt modifié"
    print("RESULT: ALL OK")
finally:
    shutil.rmtree(TMP, ignore_errors=True)
