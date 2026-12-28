# -*- coding: utf-8 -*-
"""Chantier 5 — Transferts, marché et agents.

Couvre les agents de joueurs (profil stable, exigences variables, relation),
les options de négociation (échéances, clause de revente, échange, prêt avec
option d'achat), la fenêtre de marché lisible, la concurrence IA et les
alertes/comparatif de shortlist.
"""
import json
import os
import shutil
import sys
import tempfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["FM2027_NO_AUDIO"] = "1"
sys.path.insert(0, r"C:\FM2027V2")
import app
import agents
import loan_engine
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

q = QApplication.instance() or QApplication([])
try:
    ACTIVE_SAVE_SNAPSHOT = open(r"C:\FM2027V2\data\active_save.txt", "rb").read()
except OSError:
    ACTIVE_SAVE_SNAPSHOT = None
TMP = tempfile.mkdtemp(prefix="fm_marketagents_")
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
app.init_db(fresh_universe=True, selected_division=2,
            identity={"name": "Agents FC", "arena_name": "Halle", "color1": "#2f6fed",
                      "color2": "#14171f", "division": 2})
q.setStyleSheet(app.style_for_theme("Nuit violette"))
app.MainWindow.show_game_message = lambda self, *a, **k: True
w = app.MainWindow()
w.setAttribute(Qt.WA_DontShowOnScreen, True)
w.resize(1480, 920)
w.show()
q.processEvents()
w.app_stack.setCurrentWidget(w.game_shell)
q.processEvents()


def set_date(iso):
    c = app.db()
    c.execute('UPDATE career SET "current_date"=? WHERE id=1', (iso,))
    c.commit()
    c.close()


def select_market(pid):
    c = app.db()
    p = c.execute("SELECT first_name,last_name FROM player WHERE id=?", (int(pid),)).fetchone()
    c.close()
    w.mercato_search.setText(p["last_name"])
    w.refresh_market_only(reset_page=True)
    q.processEvents()
    for r in range(w.market_table.rowCount()):
        item = w.market_table.item(r, 2)
        if item is not None and int(item.data(Qt.UserRole) or 0) == int(pid):
            w.market_table.selectRow(r)
            q.processEvents()
            w.update_market_compare()
            q.processEvents()
            return True
    return False


try:
    set_date("2026-08-10")
    c = app.db()
    c.execute("UPDATE club SET budget=20000000 WHERE id=1")
    c.execute("DELETE FROM manager_message")
    c.commit()
    c.close()

    # ------------------------------------------------------------ 1) agents stables et variables
    c = app.db()
    players = c.execute("SELECT * FROM player WHERE club_id<>1 ORDER BY id LIMIT 12").fetchall()
    c.close()
    profiles = [agents.agent_for(p) for p in players]
    assert all(agents.agent_for(p) == profiles[i] for i, p in enumerate(players)), "profil agent instable"
    assert len({p["name"] for p in profiles}) >= 3, "agents trop peu variés"
    assert len({p["style"] for p in profiles}) >= 2, "styles d'agents trop peu variés"
    p0 = players[0]
    base_salary = 2400
    assert agents.salary_expectation(p0, base_salary, 20) > agents.salary_expectation(p0, base_salary, 80)
    assert 0.90 <= agents.fee_factor(p0, 50) <= 1.12
    c = app.db()
    c.execute("DELETE FROM meta WHERE key LIKE 'agent_relation_%'")
    assert agents.get_relation(c, int(p0["id"])) == 50
    assert agents.adjust_relation(c, int(p0["id"]), 7) == 57
    assert agents.get_relation(c, int(p0["id"])) == 57
    c.commit(); c.close()
    print("1) agents : un agent stable par joueur, styles variés, relation persistante")

    # ------------------------------------------------------------ 2) fenêtre lisible + panneau marché
    info_open = w.transfer_window_info()
    assert info_open["open"] and info_open["days_left"] == 36, info_open
    assert "J-36" in info_open["text"] and "ferme le" in info_open["text"], info_open
    set_date("2026-10-15")
    info_closed = w.transfer_window_info()
    assert not info_closed["open"] and info_closed["days_to_reopen"] == 78, info_closed
    assert "MERCATO FERMÉ" in info_closed["text"] and "J-78" in info_closed["text"], info_closed
    set_date("2026-08-10")
    w.show_page(7)
    q.processEvents()
    if not w.market_side_panel.isVisible():
        w._toggle_market_detail()
        q.processEvents()
    c = app.db()
    target = c.execute("""SELECT * FROM player WHERE club_id<>1 AND is_free_agent=0
                          AND COALESCE(retired,0)=0 AND COALESCE(loan_from_club,0)=0
                          AND contract_years>=2 ORDER BY id LIMIT 1""").fetchone()
    c.close()
    assert select_market(target["id"])
    label = w.market_agent_label.text()
    prof = agents.agent_for(target)
    assert "Agent :" in label and prof["name"] in label and "confiance" in label, label
    assert w.offer_installments.count() == 3 and w.offer_clause_spin.maximum() == 25
    assert w.offer_swap_combo.count() >= 2
    assert not w.offer_options_frame.isHidden(), "options de négociation masquées pour un transfert"
    assert not w.loan_option_btn.isHidden(), "bouton prêt + option absent"
    assert w.market_side_panel.horizontalScrollBar().maximum() == 0
    print("2) marché : fenêtre lisible (J-36 / J-78), agent affiché, options et prêt-option présents")

    # ------------------------------------------------------------ 3) achat en 3 échéances + clause 15 %
    c = app.db()
    c.execute("DELETE FROM manager_message")
    c.execute("DELETE FROM transfer_installment")
    c.commit()
    target = c.execute("""SELECT * FROM player WHERE id=? AND club_id<>1""", (int(target["id"]),)).fetchone()
    c.execute("UPDATE player SET transfer_listed=1,contract_years=3,precontract_club=0,loan_from_club=0 WHERE id=?",
              (int(target["id"]),))
    c.commit()
    season, keys = w.market_pricing_context(c)
    ask = int(app.player_ask_price(target, season=season, key_player=int(target["id"]) in keys) or 0)
    bid = max(ask, int(target["market_value"] or 0), 1000)
    seller_id = int(target["club_id"])
    seller_before = int(c.execute("SELECT budget FROM club WHERE id=?", (seller_id,)).fetchone()["budget"])
    our_before = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"])
    c.close()
    assert w.submit_market_offer(int(target["id"]), bid, 3, player_salary=5000,
                                 installments=3, clause_pct=15)
    c = app.db()
    offer = c.execute("SELECT * FROM manager_message WHERE kind='market_offer' ORDER BY id DESC LIMIT 1").fetchone()
    od = json.loads(offer["action_data"] or "{}")
    c.close()
    assert od.get("installments") == 3 and od.get("clause_pct") == 15, od
    assert "3 échéances" in offer["body"] and "clause de revente 15 %" in offer["body"], offer["body"]
    assert "rival_interest" in od and isinstance(od.get("rival_ids"), list), od
    c = app.db()
    w.process_due_manager_messages(c, str(offer["due_date"]))
    c.commit()
    row = c.execute("SELECT * FROM manager_message WHERE id=?", (int(offer["id"]),)).fetchone()
    c.close()
    assert row["status"] == "ready" and json.loads(row["action_data"]).get("outcome") == "seller_accepted"
    w.confirm_player_contract = lambda pid, player, fee, salary, years, club: (True, 5000, 3)
    w._resolve_message(int(offer["id"]), "accept")
    q.processEvents()
    c = app.db()
    first = bid // 3
    installments_rows = c.execute("SELECT * FROM transfer_installment ORDER BY id").fetchall()
    our_after_first = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"])
    seller_after_first = int(c.execute("SELECT budget FROM club WHERE id=?", (seller_id,)).fetchone()["budget"])
    clause_row = c.execute("SELECT value FROM meta WHERE key=?", (f"transfer_clause_{int(target['id'])}",)).fetchone()
    c.close()
    assert len(installments_rows) == 2, [dict(r) for r in installments_rows]
    assert sum(int(r["amount"]) for r in installments_rows) + first == bid
    assert all(r["paid"] == 0 for r in installments_rows)
    assert our_after_first == our_before - first, (our_before, our_after_first, first)
    assert seller_after_first == seller_before + first, (seller_before, seller_after_first, first)
    assert clause_row and json.loads(clause_row["value"]).get("pct") == 15, clause_row
    assert w.agent_relation(int(target["id"])) >= 54, w.agent_relation(int(target["id"]))
    # Échéances suivantes
    c = app.db()
    last_due = max(str(r["due_date"]) for r in installments_rows)
    paid = w.process_transfer_installments(c, last_due)
    c.commit()
    our_after_all = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"])
    seller_after_all = int(c.execute("SELECT budget FROM club WHERE id=?", (seller_id,)).fetchone()["budget"])
    rows_after = c.execute("SELECT paid FROM transfer_installment ORDER BY id").fetchall()
    c.close()
    assert paid == 2 and all(int(r["paid"]) == 1 for r in rows_after), (paid, [dict(r) for r in rows_after])
    assert our_after_all == our_before - bid, (our_before, our_after_all, bid)
    assert seller_after_all == seller_before + bid, (seller_before, seller_after_all, bid)
    c = app.db()
    assert w.process_transfer_installments(c, last_due) == 0
    c.commit()
    # Clause de revente négociée : 15 % reversés au club vendeur d'origine
    our_clause_before = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"])
    seller_clause_before = int(c.execute("SELECT budget FROM club WHERE id=?", (seller_id,)).fetchone()["budget"])
    clause_paid = w._apply_negotiated_clause(c, int(target["id"]), 100000)
    c.commit()
    our_clause_after = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"])
    seller_clause_after = int(c.execute("SELECT budget FROM club WHERE id=?", (seller_id,)).fetchone()["budget"])
    clause_gone = c.execute("SELECT 1 FROM meta WHERE key=?", (f"transfer_clause_{int(target['id'])}",)).fetchone()
    c.close()
    assert clause_paid == 15000, clause_paid
    assert our_clause_before - our_clause_after == 15000
    assert seller_clause_after - seller_clause_before == 15000
    assert clause_gone is None
    print("3) achat : 3 échéances payées, clause 15 % stockée puis versée, relation agent en hausse")

    # ------------------------------------------------------------ 4) échange avec un joueur de l'effectif
    c = app.db()
    c.execute("DELETE FROM manager_message")
    c.execute("DELETE FROM transfer_installment")
    c.execute("UPDATE club SET budget=20000000 WHERE id=1")
    target_b = c.execute("""SELECT * FROM player WHERE club_id<>1 AND id<>? AND is_free_agent=0
                            AND COALESCE(retired,0)=0 AND COALESCE(loan_from_club,0)=0
                            AND contract_years>=2 ORDER BY id LIMIT 1""",
                         (int(target["id"]),)).fetchone()
    swap_p = c.execute("""SELECT * FROM player WHERE club_id=1 AND COALESCE(is_free_agent,0)=0
                          AND COALESCE(loan_from_club,0)=0 AND COALESCE(retired,0)=0
                          ORDER BY market_value DESC, id LIMIT 1""").fetchone()
    c.execute("UPDATE player SET transfer_listed=1,contract_years=2,precontract_club=0,loan_from_club=0 WHERE id=?",
              (int(target_b["id"]),))
    c.commit()
    season, keys = w.market_pricing_context(c)
    ask_b = int(app.player_ask_price(target_b, season=season, key_player=int(target_b["id"]) in keys) or 0)
    swap_value = int(int(swap_p["market_value"] or 0) * 0.90)
    bid_b = max(1000, int(ask_b) - swap_value)
    seller_b = int(target_b["club_id"])
    our_before_b = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"])
    c.close()
    assert w.submit_market_offer(int(target_b["id"]), bid_b, 3, player_salary=5000,
                                 swap_player_id=int(swap_p["id"]))
    c = app.db()
    ob = c.execute("SELECT * FROM manager_message WHERE kind='market_offer' ORDER BY id DESC LIMIT 1").fetchone()
    odb = json.loads(ob["action_data"] or "{}")
    c.close()
    assert odb.get("swap_player_id") == int(swap_p["id"]) and int(odb.get("swap_value") or 0) == swap_value, odb
    assert "échange avec" in ob["body"], ob["body"]
    c = app.db()
    w.process_due_manager_messages(c, str(ob["due_date"]))
    c.commit()
    row_b = c.execute("SELECT * FROM manager_message WHERE id=?", (int(ob["id"]),)).fetchone()
    c.close()
    assert json.loads(row_b["action_data"]).get("outcome") == "seller_accepted", row_b["action_data"]
    w._resolve_message(int(ob["id"]), "accept")
    q.processEvents()
    c = app.db()
    swap_after = c.execute("SELECT club_id FROM player WHERE id=?", (int(swap_p["id"]),)).fetchone()
    hist = c.execute("SELECT detail FROM player_history WHERE player_id=? ORDER BY id DESC LIMIT 1",
                     (int(swap_p["id"]),)).fetchone()
    our_after_b = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"])
    c.close()
    assert int(swap_after["club_id"]) == seller_b, (swap_after["club_id"], seller_b)
    assert hist and "Échange" in (hist["detail"] or ""), hist
    assert our_after_b == our_before_b - bid_b, (our_before_b, our_after_b, bid_b)
    print("4) échange : le joueur proposé part chez le vendeur, l'indemnité cash est bien débitée")

    # ------------------------------------------------------------ 5) prêt entrant avec option d'achat
    c = app.db()
    c.execute("DELETE FROM manager_message")
    c.execute("UPDATE club SET budget=20000000 WHERE id=1")
    target_c = c.execute("""SELECT * FROM player WHERE club_id<>1 AND id NOT IN (?,?) AND is_free_agent=0
                            AND COALESCE(retired,0)=0 AND COALESCE(loan_from_club,0)=0
                            AND contract_years>=2 AND COALESCE(precontract_club,0)=0
                            ORDER BY salary ASC, id LIMIT 1""",
                         (int(target["id"]), int(target_b["id"]))).fetchone()
    assert target_c is not None, "aucune cible pour le prêt"
    seller_c = int(target_c["club_id"])
    current_c = w._current_date(c)
    c.close()
    w._loan_analysis = lambda conn, player: (True, "test prêt option")
    assert w.request_loan(int(target_c["id"]), option_price=15000) is True
    c = app.db()
    lm = c.execute("SELECT * FROM manager_message WHERE kind='loan_request' ORDER BY id DESC LIMIT 1").fetchone()
    lmd = json.loads(lm["action_data"] or "{}")
    assert lmd.get("option_price") == 15000 and "Option d'achat convenue" in lm["body"], (lmd, lm["body"])
    c.execute("UPDATE manager_message SET due_date=? WHERE id=?", (current_c, int(lm["id"])))
    c.commit()
    w.process_due_manager_messages(c, current_c)
    c.commit()
    lm2 = c.execute("SELECT * FROM manager_message WHERE id=?", (int(lm["id"]),)).fetchone()
    prow = c.execute("SELECT club_id,loan_from_club,loan_option_price FROM player WHERE id=?",
                     (int(target_c["id"]),)).fetchone()
    c.close()
    assert json.loads(lm2["action_data"]).get("outcome") == "accepted", lm2["action_data"]
    assert int(prow["club_id"]) == 1 and int(prow["loan_from_club"]) == seller_c
    assert int(prow["loan_option_price"]) == 15000, dict(prow)
    w.refresh_loans_tab()
    q.processEvents()
    assert w.loans_in_table.rowCount() == 1
    assert "Option 15 000" in w.loans_in_table.item(0, 8).text(), w.loans_in_table.item(0, 8).text()
    assert w.loans_option_btn.isEnabled()
    c = app.db()
    budget_before_opt = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"])
    seller_budget_before = int(c.execute("SELECT budget FROM club WHERE id=?", (seller_c,)).fetchone()["budget"])
    c.close()
    assert w.exercise_loan_option(int(target_c["id"])) is True
    c = app.db()
    prow = c.execute("SELECT club_id,loan_from_club,loan_option_price FROM player WHERE id=?",
                     (int(target_c["id"]),)).fetchone()
    budget_after_opt = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"])
    seller_budget_after = int(c.execute("SELECT budget FROM club WHERE id=?", (seller_c,)).fetchone()["budget"])
    hist = c.execute("SELECT detail FROM player_history WHERE player_id=? ORDER BY id DESC LIMIT 1",
                     (int(target_c["id"]),)).fetchone()
    c.close()
    assert int(prow["club_id"]) == 1 and int(prow["loan_from_club"]) == 0 and int(prow["loan_option_price"]) == 0
    assert budget_before_opt - budget_after_opt == 15000
    assert seller_budget_after - seller_budget_before == 15000
    assert hist and "Option d'achat levée" in (hist["detail"] or ""), hist
    # Prêt sortant avec option : au retour de fin de saison, l'option est levée si le club paie.
    c = app.db()
    young = c.execute("""SELECT * FROM player WHERE club_id=1 AND COALESCE(is_free_agent,0)=0
                         AND COALESCE(loan_from_club,0)=0 AND COALESCE(retired,0)=0
                         AND id<>? ORDER BY age ASC, id LIMIT 1""", (int(target_c["id"]),)).fetchone()
    dest = c.execute("SELECT id,name FROM club WHERE id<>1 ORDER BY id LIMIT 1").fetchone()
    c.execute("UPDATE club SET budget=100000 WHERE id=?", (int(dest["id"]),))
    c.execute("UPDATE player SET club_id=?,loan_from_club=1,loan_until_season=(SELECT season FROM club WHERE id=1),"
              "loan_promise='ROTATION',loan_option_price=8000,season_matches=4,season_goals=1,season_assists=1,"
              "season_rating_sum=28,season_rating_count=4 WHERE id=?", (int(dest["id"]), int(young["id"])))
    c.commit()
    season_c = int(c.execute("SELECT season FROM club WHERE id=1").fetchone()["season"] or 1)
    budget_before_out = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"])
    c.close()
    c = app.db()
    w.return_outgoing_loans(c, season_c)
    c.commit()
    out_row = c.execute("SELECT club_id,loan_from_club,loan_option_price FROM player WHERE id=?",
                        (int(young["id"]),)).fetchone()
    dest_budget = int(c.execute("SELECT budget FROM club WHERE id=?", (int(dest["id"]),)).fetchone()["budget"])
    budget_after_out = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"])
    out_hist = c.execute("SELECT detail FROM player_history WHERE player_id=? ORDER BY id DESC LIMIT 1",
                         (int(young["id"]),)).fetchone()
    c.close()
    assert int(out_row["club_id"]) == int(dest["id"]), dict(out_row)
    assert int(out_row["loan_from_club"] or 0) == 0 and int(out_row["loan_option_price"] or 0) == 0
    assert int(dest_budget or 0) == 100000 - 8000, dest_budget
    assert budget_after_out == budget_before_out + 8000, (budget_before_out, budget_after_out)
    assert out_hist and "Option d'achat levée" in (out_hist["detail"] or ""), out_hist
    print("5) prêt + option : option entrante levée à la main, option sortante exercée en fin de saison")

    # ------------------------------------------------------------ 6) shortlist : alertes et comparatif
    c = app.db()
    c.execute("DELETE FROM manager_message")
    c.execute("DELETE FROM shortlist")
    c.commit()
    sl_players = c.execute("""SELECT * FROM player WHERE club_id<>1 AND is_free_agent=0
                              AND COALESCE(retired,0)=0 ORDER BY id LIMIT 2""").fetchall()
    for sp in sl_players:
        c.execute("INSERT OR REPLACE INTO shortlist(player_id,added_date,added_value,added_knowledge) VALUES(?,?,?,?)",
                  (int(sp["id"]), "2026-08-01", int(sp["market_value"] or 0), 0))
        c.execute("UPDATE player SET market_value=? WHERE id=?",
                  (int(sp["market_value"] or 0) + max(5000, int(sp["market_value"] or 0) // 2), int(sp["id"])))
        c.execute("INSERT OR REPLACE INTO scout_report(player_id,knowledge,reports,accuracy,updated_date) "
                  "VALUES(?,?,?,?,?)", (int(sp["id"]), 60, 1, 0.7, "2026-08-10"))
    c.commit()
    first_alerts = w.process_shortlist_alerts(c, "2026-08-12")
    c.commit()
    assert first_alerts == 2, first_alerts
    msgs = c.execute("SELECT * FROM manager_message WHERE kind='shortlist_alert' ORDER BY id").fetchall()
    assert len(msgs) == 2 and all(m["status"] == "handled" and int(m["is_read"]) == 0 for m in msgs)
    assert any("Valeur en hausse" in m["body"] for m in msgs)
    assert any("Connaissance du dossier" in m["body"] for m in msgs)
    assert all(m["title"].startswith("Alerte shortlist") for m in msgs)
    assert w.process_shortlist_alerts(c, "2026-08-13") == 0, "alerte dupliquée à données inchangées"
    c.execute("UPDATE scout_report SET knowledge=90 WHERE player_id=?", (int(sl_players[0]["id"]),))
    c.commit()
    assert w.process_shortlist_alerts(c, "2026-08-14") == 1
    c.commit()
    n_alerts = int(c.execute("SELECT COUNT(*) n FROM manager_message WHERE kind='shortlist_alert'").fetchone()["n"])
    c.close()
    assert n_alerts == 3, n_alerts
    assert w._message_category("shortlist_alert") == "scouting"
    assert "SHORTLIST" in w._message_kind_meta("shortlist_alert")[2]
    comp = w.shortlist_compare_html()
    for expected in (sl_players[0]["last_name"], sl_players[1]["last_name"], "COMPARATIF DE LA SHORTLIST",
                     "ÉCART VALEUR", "AGENT", "CONFIANCE AGENT"):
        assert expected in comp, expected
    assert "COMPARER" in w.shortlist_compare_btn.text()
    dlg = w._build_shortlist_compare_dialog()
    assert dlg.windowTitle() == "Comparatif de la shortlist"
    dlg.close(); dlg.deleteLater()
    print("6) shortlist : alertes valeur/connaissance sans doublon + comparatif complet")

    # ------------------------------------------------------------ 7) concurrence IA et payload
    c = app.db()
    c.execute("DELETE FROM manager_message")
    c.commit()
    target_d = c.execute("""SELECT * FROM player WHERE club_id<>1 AND is_free_agent=0
                            AND COALESCE(retired,0)=0 AND COALESCE(loan_from_club,0)=0
                            AND id NOT IN (?,?,?) AND market_value>0
                            ORDER BY market_value DESC LIMIT 1""",
                         (int(target["id"]), int(target_b["id"]), int(target_c["id"]))).fetchone()
    assert target_d is not None
    c.execute("UPDATE player SET transfer_listed=0,precontract_club=0 WHERE id=?", (int(target_d["id"]),))
    c.commit()
    season, keys = w.market_pricing_context(c)
    ask_d = int(app.player_ask_price(target_d, season=season, key_player=int(target_d["id"]) in keys) or 0)
    rivals = w.market_rival_clubs(int(target_d["id"]), c, min_budget=max(0, ask_d // 2))
    c.close()
    assert isinstance(rivals, list)
    assert w.submit_market_offer(int(target_d["id"]), max(1000, ask_d // 3), 3, player_salary=5000)
    c = app.db()
    md = c.execute("SELECT * FROM manager_message WHERE kind='market_offer' ORDER BY id DESC LIMIT 1").fetchone()
    mdd = json.loads(md["action_data"] or "{}")
    c.close()
    assert "rival_ids" in mdd and "rival_interest" in mdd, mdd
    assert int(mdd["rival_interest"]) == len(mdd["rival_ids"]), mdd
    print("7) concurrence : clubs rivaux listés dans le dossier d'offre")

    w.close()
    q.processEvents()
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
