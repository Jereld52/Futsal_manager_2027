# -*- coding: utf-8 -*-
"""Effectif : page fluide et personnalisable (synthèse unifiée, rôles
cliquables, tableau lisible, vue cartes, densité, fiche express et
personnalisation mémorisée)."""
import json
import os
import shutil
import sys
import tempfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["FM2027_NO_AUDIO"] = "1"
sys.path.insert(0, r"C:\FM2027V2")
import app

TMP = tempfile.mkdtemp(prefix="fm_rosterux_")
os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
DB = os.path.join(TMP, "saves", "p.db")
app.SAVE_DIR = os.path.join(TMP, "saves")
app.DEFAULT_DB_PATH = os.path.join(TMP, "never_default.db")
app.DB_PATH = DB
app.DATA_DIR = TMP
app.BASE_DIR = TMP
app.OPTIONS_FILE = os.path.join(TMP, "game_options.json")
app.ROSTER_COLS_FILE = os.path.join(TMP, "roster_columns.json")
app.active_save_path = lambda: DB
app.set_active_save_path = lambda p: None
app.init_db(fresh_universe=True, selected_division=2,
            identity={"name": "Horizon Futsal", "arena_name": "Arena Horizon", "color1": "#2f6fed",
                      "color2": "#14171f", "division": 2})

from PySide6.QtCore import Qt, QPoint
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QPushButton, QCheckBox, QComboBox
from PySide6.QtTest import QTest

q = QApplication.instance() or QApplication([])
q.setStyleSheet(app.style_for_theme("Nuit violette"))
app.MainWindow.show_game_message = lambda self, *a, **k: True
CAPS = r"C:\FM2027V2\tests\captures"
os.makedirs(CAPS, exist_ok=True)

try:
    w = app.MainWindow()
    w.setAttribute(Qt.WA_DontShowOnScreen, True)
    w.resize(1600, 900); w.show(); q.processEvents()
    w.app_stack.setCurrentWidget(w.game_shell); q.processEvents()
    w.show_page(1); q.processEvents(); w.refresh_all(); q.processEvents()
    QTest.qWait(180); w._fit_roster_layout(); q.processEvents()

    # ------------------------------------------------------------ 1) structure & synthèse
    assert w.roster_table.isVisible() and not w.roster_cards_scroll.isVisible()
    assert len(w.roster_kpi_boxes) == 7
    assert len(w.roster_role_labels) == 5 and len(w.roster_role_segments) == 5
    role_styles = [w.roster_role_labels[r].styleSheet() for r in ("Gardien","Défenseur","Ailier","Pivot","Universel")]
    assert all("qlineargradient" in s for s in role_styles) and len(set(role_styles)) == 5
    assert all(isinstance(w.roster_role_labels[r], app.ClickableRoleChip) for r in w.roster_role_labels)
    assert w.roster_role_labels["Gardien"].text() == "GARDIEN  2", w.roster_role_labels["Gardien"].text()
    # NIV en chiffres ; POTENTIEL en étoiles seules, sans aucun chiffre.
    assert int(w.roster_table.item(0, 12).text()) >= 1 and w.roster_table.item(0, 12).icon().isNull()
    pot_txt = w.roster_table.item(0, 13).text()
    assert "★" in pot_txt and not any(ch.isdigit() for ch in pot_txt), pot_txt
    assert "/20" not in pot_txt and "20" not in pot_txt, pot_txt
    # En-têtes : infobulles et titre du panneau
    assert "double-clic" in w.roster_table.horizontalHeaderItem(2).toolTip().lower()
    assert "Technique" in w.roster_table.horizontalHeaderItem(5).toolTip()
    assert w.roster_table_title.text() == "JOUEURS SOUS CONTRAT", w.roster_table_title.text()
    assert w.roster_view_table_btn.isChecked() and not w.roster_view_cards_btn.isChecked()
    assert w.roster_cols_btn.isVisible() and not w.roster_cards_sort.isVisible()
    assert w.roster_table.verticalScrollMode() == app.QAbstractItemView.ScrollPerPixel
    assert all(w.roster_table.rowHeight(r) == 46 for r in range(w.roster_table.rowCount()))
    print("1) synthèse unifiée, 5 rôles cliquables, NIV chiffré, POT en étoiles seules, infobulles, mode tableau")

    # ------------------------------------------------------------ 2) filtres & tableau 1600/1360
    for combo in (w.roster_position_filter, w.roster_status_filter):
        need = combo.fontMetrics().horizontalAdvance(combo.currentText()) + 44
        assert need <= combo.width() + 6, (combo.currentText(), combo.width(), need)
    assert w.roster_table.horizontalScrollBar().maximum() == 0
    assert w.roster_table.columnWidth(0) >= 80
    pm = w.grab(); assert not pm.isNull(); pm.save(os.path.join(CAPS, "roster_table_1600.png"))
    w.resize(1360, 900); q.processEvents(); QTest.qWait(180); w._fit_roster_layout(); q.processEvents()
    assert w.roster_table.horizontalScrollBar().maximum() == 0, w.roster_table.horizontalScrollBar().maximum()
    assert w.roster_table_title.text() == "JOUEURS SOUS CONTRAT"
    for lab in (w.roster_fit_value, w.roster_injured_value,
                w.roster_wage_value, w.roster_value_value, w.roster_age_value, w.roster_contracts_value):
        assert lab.text() and lab.text() != "—", lab.text()
    assert w.roster_avg_value.pixmap() is not None and not w.roster_avg_value.pixmap().isNull()
    assert getattr(w, "_roster_kpi_cols", None) == 7
    print("2) tableau 1600/1360 sans débordement horizontal, filtres et KPI lisibles")

    # ------------------------------------------------------------ 3) pastille de rôle cliquable
    w.resize(1600, 900); q.processEvents(); QTest.qWait(120); w._fit_roster_layout(); q.processEvents()
    chip = w.roster_role_labels["Gardien"]
    QTest.mouseClick(chip, Qt.LeftButton); q.processEvents(); QTest.qWait(60); q.processEvents()
    assert w.roster_position_filter.currentText() == "Gardien", w.roster_position_filter.currentText()
    rows = w.roster_table.rowCount()
    assert rows >= 1 and all(w.roster_table.item(r, 3).text() == "Gardien" for r in range(rows))
    assert "qlineargradient" in chip.styleSheet()
    QTest.mouseClick(chip, Qt.LeftButton); q.processEvents(); QTest.qWait(60); q.processEvents()
    assert w.roster_position_filter.currentText() == "Tous les postes"
    assert w.roster_table.rowCount() == 12
    print("3) clic pastille de rôle : filtre Gardien puis retour à tout l'effectif")

    # ------------------------------------------------------------ 4) vue CARTES
    w.roster_view_cards_btn.click(); q.processEvents(); QTest.qWait(120); q.processEvents()
    assert w._roster_view_mode == "cards"
    assert not w.roster_table.isVisible() and w.roster_cards_scroll.isVisible()
    assert w.roster_cards_sort.isVisible() and not w.roster_cols_btn.isVisible()
    assert w.roster_view_cards_btn.isChecked() and not w.roster_view_table_btn.isChecked()
    assert len(w._roster_cards) == 12, len(w._roster_cards)
    first_pid = w._roster_card_order[0]
    first_player = next(p for p in w._roster_rows if int(p["id"]) == first_pid)
    assert first_player["position"] == "Gardien", first_player["position"]
    # clic carte -> sélection + fiche express
    target_pid = w._roster_card_order[4]
    target_row = next(p for p in w._roster_rows if int(p["id"]) == target_pid)
    card = w._roster_cards[target_pid]
    # Carte : potentiel en étoiles sans chiffre (notre équipe uniquement).
    card_txt = " ".join(lab.text() for lab in card.findChildren(QLabel))
    assert "POTENTIEL" in card_txt and "★" in card_txt, card_txt
    import re as _re
    assert not _re.search(r"POTENTIEL\s*</span>\s*<span[^>]*>\s*\d+/20", card_txt), card_txt
    QTest.mouseClick(card, Qt.LeftButton, pos=card.rect().center()); q.processEvents(); QTest.qWait(40); q.processEvents()
    assert w.player_name.text() == f"{target_row['first_name']} {target_row['last_name']}", w.player_name.text()
    assert bool(card.property("selected")) is True
    for pid, other in w._roster_cards.items():
        if pid != target_pid:
            assert bool(other.property("selected")) is False
    # double-clic -> fiche complète
    opened = []
    old_show = w.show_player_profile
    w.show_player_profile = lambda player: opened.append(dict(player))
    try:
        QTest.mouseDClick(card, Qt.LeftButton, pos=card.rect().center()); q.processEvents(); QTest.qWait(40)
    finally:
        w.show_player_profile = old_show
    assert opened and int(opened[-1]["id"]) == target_pid, opened
    # tri des cartes
    w.set_roster_cards_sort("Note ▼"); q.processEvents()
    levels = [app.player_level_from_row(next(p for p in w._roster_rows if int(p["id"]) == pid))
              for pid in w._roster_card_order]
    assert levels == sorted(levels, reverse=True), levels
    w.set_roster_cards_sort("Nom A→Z"); q.processEvents()
    names = [str(next(p for p in w._roster_rows if int(p["id"]) == pid)["last_name"]).lower()
             for pid in w._roster_card_order]
    assert names == sorted(names), names
    w.set_roster_cards_sort("Poste"); q.processEvents()
    pm = w.grab(); assert not pm.isNull(); pm.save(os.path.join(CAPS, "roster_cards_1600.png"))
    print("4) vue cartes : 12 cartes, sélection, double-clic, tris Note/Nom/Poste")

    # ------------------------------------------------------------ 5) recherche fluide (debounce)
    w.search_player.setText("introuvable-xyz")
    assert w.roster_table.rowCount() == 12, "le filtre doit être temporisé"
    QTest.qWait(220); q.processEvents(); QTest.qWait(80); q.processEvents()
    assert w.roster_table.rowCount() == 0
    assert len(w._roster_cards) == 0
    assert w.player_name.text() == "AUCUN JOUEUR TROUVÉ", w.player_name.text()
    w.search_player.clear(); QTest.qWait(220); q.processEvents(); QTest.qWait(60); q.processEvents()
    assert w.roster_table.rowCount() == 12 and len(w._roster_cards) == 12
    print("5) recherche temporisée : liste et cartes se mettent à jour proprement")

    # ------------------------------------------------------------ 6) densité, options, persistance
    w.set_roster_view_mode("table"); q.processEvents()
    assert w.roster_table.isVisible() and not w.roster_cards_scroll.isVisible()
    w.set_roster_density("compact"); q.processEvents()
    assert all(w.roster_table.rowHeight(r) == 36 for r in range(w.roster_table.rowCount()))
    assert w.roster_table.iconSize() == app.QSize(22, 22), w.roster_table.iconSize()
    w.set_roster_express_visible(False); q.processEvents()
    w.roster_table.setCurrentCell(1, 2); w.update_player_panel(1); q.processEvents()
    assert not w.player_panel.isVisible()
    w.set_roster_express_visible(True); q.processEvents()
    assert w.player_panel.isVisible()
    w.set_roster_summary_visible(False); q.processEvents()
    assert not w.roster_summary_frame.isVisible()
    w.set_roster_summary_visible(True); q.processEvents()
    assert w.roster_summary_frame.isVisible()
    w.set_roster_view_mode("table"); w.set_roster_density("comfort"); q.processEvents()
    assert all(w.roster_table.rowHeight(r) == 46 for r in range(w.roster_table.rowCount()))

    # Dialogue PERSONNALISER : structure + application
    captured = []
    def _exec_apply(dlg, *a, **k):
        captured.append(dlg)
        assert set(dlg.view_buttons) == {"table", "cards"}
        assert set(dlg.density_buttons) == {"comfort", "compact"}
        assert isinstance(dlg.express_chk, QCheckBox) and isinstance(dlg.summary_chk, QCheckBox)
        assert isinstance(dlg.cards_sort_combo, QComboBox)
        for attr in ("cols_btn", "reset_btn", "apply_btn"):
            assert isinstance(getattr(dlg, attr), QPushButton)
        dlg.view_buttons["cards"].click()
        dlg.density_buttons["compact"].click()
        dlg.express_chk.setChecked(False)
        dlg.summary_chk.setChecked(False)
        dlg.cards_sort_combo.setCurrentText("Nom A→Z")
        dlg.apply_btn.click()
        return 0
    old_exec = app.QDialog.exec
    app.QDialog.exec = _exec_apply
    try:
        assert w.open_roster_customize_dialog() is True
    finally:
        app.QDialog.exec = old_exec
    q.processEvents(); QTest.qWait(80); q.processEvents()
    assert w._roster_view_mode == "cards" and w._roster_density == "compact"
    assert w._roster_express_visible is False and w._roster_summary_visible is False
    assert w._roster_cards_sort == "Nom A→Z"
    assert w.roster_cards_scroll.isVisible() and not w.roster_summary_frame.isVisible()
    assert not w.player_panel.isVisible()
    prefs = json.load(open(app.ROSTER_COLS_FILE, encoding="utf-8"))
    assert prefs["view"] == "cards" and prefs["density"] == "compact"
    assert prefs["express"] is False and prefs["summary"] is False and prefs["cards_sort"] == "Nom A→Z"
    assert "order" in prefs and "hidden" in prefs
    # Réinitialisation depuis le dialogue
    def _exec_reset(dlg, *a, **k):
        dlg.reset_btn.click()
        dlg.reject()
        return 0
    app.QDialog.exec = _exec_reset
    try:
        w.open_roster_customize_dialog()
    finally:
        app.QDialog.exec = old_exec
    q.processEvents(); QTest.qWait(80); q.processEvents()
    assert w._roster_view_mode == "table" and w._roster_density == "comfort"
    assert w._roster_express_visible is True and w._roster_summary_visible is True
    assert w._roster_cards_sort == "Poste"
    assert w._roster_col_hidden == set() and w._roster_col_order == list(range(22))
    assert w.roster_table.isVisible() and w.roster_summary_frame.isVisible()
    print("6) personnalisation : dialogue, densité, fiche express, synthèse, reset et sauvegarde")

    # ------------------------------------------------------------ 7) persistance au rechargement
    w.set_roster_view_mode("cards"); w.set_roster_density("compact")
    w.set_roster_express_visible(False); w.set_roster_cards_sort("Salaire ▼")
    q.processEvents()
    w.close(); q.processEvents()
    w2 = app.MainWindow(); w2.setAttribute(Qt.WA_DontShowOnScreen, True)
    w2.resize(1360, 800); w2.show(); q.processEvents()
    w2.app_stack.setCurrentWidget(w2.game_shell); q.processEvents()
    w2.show_page(1); q.processEvents(); w2.refresh_all(); q.processEvents(); QTest.qWait(180)
    w2._fit_roster_layout(); q.processEvents()
    assert w2._roster_view_mode == "cards" and w2._roster_density == "compact"
    assert w2._roster_express_visible is False and w2._roster_cards_sort == "Salaire ▼"
    assert w2.roster_cards_scroll.isVisible() and not w2.roster_table.isVisible()
    assert not w2.player_panel.isVisible()
    order = w2._roster_card_order
    salaries = [int(next(p for p in w2._roster_rows if int(p["id"]) == pid)["salary"] or 0) for pid in order]
    assert salaries == sorted(salaries, reverse=True), salaries
    w2.close(); q.processEvents()
    print("7) préférences d'affichage rechargées automatiquement (cartes, compact, tri salaire)")

    # ------------------------------------------------------------ 8) mode étroit 1000×720 + captures
    w3 = app.MainWindow(); w3.setAttribute(Qt.WA_DontShowOnScreen, True)
    w3.resize(1600, 900); w3.show(); q.processEvents()
    w3.app_stack.setCurrentWidget(w3.game_shell); q.processEvents()
    w3.show_page(1); q.processEvents(); w3.refresh_all(); q.processEvents()
    QTest.qWait(160); w3._fit_roster_layout(); q.processEvents()
    w3.set_roster_view_mode("cards"); q.processEvents()
    w3.resize(1000, 720); q.processEvents(); QTest.qWait(220); w3._fit_roster_layout(); q.processEvents(); QTest.qWait(100)
    assert w3._roster_cards_cols == 2, w3._roster_cards_cols
    vp = w3.roster_cards_scroll.viewport().width()
    for pid, card in w3._roster_cards.items():
        x = card.mapTo(w3.roster_cards_host, QPoint(0, 0)).x()
        assert x + card.width() <= vp + 4, (pid, x, card.width(), vp)
    for combo in (w3.roster_position_filter, w3.roster_status_filter):
        need = combo.fontMetrics().horizontalAdvance(combo.currentText()) + 44
        assert need <= combo.width() + 6, ("étroit", combo.currentText(), combo.width(), need)
    assert w3.roster_view_cards_btn.isVisible() and w3.roster_customize_btn.isVisible()
    pm = w3.grab(); assert not pm.isNull(); pm.save(os.path.join(CAPS, "roster_cards_1000.png"))
    # retour tableau en 1360 : aucun débordement
    w3.set_roster_view_mode("table"); q.processEvents()
    w3.resize(1360, 900); q.processEvents(); QTest.qWait(200); w3._fit_roster_layout(); q.processEvents()
    assert w3.roster_table.horizontalScrollBar().maximum() == 0
    assert w3.roster_table_title.text() == "JOUEURS SOUS CONTRAT"
    w3.close(); q.processEvents()
    print("8) 1000×720 : 2 colonnes de cartes sans débordement ; retour tableau 1360 propre")
finally:
    shutil.rmtree(TMP, ignore_errors=True)
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
print("RESULT: ALL OK")
