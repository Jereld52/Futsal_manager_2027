# -*- coding: utf-8 -*-
"""Textes de messagerie variés : les briefs du club ne se répètent plus mot
pour mot d'une semaine sur l'autre, tout en restant déterministes le même
jour et sans spam (cooldown par joueur / par rubrique)."""
import os
import sys
import tempfile
from datetime import date, timedelta

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["FM2027_NO_AUDIO"] = "1"
sys.path.insert(0, r"C:\FM2027V2")
import app

TMP = tempfile.mkdtemp(prefix="fm_msgtexts_")
os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
DB = os.path.join(TMP, "saves", "p.db")
app.SAVE_DIR = os.path.join(TMP, "saves")
app.DEFAULT_DB_PATH = os.path.join(TMP, "x.db")
app.DB_PATH = DB
app.DATA_DIR = TMP
app.BASE_DIR = TMP
app.OPTIONS_FILE = os.path.join(TMP, "game_options.json")
app.active_save_path = lambda: DB
app.set_active_save_path = lambda p: None
app.init_db(fresh_universe=True, selected_division=2,
            identity={"name": "Textes FC", "arena_name": "Halle", "color1": "#2f6fed",
                      "color2": "#14171f", "division": 2})

from PySide6.QtWidgets import QApplication
q = QApplication.instance() or QApplication([])
q.setStyleSheet(app.style_for_theme("Nuit violette"))
app.MainWindow.show_game_message = lambda self, *a, **k: True
w = app.MainWindow(); w.setAttribute(app.Qt.WA_DontShowOnScreen, True)
w.resize(1400, 900); w.show(); q.processEvents()


def next_monday(d):
    while d.weekday() != 0:
        d += timedelta(days=1)
    return d


# Un buteur vedette pour déclencher la rubrique joueur_buteur à chaque brief.
conn = app.db()
hero = conn.execute("SELECT id,first_name,last_name FROM player WHERE club_id=1 ORDER BY id LIMIT 1").fetchone()
conn.execute("UPDATE player SET season_goals=6, season_rating_sum=75, season_rating_count=5, season_matches=5 WHERE id=?",
             (int(hero["id"]),))
conn.commit(); conn.close()
hero_name = f"{hero['first_name']} {hero['last_name']}"

base = date(2026, 9, 7)
mondays = [next_monday(base + timedelta(days=7 * i)) for i in range(5)]
bodies = []
for i, monday in enumerate(mondays):
    iso = monday.isoformat()
    conn = app.db()
    # Le compteur du buteur évolue chaque semaine : la rubrique peut revenir,
    # avec une tournure potentiellement différente.
    conn.execute("UPDATE player SET season_goals=?, season_rating_sum=? WHERE id=?",
                 (6 + i, 75 + 15 * i, int(hero["id"])))
    conn.commit()
    w.generate_live_club_messages(conn, iso)
    conn.commit()
    rows = conn.execute("SELECT body FROM manager_message WHERE kind='club_news' AND created_date=?", (iso,)).fetchall()
    conn.close()
    bodies.append(rows[0]["body"] if rows else "")
assert sum(1 for b in bodies if b) >= 3, [len(b) for b in bodies]   # le cooldown peut écrêter une semaine
# Le cooldown (nom + chiffres clés) écrête les semaines où la même ligne
# reviendrait inchangée : on exige le buteur dans au moins 2 briefs sur 5.
assert sum(1 for b in bodies if hero_name in b) >= 2, [b[:120] for b in bodies]
# Même jour, régénération = pas de doublon (déduplication existante).
conn = app.db()
w.generate_live_club_messages(conn, mondays[0].isoformat())
conn.commit()
n_same = conn.execute("SELECT COUNT(*) n FROM manager_message WHERE kind='club_news' AND created_date=?",
                      (mondays[0].isoformat(),)).fetchone()["n"]
conn.close()
assert int(n_same) == 1, n_same
print("1) brief déterministe le même jour, sans doublon:", mondays[0].isoformat())

# Sur 5 lundis, la formulation du buteur varie (au moins 2 tournures distinctes).
def buteur_line(body):
    for line in body.splitlines():
        if hero_name in line and ("but" in line.lower() or "réalisation" in line.lower() or "en feu" in line.lower()):
            return line.strip()
    return ""
lines = [buteur_line(b) for b in bodies if buteur_line(b)]
assert len(lines) >= 2, lines
assert len(set(lines)) >= 2, lines
print("2) formulations du buteur variées sur 5 semaines :", len(set(lines)), "tournures :", len(lines), "apparitions")

# Deux semaines plus tard, le buteur (chiffres encore en hausse) reparle :
# le cooldown ne l'étouffe pas quand sa ligne a changé.
conn = app.db()
conn.execute("UPDATE player SET season_goals=12, season_rating_sum=150 WHERE id=?", (int(hero["id"]),))
conn.commit(); conn.close()
later = mondays[-1] + timedelta(days=14)
conn = app.db()
w.generate_live_club_messages(conn, later.isoformat())
conn.commit()
later_rows = conn.execute("SELECT body FROM manager_message WHERE kind='club_news' AND created_date=? ORDER BY id DESC LIMIT 1",
                          (later.isoformat(),)).fetchall()
conn.close()
later_body = later_rows[0]["body"] if later_rows else ""
assert hero_name in later_body, later_body[:300]
print("3) le buteur reparle quand ses chiffres ont changé (cooldown nom+stats)")

w.close(); q.processEvents()
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
print("RESULT: ALL OK")
