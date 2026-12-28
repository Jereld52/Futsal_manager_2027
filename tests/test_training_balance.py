# -*- coding: utf-8 -*-
"""Entraînement rééquilibré : intensités cohérentes moteur/aperçu/charge.

- Légère : aucune fatigue, progression ×0,85, risque faible.
- Normale : fatigue −1, progression ×1,00.
- Intense : fatigue −3, progression ×1,35, risque élevé.
Les constantes sont partagées (TRAINING_FATIGUE / RISK_BASE / LOAD_POINTS /
PLANS) entre le moteur, l'aperçu du jour sélectionné et le KPI de charge :
une seule source de vérité, vérifiable ici.
"""
import os
import sys
import tempfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["FM2027_NO_AUDIO"] = "1"
sys.path.insert(0, r"C:\FM2027V2")
import app

TMP = tempfile.mkdtemp(prefix="fm_trainbal_")
os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
app.SAVE_DIR = os.path.join(TMP, "saves")
app.DEFAULT_DB_PATH = os.path.join(TMP, "x.db")
app.DB_PATH = os.path.join(TMP, "saves", "p.db")
app.DATA_DIR = TMP
app.BASE_DIR = TMP
app.OPTIONS_FILE = os.path.join(TMP, "game_options.json")
app.active_save_path = lambda: app.DB_PATH
app.set_active_save_path = lambda p: None
app.init_db(fresh_universe=True, selected_division=2,
            identity={"name": "Balance FC", "arena_name": "Halle", "color1": "#2f6fed",
                      "color2": "#14171f", "division": 2})

# ---------------------------------------------------------------- 1) constantes + ratios
assert app.TRAINING_FATIGUE == {"Faible": 0, "Normale": 1, "Élevée": 3}
assert app.TRAINING_LOAD_POINTS == {"Faible": 1, "Normale": 2, "Élevée": 3}
assert app.TRAINING_RISK_BASE["Faible"] < app.TRAINING_RISK_BASE["Normale"] < app.TRAINING_RISK_BASE["Élevée"]
assert app.training_effective_intensity("Faible", "Élevée") == "Normale"
assert app.training_effective_intensity("Élevée", "Faible") == "Normale"
assert app.training_effective_intensity("Élevée", "Élevée") == "Élevée"
assert app.training_effective_intensity("Faible", "Faible") == "Faible"
g_n = app.training_growth_probability(70, "Normale", .62, 22, 1.0, 1.0)
g_f = app.training_growth_probability(70, "Faible", .62, 22, 1.0, 1.0)
g_e = app.training_growth_probability(70, "Élevée", .62, 22, 1.0, 1.0)
assert abs(g_f / g_n - 0.85) < 1e-9 and abs(g_e / g_n - 1.35) < 1e-9, (g_f, g_n, g_e)
print("1) intensités: fatigue 0/1/3, progression ×0,85/×1,00/×1,35, intensité effective cohérente")

# ---------------------------------------------------------------- 2) aperçu du jour (UI)
from PySide6.QtWidgets import QApplication, QPushButton
from PySide6.QtTest import QTest
q = QApplication.instance() or QApplication([])
q.setStyleSheet(app.style_for_theme("Nuit violette"))
app.MainWindow.show_game_message = lambda self, *a, **k: True
conn = app.db()
conn.execute("UPDATE facility SET youth_level=4, medical_level=3 WHERE id=1")
conn.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('training_intensity','Normale')")
conn.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('training_focus','Équilibré')")
conn.commit(); conn.close()
w = app.MainWindow(); w.setAttribute(app.Qt.WA_DontShowOnScreen, True)
w.resize(1600, 1000); w.show(); q.processEvents()
w.app_stack.setCurrentWidget(w.game_shell)
w.show_page(4); QTest.qWait(150); q.processEvents()

w.training_activity_combo.setCurrentIndex(w.training_activity_combo.findData("Technique"))
w.training_intensity_combo.setCurrentIndex(w.training_intensity_combo.findData("Élevée"))
w._training_update_day_preview(); q.processEvents()
txt = w.training_day_preview.text()
assert "Technique (Élevée)" in txt and "Technique + Passe" in txt, txt
assert "fatigue -3" in txt and "charge +3" in txt and "risque" in txt and "centre niv. 4/8" in txt, txt
# intensité globale Élevée : une séance Légère devient Normale dans l'aperçu
conn = app.db()
conn.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('training_intensity','Élevée')")
conn.commit(); conn.close()
w.training_intensity_combo.setCurrentIndex(w.training_intensity_combo.findData("Faible"))
w._training_update_day_preview(); q.processEvents()
txt = w.training_day_preview.text()
assert "(Normale)" in txt and "fatigue -1" in txt and "charge +2" in txt, txt
conn = app.db()
conn.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('training_intensity','Normale')")
conn.commit(); conn.close()
w.training_activity_combo.setCurrentIndex(w.training_activity_combo.findData("Repos"))
w._training_update_day_preview(); q.processEvents()
assert "Repos complet" in w.training_day_preview.text()
print("2) aperçu: attributs, intensité effective, fatigue/risque/charge du moteur")

# ---------------------------------------------------------------- 3) boutons FICHE lisibles (onglet Individuel)
w.training_tabs.setCurrentIndex(1); QTest.qWait(150); q.processEvents()
fiche_btns = [b for card in w.training_indiv_cards for b in card.findChildren(QPushButton)
              if b.text().startswith("FICHE")]
assert fiche_btns, "aucun bouton FICHE dans l'onglet Individuel"
for b in fiche_btns:
    assert b.minimumHeight() >= 28 and b.minimumWidth() >= 64, (b.text(), b.minimumHeight(), b.minimumWidth())
    assert "padding:3px 6px" in b.styleSheet(), b.styleSheet()
print(f"3) boutons FICHE: {len(fiche_btns)} boutons lisibles (28 px mini, padding réduit)")

# ---------------------------------------------------------------- 4) KPI charge codé couleur
w.training_tabs.setCurrentIndex(0); q.processEvents()
start, _end = w._training_week_bounds()
w.training_pending = {}
for i in range(6):
    w.training_pending[(start + app.timedelta(days=i)).isoformat()] = ("Technique", "Élevée")
w._update_training_load_ui(); q.processEvents()
assert w.training_kpi_load.text() == "17/20", w.training_kpi_load.text()
assert "#e0838f" in w.training_kpi_load.styleSheet(), w.training_kpi_load.styleSheet()
w.training_pending = {}
w._update_training_load_ui(); q.processEvents()
assert w.training_kpi_load.text() == "0/20" and "#d9c08a" in w.training_kpi_load.styleSheet()
print("4) KPI charge: 17/20 en rouge (surcharge), 0/20 en doré (semaine légère)")

w.close(); q.processEvents()
print("RESULT: ALL OK")
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
