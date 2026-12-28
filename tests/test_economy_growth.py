# -*- coding: utf-8 -*-
"""Économie plus vivante et équilibrée pour que les petits clubs grandissent,
et nouvelle génération annuelle de joueurs avec de rares superstars."""
import os
import random
import sys
import tempfile

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app
import ai_finance
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

q = QApplication.instance() or QApplication([])
TMP = tempfile.mkdtemp(prefix="fm_econ_growth_")
os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
DB = os.path.join(TMP, "saves", "p.db")
app.SAVE_DIR = os.path.join(TMP, "saves")
app.DEFAULT_DB_PATH = DB
app.DB_PATH = DB
app.DATA_DIR = TMP
app.BASE_DIR = TMP
app.OPTIONS_FILE = os.path.join(TMP, "o.json")
app.active_save_path = lambda: DB
app.set_active_save_path = lambda p: None
try:
    open(r"C:\FM2027V2\data\error.log", "r+b").truncate(0)
except FileNotFoundError:
    open(r"C:\FM2027V2\data\error.log", "wb").close()
app.init_db(fresh_universe=True, selected_division=6,
            identity={"name": "Petit Club", "arena_name": "Halle", "color1": "#2f6fed",
                      "color2": "#14171f", "division": 6})
app.MainWindow.show_game_message = lambda self, *a, **k: True
w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
w.resize(1300, 800); w.show(); q.processEvents()

# ------------------------------------------------------------ 1) dotations TV progressives
assert app.league_tv_amount(6) == 15000 and app.league_tv_amount(1) == 55000, (
    app.league_tv_amount(6), app.league_tv_amount(1))
assert app.league_tv_amount(6) < app.league_tv_amount(3) < app.league_tv_amount(1)
c = app.db()
before = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"] or 0)
w.process_league_distribution(c, "2026-09-01")
c.commit()
after = int(c.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"] or 0)
tx = c.execute("SELECT amount FROM finance_tx WHERE club_id=1 AND category='Diffusion' ORDER BY id DESC LIMIT 1").fetchone()
club = c.execute("SELECT * FROM club WHERE id=1").fetchone()
fac = c.execute("SELECT * FROM facility WHERE id=1").fetchone()
est = w.estimate_monthly_finance(c, club, fac)
c.close()
assert after - before == 15000 and tx and int(tx["amount"]) == 15000, (after - before, dict(tx) if tx else None)
assert est["tv"] == 15000, est["tv"]
print("1) dotations TV : L6 15 000 €/mois (vs L1 55 000 €), créditées et estimées pareil")

# ------------------------------------------------------------ 2) primes de fin de saison relevées
assert app.SEASON_RANK_BASE[6] == 5000 and app.SEASON_RANK_BASE[1] == 100000
assert app.PROMOTION_PRIZES[6] == 55000 and app.PROMOTION_PRIZES[1] == 650000
assert app.PARACHUTE_PRIZES[6] == 10000 and app.PARACHUTE_PRIZES[1] == 220000
assert app.SEASON_RANK_BASE[6] < app.SEASON_RANK_BASE[3] < app.SEASON_RANK_BASE[1]
print("2) primes de saison relevées : classement L6 5 000 €, montée L6→L5 55 000 €, parachute L6 10 000 €")

# ------------------------------------------------------------ 3) les clubs IA des divisions basses dégagent un excédent
c = app.db()
rows = c.execute("SELECT * FROM club WHERE id<>1 AND division=6").fetchall()
nets = [ai_finance.monthly_net(c, r) for r in rows]
c.close()
assert rows and sum(nets) / len(nets) > 0, nets
print("3) clubs IA L6 : excédent mensuel moyen +%d € (ils accumulent et achètent)" % int(sum(nets) / len(nets)))

# ------------------------------------------------------------ 4) nouvelle génération annuelle + superstars rares
c = app.db()
random.seed(2026)
before_id = int(c.execute("SELECT COALESCE(MAX(id),0) m FROM player").fetchone()["m"])
for season in range(2, 42):
    w.process_youth_gems(c, season)
    c.commit()
rows = c.execute("SELECT age,potential_fixed,is_free_agent,club_id FROM player WHERE id>?", (before_id,)).fetchall()
news_n = int(c.execute("SELECT COUNT(*) n FROM news WHERE title='Nouvelle génération'").fetchone()["n"])
c.close()
assert 2 * 40 <= len(rows) <= 4 * 40, len(rows)
ages = [int(r["age"]) for r in rows]
pots = [int(r["potential_fixed"] or 0) for r in rows]
assert all(15 <= a <= 17 for a in ages), ages[:10]
assert max(pots) >= 19, "aucune superstar potentielle en 40 saisons"
share_stars = sum(1 for p in pots if p >= 19) / len(pots)
share_mid = sum(1 for p in pots if p <= 17) / len(pots)
assert 0 < share_stars < 0.20, share_stars
assert share_mid > 0.50, share_mid
assert news_n >= 10, news_n
print("4) nouvelle génération : %d joueurs sur 40 saisons, %d superstars (%.0f %%), %d espoirs moyens (%.0f %% ; %d annonces)" % (
    len(rows), sum(1 for p in pots if p >= 19), share_stars * 100,
    sum(1 for p in pots if p <= 17), share_mid * 100, news_n))

w.close(); q.processEvents()
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
print("RESULT: ALL OK")
