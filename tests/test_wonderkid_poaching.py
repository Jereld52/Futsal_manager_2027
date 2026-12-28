# -*- coding: utf-8 -*-
"""Pépites des petits clubs : bien valorisées et débauchées par les moyens /
gros clubs à coups de belles offres.

1) Valorisation : prime pépite (≤21 ans, pot ≥16) renforcée, surcote en
   division basse ; une pépite de L6 vaut plus que l'équivalent en L1.
2) Prix demandé : surcote pépite dans player_ask_price.
3) Offre de débauchage au manager : une pépite non listée reçoit une offre
   « pépite » (fee ≥ 1,45× valeur) d'un club moyen/gros.
4) Marché IA-IA : un club moyen/gros débauche une pépite d'une division
   inférieure même hors liste, à une belle offre.
"""
import json
import os
import random
import shutil
import sys
import tempfile
from datetime import date, timedelta
from unittest import mock

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app
import ai_finance
from PySide6.QtWidgets import QApplication

q = QApplication.instance() or QApplication([])
TMP = tempfile.mkdtemp(prefix="fm_wonderkid_")
os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
DB = os.path.join(TMP, "saves", "p.db")
app.SAVE_DIR = os.path.join(TMP, "saves")
app.DEFAULT_DB_PATH = DB
app.DB_PATH = DB
app.DATA_DIR = TMP
app.BASE_DIR = TMP
app.OPTIONS_FILE = os.path.join(TMP, "o.json")
app.error_log_path = lambda *a, **k: os.path.join(TMP, "error.log")
app.active_save_path = lambda: DB
app.set_active_save_path = lambda p: None
try:
    app.ERROR_LOG = os.path.join(TMP, "error.log")
except Exception:
    pass
try:
    open(r"C:\FM2027V2\data\error.log", "r+b").truncate(0)
except FileNotFoundError:
    open(r"C:\FM2027V2\data\error.log", "wb").close()

app.init_db(fresh_universe=True, selected_division=6,
            identity={"name": "Petit Club", "arena_name": "Halle", "color1": "#2f6fed",
                      "color2": "#14171f", "division": 6})
app.MainWindow.show_game_message = lambda self, *a, **k: True
w = app.MainWindow(); w.show(); q.processEvents()

# ------------------------------------------------------------ 1) valorisation
v_wk_l6 = app.compute_market_value(10, 17, 19, "Ailier", 6, 20)
v_old_l6 = app.compute_market_value(10, 17, 14, "Ailier", 6, 20)   # prime ≤21 ans activée (pot ≥16 seulement)
v_plain = app.compute_market_value(10, 17, 12, "Ailier", 6, 20)
assert v_wk_l6 > v_plain * 2.2, (v_wk_l6, v_plain)    # prime pépite massive en L6
assert v_wk_l6 > v_old_l6 * 1.6, (v_wk_l6, v_old_l6)  # le très haut potentiel décroche la prime pépite
ok, gap, pot = app.wonderkid_profile({"age": 17, "position": "Ailier", "potential_fixed": 19, "technique": 50, "passing": 50,
                                      "finishing": 50, "defense": 50, "goalkeeper": 10, "stamina": 50,
                                      "speed": 50, "dribble": 50, "positioning": 50})
assert ok and gap >= 4 and pot == 19, (ok, gap, pot)
not_wk, _, _ = app.wonderkid_profile({"age": 25, "position": "Ailier", "potential_fixed": 19, "technique": 50, "passing": 50,
                                      "finishing": 50, "defense": 50, "goalkeeper": 10, "stamina": 50,
                                      "speed": 50, "dribble": 50, "positioning": 50})
assert not not_wk
print("1) valorisation : pépite L6 %d € vs joueur ordinaire %d € (prime ×%.2f)" % (v_wk_l6, v_plain, v_wk_l6 / max(1, v_plain)))

# ------------------------------------------------------------ 2) prix demandé pépite
def _row(pot):
    return {"id": 9001, "age": 17, "position": "Ailier", "market_value": 30000, "transfer_listed": 0,
            "contract_years": 3, "technique": 50, "passing": 50, "finishing": 50, "defense": 50,
            "goalkeeper": 10, "stamina": 50, "speed": 50, "dribble": 50, "positioning": 50,
            "potential_fixed": pot, "is_free_agent": 0}
ask_wk = app.player_ask_price(_row(19), season=1)
ask_plain = app.player_ask_price(_row(12), season=1)
assert ask_wk > ask_plain * 1.08, (ask_wk, ask_plain)
print("2) prix demandé : pépite %d € vs ordinaire %d € (+%d %%)" % (
    ask_wk, ask_plain, int(round((ask_wk / max(1, ask_plain) - 1) * 100))))

# ------------------------------------------------------------ 3) offre de débauchage au manager
conn = app.db()
base_next = int(conn.execute("SELECT COALESCE(MAX(id),0) m FROM player").fetchone()["m"])
shirt = int(conn.execute("SELECT COALESCE(MAX(shirt_number),0) v FROM player WHERE club_id=1").fetchone()["v"]) + 1
conn.execute("""INSERT INTO player(club_id,first_name,last_name,age,position,technique,passing,finishing,
             defense,goalkeeper,stamina,condition,morale,nationality,salary,contract_years,
             market_value,is_free_agent,shirt_number,dribble,speed,positioning,potential_fixed)
             VALUES(1,'Jeune','Pépite',17,'Ailier',55,55,55,55,10,60,100,80,'Française',900,8,30000,0,?,62,65,60,20)""",
             (shirt,))
pid = int(conn.execute("SELECT id FROM player ORDER BY id DESC LIMIT 1").fetchone()["id"])
app.record_player_history(conn, pid, 1, "formation", "Formation — Ailier, précoce, promotion 2")
# Des clubs moyens/gros solides et riches.
conn.execute("UPDATE club SET budget=6000000, reputation=80 WHERE id<>1 AND division<=3")
conn.execute("UPDATE player SET transfer_listed=0 WHERE club_id=1")
conn.commit()
mv = int(conn.execute("SELECT market_value FROM player WHERE id=?", (pid,)).fetchone()["market_value"])
conn.close()
random.seed(777)
offer = None
for d in range(160):
    day = (date(2026, 9, 1) + timedelta(days=d)).isoformat()
    c = app.db()
    w.generate_transfer_interest(c, day)
    c.commit()
    rows = c.execute("SELECT action_data,title FROM manager_message WHERE kind='transfer_sale' ORDER BY id").fetchall()
    c.close()
    for r in rows:
        try:
            data = json.loads(r["action_data"] or "{}")
        except Exception:
            continue
        if int(data.get("player_id") or 0) == pid and data.get("wonderkid"):
            offer = (data, r["title"]); break
    if offer:
        break
assert offer is not None, "aucune offre de débauchage reçue pour la pépite"
odata, otitle = offer
fee = int(odata.get("fee") or 0)
assert fee >= int(mv * 1.45), (fee, mv)
c = app.db()
buyer = c.execute("SELECT division,reputation,budget FROM club WHERE id=?", (int(odata["buyer_id"]),)).fetchone()
c.close()
assert int(buyer["division"] or 6) <= 4, dict(buyer)
print("3) débauchage manager : %s — %d € (+%d %%) par un club L%s" % (
    otitle, fee, int(round((fee / max(1, mv) - 1) * 100)), buyer["division"]))

# ------------------------------------------------------------ 4) débauchage IA-IA
c = app.db()
c.execute("UPDATE player SET transfer_listed=0 WHERE club_id<>1")
# Un petit club IA et une pépite de 17 ans, potentiel 20.
small = c.execute("SELECT * FROM club WHERE id NOT IN (0,1) AND division=6 ORDER BY id LIMIT 1").fetchone()
if small is None:
    small = c.execute("SELECT * FROM club WHERE id NOT IN (0,1) ORDER BY division DESC, id LIMIT 1").fetchone()
    c.execute("UPDATE club SET division=6 WHERE id=?", (int(small["id"]),))
small_id = int(small["id"])
c.execute("UPDATE club SET budget=500000 WHERE id=?", (small_id,))
big = c.execute("SELECT * FROM club WHERE id NOT IN (0,1,?) AND division=1 ORDER BY budget DESC LIMIT 1", (small_id,)).fetchone()
big_id = int(big["id"])
c.execute("UPDATE club SET budget=9000000, reputation=85 WHERE id=?", (big_id,))
shirt_s = int(c.execute("SELECT COALESCE(MAX(shirt_number),0) v FROM player WHERE club_id=?", (small_id,)).fetchone()["v"]) + 1
c.execute("""INSERT INTO player(club_id,first_name,last_name,age,position,technique,passing,finishing,
             defense,goalkeeper,stamina,condition,morale,nationality,salary,contract_years,
             market_value,is_free_agent,shirt_number,dribble,speed,positioning,potential_fixed)
             VALUES(?,'Crack','Minot',17,'Pivot',54,54,54,54,10,60,100,80,'Française',800,4,25000,0,?,60,62,59,20)""",
             (small_id, shirt_s))
crack = int(c.execute("SELECT id FROM player ORDER BY id DESC LIMIT 1").fetchone()["id"])
mv_crack = int(c.execute("SELECT market_value FROM player WHERE id=?", (crack,)).fetchone()["market_value"])
# Isole la pépite dans l'échantillon RANDOM() du marché IA (seuls les contrats >= 2 ans sont candidats).
c.execute("UPDATE player SET contract_years=1 WHERE club_id NOT IN (0,1) AND id<>?", (crack,))
c.commit(); c.close()
total_before = None
moved = False
for wk in range(8):
    day = (date(2026, 9, 2) + timedelta(days=7 * wk)).isoformat()   # mercredi
    c = app.db()
    if total_before is None:
        total_before = int(c.execute("SELECT SUM(budget) s FROM club").fetchone()["s"] or 0)
    with mock.patch.object(ai_finance.random, "random", return_value=0.0):
        deals = ai_finance.process_ai_transfer_market(w, c, day)
    c.commit()
    total_after = int(c.execute("SELECT SUM(budget) s FROM club").fetchone()["s"] or 0)
    assert deals <= 4, deals
    assert total_after == total_before, (total_before, total_after)
    total_before = total_after
    prow = c.execute("SELECT club_id FROM player WHERE id=?", (crack,)).fetchone()
    if int(prow["club_id"]) != small_id:
        moved = True; c.close(); break
    c.close()
assert moved, "la pépite du petit club IA n'a pas été débauchée"
c = app.db()
prow = c.execute("SELECT club_id FROM player WHERE id=?", (crack,)).fetchone()
new_club = c.execute("SELECT division FROM club WHERE id=?", (int(prow["club_id"]),)).fetchone()
hist = c.execute("SELECT detail FROM player_history WHERE player_id=? AND kind='transfer' ORDER BY id DESC LIMIT 1", (crack,)).fetchone()
c.close()
assert int(new_club["division"] or 6) < 6, dict(new_club)
assert hist and "Débauchage" in (hist["detail"] or ""), dict(hist) if hist else None
print("4) débauchage IA-IA : Crack Minot passe de L6 à L%s pour une belle offre" % new_club["division"])

w.close(); q.processEvents()
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
print("RESULT: ALL OK")
