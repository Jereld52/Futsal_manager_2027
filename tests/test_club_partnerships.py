# -*- coding: utf-8 -*-
"""Partenariats de clubs : création (3 max), aide annuelle FIXE versée
automatiquement en fin de saison (le plus grand club aide le plus petit),
liste de candidats courte et pertinente (gros ↔ petits), dialogue validable,
prêts facilités dans les deux sens, onglet PARTENARIATS et migration vieux saves."""
import json
import os
import random
import shutil
import sys
import tempfile
from datetime import timedelta

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app
import partnerships
from loan_engine import loan_candidates, request_loan_out, recall_loaned_player
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog
from PySide6.QtTest import QTest

q = QApplication.instance() or QApplication([])
CAPS = r"C:\FM2027V2\tests\captures"
os.makedirs(CAPS, exist_ok=True)
TMP = tempfile.mkdtemp(prefix="fm_partners_")
try:
    os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
    DB = os.path.join(TMP, "saves", "p.db")
    app.SAVE_DIR = os.path.join(TMP, "saves"); app.DEFAULT_DB_PATH = DB; app.DB_PATH = DB
    app.DATA_DIR = TMP; app.BASE_DIR = TMP; app.OPTIONS_FILE = os.path.join(TMP, "game_options.json")
    app.active_save_path = lambda: DB
    app.set_active_save_path = lambda p: None
    app.init_db(fresh_universe=True, selected_division=2,
                identity={"name": "Partenaires FC", "arena_name": "Halle",
                          "color1": "#2f6fed", "color2": "#14171f", "division": 2})
    random.seed(20261227)
    q.setStyleSheet(app.style_for_theme("Nuit violette"))
    old_exec = app.QDialog.exec
    app.QDialog.exec = lambda dlg, *a, **k: 1 if "Avant-match" in dlg.windowTitle() else 0
    app.MainWindow.show_game_message = lambda self, *a, **k: True
    try:
        w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
        w.resize(1600, 900); w.show(); q.processEvents()
        w.activate_career(DB); q.processEvents()
        w.app_stack.setCurrentWidget(w.game_shell); q.processEvents()

        # ------------------------------------------------------------ 1) socle & règles
        c = app.db()
        partnerships.ensure_schema(c)
        clubs = [x for x in partnerships.available_clubs(c) if int(x["division"] or 6) >= 2]
        assert len(clubs) >= 10, len(clubs)
        pick = [int(clubs[i]["id"]) for i in (0, 1, 2, 3)]
        today = c.execute('SELECT "current_date" d FROM career WHERE id=1').fetchone()["d"]
        c.execute("UPDATE club SET budget=1000000, reputation=50, division=2 WHERE id=1")
        c.execute("UPDATE club SET budget=100000, reputation=15, division=6 WHERE id=?", (pick[0],))
        c.execute("UPDATE club SET budget=120000, reputation=12, division=6 WHERE id=?", (pick[1],))
        c.execute("UPDATE club SET reputation=30, division=4 WHERE id=?", (pick[2],))
        c.commit()
        ok, msg = partnerships.create_partnership(c, pick[0], "sportif", today)
        assert ok, msg
        assert not partnerships.create_partnership(c, pick[0], "financier", today)[0]
        assert not partnerships.create_partnership(c, pick[0] + 999999 if False else 1, "sportif", today)[0]
        assert not partnerships.create_partnership(c, pick[1], "inconnu", today)[0]
        ok2, msg2 = partnerships.create_partnership(c, pick[1], "financier", today)
        assert ok2, msg2
        ok3, msg3 = partnerships.create_partnership(c, pick[2], "complet", today)
        assert ok3, msg3
        ok4, msg4 = partnerships.create_partnership(c, pick[3], "sportif", today)
        assert not ok4 and "maximum" in msg4.lower(), msg4
        c.commit()
        rows = partnerships.partnership_rows(c)
        assert len(rows) == 3 and {str(r["kind"]) for r in rows} == {"sportif", "financier", "complet"}
        assert int(rows[0]["relation"] or 0) == 55
        # Aide annuelle fixe stockée à la création (gros club L2 -> petits L6/L4).
        for r in rows:
            exp_aid, exp_dir = partnerships.annual_aid_preview(2, 50, int(r["club_division"]), int(r["club_reputation"]), str(r["kind"]))
            assert int(r["annual_aid"] or 0) == exp_aid, (r["club_name"], int(r["annual_aid"] or 0), exp_aid)
            assert str(r["aid_direction"] or "") == exp_dir, (r["club_name"], r["aid_direction"], exp_dir)
            assert exp_aid > 0 and exp_dir == "out", (r["club_name"], exp_aid, exp_dir)
        print("1) partenariats : création sportif / financier / complet, aide annuelle fixe calculée, 4e refusé")

        # ------------------------------------------------------------ 2) aide annuelle automatique (fin de saison)
        # Le club du manager (L2) est le plus grand : il verse l'aide fixe aux petits clubs.
        c.execute("UPDATE club_partnership SET total_aid=0, last_aid_season=0")
        c.commit()
        host_b0 = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"] or 0)
        p0_b0 = int(c.execute("SELECT budget FROM club WHERE id=?", (pick[0],)).fetchone()["budget"] or 0)
        rep0 = int(c.execute("SELECT reputation FROM club WHERE id=1").fetchone()["reputation"] or 0)
        a0 = int(partnerships.get_partnership(c, pick[0])["annual_aid"] or 0)
        a1 = int(partnerships.get_partnership(c, pick[1])["annual_aid"] or 0)
        a2 = int(partnerships.get_partnership(c, pick[2])["annual_aid"] or 0)
        paid = partnerships.process_partnership_annual_aid(c, 1, today)
        c.commit()
        assert len(paid) == 3 and all(x["direction"] == "out" for x in paid), paid
        host_b1 = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"] or 0)
        p0_b1 = int(c.execute("SELECT budget FROM club WHERE id=?", (pick[0],)).fetchone()["budget"] or 0)
        assert host_b1 == host_b0 - (a0 + a1 + a2), (host_b0, host_b1, a0, a1, a2)
        assert p0_b1 == p0_b0 + a0, (p0_b0, p0_b1, a0)
        tx = c.execute("SELECT amount,label FROM finance_tx WHERE club_id=1 AND category='Partenariat' ORDER BY id DESC LIMIT 1").fetchone()
        assert tx and int(tx["amount"]) < 0 and "aide annuelle" in tx["label"].lower(), dict(tx) if tx else None
        # Même saison : jamais payée deux fois.
        assert partnerships.process_partnership_annual_aid(c, 1, today) == []
        # Saison suivante : versée à nouveau.
        paid2 = partnerships.process_partnership_annual_aid(c, 2, today)
        assert len(paid2) == 3, paid2
        c.commit()
        # Fin de partenariat : le montant cesse d'être versé.
        ok_e, msg_e = partnerships.end_partnership(c, pick[2])
        assert ok_e and partnerships.get_partnership(c, pick[2]) is None
        assert len(partnerships.process_partnership_annual_aid(c, 3, today)) == 2
        c.commit()
        # Petit club du manager (L6) avec un grand club (L1) : le grand club VERSE l'aide.
        big = c.execute("SELECT id,name FROM club WHERE id<>1 AND division=1 ORDER BY reputation DESC LIMIT 1").fetchone()
        big_id = int(big["id"])
        c.execute("UPDATE club SET division=6, reputation=10 WHERE id=1")
        c.commit()
        ok_b, msg_b = partnerships.create_partnership(c, big_id, "financier", today)
        assert ok_b, msg_b
        row_b = partnerships.get_partnership(c, big_id)
        exp_b, dir_b = partnerships.annual_aid_preview(6, 10, 1, 80, "financier")
        assert int(row_b["annual_aid"] or 0) == exp_b and str(row_b["aid_direction"]) == "in" and dir_b == "in", (dict(row_b), exp_b)
        mb0 = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"] or 0)
        bb0 = int(c.execute("SELECT budget FROM club WHERE id=?", (big_id,)).fetchone()["budget"] or 0)
        paid_in = partnerships.process_partnership_annual_aid(c, 4, today)
        c.commit()
        got = next((x for x in paid_in if int(x["partner_id"]) == big_id), None)
        assert got and got["direction"] == "in" and int(got["amount"]) == exp_b, (paid_in, exp_b)
        mb1 = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"] or 0)
        bb1 = int(c.execute("SELECT budget FROM club WHERE id=?", (big_id,)).fetchone()["budget"] or 0)
        delta = sum(int(x["amount"]) if x["direction"] == "in" else -int(x["amount"]) for x in paid_in)
        assert mb1 == mb0 + delta and bb1 == bb0 - exp_b, (mb0, mb1, bb0, bb1, exp_b, paid_in)
        tx_in = c.execute("SELECT amount,label FROM finance_tx WHERE club_id=1 AND category='Partenariat' AND label LIKE ? ORDER BY id DESC LIMIT 1",
                          (f"%aide annuelle de%{big['name']}%",)).fetchone()
        assert tx_in and int(tx_in["amount"]) == exp_b, dict(tx_in) if tx_in else None
        assert partnerships.end_partnership(c, big_id)[0]
        # Retour à la situation de départ (L2, réputation 50) pour la suite.
        c.execute("UPDATE club SET division=2, reputation=50 WHERE id=1")
        ok_new, msg_new = partnerships.create_partnership(c, pick[3], "sportif", today)
        assert ok_new, msg_new
        c.commit()
        print("2) aide annuelle fixe : versée par le grand club (out) ou au petit club (in), auto en fin de saison, jamais deux fois")

        # ------------------------------------------------------------ 3) prêts facilités (sortant)
        young = int(c.execute("""SELECT id FROM player WHERE club_id=1 AND is_free_agent=0
                                 ORDER BY age ASC, id ASC LIMIT 1""").fetchone()["id"])
        c.execute("UPDATE player SET age=19, loan_from_club=0, loan_until_season=0, loan_promise='', injury_days=0, injury_matches=0 WHERE id=?", (young,))
        c.execute("UPDATE club SET budget=1000000, reputation=50 WHERE id=1")
        c.commit()
        cands = loan_candidates(c, young)
        assert cands, "aucun candidat"
        partner_cand = next((x for x in cands if x["id"] == pick[3]), None)
        assert partner_cand and partner_cand.get("partner") is True, cands
        c.close()
        ok_req = request_loan_out(w, young, pick[3], "TITULAIRE")
        assert ok_req
        c = app.db()
        msg_row = c.execute("SELECT * FROM manager_message WHERE kind='loan_out_request' ORDER BY id DESC LIMIT 1").fetchone()
        assert msg_row
        c.execute("UPDATE manager_message SET due_date=? WHERE id=?", (today, int(msg_row["id"])))
        c.commit()
        w.process_due_manager_messages(c, today)
        msg_row = c.execute("SELECT * FROM manager_message WHERE id=?", (int(msg_row["id"]),)).fetchone()
        data = json.loads(msg_row["action_data"] or "{}")
        assert data.get("outcome") == "accepted", (data, [x["name"] for x in cands])
        prow = c.execute("SELECT club_id,loan_from_club FROM player WHERE id=?", (young,)).fetchone()
        assert int(prow["club_id"]) == pick[3] and int(prow["loan_from_club"]) == 1
        rp = partnerships.get_partnership(c, pick[3])
        assert int(rp["loans_sent"] or 0) == 1 and int(rp["relation"] or 0) >= 59, dict(rp)
        assert "partenariat" in (data.get("loan_reason") or "").lower() or "partenariat" in (msg_row["body"] or "").lower()
        c.commit(); c.close()
        assert recall_loaned_player(w, young)
        print("3) prêt sortant : club partenaire prioritaire et acceptation garantie (TITULAIRE), compteur/relation mis à jour")

        # ------------------------------------------------------------ 4) prêt entrant depuis un partenaire
        c = app.db()
        priority_ids = sorted(partnerships.loan_priority_partner_ids(c))
        assert priority_ids, "aucun partenaire sportif/complet"
        ph = ",".join("?" for _ in priority_ids)
        target = c.execute(f"""SELECT p.* FROM player p WHERE p.club_id IN ({ph}) AND COALESCE(p.is_free_agent,0)=0
                               AND COALESCE(p.retired,0)=0 AND COALESCE(p.loan_from_club,0)=0
                               AND COALESCE(p.contract_years,0)>1 AND p.age<=24
                               ORDER BY p.salary ASC LIMIT 1""", tuple(priority_ids)).fetchone()
        assert target is not None, "aucun joueur prêtable chez les partenaires"
        target_pid = int(target["id"]); from_club = int(target["club_id"])
        row_before = partnerships.get_partnership(c, from_club)
        received_before = int(row_before["loans_received"] or 0)
        c.close()
        assert w.request_loan(target_pid)
        c = app.db()
        msg_in = c.execute("SELECT * FROM manager_message WHERE kind='loan_request' ORDER BY id DESC LIMIT 1").fetchone()
        assert msg_in
        c.execute("UPDATE manager_message SET due_date=? WHERE id=?", (today, int(msg_in["id"])))
        c.commit()
        w.process_due_manager_messages(c, today)
        msg_in = c.execute("SELECT * FROM manager_message WHERE id=?", (int(msg_in["id"]),)).fetchone()
        data_in = json.loads(msg_in["action_data"] or "{}")
        assert data_in.get("outcome") == "accepted", (data_in, msg_in["title"])
        prow_in = c.execute("SELECT club_id,loan_from_club FROM player WHERE id=?", (target_pid,)).fetchone()
        assert int(prow_in["club_id"]) == 1 and int(prow_in["loan_from_club"]) == from_club
        row_after = partnerships.get_partnership(c, from_club)
        assert int(row_after["loans_received"] or 0) == received_before + 1, dict(row_after)
        assert "partenariat" in (data_in.get("loan_reason") or "").lower(), data_in
        c.commit(); c.close()
        print("4) prêt entrant : un partenaire prête son jeune en priorité (acceptation immédiate), compteur mis à jour")

        # ------------------------------------------------------------ 5) UI : onglet PARTENARIATS
        w.show_page(7); q.processEvents(); QTest.qWait(160); q.processEvents()
        tabs = w.mercato_tabs
        idx_partner = next(i for i in range(tabs.count()) if tabs.tabText(i) == "PARTENARIATS")
        tabs.setCurrentIndex(idx_partner); q.processEvents(); QTest.qWait(160); q.processEvents()
        w.refresh_partnerships_tab(); q.processEvents()
        assert w.partners_table.rowCount() == 3, w.partners_table.rowCount()
        assert w.partners_count.text() == "PARTENAIRES : 3 / 3", w.partners_count.text()
        assert not w.partners_new_btn.isEnabled(), "bouton nouveau partenariat actif alors que 3/3"
        headers = [w.partners_table.horizontalHeaderItem(i).text() for i in range(w.partners_table.columnCount())]
        for need in ("CLUB", "LIGUE", "TYPE", "RELATION", "AIDE / AN", "AIDE VERSÉE", "PRÊTS SORTIS", "PRÊTS ENTRANTS", "STATUT"):
            assert need in headers, headers
        # Plus de bouton manuel d'aide : montants fixes intégrés au partenariat.
        assert w.partners_aid_btn.isHidden() and w.partners_aid_amount.isHidden(), "bouton manuel d'aide encore visible"
        assert not w.partners_aid_btn.isEnabled() and not w.partners_aid_amount.isEnabled()
        ann_col = headers.index("AIDE / AN")
        assert any("€/an" in (w.partners_table.item(r, ann_col).text() if w.partners_table.item(r, ann_col) else "")
                   for r in range(w.partners_table.rowCount())), "colonne AIDE / AN vide"
        # Cibles prêtables (déterminisme : garantir un jeune prêtable chez un partenaire).
        _c = app.db()
        _tp = _c.execute("SELECT id FROM player WHERE club_id=? ORDER BY id LIMIT 1", (pick[3],)).fetchone()
        _c.execute("UPDATE player SET age=20, contract_years=3, loan_from_club=0, is_free_agent=0, retired=0 WHERE id=?", (int(_tp["id"]),))
        _c.commit(); _c.close()
        w.refresh_partnerships_tab(); q.processEvents()
        assert w.partners_targets_table.rowCount() >= 1, w.partners_targets_table.rowCount()
        assert not w.partners_targets_empty.isVisible()
        # Fin de partenariat depuis l'UI (sélection pick[0])
        r0 = next(r for r in range(w.partners_table.rowCount()) if w.partners_table.item(r, 0).data(Qt.UserRole) == pick[0])
        w.partners_table.selectRow(r0); q.processEvents()
        assert w.end_selected_partnership() is True
        assert w.partners_table.rowCount() == 2
        assert w.partners_new_btn.isEnabled()
        assert not w.grab().isNull()
        w.grab().save(os.path.join(CAPS, "partnerships_tab.png"))
        # Responsive 1360 : actions visibles
        w.resize(1360, 900); q.processEvents(); QTest.qWait(160); q.processEvents()
        w.show_page(7); tabs.setCurrentIndex(idx_partner); w.refresh_partnerships_tab(); q.processEvents(); QTest.qWait(160); q.processEvents()
        assert tabs.currentIndex() == idx_partner, tabs.currentIndex()
        assert w.partners_table.isVisible() and w.partners_new_btn.isVisible()
        assert w.partners_loan_out_btn.isVisible() and w.partners_loan_in_btn.isVisible()
        w.resize(1600, 900); q.processEvents(); QTest.qWait(120); q.processEvents()
        # Dialogue construit sans erreur (rejeté en environnement de test)
        old_exec2 = app.QDialog.exec
        app.QDialog.exec = lambda dlg, *a, **k: QDialog.Rejected
        try:
            assert w.open_partnership_dialog() is False
            assert w.open_loan_out_dialog(young) is False
        finally:
            app.QDialog.exec = old_exec2
        print("5) UI : onglet PARTENARIATS (3/3, AIDE / AN lisible, pas de bouton manuel, fin de partenariat, cibles prêtables)")

        # ------------------------------------------------------------ 5b) liste courte + dialogue validable
        c = app.db()
        recos_big = partnerships.recommended_clubs(c)
        assert 0 < len(recos_big) <= partnerships.RECOMMENDED_CLUBS_LIMIT, len(recos_big)
        assert all(int(x["division"] or 6) > 2 for x in recos_big[:6]), [(x["name"], x["division"]) for x in recos_big[:6]]
        c.execute("UPDATE club SET division=6, reputation=10 WHERE id=1")
        c.execute("UPDATE club SET division=2, reputation=50 WHERE id=1")  # test petit club
        c.execute("UPDATE club SET division=6, reputation=10 WHERE id=1")
        recos_small = partnerships.recommended_clubs(c)
        c.close()
        assert 0 < len(recos_small) <= partnerships.RECOMMENDED_CLUBS_LIMIT, len(recos_small)
        assert all(int(x["division"] or 6) < 6 for x in recos_small[:6]), [(x["name"], x["division"]) for x in recos_small[:6]]
        # Dialogue : validable (le 1er club recommandé est présélectionné).
        old_exec3 = app.QDialog.exec
        app.QDialog.exec = lambda dlg, *a, **k: QDialog.Accepted if dlg.windowTitle() == "Nouveau partenariat" else QDialog.Rejected
        try:
            assert w.open_partnership_dialog() is True, "le dialogue doit créer le partenariat"
        finally:
            app.QDialog.exec = old_exec3
        c = app.db(); c.execute("UPDATE club SET division=2, reputation=50 WHERE id=1"); c.commit(); c.close()
        print("5b) candidats : ≤10 clubs, grands clubs en tête pour un petit, petits clubs en tête pour un gros ; dialogue validable")

        # ------------------------------------------------------------ 6) migration vieux save
        c = app.db()
        c.execute("DROP TABLE IF EXISTS club_partnership")
        c.commit(); c.close()
        assert w.create_club_partnership(pick[0], "sportif") is True
        c = app.db()
        prow = partnerships.get_partnership(c, pick[0])
        assert prow is not None
        # Ancien schéma sans colonnes d'aide annuelle : ensure_schema migre.
        c.execute("DROP TABLE IF EXISTS club_partnership")
        c.execute("""CREATE TABLE club_partnership(
            id INTEGER PRIMARY KEY AUTOINCREMENT, partner_club_id INTEGER NOT NULL UNIQUE,
            kind TEXT NOT NULL DEFAULT 'sportif', relation INTEGER NOT NULL DEFAULT 55,
            total_aid INTEGER NOT NULL DEFAULT 0, loans_sent INTEGER NOT NULL DEFAULT 0,
            loans_received INTEGER NOT NULL DEFAULT 0, started_date TEXT NOT NULL DEFAULT '',
            last_aid_date TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT '')""")
        c.execute("INSERT INTO club_partnership(partner_club_id,kind,relation) VALUES(?, 'sportif', 55)", (pick[0],))
        c.commit()
        partnerships.ensure_schema(c)
        cols = {str(r[1]) for r in c.execute("PRAGMA table_info(club_partnership)").fetchall()}
        assert {"annual_aid", "aid_direction", "last_aid_season"} <= cols, cols
        # À l'affichage, l'aide annuelle de l'ancien partenariat est calculée et enregistrée.
        c.close()
        w.refresh_partnerships_tab(); q.processEvents()
        c = app.db()
        prow = partnerships.get_partnership(c, pick[0])
        assert prow is not None and int(prow["annual_aid"] or 0) > 0, dict(prow) if prow else None
        c.close()
        assert w.partners_table.rowCount() >= 1
        print("6) vieux save : table recréée, colonnes d'aide annuelle ajoutées, montant calculé")
        w.close(); q.processEvents()
    finally:
        app.QDialog.exec = old_exec
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print("RESULT: ALL OK")
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
