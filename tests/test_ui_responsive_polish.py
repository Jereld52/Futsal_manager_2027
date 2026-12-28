# -*- coding: utf-8 -*-
"""Interface sobre et homogene : menus lisibles, defilement fluide, mise en page
responsive (1600x900 sans defilement, 1360x768 propre) et KPI sans troncature."""
import copy
import os
import sys
import tempfile
import time

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.pop("QT_QPA_PLATFORM", None)
sys.path.insert(0, r"C:\FM2027V2")
import app
import match_pitch3d as m3
from match_pitch2d import Pitch2DWidget

TMP = tempfile.mkdtemp(prefix="fm_ui_resp_")
os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
DB = os.path.join(TMP, "saves", "p.db")
app.SAVE_DIR = os.path.join(TMP, "saves")
app.DEFAULT_DB_PATH = DB
app.DB_PATH = DB
app.DATA_DIR = TMP
app.BASE_DIR = TMP
app.OPTIONS_FILE = os.path.join(TMP, "game_options.json")
app.active_save_path = lambda: DB
app.set_active_save_path = lambda p: None
app.init_db(fresh_universe=True, selected_division=2,
            identity={"name": "Horizon Futsal", "arena_name": "Arena Horizon",
                      "color1": "#2f6fed", "color2": "#14171f", "division": 2})

from PySide6.QtWidgets import QApplication, QLabel, QComboBox, QAbstractButton, QWidget, QCheckBox, QRadioButton
from PySide6.QtCore import Qt, QPoint, QPointF
from PySide6.QtGui import QWheelEvent, QFontMetrics, QColor
from PySide6.QtTest import QTest
q = QApplication.instance() or QApplication([])
q.setStyleSheet(app.style_for_theme("Nuit violette"))
app.MainWindow.show_game_message = lambda self, *a, **k: True
w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
w.resize(1600, 900); w.show(); q.processEvents()
w.activate_career(DB); q.processEvents()
w.game_options["match_view_mode"] = "2d"; w.apply_match_view_mode(); q.processEvents()

TITLES = ["Direction sportive", "Effectif", "Tactiques", "Centre de match",
          "Entraînement", "Infrastructure", "Messagerie", "Transferts",
          "Calendrier", "Finances", "Personnel du club", "Compétitions",
          "Recherche", "Centre de formation"]


def visible_clips(page):
    clips = []
    for obj in page.findChildren(QWidget):
        if not obj.isVisible() or obj.width() <= 0 or obj.height() <= 0:
            continue
        cls = type(obj).__name__
        if cls in ("ElidedLabel", "PitchZone"):
            continue
        txt = ""
        if isinstance(obj, (QLabel, QAbstractButton)):
            txt = obj.text()
        elif isinstance(obj, QComboBox):
            txt = obj.currentText()
        if not txt or "<" in txt:
            continue
        clean = txt.replace("\n", " "); fm = QFontMetrics(obj.font())
        if isinstance(obj, QLabel):
            if obj.wordWrap():
                continue
            need = fm.horizontalAdvance(clean) + 2
            if need > obj.width() + 2:
                clips.append((cls, clean[:32], obj.width(), need))
        elif isinstance(obj, QAbstractButton):
            need = fm.horizontalAdvance(clean) + 4
            if need > obj.width() + 2 and obj.maximumWidth() < 16777215:
                clips.append((cls, clean[:32], obj.width(), need))
        elif isinstance(obj, QComboBox):
            need = fm.horizontalAdvance(clean) + 44
            if need > obj.width() + 6:
                clips.append((cls, clean[:32], obj.width(), need))
    return clips


# 1) 1600x900 : toutes les pages tiennent sans defilement ni texte tronque.
for idx, title in enumerate(TITLES):
    w.show_page(idx); QTest.qWait(50); q.processEvents()
    assert w.main_scroll.horizontalScrollBar().maximum() == 0, (title, "hscroll")
    vs = w.main_scroll.verticalScrollBar().maximum()
    assert vs <= 2, (title, "vscroll", vs)
    clips = visible_clips(w.pages[idx])
    assert not clips, (title, clips[:4])
nav = w._nav_scroll
assert isinstance(nav, app.SmoothScrollArea)
assert nav.verticalScrollBar().maximum() <= 1, nav.verticalScrollBar().maximum()
for b in w.nav_buttons:
    if b.isVisible():
        assert b.height() >= 38, (b.text(), b.height())
        assert b.fontMetrics().horizontalAdvance(b.text()) + 16 <= b.width(), (b.text(), b.width())
print("1) 1600x900 : 14 pages sans défilement ni troncature, menu latéral complet")

# 2) 1360x768 : menu defilable lisible, auto-centrage, molette adoucie, KPI lisibles.
w.resize(1360, 768); QTest.qWait(80); q.processEvents()
w.show_page(0); QTest.qWait(80); q.processEvents()
assert w.main_scroll.horizontalScrollBar().maximum() == 0
assert nav.verticalScrollBar().maximum() > 0, "menu latéral défilable attendu en 768p"
for b in w.nav_buttons:
    if b.isVisible():
        assert b.height() >= 38, (b.text(), b.height())
        assert b.fontMetrics().horizontalAdvance(b.text()) + 16 <= b.width(), (b.text(), b.width())
w.show_page(10); QTest.qWait(320); q.processEvents()
entry = w.page_nav_entries[10]; nbar = nav.verticalScrollBar()
top = entry.y(); bottom = top + entry.height()
assert bottom <= nbar.value() + nav.viewport().height() + 6, (nbar.value(), top, bottom, nav.viewport().height())
assert top + 20 >= nbar.value() - 2, (nbar.value(), top)
sa = w.main_scroll; sbar = sa.verticalScrollBar()
w.show_page(9); QTest.qWait(140); q.processEvents()
maxv = sbar.maximum(); assert maxv > 10, maxv
sbar.setValue(0); sa._smooth_target = None; sa._smooth_timer.stop()
ev = QWheelEvent(QPointF(120, 120), QPointF(120, 120), QPoint(0, 0), QPoint(0, -120),
                 Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False)
q.sendEvent(sa.viewport(), ev); q.processEvents()
assert sa._smooth_target is not None and sa._smooth_target > 0, "molette doit amorcer un défilement"
QTest.qWait(350); q.processEvents()
assert 0 < sbar.value() <= maxv, sbar.value()
# KPI sans troncature a 1360
w.show_page(5); QTest.qWait(140); q.processEvents()
for lab in (w.facility_kpi_capacity, w.facility_kpi_attendance,
            w.facility_kpi_revenue, w.facility_budget_label):
    assert lab.fontMetrics().horizontalAdvance(lab.text()) <= lab.width() + 2, (lab.text(), lab.width())
    card = lab.parentWidget()
    for cap in card.findChildren(QLabel):
        if cap is not lab and cap.text() and not cap.wordWrap():
            assert cap.fontMetrics().horizontalAdvance(cap.text()) <= cap.width() + 2, (cap.text(), cap.width())
w.show_page(1); QTest.qWait(140); q.processEvents()
for lab in (w.roster_fit_value, w.roster_injured_value, w.roster_avg_value,
            w.roster_wage_value, w.roster_value_value, w.roster_age_value,
            w.roster_contracts_value):
    assert lab.fontMetrics().horizontalAdvance(lab.text()) <= lab.width() + 2, (lab.text(), lab.width())
w.show_page(9); QTest.qWait(160); q.processEvents()
for card in (w.finance_card, w.finance_income_card, w.finance_expense_card, w.finance_net_card):
    v = card.findChild(QLabel, "BigNumber")
    assert v.height() >= 34, (v.text(), v.height())
print("2) 1360x768 : menu défilable et auto-centré, molette adoucie, KPI lisibles")

# 3) Styles homogenes, onglets responsifs et fluidite du maillage 3D.
assert "QPushButton#NavButton:hover" in app.STYLE
assert "QPushButton#NavButton:checked" in app.STYLE and "QPushButton#NavButton:disabled" in app.STYLE
assert "QPushButton#TileButton:focus" in app.STYLE
assert isinstance(w.finance_tabs, app.ResponsiveTabWidget)
w.show_page(9); QTest.qWait(120); q.processEvents()
w.finance_tabs.setCurrentIndex(3); QTest.qWait(160); q.processEvents()
assert w.finance_tabs.currentIndex() == 3
w.finance_tabs.setCurrentIndex(0); QTest.qWait(120); q.processEvents()
builder = m3._MeshBuilder(); col = QColor("#2f6fed")
builder.add_tri((0, 0, 0), (1, 0, 0), (0, 1, 0), col, (0, 0, 1))
builder.add_tri((0, 0, 1), (1, 0, 1), (0, 1, 1), col, (0, 0, 1))
assert builder.triangles == 2 and len(builder._color_cache) == 1
assert len(builder.data()) == 240 and len(builder.data()) % 40 == 0


def people(prefix, base):
    out = [{"id": base, "first_name": "G", "last_name": "K",
            "position": "Gardien", "shirt_number": 1, "condition": 85}]
    for i in range(4):
        out.append({"id": base + 1 + i, "first_name": "J", "last_name": f"{prefix}{i}",
                    "position": ["Défenseur", "Ailier", "Pivot", "Universel"][i],
                    "shirt_number": 2 + i, "condition": 85})
    return out


STATE = {"elapsed_seconds": 300, "hg": 0, "ag": 0, "is_home": True,
         "lineup": people("h", 100), "opponent_lineup": people("a", 200),
         "possession_side": "h", "passes": {"h": 1, "a": 0},
         "players_on": {"h": 5, "a": 5}, "conditions": {}, "opponent_conditions": {},
         "finished": False, "half_time_break": False}
m = Pitch2DWidget(); m.reset_teams("Horizon", "Océan", "#2f6fed", "#f0a34e")
m.set_atmosphere(1800, 2400, ["KimoRent", "AeroFly"], "Arena Horizon")
m.note_state(copy.deepcopy(STATE))
cache = {}
t0 = time.perf_counter()
for _ in range(4):
    m3._build_dynamic_mesh(m, time.monotonic(), cache)
dt = (time.perf_counter() - t0) / 4.0
assert dt < 0.05, ("maillage dynamique trop lent", dt)
print("3) style homogène, onglets responsifs, maillage 3D mis en cache (%.1f ms/frame)" % (dt * 1000))

# 4) Autres tailles demandées : 1280x720 et 1920x1080, 14 pages sans
# débordement horizontal ni troncature de libellé/bouton/menu.
for size_w, size_h in ((1280, 720), (1920, 1080)):
    w.resize(size_w, size_h); QTest.qWait(100); q.processEvents()
    for idx, title in enumerate(TITLES):
        w.show_page(idx); QTest.qWait(45); q.processEvents()
        assert w.main_scroll.horizontalScrollBar().maximum() == 0, (size_w, size_h, title, "hscroll")
        clips = visible_clips(w.pages[idx])
        assert not clips, (size_w, size_h, title, clips[:4])
    for b in w.nav_buttons:
        if b.isVisible():
            assert b.height() >= 36, (size_w, size_h, b.text(), b.height())
            assert b.fontMetrics().horizontalAdvance(b.text()) + 16 <= b.width(), (size_w, size_h, b.text(), b.width())
print("4) 1280x720 et 1920x1080 : 14 pages sans débordement horizontal ni texte tronqué")

# 5) Infobulles : aucun bouton visible sans libellé ni infobulle (y compris
# boutons icône/effacement des recherches) sur les 14 pages.
w.resize(1600, 900); QTest.qWait(80); q.processEvents()
for idx, title in enumerate(TITLES):
    w.show_page(idx); QTest.qWait(45); q.processEvents()
    for b in w.pages[idx].findChildren(QAbstractButton):
        if not b.isVisible() or isinstance(b, (QCheckBox, QRadioButton)):
            continue
        txt = (b.text() or "").strip(); tip = (b.toolTip() or "").strip()
        if not txt:
            assert tip, (title, "bouton sans libellé ni infobulle", type(b).__name__)
        elif len(txt) <= 2 and b.icon().isNull():
            assert tip, (title, "bouton court sans infobulle", txt)
print("5) infobulles : boutons icône/courts documentés sur les 14 pages")

w.close(); q.processEvents()
print("RESULT: ALL OK")
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
