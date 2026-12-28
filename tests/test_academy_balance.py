# -*- coding: utf-8 -*-
"""Équilibrage de la formation : accessibilité, rétention, ventes et clause
de revente (pourcentage à vie au club formateur).

Couvre :
  1. Coûts d'ouverture / moyens renforcés dégressifs selon la division.
  2. Structures (chantiers) moins chères pour les petits clubs.
  3. invest_academy débite le tarif dégressif (ouverture + annuel).
  4. Promotion de 2 à 4 jeunes dans un petit centre, contrat de 8 ans.
  5. Plafond souple d'effectif : la promotion est réduite, jamais nulle.
  6. Clause de revente : détection du club formateur, calcul 10 %, flux de
     trésorerie, garde-fous (vendeur/acheteur formateur, montant dérisoire).
  7. Offres mercato plus fréquentes et mieux valorisées pour les produits
     du centre de formation.
"""
import json
import os
import random
import sys
import tempfile

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app
import sell_on
from PySide6.QtWidgets import QApplication

TMP = tempfile.mkdtemp(prefix="fm_acadbal_")
os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
app.SAVE_DIR = os.path.join(TMP, "saves")
app.DEFAULT_DB_PATH = os.path.join(TMP, "x.db")
app.DB_PATH = os.path.join(TMP, "saves", "p.db")
app.DATA_DIR = TMP
app.BASE_DIR = TMP
app.OPTIONS_FILE = os.path.join(TMP, "game_options.json")
app.ERROR_LOG = os.path.join(TMP, "error.log")
app.ROSTER_COLS_FILE = os.path.join(TMP, "roster_cols.json")
app.active_save_path = lambda: app.DB_PATH
app.set_active_save_path = lambda p: None


def _init(division):
    app.init_db(fresh_universe=True, selected_division=division,
                identity={"name": "Bal FC", "arena_name": "A", "color1": "#2f6fed",
                          "color2": "#101a2e", "division": division})


# ------------------------------------------------------------ 1) coûts dégressifs
_init(6)
c = app.db()
assert app.academy_unlock_cost(c) == 80000, app.academy_unlock_cost(c)
assert app.academy_annual_invest_cost(c) == 25000, app.academy_annual_invest_cost(c)
c.execute("UPDATE club SET division=1 WHERE id=1"); c.commit(); c.close()
assert app.academy_unlock_cost() == 250000
assert app.academy_annual_invest_cost() == 50000
print("1) coûts dégressifs : L6 80k/25k -> L1 250k/50k")

# ------------------------------------------------------------ 2) structures dégressives
q = QApplication.instance() or QApplication([])
w = app.MainWindow(); w.resize(1400, 900); w.show()
w.show_game_message = lambda *a, **k: True
q.processEvents()
c = app.db(); c.execute("UPDATE club SET division=6 WHERE id=1"); c.commit(); c.close()
y6, _ = w.facility_upgrade_terms("youth_level", 1)
a6, _ = w.facility_upgrade_terms("arena_level", 1)
c = app.db(); c.execute("UPDATE club SET division=1 WHERE id=1"); c.commit(); c.close()
y1, _ = w.facility_upgrade_terms("youth_level", 1)
a1, _ = w.facility_upgrade_terms("arena_level", 1)
assert y1 > y6 and a1 > a6, (y1, y6, a1, a6)
assert y6 > 0 and a6 > 0
assert y1 < 125000 and a1 < 180000, (y1, a1)
print("2) structures dégressives : youth L6 %d vs L1 %d | arena L6 %d vs L1 %d" % (y6, y1, a6, a1))

# ------------------------------------------------------------ 3) invest_academy dynamique
c = app.db()
c.execute("DELETE FROM meta WHERE key='academy_unlocked'")
c.execute("UPDATE club SET division=6, budget=200000 WHERE id=1")
c.commit(); c.close()
w.invest_academy(); q.processEvents()
c = app.db()
assert app.academy_unlocked(c)
budget = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"] or 0)
tx = c.execute("SELECT amount FROM finance_tx WHERE club_id=1 AND label='Ouverture du centre de formation' ORDER BY id DESC LIMIT 1").fetchone()
c.close()
assert budget == 120000, budget
assert tx and int(tx["amount"]) == -80000, dict(tx)
c = app.db(); c.execute("UPDATE club SET budget=100000 WHERE id=1"); c.commit(); c.close()
w.invest_academy(); q.processEvents()
c = app.db()
b2 = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"] or 0)
tx2 = c.execute("SELECT amount FROM finance_tx WHERE club_id=1 AND label='Moyens renforcés du centre de formation' ORDER BY id DESC LIMIT 1").fetchone()
c.close()
assert b2 == 75000, b2
assert tx2 and int(tx2["amount"]) == -25000, dict(tx2)
print("3) invest_academy dynamique : ouverture -80k, annuel -25k")

# ------------------------------------------------------------ 4) promotion 2-4, contrat 8 ans
c = app.db()
c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('academy_unlocked','1')")
c.execute("UPDATE facility SET youth_level=2 WHERE id=1")
c.execute("DELETE FROM player WHERE club_id=1")
c.commit()
before = int(c.execute("SELECT COALESCE(MAX(id),0) m FROM player").fetchone()["m"])
c.close()
random.seed(123)
c = app.db(); w.process_academy_intake(c, 2); c.commit()
rows = c.execute("SELECT * FROM player WHERE id>? AND club_id=1", (before,)).fetchall(); c.close()
assert 2 <= len(rows) <= 4, len(rows)
assert all(int(r["contract_years"]) == 8 for r in rows)
print("4) promotion 2-4 jeunes, contrat 8 ans :", len(rows))

# ------------------------------------------------------------ 5) plafond souple
c = app.db()
c.execute("DELETE FROM player WHERE club_id=1")
for i in range(21):
    c.execute("""INSERT INTO player(club_id,first_name,last_name,age,position,technique,passing,finishing,
                 defense,goalkeeper,stamina,condition,morale,nationality,salary,contract_years,
                 market_value,is_free_agent,shirt_number,dribble,speed,positioning,potential_fixed)
                 VALUES(1,?,?,?,?,?,?,?,?,?,?,?,?,'Française',1500,3,20000,0,?,?,?,?,?)""",
              ("Cap", str(i), 22, "Universel", 50, 50, 50, 50, 10, 60, 100, 70,
               i + 1, 50, 50, 50, 15))
c.commit()
before = int(c.execute("SELECT COALESCE(MAX(id),0) m FROM player").fetchone()["m"])
c.close()
random.seed(456)
c = app.db(); w.process_academy_intake(c, 3); c.commit()
new = c.execute("SELECT COUNT(*) n FROM player WHERE id>? AND club_id=1", (before,)).fetchone()["n"]
c.close()
assert int(new) == 1, new
print("5) plafond souple : promotion réduite à 1 (jamais nulle)")

# ------------------------------------------------------------ 6) clause de revente (sell-on)
c = app.db()
other = int(c.execute("SELECT id FROM club WHERE id<>1 ORDER BY id LIMIT 1").fetchone()["id"])
third = int(c.execute("SELECT id FROM club WHERE id<>1 AND id<>? ORDER BY id LIMIT 1", (other,)).fetchone()["id"])
c.execute("UPDATE club SET budget=1000000 WHERE id IN (?,?)", (other, third))
shirt = int(c.execute("SELECT COALESCE(MAX(shirt_number),0) v FROM player WHERE club_id=?", (other,)).fetchone()["v"]) + 1
c.execute("""INSERT INTO player(club_id,first_name,last_name,age,position,technique,passing,finishing,
             defense,goalkeeper,stamina,condition,morale,nationality,salary,contract_years,
             market_value,is_free_agent,shirt_number,dribble,speed,positioning,potential_fixed)
             VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,'Française',1500,4,100000,0,?,?,?,?,?)""",
          (other, "Formé", "Ailleurs", 21, "Pivot", 60, 60, 60, 60, 10, 60, 100, 70, shirt, 60, 60, 60, 16))
pid = int(c.execute("SELECT id FROM player ORDER BY id DESC LIMIT 1").fetchone()["id"])
app.record_player_history(c, pid, other, "formation", "Centre de formation Étoile")
c.commit()
assert sell_on.training_club_id(c, pid) == other
assert sell_on.sell_on_due(c, pid, 100000, third, 1) == 10000
assert sell_on.sell_on_due(c, pid, 100000, other, 1) == 0       # vendeur = formateur
assert sell_on.sell_on_due(c, pid, 100000, third, other) == 0   # acheteur = formateur
assert sell_on.sell_on_due(c, pid, 4000, third, 1) == 0         # montant dérisoire
res = sell_on.apply_sell_on(w, c, pid, 100000, third, 1)
assert res and res["club_id"] == other and res["amount"] == 10000, res
b_other = int(c.execute("SELECT budget FROM club WHERE id=?", (other,)).fetchone()["budget"])
b_third = int(c.execute("SELECT budget FROM club WHERE id=?", (third,)).fetchone()["budget"])
c.close()
assert b_other == 1010000, b_other
assert b_third == 990000, b_third
print("6) sell-on : 10 %% reversés au club formateur (détection, calcul, flux OK)")

# ------------------------------------------------------------ 7) vente par le manager -> clause vers le formateur
c = app.db()
shirt1 = int(c.execute("SELECT COALESCE(MAX(shirt_number),0) v FROM player WHERE club_id=1").fetchone()["v"]) + 1
c.execute("""INSERT INTO player(club_id,first_name,last_name,age,position,technique,passing,finishing,
             defense,goalkeeper,stamina,condition,morale,nationality,salary,contract_years,
             market_value,is_free_agent,shirt_number,dribble,speed,positioning,potential_fixed)
             VALUES(1,?,?,?,?,?,?,?,?,?,?,?,?,'Française',1500,3,100000,0,?,?,?,?,?)""",
          ("Revente", "Clause", 23, "Ailier", 60, 60, 60, 60, 10, 60, 100, 70, shirt1, 60, 60, 60, 15))
pid2 = int(c.execute("SELECT id FROM player ORDER BY id DESC LIMIT 1").fetchone()["id"])
app.record_player_history(c, pid2, third, "formation", "Centre de formation Autre")
c.execute("UPDATE club SET budget=500000 WHERE id=1")
c.execute("UPDATE club SET budget=1000000 WHERE id=?", (third,))
buyer = int(c.execute("SELECT id FROM club WHERE id<>1 AND id<>? ORDER BY id LIMIT 1", (third,)).fetchone()["id"])
c.commit()
app.queue_manager_message(c, "transfer_sale", "Offre reçue", "Test", "2026-07-01", "2026-07-02",
                          {"player_id": pid2, "buyer_id": buyer, "final_fee": 100000,
                           "player_name": "Revente Clause"}, ready=True)
msg = c.execute("SELECT * FROM manager_message WHERE kind='transfer_sale' ORDER BY id DESC LIMIT 1").fetchone()
data = json.loads(msg["action_data"])
c.close()
w._accept_sale_offer(msg, data); q.processEvents()
c = app.db()
b1 = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"])
b_form = int(c.execute("SELECT budget FROM club WHERE id=?", (third,)).fetchone()["budget"])
clause_tx = c.execute("SELECT amount FROM finance_tx WHERE club_id=1 AND label LIKE 'Clause de revente%' ORDER BY id DESC LIMIT 1").fetchone()
c.close()
assert b1 == 590000, b1            # 500000 + 100000 - 10000
assert b_form == 1010000, b_form   # 1000000 + 10000
assert clause_tx and int(clause_tx["amount"]) == -10000, dict(clause_tx)
print("7) vente manager : clause de 10k versée au club formateur")

# ------------------------------------------------------------ 8) offres attractives produits académiques
c = app.db()
c.execute("UPDATE player SET transfer_listed=0 WHERE club_id=1")
shirt2 = int(c.execute("SELECT COALESCE(MAX(shirt_number),0) v FROM player WHERE club_id=1").fetchone()["v"]) + 1
c.execute("""INSERT INTO player(club_id,first_name,last_name,age,position,technique,passing,finishing,
             defense,goalkeeper,stamina,condition,morale,nationality,salary,contract_years,
             market_value,is_free_agent,shirt_number,dribble,speed,positioning,potential_fixed)
             VALUES(1,?,?,?,?,?,?,?,?,?,?,?,?,'Française',1200,8,20000,0,?,?,?,?,?)""",
          ("Pépite", "Maison", 18, "Ailier", 55, 55, 55, 55, 10, 60, 100, 70, shirt2, 60, 60, 60, 18))
pid3 = int(c.execute("SELECT id FROM player ORDER BY id DESC LIMIT 1").fetchone()["id"])
app.record_player_history(c, pid3, 1, "formation", "Formation — Ailier, tardif, promotion 2")
c.execute("UPDATE player SET transfer_listed=1 WHERE id=?", (pid3,))
c.commit(); c.close()
from datetime import date, timedelta
random.seed(2026)
found_fees = []
for day in range(300):
    c = app.db()
    w.generate_transfer_interest(c, (date(2026, 9, 1) + timedelta(days=day)).isoformat())
    c.commit()
    rows = c.execute("SELECT action_data FROM manager_message WHERE kind='transfer_sale' AND action_data LIKE ?",
                     ('%"player_id": ' + str(pid3) + '%',)).fetchall()
    for r in rows:
        try:
            d = json.loads(r["action_data"] or "{}")
        except Exception:
            continue
        if int(d.get("player_id") or 0) == pid3:
            found_fees.append(int(d.get("fee") or 0))
    c.close()
    if found_fees:
        break
assert found_fees, "aucune offre reçue pour le produit du centre"
assert all(f >= int(20000 * 0.85) for f in found_fees), found_fees
print("8) offres attractives produits académiques :", found_fees)

w.close(); q.processEvents()
size = os.path.getsize(r"C:\FM2027V2\data\error.log")
assert size == 0, size
print("RESULT: ALL OK")
