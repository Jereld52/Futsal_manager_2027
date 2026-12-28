# -*- coding: utf-8 -*-
"""Équilibrage effectif : le garde-fou de fin de saison ne recrute pas les
stars du marché libre pour un petit club, et le réapprovisionnement du marché
génère de vrais joueurs libres au lieu de casser des contrats en cours."""
import os
import shutil
import sys
import tempfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["FM2027_NO_AUDIO"] = "1"
sys.path.insert(0, r"C:\FM2027V2")
import app
from squad_engine import maintain_minimum_squad

TMP = tempfile.mkdtemp(prefix="fm_squadbal_")
try:
    os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
    DB = os.path.join(TMP, "saves", "p.db")
    app.SAVE_DIR = os.path.join(TMP, "saves")
    app.DEFAULT_DB_PATH = os.path.join(TMP, "x.db")
    app.DB_PATH = DB
    app.DATA_DIR = TMP
    app.BASE_DIR = TMP
    app.OPTIONS_FILE = os.path.join(TMP, "o.json")
    app.ERROR_LOG = os.path.join(TMP, "error.log")
    app.active_save_path = lambda: DB
    app.set_active_save_path = lambda p: None
    app.init_db(fresh_universe=True, selected_division=6,
                identity={"name": "Petit Garde-Fou", "arena_name": "Halle",
                          "color1": "#2f6fed", "color2": "#14171f", "division": 6})

    class Host:
        def log_error(self, context, exc):
            raise AssertionError(f"{context}: {exc!r}")

        @staticmethod
        def _current_date(conn):
            return str(conn.execute('SELECT "current_date" d FROM career WHERE id=1').fetchone()["d"])

    c = app.db()
    # 1) Un club de L6 sous le minimum (4 joueurs) ne doit pas être complété
    #    par les stars du marché libre (L20, salaire 9 000 €).
    rows = c.execute("SELECT id FROM player WHERE club_id=1 AND COALESCE(is_free_agent,0)=0 ORDER BY id").fetchall()
    assert len(rows) >= 12, len(rows)
    keep_ids = {int(r["id"]) for r in rows[:4]}
    for r in rows[4:]:
        c.execute("UPDATE player SET is_free_agent=1,contract_years=0,club_id=2,free_agent_since='2026-07-01' WHERE id=?",
                  (int(r["id"]),))
    star = c.execute("SELECT id FROM player WHERE is_free_agent=1 ORDER BY market_value DESC LIMIT 1").fetchone()
    star_id = int(star["id"])
    c.execute("""UPDATE player SET age=22,technique=96,passing=96,finishing=96,defense=96,goalkeeper=96,
                        stamina=96,dribble=96,speed=96,positioning=96,potential_fixed=20,salary=9000,
                        market_value=500000,is_free_agent=1,club_id=2,retired=0,injury_days=0,
                        injury_matches=0,suspension_matches=0,contract_years=0,free_agent_since='2026-07-01'
                 WHERE id=?""", (star_id,))
    c.execute("UPDATE club SET budget=60000,division=6,reputation=12 WHERE id=1")
    c.commit()
    added = maintain_minimum_squad(Host(), c, 12)
    c.commit()
    roster = c.execute("SELECT * FROM player WHERE club_id=1 AND COALESCE(is_free_agent,0)=0").fetchall()
    assert len(roster) >= 12 and added >= 8, (len(roster), added)
    assert star_id not in {int(p["id"]) for p in roster}, "star L20 signée par un club de L6"
    levels = [app.player_level_from_row(p) for p in roster]
    assert max(levels) <= 15, max(levels)  # niveau plafonné par la division
    new_signings = [p for p in roster if int(p["id"]) not in keep_ids]
    assert new_signings and all(int(p["contract_years"] or 0) >= 2 for p in new_signings), \
        [(p["id"], p["contract_years"]) for p in new_signings]
    free_at_1 = c.execute("SELECT COUNT(*) n FROM player WHERE is_free_agent=1 AND club_id=1").fetchone()["n"]
    assert free_at_1 == 0
    print("1) garde-fou L6 : effectif complété sans star du marché libre, contrats ≥ 2 ans")

    # 2) ensure_free_agents génère de nouveaux libres sans casser de contrats.
    before_contracted = {
        int(r["id"]): (int(r["contract_years"] or 0), int(r["club_id"] or 0))
        for r in c.execute("SELECT id,contract_years,club_id FROM player "
                           "WHERE COALESCE(is_free_agent,0)=0 AND COALESCE(retired,0)=0").fetchall()
    }
    free_now = int(c.execute("SELECT COUNT(*) n FROM player WHERE is_free_agent=1 AND COALESCE(retired,0)=0").fetchone()["n"])
    c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('free_agent_target',?)", (str(free_now + 5),))
    c.commit()
    app.ensure_free_agents(c)
    c.commit()
    free_after = int(c.execute("SELECT COUNT(*) n FROM player WHERE is_free_agent=1 AND COALESCE(retired,0)=0").fetchone()["n"])
    assert free_after >= free_now + 5, (free_now, free_after)
    changed = []
    for pid, (cy, cid) in before_contracted.items():
        row = c.execute("SELECT is_free_agent,contract_years,club_id FROM player WHERE id=?", (pid,)).fetchone()
        if row is None or int(row["is_free_agent"] or 0) or int(row["contract_years"] or 0) != cy or int(row["club_id"] or 0) != cid:
            changed.append(pid)
    assert not changed, f"contrats cassés arbitrairement : {changed[:5]}"
    print("2) marché libre : nouveaux joueurs générés, aucun contrat en cours cassé")
    c.close()
finally:
    shutil.rmtree(TMP, ignore_errors=True)
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
print("RESULT: ALL OK")
