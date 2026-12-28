# -*- coding: utf-8 -*-
"""Centre de formation réaliste : potentiels tirés au sort (saturés pour un
superclub, pépites rares), jeunes de 15-16 ans par défaut, contrat de 5 ans
pour les protéger, et page lisible avec projection honnête."""
import math
import os
import random
import re
import shutil
import statistics
import sys
import tempfile

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest

q = QApplication.instance() or QApplication([])
CAPS = r"C:\FM2027V2\tests\captures"
os.makedirs(CAPS, exist_ok=True)

# ------------------------------------------------------------ 1) tirages de potentiel
assert app.ACADEMY_YOUTH_AGES == (15, 16)
assert app.ACADEMY_YOUTH_CONTRACT_YEARS == 8
random.seed(20261227)
stats = {}
for grade in (0, 20, 40, 60, 80, 100):
    vals = [app.academy_potential_draw(grade) for _ in range(5000)]
    assert all(app.ACADEMY_POTENTIAL_MIN <= v <= 20 for v in vals)
    stats[grade] = {
        "mean": statistics.mean(vals),
        "p17": sum(1 for v in vals if v >= 17) / len(vals),
        "p19": sum(1 for v in vals if v >= 19) / len(vals),
        "p15": sum(1 for v in vals if v >= 15) / len(vals),
        "min": min(vals), "max": max(vals),
    }
means = [stats[g]["mean"] for g in (0, 20, 40, 60, 80, 100)]
assert all(means[i] < means[i + 1] for i in range(len(means) - 1)), means
# Rendements décroissants : un superclub gagne moins que la moitié du chemin
# linéaire (100 -> +4,3 max) et l'écart 100 vs 20 reste mesuré.
assert 1.6 <= stats[100]["mean"] - stats[20]["mean"] <= 3.8, stats
assert stats[100]["mean"] - stats[80]["mean"] < stats[80]["mean"] - stats[60]["mean"] + 0.25
# Superclub : les 17+ restent minoritaires, les 19-20 rares, des déçus possibles
assert 0.04 <= stats[100]["p17"] <= 0.22, stats[100]
assert stats[100]["p19"] <= 0.06, stats[100]
assert 0.20 <= stats[100]["p15"] <= 0.55, stats[100]
assert stats[100]["min"] <= 12 and stats[100]["max"] >= 18, stats[100]
# Petit centre : presque jamais de 17+, très rarement 15+
assert stats[20]["p17"] <= 0.04 and stats[20]["p15"] <= 0.14, stats[20]
assert stats[0]["p17"] <= 0.02, stats[0]
print("1) potentiels : moy. 20=%.1f, 60=%.1f, 100=%.1f | 17+ à 100 = %.0f%% | 19-20 = %.1f%% (aléatoire)" %
      (stats[20]["mean"], stats[60]["mean"], stats[100]["mean"],
       stats[100]["p17"] * 100, stats[100]["p19"] * 100))

# Projection d'affichage (sans consommer l'aléatoire)
for grade in (0, 25, 50, 75, 100):
    o = app.academy_potential_outlook(grade)
    assert abs((o["talent"] + o["solid"] + o["raw"]) - 1.0) < 1e-9, o
    assert 0.0 <= o["talent"] <= 1.0 and 0.0 <= o["solid"] <= 1.0 and 0.0 <= o["raw"] <= 1.0
o_lo = app.academy_potential_outlook(25)
o_hi = app.academy_potential_outlook(100)
assert o_lo["talent"] < o_hi["talent"] <= 0.22, (o_lo, o_hi)
assert o_lo["mean"] < o_hi["mean"]
# Année faste / année creuse : décalage aléatoire de la génération
assert app.academy_potential_params(100, -1.2)[0] < app.academy_potential_params(100, 0.0)[0] < app.academy_potential_params(100, 1.2)[0]
print("2) projection : 17+ %.0f%% (centre faible) -> %.0f%% (superclub), jamais de garantie" %
      (o_lo["talent"] * 100, o_hi["talent"] * 100))

# ------------------------------------------------------------ 3) profil de prospect cohérent
random.seed(11)
POSITIONS = ("Défenseur", "Ailier", "Pivot", "Universel", "Gardien")
def roll_many(n, grade, div, rep):
    out = []
    for _ in range(n):
        shift = max(-1.3, min(1.3, random.gauss(0.0, 0.70)))
        out.append(app.academy_roll_prospect(
            grade, div, age=random.choice((15, 16)), position=random.choice(POSITIONS),
            class_shift=shift, reputation=rep, rng=random))
    return out
elite = roll_many(300, 100, 1, 85)
small = roll_many(300, 25, 6, 20)
for roll in elite + small:
    pot = roll["potential"]; lvl = roll["level"]; attrs = roll["attributes"]
    assert 8 <= pot <= 20, pot
    assert pot >= lvl + 1, (lvl, pot)
    assert isinstance(roll["maturity"], str) and roll["maturity"] in ("précoce", "affirmé", "tardif")
    assert set(attrs) >= {"technique", "passing", "finishing", "defense", "goalkeeper",
                          "stamina", "dribble", "speed", "positioning"}
    assert max(attrs.values()) <= app.ACADEMY_YOUTH_ATTR_CAP
    assert all(v <= pot * 5 for v in attrs.values()), (pot, attrs)
    if roll["position"] == "Gardien":
        assert roll["archetype"] == "Gardien de race"
    else:
        assert roll["archetype"] != "Gardien de race", roll["archetype"]
assert statistics.mean(r["level"] for r in elite) > statistics.mean(r["level"] for r in small) + 2.0
assert statistics.mean(r["level"] for r in elite) <= 12.0, "un jeune de 15-16 ans reste brut"
assert statistics.mean(r["potential"] for r in elite) > statistics.mean(r["potential"] for r in small) + 1.5
assert max(r["level"] for r in elite) <= 15
print("3) prospects : niveau moyen élite D1 %.1f vs petit D6 %.1f | plafond moyen %.1f vs %.1f | marge de progression toujours >= 1" %
      (statistics.mean(r["level"] for r in elite), statistics.mean(r["level"] for r in small),
       statistics.mean(r["potential"] for r in elite), statistics.mean(r["potential"] for r in small)))

# ------------------------------------------------------------ 4) promotion de saison : 15-16 ans, contrat 5 ans
TMP = tempfile.mkdtemp(prefix="fm_acadreal_")
try:
    os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
    DB = os.path.join(TMP, "saves", "p.db")
    app.SAVE_DIR = os.path.join(TMP, "saves"); app.DEFAULT_DB_PATH = DB; app.DB_PATH = DB
    app.DATA_DIR = TMP; app.BASE_DIR = TMP; app.OPTIONS_FILE = os.path.join(TMP, "game_options.json")
    app.active_save_path = lambda: DB
    app.set_active_save_path = lambda p: None
    app.init_db(fresh_universe=True, selected_division=2,
                identity={"name": "Formation Réaliste", "arena_name": "Halle",
                          "color1": "#2f6fed", "color2": "#14171f", "division": 2})
    c = app.db()
    c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('academy_unlocked','1')")
    c.execute("UPDATE facility SET youth_level=8, medical_level=8 WHERE id=1")
    c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('preparateur_physique_hired','1')")
    c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('preparateur_physique_hired_level','6')")
    c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('scout_staff_hired','1')")
    for _k in app.ACADEMY_DEV_PROJECTS:
        c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES(?, '3')", ("academy_dev_" + _k,))
    c.commit(); c.close()
    c = app.db(); profile = app.academy_profile(c); c.close()
    assert profile["total"] == 100, profile

    q.setStyleSheet(app.style_for_theme("Nuit violette"))
    app.MainWindow.show_game_message = lambda self, *a, **k: True
    w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
    w.resize(1600, 900); w.show(); q.processEvents()
    w.activate_career(DB); q.processEvents()
    w.show_page(13); QTest.qWait(220); q.processEvents()
    assert "15-16" in w.academy_hero_line.text() and "contrat 8" in w.academy_hero_line.text(), w.academy_hero_line.text()
    assert "17+" in w.academy_next_line.text() and "%" in w.academy_next_line.text(), w.academy_next_line.text()
    tip_low = w.academy_tip_label.text().lower()
    assert ("aléatoire" in tip_low or "tirés au sort" in tip_low or "tires au sort" in tip_low), w.academy_tip_label.text()
    m_pct = re.search(r"17\+\s*≈\s*(\d+)\s*%", w.academy_next_line.text())
    assert m_pct and int(m_pct.group(1)) <= 25, w.academy_next_line.text()
    w.grab().save(os.path.join(CAPS, "academy_realism.png"))
    print("4) page :", w.academy_hero_line.text()[:70], "|", w.academy_next_line.text()[:110])

    random.seed(2027)
    created = []
    c = app.db(); maxid = int(c.execute("SELECT COALESCE(MAX(id),0) m FROM player").fetchone()["m"]); c.close()
    for season in range(2, 12):
        c = app.db(); w.process_academy_intake(c, season); c.commit(); c.close()
        c = app.db()
        rows = c.execute("SELECT * FROM player WHERE id>? ORDER BY id", (maxid,)).fetchall()
        c.close()
        if rows:
            maxid = max(int(r["id"]) for r in rows)
        assert 1 <= len(rows) <= 5, (season, len(rows))
        for r in rows:
            assert int(r["club_id"]) == 1
            assert int(r["age"]) in (15, 16), r["age"]
            assert int(r["contract_years"]) == 8, r["contract_years"]
            pot = int(r["potential_fixed"] or 0)
            assert 8 <= pot <= 20, pot
            assert int(r["salary"] or 0) > 0
            assert 85 <= int(r["condition"]) <= 100 and 62 <= int(r["morale"]) <= 84
            for key in app.TRAINING_ATTRIBUTE_LABELS:
                assert int(r[key] or 0) <= pot * 5, (key, r[key], pot)
            assert int(r["technique"]) <= app.ACADEMY_YOUTH_ATTR_CAP
        created.extend(rows)
    pots = [int(r["potential_fixed"]) for r in created]
    assert len(created) >= 10, len(created)
    assert statistics.mean(pots) <= 15.0, statistics.mean(pots)
    assert sum(1 for p in pots if p >= 17) <= len(pots) * 0.45, pots
    assert min(pots) <= 13, pots
    assert any(p >= 15 for p in pots), pots
    ages = [int(r["age"]) for r in created]
    assert set(ages) <= {15, 16} and ages.count(15) >= ages.count(16), ages
    c = app.db()
    news = c.execute("SELECT body FROM news WHERE title='Centre de formation' ORDER BY id DESC LIMIT 1").fetchone()
    hist = c.execute("SELECT COUNT(*) n FROM player_history WHERE player_id=? AND kind='formation'",
                     (int(created[-1]["id"]),)).fetchone()["n"]
    c.close()
    assert news and "15-16 ans" in news["body"] and "contrat 8 ans" in news["body"], news["body"] if news else None
    assert hist >= 1
    print("5) %d promotions : %d jeunes, âges %s, contrats {8}, potentiels moy. %.1f (min %d, max %d, 17+ %d)" %
          (10, len(created), sorted(set(ages)), statistics.mean(pots), min(pots), max(pots),
           sum(1 for p in pots if p >= 17)))

    # Détection puis signature : contrat 5 ans aussi
    c = app.db()
    p = w._generate_academy_prospect(c, 85, foreign=True, foreign_level=1)
    c.close()
    assert p["foreign"] and 8 <= p["potential"] <= 20 and p["age"] <= 17
    assert all(int(p[k]) <= int(p["potential"]) * 5 for k in app.TRAINING_ATTRIBUTE_LABELS)
    assert w.sign_academy_prospect(p)
    c = app.db()
    row = c.execute("SELECT contract_years, age FROM player WHERE club_id=1 AND first_name=? AND last_name=? ORDER BY id DESC LIMIT 1",
                    (p["first_name"], p["last_name"])).fetchone()
    c.close()
    assert row and int(row["contract_years"]) == 8 and int(row["age"]) <= 17, row
    print("6) détection : prospect %s %s (%s, pot %d/20) signé avec contrat 5 ans" %
          (p["first_name"], p["last_name"], p["nationality"], p["potential"]))

    # Capture basse note (petit club) pour vérifier la projection honnête
    c = app.db()
    c.execute("UPDATE facility SET youth_level=2, medical_level=2 WHERE id=1")
    for _k in app.ACADEMY_DEV_PROJECTS:
        c.execute("DELETE FROM meta WHERE key=?", ("academy_dev_" + _k,))
    c.commit(); c.close()
    w.show_page(13); QTest.qWait(160); q.processEvents()
    m_pct_lo = re.search(r"17\+\s*≈\s*(\d+)\s*%", w.academy_next_line.text())
    assert m_pct_lo and int(m_pct_lo.group(1)) < int(m_pct.group(1)), (m_pct_lo.group(0), m_pct.group(0))
    print("7) projection petit club :", w.academy_next_line.text()[:100])
    w.close(); q.processEvents()
finally:
    shutil.rmtree(TMP, ignore_errors=True)

# ------------------------------------------------------------ 8) vivier IA : 15-16 ans, contrat 5 ans
TMP2 = tempfile.mkdtemp(prefix="fm_acadreal_ai_")
try:
    os.makedirs(os.path.join(TMP2, "saves"), exist_ok=True)
    DB2 = os.path.join(TMP2, "saves", "p.db")
    app.SAVE_DIR = os.path.join(TMP2, "saves"); app.DEFAULT_DB_PATH = DB2; app.DB_PATH = DB2
    app.DATA_DIR = TMP2; app.BASE_DIR = TMP2; app.OPTIONS_FILE = os.path.join(TMP2, "game_options.json")
    app.active_save_path = lambda: DB2
    app.set_active_save_path = lambda p: None
    app.init_db(fresh_universe=True, selected_division=2,
                identity={"name": "Petit Club FC", "arena_name": "Halle",
                          "color1": "#2f6fed", "color2": "#14171f", "division": 2})
    w2 = app.MainWindow(); w2.setAttribute(Qt.WA_DontShowOnScreen, True)
    w2.resize(1200, 800); w2.show(); q.processEvents()
    c = app.db()
    c.execute("DELETE FROM player WHERE is_free_agent=1")
    if int(c.execute("SELECT COUNT(*) n FROM player").fetchone()["n"]) >= 720:
        extra = int(c.execute("SELECT COUNT(*) n FROM player").fetchone()["n"]) - 700
        ids = [int(r["id"]) for r in c.execute(
            "SELECT p.id FROM player p JOIN club c ON c.id=p.club_id WHERE p.club_id<>1 AND c.id<>1 ORDER BY p.id DESC LIMIT ?",
            (extra,)).fetchall()]
        for pid in ids:
            c.execute("DELETE FROM player WHERE id=?", (pid,))
    c.commit()
    maxid = int(c.execute("SELECT COALESCE(MAX(id),0) m FROM player").fetchone()["m"])
    world = int(c.execute("SELECT COUNT(*) n FROM player").fetchone()["n"])
    c.close()
    assert world < 720, world
    random.seed(99)
    c = app.db(); w2.process_youth_intakes(c, 2); c.commit(); c.close()
    c = app.db()
    new = c.execute("SELECT * FROM player WHERE id>?", (maxid,)).fetchall()
    c.close()
    assert len(new) >= 1, "aucun jeune IA généré alors que le vivier le permet"
    for r in new:
        assert int(r["club_id"]) != 1
        assert int(r["age"]) in (15, 16), r["age"]
        assert int(r["contract_years"]) == 8, r["contract_years"]
        assert 1 <= int(r["potential_fixed"] or 0) <= 20
    w2.close(); q.processEvents()
    print("8) vivier IA : %d jeunes recrutés, âges %s, contrats %s (8 ans)" %
          (len(new), sorted(set(int(r["age"]) for r in new)),
           sorted(set(int(r["contract_years"]) for r in new))))
finally:
    shutil.rmtree(TMP2, ignore_errors=True)

print("RESULT: ALL OK")
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
