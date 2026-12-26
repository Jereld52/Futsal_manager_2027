# -*- coding: utf-8 -*-
"""Entraînement visuel : centre, potentiel et temps pour évoluer cohérents."""
import os, sys, tempfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, r"C:\FM2027V2")
import app

TMP = tempfile.mkdtemp(prefix="fm_trainvis_")
os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
app.SAVE_DIR = os.path.join(TMP, "saves")
app.DEFAULT_DB_PATH = os.path.join(TMP, "x.db")
app.DB_PATH = os.path.join(TMP, "saves", "p.db")
app.DATA_DIR = TMP
app.BASE_DIR = TMP
app.active_save_path = lambda: app.DB_PATH
app.set_active_save_path = lambda p: None
app.init_db(fresh_universe=True, selected_division=3,
            identity={"name": "Visuel FC", "arena_name": "Halle", "color1": "#2f6fed",
                      "color2": "#14171f", "division": 3})


def fake_player(age=17, potential=18, base=50, focus="", position="Ailier"):
    return {"position": position, "technique": base, "passing": base, "finishing": base,
            "defense": base, "stamina": base, "goalkeeper": base, "speed": base,
            "dribble": base, "positioning": base, "age": age,
            "potential_fixed": potential, "morale": 70, "season_matches": 5,
            "training_focus": focus}


# 1) Le centre d'entraînement expose les mêmes facteurs que le moteur.
conn = app.db()
conn.execute("UPDATE facility SET youth_level=1 WHERE id=1")
conn.commit()
center1 = app.training_center_profile(conn)
conn.execute("UPDATE facility SET youth_level=8 WHERE id=1")
conn.commit()
center8 = app.training_center_profile(conn)
conn.close()
assert center8["youth_level"] == 8 and center1["youth_level"] == 1
assert center8["academy_factor"] > center1["academy_factor"]
assert center8["quality_expected"] > center1["quality_expected"]
assert center8["base_speed_pct"] > center1["base_speed_pct"]
print("1) centre: niv.1", center1["base_speed_pct"], "% -> niv.8", center8["base_speed_pct"], "%")

# 2) Temps pour évoluer : le centre, le potentiel, l'âge et le focus comptent.
young = fake_player(age=17, potential=18, base=50)
sessions = [("Technique", "Normale")] * 3
est1 = app.estimate_player_development(young, center1, points=0.5, sessions=sessions)
est8 = app.estimate_player_development(young, center8, points=0.5, sessions=sessions)
assert est8["total_weekly"] > est1["total_weekly"], (est1, est8)
assert est8["weeks_to_point"] <= est1["weeks_to_point"]
assert est8["weeks_to_star"] < est1["weeks_to_star"]
assert est8["session_points"] > 0
print("2) jeune: centre niv.1 ->", est1["weeks_to_point"], "sem. | niv.8 ->", est8["weeks_to_point"], "sem.")

without = app.estimate_player_development(young, center8, points=0.0, sessions=[])
with_sessions = app.estimate_player_development(young, center8, points=0.0, sessions=sessions)
assert with_sessions["total_weekly"] > without["total_weekly"]
focused = app.estimate_player_development(fake_player(age=24, potential=16, base=50, focus="technique"),
                                          center8, sessions=[])
plain = app.estimate_player_development(fake_player(age=24, potential=16, base=50), center8, sessions=[])
assert focused["weekly_points"] > plain["weekly_points"]

# Plafond atteint : plus de temps affiché.
capped = fake_player(age=24, potential=10, base=48)
est_capped = app.estimate_player_development(capped, center8)
assert est_capped["capped"] and est_capped["weeks_to_point"] is None and est_capped["weeks_to_star"] is None
# Marge plus grande = progression plus rapide.
low_room = app.estimate_player_development(fake_player(age=24, potential=11, base=50), center8)
high_room = app.estimate_player_development(fake_player(age=24, potential=18, base=50), center8)
assert high_room["total_weekly"] > low_room["total_weekly"]
assert high_room["weeks_to_point"] <= low_room["weeks_to_point"]
# Senior en fin de carrière : sans séance, plus de progression continue.
old = app.estimate_player_development(fake_player(age=34, potential=18, base=50), center8)
assert old["weekly_points"] == 0.0 and old["weeks_to_point"] is None
assert app.format_development_eta(1) == "cette semaine"
assert app.format_development_eta(4).startswith("≈ 4")
assert "an" in app.format_development_eta(60)
print("3) potentiel/âge/focus : marge, plafond et estimations cohérents")

# 4) Interface : centre visible, calendrier compact et lisible, ETA sur les cartes.
from PySide6.QtWidgets import QApplication, QLabel
from PySide6.QtTest import QTest
q = QApplication.instance() or QApplication([])
q.setStyleSheet(app.style_for_theme("Nuit violette"))
app.MainWindow.show_game_message = lambda self, *a, **k: True
w = app.MainWindow(); w.setAttribute(app.Qt.WA_DontShowOnScreen, True)
w.resize(1600, 1000); w.show(); q.processEvents()
w.app_stack.setCurrentWidget(w.game_shell)
w.show_page(4); QTest.qWait(120); q.processEvents()

for attr in ("training_center_label", "training_center_value", "training_center_bar",
             "training_indiv_center_banner", "training_evo_center_banner",
             "training_indiv_eta", "training_evo_kpi_eta", "training_day_preview"):
    assert hasattr(w, attr), attr
assert w.training_center_value.text() == "NIV. 8/8", w.training_center_value.text()
assert w.training_center_bar.level == 8
assert "vitesse" in w.training_center_effect.text()

w.training_preset_combo.setCurrentIndex(w.training_preset_combo.findData("development"))
# Une nouvelle carrière ne pénalise pas des joueurs « inactifs » avant le jour 1.
check=app.db()
w.training_inactivity_check(check,w._career_day()); check.commit()
stale=check.execute("SELECT COUNT(*) n FROM player_training_log WHERE activity_key='Inactivité'").fetchone()["n"]
stamp=check.execute("SELECT value FROM meta WHERE key='atrophy_last_check'").fetchone()
check.close()
assert int(stale)==0, stale
assert stamp and stamp["value"], "le compteur d'inactivité doit démarrer au jour 1"
w.apply_training_preset(); q.processEvents()
cells = w.training_calendar.cells
assert len(cells) == 14
assert max(c.maximumHeight() for c in cells) <= 110, [c.maximumHeight() for c in cells]
assert len(w.training_calendar.load_strip.days) == 14
assert w.training_calendar.month_label.text() == "2 SEMAINES"
assert any(c.session_label.text() != "Libre" for c in cells)
assert any(d.get("activity") for d in w.training_calendar.load_strip.days)
print("4) calendrier compact: 14 cases, bandeau de charge, ateliers visibles")

# Aperçu du jour : cohérent avec l'activité et l'intensité choisies.
w.training_activity_combo.setCurrentIndex(w.training_activity_combo.findData("Technique"))
w.training_intensity_combo.setCurrentIndex(w.training_intensity_combo.findData("Normale"))
w._training_editor_activity_changed(); q.processEvents()
assert "qualité" in w.training_day_preview.text() and "centre niv." in w.training_day_preview.text()
w.training_activity_combo.setCurrentIndex(w.training_activity_combo.findData("Repos"))
w._training_editor_activity_changed(); q.processEvents()
assert "Repos complet" in w.training_day_preview.text()

# Onglet INDIVIDUEL : ETA + barre niveau/potentiel sur chaque carte.
w.training_tabs.setCurrentIndex(1); QTest.qWait(100); q.processEvents()
assert w.training_indiv_cards
card_labels = [lbl.text() for card in w.training_indiv_cards for lbl in card.findChildren(QLabel)]
assert any("pour +1 pt" in t for t in card_labels), card_labels[:12]
assert any("pour +1 niveau" in t for t in card_labels), card_labels[:12]
assert any("plafond atteint" in t or "reste " in t for t in card_labels)
assert all(card.findChildren(app.LevelBar) for card in w.training_indiv_cards)
assert w.training_indiv_eta.text().startswith("TEMPS MOYEN") and not w.training_indiv_eta.text().endswith("—")
assert w.training_indiv_center_value.text() == "NIV. 8/8"
print("5) individuel:", w.training_indiv_eta.text())

# Onglet PROGRESSION : ETA + KPI moyen + centre affiché.
w.training_tabs.setCurrentIndex(2); QTest.qWait(100); q.processEvents()
assert w.training_evo_cards
evo_labels = [lbl.text() for card in w.training_evo_cards for lbl in card.findChildren(QLabel)]
assert any(("pour +1 pt" in t or "plafond atteint" in t) for t in evo_labels), evo_labels[:12]
assert w.training_evo_kpi_eta[1].text() != "—", w.training_evo_kpi_eta[1].text()
assert w.training_evo_center_value.text() == "NIV. 8/8"
print("6) progression:", w.training_evo_kpi_eta[1].text())

# 7) Le niveau du centre se reflète immédiatement dans l'interface.
conn = app.db(); conn.execute("UPDATE facility SET youth_level=1 WHERE id=1"); conn.commit(); conn.close()
w.refresh_training_individual(); q.processEvents()
assert w.training_center_value.text() == "NIV. 1/8"
assert w.training_indiv_center_value.text() == "NIV. 1/8"
assert w.training_indiv_center_bar.level == 1
low_hint = w.training_indiv_center_hint.text()
conn = app.db(); conn.execute("UPDATE facility SET youth_level=8 WHERE id=1"); conn.commit(); conn.close()
w.refresh_training_individual(); q.processEvents()
assert w.training_center_value.text() == "NIV. 8/8"
assert w.training_indiv_center_hint.text() != low_hint
print("7) centre niv.1 puis niv.8 : libellés, barre et qualité mis à jour")

# 8) En-tête unique (pas de doublon du titre de page).
page = w.pages[4]
assert sum(1 for lbl in page.findChildren(QLabel)
           if lbl.text().strip().lower() == "entraînement") == 1

out_dir = r"C:\FM2027V2\tests\captures"
os.makedirs(out_dir, exist_ok=True)
w.training_tabs.setCurrentIndex(0); q.processEvents()
assert not w.grab().isNull()
w.close(); q.processEvents()
size = os.path.getsize(r"C:\FM2027V2\data\error.log")
assert size == 0, size
print("RESULT: ALL OK")
