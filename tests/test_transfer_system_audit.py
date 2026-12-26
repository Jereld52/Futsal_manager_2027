# -*- coding: utf-8 -*-
"""Audit complet du système de transferts : offres IA, contre-offres, ventes, prêts, pré-contrats.

Couvre les régressions corrigées :
  1. Contre-offre de vente acceptée par l'acheteur : dossier actionnable puis vente finalisée.
  2. Achat d'un joueur listé : accord vendeur réellement confirmable, frais/salaire cohérents,
     arrivée différée honorée.
  3. Contrat joueur libre déjà signé ailleurs : impossible de le « voler » via un dossier clos.
  4. Vente hors mercato : dossier « DÉPART PROGRAMMÉ » visible et actif jusqu'au départ.
  5. Panneau marché : le rafraîchissement conserve le prix demandé, le salaire et le pré-contrat.
  6. Joueurs prêtés / pré-signés / cibles réservées : jamais listés ni vendus par erreur.
  7. Pré-contrats : joueur prêté refusé, messages en attente nettoyés, pas de doublon.
  8. Prêt sortant : refusé si le joueur n'est plus éligible à la réponse du club.
  9. Négociations uniques par joueur (offre / prêt / pré-contrat).
 10. Offre de vente retirée si l'acheteur n'a plus les moyens : dossier classé, pas fantôme.
"""
import json
import os
import random
import shutil
import sys
import tempfile
from unittest import mock

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app
import ai_finance
import loan_engine

TMP = tempfile.mkdtemp(prefix="fm_transfer_audit_")
try:
    os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
    DB = os.path.join(TMP, "saves", "p.db")
    app.SAVE_DIR = os.path.join(TMP, "saves"); app.DEFAULT_DB_PATH = DB; app.DB_PATH = DB
    app.DATA_DIR = TMP; app.BASE_DIR = TMP; app.OPTIONS_FILE = os.path.join(TMP, "o.json")
    app.active_save_path = lambda: DB
    app.set_active_save_path = lambda p: None
    app.init_db(fresh_universe=True, selected_division=3,
                identity={"name": "Audit FC", "arena_name": "Arena Audit",
                          "color1": "#2f6fed", "color2": "#14171f", "division": 3})
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QLabel, QPushButton
    q = QApplication.instance() or QApplication([])
    q.setStyleSheet(app.style_for_theme("Nuit violette"))
    app.QDialog.exec = lambda self, *a, **k: 1
    app.MainWindow.show_game_message = lambda self, *a, **k: True
    w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
    w.resize(1500, 900); w.show(); q.processEvents()
    w.app_stack.setCurrentWidget(w.game_shell); q.processEvents()

    def set_date(iso):
        c = app.db(); c.execute('UPDATE career SET "current_date"=? WHERE id=1', (iso,)); c.commit(); c.close()

    def row_by_id(mid):
        c = app.db(); r = c.execute("SELECT * FROM manager_message WHERE id=?", (int(mid),)).fetchone(); c.close()
        return r

    def data_of(row):
        return json.loads(row["action_data"] or "{}")

    def insert_msg(kind, title, body, due, data, status="ready", ready=True):
        c = app.db()
        app.queue_manager_message(c, kind, title, body, w._current_date(c), due, data,
                                  is_read=(status == "ready"), ready=ready)
        c.commit()
        mid = int(c.execute("SELECT MAX(id) FROM manager_message").fetchone()[0])
        if status != "ready":
            c.execute("UPDATE manager_message SET status=? WHERE id=?", (status, mid)); c.commit()
        c.close()
        return mid

    def offers_cards():
        w.show_page(7); q.processEvents()
        w.mercato_tabs.setCurrentIndex(0); w._refresh_offers_tab(); q.processEvents()
        cards = []
        for name in ("offers_out_cards_layout", "offers_in_cards_layout"):
            lay = getattr(w, name, None)
            if lay is None: continue
            for i in range(lay.count()):
                it = lay.itemAt(i).widget()
                if it is not None and it.objectName() == "OfferCard":
                    cards.append(it)
        return cards

    def cards_for_player(name):
        out = []
        for card in offers_cards():
            labels = [lab.text() for lab in card.findChildren(QLabel)]
            if any(name in t for t in labels):
                out.append(card)
        return out

    # Calendrier maîtrisé : fenêtre d'été ouverte.
    set_date("2026-08-10")
    c = app.db()
    c.execute("UPDATE club SET budget=100000000 WHERE id=1")
    c.execute("DELETE FROM manager_message")
    c.commit(); c.close()

    # ================================================================ 1) contre-offre de vente acceptée
    c = app.db()
    own = c.execute("""SELECT * FROM player WHERE club_id=1 AND COALESCE(loan_from_club,0)=0
                       AND COALESCE(retired,0)=0 AND injury_matches<=0 ORDER BY id LIMIT 1""").fetchone()
    buyer = c.execute("SELECT id,name FROM club WHERE id<>1 ORDER BY id LIMIT 1").fetchone()
    c.execute("UPDATE club SET budget=1000000 WHERE id=?", (int(buyer["id"]),))
    c.execute("UPDATE player SET transfer_listed=1,contract_years=3 WHERE id=?", (int(own["id"]),))
    c.commit(); c.close()
    buyer_before = 1000000
    sale_mid = insert_msg("transfer_sale", "Offre reçue • " + buyer["name"], "Test",
                          "2026-08-12",
                          {"player_id": int(own["id"]), "player_name": f"{own['first_name']} {own['last_name']}",
                           "buyer_id": int(buyer["id"]), "buyer_name": buyer["name"],
                           "fee": 10000, "buyer_limit": 22000})
    w.refresh_manager_message_queue(app.db().execute("SELECT * FROM manager_message ORDER BY id DESC LIMIT 400").fetchall())
    w.counter_terms_dialog = lambda *a, **k: {"amount": 18000, "years": None}
    w.resolve_manager_message("counter", sale_mid)
    c = app.db()
    counter = c.execute("SELECT * FROM manager_message WHERE kind='transfer_sale_counter' ORDER BY id DESC LIMIT 1").fetchone()
    c.close()
    assert counter is not None and counter["status"] == "waiting", dict(counter) if counter else None
    c = app.db(); w.process_due_manager_messages(c, str(counter["due_date"])); c.commit()
    row = c.execute("SELECT * FROM manager_message WHERE id=?", (int(counter["id"]),)).fetchone(); c.close()
    d = data_of(row)
    assert row["status"] == "ready", row["status"]
    assert d.get("outcome") == "buyer_accepted", d
    assert int(d.get("final_fee") or 0) == 18000, d
    assert "Clique ACCEPTER" in row["body"], row["body"]
    assert w._message_is_actionable(row), "la contre-offre acceptée doit rester actionnable"
    c = app.db()
    assert int(c.execute("SELECT club_id FROM player WHERE id=?", (int(own["id"]),)).fetchone()["club_id"]) == 1
    assert int(c.execute("SELECT budget FROM club WHERE id=?", (int(buyer["id"]),)).fetchone()["budget"]) == buyer_before
    c.close()
    cards = cards_for_player(own["last_name"])
    assert cards, "carte du dossier de vente absente"
    labels = [b.text() for b in cards[0].findChildren(QPushButton)]
    assert "ACCEPTER" in labels, labels
    w.refresh_manager_message_queue(list(app.db().execute("SELECT * FROM manager_message ORDER BY id DESC LIMIT 400").fetchall()))
    w._resolve_message(int(counter["id"]), "accept"); q.processEvents()
    c = app.db()
    row = c.execute("SELECT * FROM manager_message WHERE id=?", (int(counter["id"]),)).fetchone()
    pclub = int(c.execute("SELECT club_id FROM player WHERE id=?", (int(own["id"]),)).fetchone()["club_id"])
    our_b = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"])
    buyer_after = int(c.execute("SELECT budget FROM club WHERE id=?", (int(buyer["id"]),)).fetchone()["budget"])
    c.close()
    assert pclub == int(buyer["id"]), pclub
    assert buyer_after == buyer_before - 18000, (buyer_before, buyer_after)
    assert our_b == 100000000 + 18000, our_b
    assert row["status"] == "handled" and data_of(row).get("outcome") == "accepted", (row["status"], row["action_data"])
    assert not cards_for_player(own["last_name"]), "dossier soldé encore affiché actif"
    print("1) contre-offre de vente : acceptée par l'acheteur -> vente finalisée et payée")

    # ================================================================ 2) achat d'un joueur listé
    c = app.db()
    target = c.execute("""SELECT p.*,c.name club_name FROM player p JOIN club c ON c.id=p.club_id
                          WHERE p.club_id<>1 AND p.is_free_agent=0 AND COALESCE(p.retired,0)=0
                            AND COALESCE(p.loan_from_club,0)=0 AND p.market_value BETWEEN 8000 AND 120000
                          ORDER BY p.id LIMIT 1""").fetchone()
    assert target is not None
    c.execute("UPDATE player SET transfer_listed=1,contract_years=2,precontract_club=0 WHERE id=?", (int(target["id"]),))
    c.commit()
    season, keys = w.market_pricing_context(c)
    ask = int(app.player_ask_price(target, season=season, key_player=int(target["id"]) in keys) or 0)
    ask = max(ask, int(target["market_value"] or 0), 1000)
    seller_id = int(target["club_id"])
    seller_before = int(c.execute("SELECT budget FROM club WHERE id=?", (seller_id,)).fetchone()["budget"])
    c.close()
    our_before = 100000000 + 18000
    assert w.submit_market_offer(int(target["id"]), ask, 3, player_salary=900)
    c = app.db()
    mo = c.execute("SELECT * FROM manager_message WHERE kind='market_offer' ORDER BY id DESC LIMIT 1").fetchone()
    c.close()
    c = app.db(); w.process_due_manager_messages(c, str(mo["due_date"])); c.commit()
    row = c.execute("SELECT * FROM manager_message WHERE id=?", (int(mo["id"]),)).fetchone()
    d = data_of(row)
    c.close()
    assert row["status"] == "ready" and d.get("outcome") == "seller_accepted", (row["status"], d)
    assert "Confirme le contrat" in row["body"], row["body"]
    assert w._message_is_actionable(row), "l'accord vendeur doit être confirmable dans la messagerie"
    cards = cards_for_player(target["last_name"])
    assert cards and "ACCEPTER" in [b.text() for b in cards[0].findChildren(QPushButton)]
    w.refresh_manager_message_queue(list(app.db().execute("SELECT * FROM manager_message ORDER BY id DESC LIMIT 400").fetchall()))
    w._resolve_message(int(mo["id"]), "accept"); q.processEvents()
    c = app.db()
    row = c.execute("SELECT * FROM manager_message WHERE id=?", (int(mo["id"]),)).fetchone()
    arr = c.execute("SELECT * FROM manager_message WHERE kind='transfer_arrival' AND status='waiting' AND action_data LIKE ? ORDER BY id DESC LIMIT 1",
                    (f'%{int(target["id"])}%',)).fetchone()
    seller_mid = int(c.execute("SELECT budget FROM club WHERE id=?", (seller_id,)).fetchone()["budget"])
    our_mid = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"])
    pclub = int(c.execute("SELECT club_id FROM player WHERE id=?", (int(target["id"]),)).fetchone()["club_id"])
    c.close()
    assert row["status"] == "handled" and data_of(row).get("outcome") == "accepted", (row["status"], row["action_data"])
    assert arr is not None and arr["due_date"] > row["created_date"], "arrivée différée attendue"
    assert pclub == seller_id, "le joueur ne bouge qu'à la date d'arrivée"
    assert our_mid == our_before - ask, (our_mid, our_before, ask)
    assert seller_mid == seller_before + ask, (seller_mid, seller_before, ask)
    ad = data_of(arr)
    assert int(ad.get("final_fee") or ad.get("fee") or 0) == ask
    c = app.db(); w.process_due_manager_messages(c, str(arr["due_date"])); c.commit()
    prow = c.execute("SELECT * FROM player WHERE id=?", (int(target["id"]),)).fetchone()
    arr_after = c.execute("SELECT * FROM manager_message WHERE id=?", (int(arr["id"]),)).fetchone()
    c.close()
    signup = app.db().execute("SELECT division,reputation FROM club WHERE id=1").fetchone()
    demand, _ = app.player_salary_demand(target, signup)
    assert int(prow["club_id"] or 0) == 1 and int(prow["salary"] or 0) >= demand, (prow["club_id"], prow["salary"], demand)
    assert int(prow["contract_years"] or 0) == 3, prow["contract_years"]
    assert data_of(arr_after).get("outcome") == "completed", arr_after["action_data"]
    print("2) joueur listé : accord confirmé, indemnité réglée, arrivée honorée au salaire demandé")

    # ================================================================ 3) joueur libre signé ailleurs : dossier verrouillé
    c = app.db()
    free = c.execute("SELECT * FROM player WHERE is_free_agent=1 AND COALESCE(retired,0)=0 ORDER BY id LIMIT 1").fetchone()
    riv = c.execute("SELECT id,name FROM club WHERE id<>1 ORDER BY id DESC LIMIT 1").fetchone()
    c.execute("UPDATE player SET club_id=?,is_free_agent=0,contract_years=2,salary=1500 WHERE id=?",
              (int(riv["id"]), int(free["id"])))
    c.commit()
    own2 = c.execute("""SELECT * FROM player WHERE club_id=1 AND id<>? AND COALESCE(loan_from_club,0)=0
                        ORDER BY id LIMIT 1""", (int(own["id"]),)).fetchone()
    c.close()
    fa_mid = insert_msg("free_agent_contract", "Mercato • signature manquée", "Test", "2026-08-10",
                        {"player_id": int(free["id"]), "player_name": f"{free['first_name']} {free['last_name']}",
                         "offer_salary": 1000, "offer_years": 2, "outcome": "rival", "rival_club": riv["name"]},
                        status="ready", ready=True)
    c = app.db(); budget_before = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"]); c.close()
    w.refresh_manager_message_queue(list(app.db().execute("SELECT * FROM manager_message ORDER BY id DESC LIMIT 400").fetchall()))
    w._resolve_message(fa_mid, "accept"); q.processEvents()
    c = app.db()
    prow = c.execute("SELECT club_id,is_free_agent,salary FROM player WHERE id=?", (int(free["id"]),)).fetchone()
    budget_after = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"])
    row = c.execute("SELECT * FROM manager_message WHERE id=?", (fa_mid,)).fetchone()
    c.close()
    assert int(prow["club_id"]) == int(riv["id"]) and int(prow["is_free_agent"] or 0) == 0, dict(prow)
    assert int(prow["salary"] or 0) == 1500, prow["salary"]
    assert budget_after == budget_before, (budget_before, budget_after)
    assert row["status"] == "handled", row["status"]
    # Prolongation interne marquée "signé ailleurs" : carte inactive, aucun bouton d'action.
    co_mid = insert_msg("contract_offer", "Contrat • signature manquée", "Test", "2026-08-10",
                        {"player_id": int(own2["id"]), "player_name": f"{own2['first_name']} {own2['last_name']}",
                         "offer_salary": 1200, "offer_years": 2, "outcome": "rival", "rival_club": riv["name"]})
    cards = cards_for_player(own2["last_name"])
    assert not cards, "un contrat interne 'signé ailleurs' ne doit pas rester actif"
    print("3) joueur libre signé ailleurs : contrat impossible à signer, dossier clos")

    # ================================================================ 4) vente hors mercato : départ programmé visible
    set_date("2026-10-15")
    c = app.db()
    own3 = c.execute("""SELECT * FROM player WHERE club_id=1 AND id NOT IN (?,?)
                        AND COALESCE(loan_from_club,0)=0 AND COALESCE(retired,0)=0
                        ORDER BY id LIMIT 1""", (int(own["id"]), int(own2["id"]))).fetchone()
    buyer3 = c.execute("SELECT id,name FROM club WHERE id<>1 ORDER BY id DESC LIMIT 1 OFFSET 1").fetchone()
    c.execute("UPDATE club SET budget=500000 WHERE id=?", (int(buyer3["id"]),))
    c.execute("UPDATE player SET transfer_listed=1,contract_years=2 WHERE id=?", (int(own3["id"]),))
    c.commit(); c.close()
    sale3 = insert_msg("transfer_sale", "Offre reçue • " + buyer3["name"], "Test", "2026-10-17",
                       {"player_id": int(own3["id"]), "player_name": f"{own3['first_name']} {own3['last_name']}",
                        "buyer_id": int(buyer3["id"]), "buyer_name": buyer3["name"], "fee": 25000, "buyer_limit": 30000})
    w.refresh_manager_message_queue(list(app.db().execute("SELECT * FROM manager_message ORDER BY id DESC LIMIT 400").fetchall()))
    w._resolve_message(sale3, "accept"); q.processEvents()
    c = app.db()
    row = c.execute("SELECT * FROM manager_message WHERE id=?", (sale3,)).fetchone()
    dep = c.execute("SELECT * FROM manager_message WHERE kind='transfer_departure' AND status='waiting' ORDER BY id DESC LIMIT 1").fetchone()
    pclub = int(c.execute("SELECT club_id FROM player WHERE id=?", (int(own3["id"]),)).fetchone()["club_id"])
    c.close()
    d = data_of(row)
    assert row["status"] == "handled" and d.get("deferred") and d.get("effective_date") == "2027-01-01", d
    assert dep is not None and dep["due_date"] == "2027-01-01", dict(dep) if dep else None
    assert pclub == 1, "le joueur reste au club jusqu'à l'ouverture"
    cards = cards_for_player(own3["last_name"])
    assert cards, "le départ programmé doit rester visible dans les offres"
    labels = [lab.text() for lab in cards[0].findChildren(QLabel)] + [b.text() for b in cards[0].findChildren(QPushButton)]
    assert any("DÉPART PROGRAMMÉ" in t for t in labels), labels
    assert "ACCEPTER" not in labels and "REFUSER" not in labels and "CONTRE" not in labels, labels
    c = app.db(); w.process_due_manager_messages(c, "2027-01-01"); c.commit()
    prow = c.execute("SELECT club_id FROM player WHERE id=?", (int(own3["id"]),)).fetchone()
    dep_after = c.execute("SELECT * FROM manager_message WHERE id=?", (int(dep["id"]),)).fetchone()
    c.close()
    assert int(prow["club_id"]) == int(buyer3["id"]), dict(prow)
    assert data_of(dep_after).get("outcome") == "completed", dep_after["action_data"]
    assert not cards_for_player(own3["last_name"]), "joueur parti : plus de carte active"
    print("4) vente hors mercato : départ programmé visible et actif -> exécuté à l'ouverture")

    # ================================================================ 5) panneau marché : une seule logique d'affichage
    set_date("2026-08-10")
    w.show_page(7); q.processEvents()
    c = app.db()
    exp = c.execute("""SELECT * FROM player WHERE club_id<>1 AND is_free_agent=0 AND COALESCE(retired,0)=0
                       AND COALESCE(loan_from_club,0)=0 AND contract_years<=1 AND COALESCE(precontract_club,0)=0
                       ORDER BY id LIMIT 1""").fetchone()
    c.close()
    assert exp is not None
    w.mercato_search.setText(exp["last_name"]); w.refresh_market_only(reset_page=True); q.processEvents()
    row_idx = -1
    for r in range(w.market_table.rowCount()):
        it = w.market_table.item(r, 2)
        if it is not None and int(it.data(Qt.UserRole) or 0) == int(exp["id"]):
            row_idx = r; break
    assert row_idx >= 0, "cible introuvable dans le marché filtré"
    w.market_table.selectRow(row_idx); q.processEvents()
    w.update_market_compare(); q.processEvents()
    label_before = w.offer_type_label.text(); amount_before = w.offer_amount.value()
    salary_before = w.transfer_salary_spin.value(); pre_before = not w.precontract_btn.isHidden()
    assert "PRIX DEMANDÉ" in label_before, label_before
    assert pre_before, "bouton pré-contrat attendu pour un joueur en fin de contrat"
    w.refresh_market_only(reset_page=False); q.processEvents()
    assert w.offer_type_label.text() == label_before, (w.offer_type_label.text(), label_before)
    assert w.offer_amount.value() == amount_before, (w.offer_amount.value(), amount_before)
    assert w.transfer_salary_spin.value() == salary_before
    assert (not w.precontract_btn.isHidden()) == pre_before
    assert exp["last_name"] in w.market_selected_name.text(), w.market_selected_name.text()
    # Panneau latéral d'offre : défilable verticalement, jamais de débordement horizontal.
    if hasattr(w, "market_side_panel"):
        if not w.market_side_panel.isVisible():
            w._toggle_market_detail(); q.processEvents()
        inner = w.market_side_panel.widget(); vp = w.market_side_panel.viewport()
        assert inner.width() <= vp.width() + 2, (inner.width(), vp.width())
        assert w.market_side_panel.horizontalScrollBar().maximum() == 0
        w._toggle_market_detail(); q.processEvents()
    # Un joueur prêté chez un club IA n'apparaît plus dans le marché.
    c = app.db()
    loaned_ai = c.execute("""SELECT id FROM player WHERE club_id<>1 AND is_free_agent=0
                             AND COALESCE(loan_from_club,0)=0 ORDER BY id LIMIT 1""").fetchone()
    other_id = int(c.execute("SELECT id FROM club WHERE id<>1 ORDER BY id LIMIT 1").fetchone()["id"])
    c.execute("UPDATE player SET loan_from_club=? WHERE id=?", (other_id, int(loaned_ai["id"])))
    c.commit(); c.close()
    w.mercato_search.clear(); w.refresh_market_only(reset_page=True); q.processEvents()
    ids = {int(p["id"]) for p in w._market_rows}
    assert int(loaned_ai["id"]) not in ids, "un joueur prêté ne doit pas être proposé au transfert"
    print("5) panneau marché : prix demandé/salaire/pré-contrat stables après rafraîchissement ; prêtés exclus")

    # ================================================================ 6) offres IA : prêtés / pré-signés / cibles réservées protégés
    c = app.db()
    own_loan = c.execute("""SELECT * FROM player WHERE club_id=1 AND COALESCE(loan_from_club,0)=0
                            AND COALESCE(retired,0)=0 AND id NOT IN (?,?,?)
                            ORDER BY id LIMIT 1""", (int(own["id"]), int(own2["id"]), int(own3["id"]))).fetchone()
    c.execute("UPDATE player SET loan_from_club=?,transfer_listed=1,loan_until_season=(SELECT season FROM club WHERE id=1) WHERE id=?",
              (other_id, int(own_loan["id"])))
    c.execute("DELETE FROM manager_message WHERE kind='transfer_sale'")
    c.commit(); c.close()
    rng_state = random.getstate()
    random.seed(1234)
    with mock.patch.object(app.random, "random", return_value=0.0):
        for _ in range(80):
            c = app.db(); w.generate_transfer_interest(c, "2026-08-10"); c.commit(); c.close()
    random.setstate(rng_state)
    c = app.db()
    bad = c.execute("""SELECT COUNT(*) n FROM manager_message WHERE kind='transfer_sale'
                       AND status IN ('waiting','ready') AND action_data LIKE ?""",
                    (f'%"player_id": {int(own_loan["id"])}%',)).fetchone()["n"]
    assert int(bad) == 0, "offre IA émise pour un joueur prêté chez nous"
    # Restaure le joueur prêté.
    c.execute("UPDATE player SET loan_from_club=0,loan_until_season=0 WHERE id=?", (int(own_loan["id"]),))
    # Club IA dédié : 3 joueurs protégés (prêté, pré-signé, cible réservée), tous les autres hors critères.
    club_a = c.execute("""SELECT c.id FROM club c WHERE c.id<>1 AND
                          (SELECT COUNT(*) FROM player p WHERE p.club_id=c.id AND p.is_free_agent=0)>=3
                          ORDER BY c.id LIMIT 1""").fetchone()
    ca = int(club_a["id"])
    prot = c.execute("""SELECT id FROM player WHERE club_id=? AND is_free_agent=0 AND COALESCE(retired,0)=0
                        ORDER BY id LIMIT 3""", (ca,)).fetchall()
    proto_ids = [int(r["id"]) for r in prot]
    other_club = int(c.execute("SELECT id FROM club WHERE id<>1 AND id<>? ORDER BY id LIMIT 1", (ca,)).fetchone()["id"])
    c.execute("""UPDATE player SET contract_years=4 WHERE club_id=? AND id NOT IN (?,?,?)""",
              (ca, proto_ids[0], proto_ids[1], proto_ids[2]))
    c.execute("UPDATE player SET contract_years=1,loan_from_club=?,precontract_club=0,transfer_listed=0 WHERE id=?",
              (other_club, proto_ids[0]))
    c.execute("UPDATE player SET contract_years=1,loan_from_club=0,precontract_club=1,precontract_from=?,precontract_salary=1500,precontract_years=2,transfer_listed=0 WHERE id=?",
              (ca, proto_ids[1]))
    c.execute("UPDATE player SET contract_years=1,loan_from_club=0,precontract_club=0,transfer_listed=0 WHERE id=?",
              (proto_ids[2],))
    c.commit()
    decoy = proto_ids[2]
    # Message d'arrivée en attente pour réserver la cible 3.
    app.queue_manager_message(c, "transfer_arrival", "Recrutement • arrivée annoncée", "Test",
                              "2026-08-10", "2026-08-13",
                              {"player_id": decoy, "fee": 1000, "salary": 900, "years": 3,
                               "club_name": "X", "player_name": "Cible réservée", "seller_club_id": ca}, is_read=False)
    c.commit(); c.close()
    with mock.patch.object(app.random, "random", return_value=0.0):
        c = app.db(); w.generate_transfer_market_listings(c, "2026-08-10"); c.commit(); c.close()
    c = app.db()
    flags = {int(r["id"]): int(r["transfer_listed"] or 0) for r in
             c.execute("SELECT id,transfer_listed FROM player WHERE id IN (?,?,?)", tuple(proto_ids)).fetchall()}
    c.close()
    assert all(v == 0 for v in flags.values()), ("joueurs protégés listés", flags)
    # Marché IA-IA : la cible réservée et le joueur pré-signé ne sont jamais achetés.
    c = app.db()
    c.execute("UPDATE player SET transfer_listed=0 WHERE club_id<>1")
    c.execute("UPDATE player SET transfer_listed=1 WHERE id IN (?,?)", (proto_ids[1], proto_ids[2]))
    c.commit(); c.close()
    with mock.patch.object(ai_finance.random, "random", return_value=0.0):
        c = app.db()
        for _ in range(4):
            ai_finance.process_ai_transfer_market(w, c, "2026-08-12")
        c.commit()
        clubs = {int(r["id"]): int(r["club_id"]) for r in
                 c.execute("SELECT id,club_id FROM player WHERE id IN (?,?)", (proto_ids[1], proto_ids[2])).fetchall()}
        c.close()
    assert clubs[proto_ids[1]] == ca and clubs[proto_ids[2]] == ca, ("protégés vendus par l'IA", clubs)
    print("6) offres IA / listings / marché IA-IA : prêtés, pré-signés et cibles réservées protégés")

    # ================================================================ 7) pré-contrats : prêté interdit + messages nettoyés
    set_date("2027-01-15")
    w.show_game_message = lambda self, *a, **k: True
    c = app.db()
    loaned_foreign = c.execute("""SELECT * FROM player WHERE club_id<>1 AND is_free_agent=0
                                  AND COALESCE(retired,0)=0 AND contract_years<=1
                                  ORDER BY id LIMIT 1""").fetchone()
    c.execute("UPDATE player SET loan_from_club=2 WHERE id=?", (int(loaned_foreign["id"]),))
    pre_target = c.execute("""SELECT * FROM player WHERE club_id<>1 AND is_free_agent=0
                              AND COALESCE(retired,0)=0 AND contract_years<=1 AND id NOT IN (?,?)
                              AND COALESCE(loan_from_club,0)=0 AND COALESCE(precontract_club,0)=0
                              ORDER BY id LIMIT 1""", (int(loaned_foreign["id"]), int(decoy))).fetchone()
    c.commit(); c.close()
    assert pre_target is not None
    w.counter_terms_dialog = lambda *a, **k: {"amount": 2100, "years": 2}
    assert w.sign_precontract(int(loaned_foreign["id"])) is False, "pré-contrat interdit pour un joueur prêté"
    c = app.db()
    assert c.execute("SELECT COUNT(*) n FROM precontract_offer WHERE player_id=?", (int(loaned_foreign["id"]),)).fetchone()["n"] == 0
    c.close()
    assert w.sign_precontract(int(pre_target["id"])) is True
    c = app.db()
    offer = c.execute("SELECT * FROM precontract_offer WHERE player_id=? AND status='waiting'", (int(pre_target["id"]),)).fetchone()
    c.close()
    calling = [r for r in app.db().execute("SELECT id,action_data FROM manager_message WHERE kind='club_news' AND status='waiting'").fetchall()
               if int(json.loads(r["action_data"] or "{}").get("offer_id") or 0) == int(offer["id"])]
    assert calling, "message d'offre de pré-contrat en attente attendu"
    c = app.db()
    assert w.finalize_precontract(c, offer, True, counter_salary=0) is True
    c.commit()
    closed = [r for r in c.execute("SELECT id,action_data FROM manager_message WHERE kind='club_news' AND status='waiting'").fetchall()
              if int(json.loads(r["action_data"] or "{}").get("offer_id") or 0) == int(offer["id"])]
    signed = c.execute("SELECT * FROM manager_message WHERE title='Pré-contrat signé' ORDER BY id DESC LIMIT 1").fetchone()
    c.close()
    assert not closed, "l'ancien message d'offre doit être clos après décision"
    assert signed is not None and signed["status"] == "ready", dict(signed) if signed else None
    c = app.db(); w.process_due_manager_messages(c, str(offer["decision_date"])); c.commit()
    ghost = c.execute("""SELECT COUNT(*) n FROM manager_message WHERE title='Pré-contrat • offre envoyée'
                         AND status IN ('waiting','ready') AND action_data LIKE ?""",
                      (f'%{int(pre_target["id"])}%',)).fetchone()["n"]
    c.close()
    assert int(ghost) == 0, "aucune relance fantôme de l'offre de pré-contrat"
    print("7) pré-contrats : joueur prêté refusé, message d'offre clos, aucun doublon à l'échéance")

    # ================================================================ 8) prêt sortant : éligibilité revérifiée à la réponse
    set_date("2026-08-10")
    c = app.db()
    young = c.execute("""SELECT * FROM player WHERE club_id=1 AND age<=22 AND COALESCE(loan_from_club,0)=0
                         AND COALESCE(retired,0)=0 AND injury_days=0 AND injury_matches=0 ORDER BY age, id LIMIT 1""").fetchone()
    c.execute("UPDATE player SET age=19 WHERE id=?", (int(young["id"]),))
    c.execute("DELETE FROM manager_message WHERE kind IN ('loan_out_request','transfer_sale','transfer_sale_counter') AND action_data LIKE ?",
              (f'%{int(young["id"])}%',))
    c.commit(); c.close()
    cands = loan_engine.loan_candidates(app.db(), int(young["id"]))
    assert cands, "aucun club candidat pour le prêt"
    assert loan_engine.request_loan_out(w, int(young["id"]), int(cands[0]["id"]), "ROTATION") is True
    c = app.db()
    lm = c.execute("SELECT * FROM manager_message WHERE kind='loan_out_request' ORDER BY id DESC LIMIT 1").fetchone()
    c.execute("UPDATE player SET age=28 WHERE id=?", (int(young["id"]),))
    c.execute("UPDATE manager_message SET due_date=? WHERE id=?", (w._current_date(c), int(lm["id"])))
    c.commit()
    w.process_due_manager_messages(c, w._current_date(c)); c.commit()
    lm2 = c.execute("SELECT * FROM manager_message WHERE id=?", (int(lm["id"]),)).fetchone()
    pclub = int(c.execute("SELECT club_id FROM player WHERE id=?", (int(young["id"]),)).fetchone()["club_id"])
    c.close()
    assert data_of(lm2).get("outcome") == "refused", lm2["action_data"]
    assert pclub == 1, "un joueur devenu inéligible ne part pas en prêt"
    print("8) prêt sortant : refusé proprement si le joueur n'est plus éligible")

    # ================================================================ 9) une seule négociation par joueur
    c = app.db()
    t_off = c.execute("""SELECT * FROM player WHERE club_id<>1 AND is_free_agent=0 AND COALESCE(retired,0)=0
                         AND COALESCE(loan_from_club,0)=0 AND contract_years>=2 AND id<>?
                         ORDER BY id LIMIT 1""", (int(loaned_foreign["id"]),)).fetchone()
    c.execute("UPDATE player SET precontract_club=0 WHERE id=?", (int(t_off["id"]),))
    c.commit()
    c.execute("DELETE FROM manager_message WHERE status IN ('waiting','ready') AND kind IN ('market_offer','loan_request','free_agent_contract','transfer_arrival') AND action_data LIKE ?",
              (f'%{int(t_off["id"])}%',))
    app.queue_manager_message(c, "market_offer", "Offre en cours", "Test", w._current_date(c), w._current_date(c),
                              {"player_id": int(t_off["id"]), "club_id": int(t_off["club_id"]),
                               "player_name": "Test", "bid": 1000, "seller_ask": 2000,
                               "offer_salary": 900, "offer_years": 2}, is_read=True)
    c.commit(); c.close()
    assert w.request_loan(int(t_off["id"])) is False, "prêt interdit pendant une offre de transfert"
    c = app.db()
    assert c.execute("SELECT COUNT(*) n FROM manager_message WHERE kind='loan_request' AND action_data LIKE ?",
                     (f'%{int(t_off["id"])}%',)).fetchone()["n"] == 0
    c.execute("DELETE FROM manager_message WHERE kind='market_offer' AND action_data LIKE ?", (f'%{int(t_off["id"])}%',))
    c.execute("DELETE FROM manager_message WHERE kind='loan_request' AND action_data LIKE ?", (f'%{int(t_off["id"])}%',))
    app.queue_manager_message(c, "loan_request", "Prêt en cours", "Test", w._current_date(c), w._current_date(c),
                              {"player_id": int(t_off["id"]), "from_club": int(t_off["club_id"]),
                               "player_name": "Test"}, is_read=True)
    c.commit(); c.close()
    assert w.submit_market_offer(int(t_off["id"]), 5000, 2, 900) is False, "offre interdite pendant une demande de prêt"
    c = app.db()
    assert c.execute("SELECT COUNT(*) n FROM manager_message WHERE kind='market_offer' AND action_data LIKE ?",
                     (f'%{int(t_off["id"])}%',)).fetchone()["n"] == 0
    c.close()
    print("9) une seule négociation active par joueur (offre / prêt / pré-contrat)")

    # ================================================================ 10) offre retirée si l'acheteur n'a plus les moyens
    c = app.db()
    own4 = c.execute("""SELECT * FROM player WHERE club_id=1 AND COALESCE(loan_from_club,0)=0
                        AND COALESCE(retired,0)=0 AND injury_matches<=0
                        ORDER BY id LIMIT 1""").fetchone()
    broke = c.execute("SELECT id,name FROM club WHERE id<>1 ORDER BY id LIMIT 1 OFFSET 2").fetchone()
    c.execute("UPDATE club SET budget=0 WHERE id=?", (int(broke["id"]),))
    c.execute("UPDATE player SET transfer_listed=1 WHERE id=?", (int(own4["id"]),))
    c.commit(); c.close()
    m10 = insert_msg("transfer_sale", "Offre reçue • " + broke["name"], "Test", "2026-08-13",
                     {"player_id": int(own4["id"]), "player_name": f"{own4['first_name']} {own4['last_name']}",
                      "buyer_id": int(broke["id"]), "buyer_name": broke["name"], "fee": 9000, "buyer_limit": 10000})
    w.refresh_manager_message_queue(list(app.db().execute("SELECT * FROM manager_message ORDER BY id DESC LIMIT 400").fetchall()))
    w._resolve_message(m10, "accept"); q.processEvents()
    c = app.db()
    row = c.execute("SELECT * FROM manager_message WHERE id=?", (m10,)).fetchone()
    pclub = int(c.execute("SELECT club_id FROM player WHERE id=?", (int(own4["id"]),)).fetchone()["club_id"])
    c.close()
    assert row["status"] == "handled" and data_of(row).get("outcome") == "cancelled", (row["status"], row["action_data"])
    assert pclub == 1
    assert not cards_for_player(own4["last_name"]), "offre retirée : plus de carte active"
    print("10) offre retirée si l'acheteur n'a plus les moyens : dossier classé proprement")

    w.close(); q.processEvents()
finally:
    shutil.rmtree(TMP, ignore_errors=True)

size = os.path.getsize(r"C:\FM2027V2\data\error.log")
assert size == 0, size
print("OK Audit du système de transferts")
print("RESULT: ALL OK")
