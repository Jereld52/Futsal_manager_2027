# -*- coding: utf-8 -*-
"""Harmonisation des pages : CSS dédoublonné, finances, mercato et transitions."""
import os, sys, tempfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, r"C:\FM2027V2")
import app

TMP = tempfile.mkdtemp(prefix="fm_polish_")
os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
app.SAVE_DIR = os.path.join(TMP, "saves")
app.DEFAULT_DB_PATH = os.path.join(TMP, "x.db")
app.DB_PATH = os.path.join(TMP, "saves", "p.db")
app.DATA_DIR = TMP
app.BASE_DIR = TMP
app.active_save_path = lambda: app.DB_PATH
app.set_active_save_path = lambda p: None
app.init_db(fresh_universe=True, selected_division=2,
            identity={"name": "Polish FC", "arena_name": "Halle", "color1": "#2f6fed",
                      "color2": "#14171f", "division": 2})

# 1) Feuille de style : sélecteurs uniques et états interactifs homogènes.
style = app.STYLE
for selector in ("QFrame#HeroPanel {", "QFrame#Panel {", "QFrame#KPI {"):
    assert style.count(selector) == 1, (selector, style.count(selector))
assert "QPushButton:pressed" in style and "QPushButton:focus" in style
assert "QTableWidget::item:hover" in style and "QListWidget::item:hover" in style
assert "QComboBox:disabled" in style
print("1) feuille de style : sélecteurs uniques, hover/focus/pressed cohérents")

from PySide6.QtWidgets import QApplication, QLabel
from PySide6.QtTest import QTest
q = QApplication.instance() or QApplication([])
q.setStyleSheet(app.style_for_theme("Nuit violette"))
app.MainWindow.show_game_message = lambda self, *a, **k: True
w = app.MainWindow(); w.setAttribute(app.Qt.WA_DontShowOnScreen, True)
w.resize(1600, 1000); w.show(); q.processEvents()
w.app_stack.setCurrentWidget(w.game_shell); q.processEvents()

# 2) Transitions : hors écran, aucune opacité laissée en attente.
w.show_page(1); q.processEvents()
assert w.pages[1].graphicsEffect() is None
print("2) transitions : page immédiatement lisible hors écran")

# 3) Finances : plus de « -0 € » ni de « +0 € ».
w.show_page(9); QTest.qWait(120); q.processEvents()
for card in (w.finance_income_card, w.finance_expense_card, w.finance_net_card):
    val = card.findChild(QLabel, "BigNumber").text()
    assert val in ("0 €", "1 950 000 €", "+1 950 000 €"), val
expense = w.finance_expense_card.findChild(QLabel, "BigNumber").text()
assert expense == "0 €", expense
print("3) finances : sorties récentes =", expense)

# 4) Mercato : colonnes lisibles et pas de scroll horizontal sur grand écran.
w.show_page(7); QTest.qWait(260); q.processEvents()
table = w.market_table; header = table.horizontalHeader()
assert table.rowCount() > 0
sizes = {table.horizontalHeaderItem(i).text(): header.sectionSize(i) for i in range(header.count())}
assert sizes["ÉTAT"] >= 58 and sizes["POSTE"] >= 80 and sizes["FORME"] >= 54, sizes
assert sizes["SCOUT"] >= 54 and sizes["MORAL"] >= 54, sizes
assert table.horizontalScrollBar().maximum() == 0, table.horizontalScrollBar().maximum()
row0 = [table.item(0, c).text() for c in range(table.columnCount())]
assert "GRATUIT" in row0, row0[:12]
print("4) mercato : colonnes lisibles, sans scroll horizontal, libellé GRATUIT")

# 5) Calendrier : l'affiche avant-match est visuelle et lisible.
w.show_page(8); QTest.qWait(180); q.processEvents()
html = w.calendar_report_browser.toHtml()
assert "PROCHAIN RENDEZ-VOUS" in html.upper() or "JOURNÉE" in html.upper()
print("5) calendrier : aperçu avant-match visuel")

w.close(); q.processEvents()
size = os.path.getsize(r"C:\FM2027V2\data\error.log")
assert size == 0, size
print("RESULT: ALL OK")
