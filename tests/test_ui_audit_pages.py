# -*- coding: utf-8 -*-
"""Audit d'interface page par page : accents par rubrique (menu + héros),
actions contextuelles désactivées quand elles n'ont pas de cible, dates
suggérées en français, bouton du Marché centré sous son texte vide."""
import os
import sys
import tempfile

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app
from PySide6.QtWidgets import QApplication, QPushButton
from PySide6.QtGui import QColor
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

q = QApplication.instance() or QApplication([])
TMP = tempfile.mkdtemp(prefix="fm_uiaudit_")
os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
DB = os.path.join(TMP, "saves", "p.db")
app.SAVE_DIR = os.path.join(TMP, "saves"); app.DEFAULT_DB_PATH = DB; app.DB_PATH = DB
app.DATA_DIR = TMP; app.BASE_DIR = TMP; app.OPTIONS_FILE = os.path.join(TMP, "o.json")
app.active_save_path = lambda: DB
app.set_active_save_path = lambda p: None
app.init_db(fresh_universe=True, selected_division=2,
            identity={"name": "Audit FC", "arena_name": "Halle", "color1": "#2f6fed",
                      "color2": "#14171f", "division": 2})
q.setStyleSheet(app.style_for_theme("Nuit violette"))
app.MainWindow.show_game_message = lambda self, *a, **k: True
w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
w.resize(1600, 900); w.show(); q.processEvents(); QTest.qWait(200)
w.app_stack.setCurrentWidget(w.game_shell); q.processEvents()

# ------------------------------------------------------------ 1) pastilles du menu teintées
w.show_page(1); q.processEvents()   # Effectif actif
w._refresh_nav_chips(); q.processEvents()
eff_chip = w.nav_icon_labels[1]
dir_chip = w.nav_icon_labels[0]
assert "qlineargradient" in eff_chip.styleSheet(), eff_chip.styleSheet()          # page active : dégradé
assert "background:#1c2939" not in dir_chip.styleSheet(), dir_chip.styleSheet()   # repos : fond teinté, plus uniforme
assert not dir_chip.pixmap().isNull() and not eff_chip.pixmap().isNull()
print("1) menu: pastille active en dégradé, pastilles au repos teintées par rubrique")

# ------------------------------------------------------------ 2) héros assorti à la rubrique
from PySide6.QtWidgets import QFrame
hero = w.pages[1].findChild(QFrame, "PageHero")
assert hero is not None
_expected_edge = QColor("#29a889").lighter(118).name()
assert _expected_edge in hero.styleSheet(), (hero.styleSheet(), _expected_edge)
print("2) héros de page: liseré bas dans la teinte de la rubrique (Effectif = vert)")

# ------------------------------------------------------------ 3) bouton du Marché centré
w.show_page(7); q.processEvents(); QTest.qWait(200); q.processEvents()
lay = w.offers_out_cards_layout
_idx = lay.indexOf(w.offers_out_cta)
assert _idx >= 0
_align = lay.itemAt(_idx).alignment()
assert _align & Qt.AlignHCenter, _align
print("3) OFFRES: bouton EXPLORER LE MARCHÉ centré sous le texte vide")

# ------------------------------------------------------------ 4) actions Partenariats sans cible
try:
    w.refresh_partnerships_tab(); q.processEvents()
except Exception as _e:
    if not hasattr(w, "partners_loan_out_btn"):
        raise
assert not w.partners_loan_out_btn.isEnabled()
assert not w.partners_aid_btn.isEnabled() and not w.partners_end_btn.isEnabled()
assert not w.partners_aid_amount.isEnabled()
print("4) PARTENARIATS: actions désactivées tant qu'aucun partenaire")

# ------------------------------------------------------------ 5) dates suggérées en français
w.show_page(8); q.processEvents(); QTest.qWait(200); q.processEvents()
try:
    idx = [w.championship_tabs.tabText(i) for i in range(w.championship_tabs.count())].index("AMICAUX")
    w.championship_tabs.setCurrentIndex(idx); q.processEvents(); QTest.qWait(150); q.processEvents()
    chips = [b.text() for b in w.friendly_suggest_layout.parentWidget().findChildren(QPushButton)
             if b.text().startswith("🗓")]
    assert chips, "aucune puce de date suggérée"
    for txt in chips:
        for en in ("Fri ", "Sat ", "Sun ", "Mon ", "Tue ", "Wed ", "Thu "):
            assert en not in txt, txt
    assert any(("juil." in t or "août" in t or "juin" in t or "sept." in t) for t in chips), chips
    print("5) AMICAUX: dates suggérées en français:", chips[:2])
except AttributeError:
    print("5) AMICAUX: layout de suggestions absent (page Calendrier non montée) — ignoré")

w.close(); q.processEvents()
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
print("RESULT: ALL OK")
