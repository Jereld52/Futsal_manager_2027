# -*- coding: utf-8 -*-
"""Dialogues sans cadre : ascenseurs, listes et menus déroulants doivent
rester cliquables (le filtre de déplacement de fenêtre ne doit jamais
intercepter les contrôles interactifs ni leurs viewports/ascenseurs)."""
import os
import shutil
import sys
import tempfile

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app
import ui_components as ui
from PySide6.QtCore import Qt, QPoint
from PySide6.QtWidgets import (
    QApplication, QDialog, QComboBox, QListWidget, QScrollArea, QTableWidget,
    QAbstractItemView, QAbstractSlider, QScrollBar, QAbstractScrollArea,
    QAbstractButton, QLineEdit, QTabBar, QToolButton, QTextEdit, QPlainTextEdit,
    QSpinBox, QWidget, QVBoxLayout, QLabel, QTabWidget, QPushButton, QCheckBox,
)
from PySide6.QtTest import QTest

q = QApplication.instance() or QApplication([])
TMP = tempfile.mkdtemp(prefix="fm_dlgmouse_")
try:
    os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
    DB = os.path.join(TMP, "saves", "p.db")
    app.SAVE_DIR = os.path.join(TMP, "saves")
    app.DEFAULT_DB_PATH = DB
    app.DB_PATH = DB
    app.DATA_DIR = TMP
    app.BASE_DIR = TMP
    app.OPTIONS_FILE = os.path.join(TMP, "o.json")
    app.ERROR_LOG = os.path.join(TMP, "error.log")
    try:
        app.ROSTER_COLS_FILE = os.path.join(TMP, "rc.json")
    except Exception:
        pass
    app.active_save_path = lambda: DB
    app.set_active_save_path = lambda p: None
    app.init_db(fresh_universe=True, selected_division=2,
                identity={"name": "Mouse FC", "arena_name": "Halle",
                          "color1": "#2f6fed", "color2": "#14171f", "division": 2})
    q.setStyleSheet(app.style_for_theme("Nuit violette"))
    app.MainWindow.show_game_message = lambda self, *a, **k: True

    INTERACTIVE = (QAbstractButton, QLineEdit, QAbstractItemView, QAbstractSlider,
                   QScrollBar, QScrollArea, QAbstractScrollArea, QComboBox, QTabBar,
                   QToolButton, QTextEdit, QPlainTextEdit, QSpinBox)

    def interactive_drag_widgets(root):
        bad = []
        for w in root.findChildren(QWidget):
            if not w.property("dialogDragArea"):
                continue
            cur = w
            while cur is not None and cur is not root:
                if isinstance(cur, INTERACTIVE):
                    bad.append(type(w).__name__ + "<" + type(cur).__name__ + ">")
                    break
                cur = cur.parentWidget()
        return bad

    def button_label_issues(root):
        issues = []
        for b in root.findChildren(QAbstractButton):
            if not b.isVisible():
                continue
            txt = (b.text() or "").strip()
            tip = (b.toolTip() or "").strip()
            if not txt and not tip:
                issues.append(("sans texte ni infobulle", type(b).__name__))
            elif 0 < len(txt) <= 2 and not tip and b.icon().isNull():
                issues.append((txt, "icône sans infobulle"))
        return issues

    # ------------------------------------------------------------ 1) dialogue générique
    dlg = app.QDialog()
    dlg.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
    dlg.setAttribute(Qt.WA_DontShowOnScreen, True)
    lay = QVBoxLayout(dlg)
    combo = app.QComboBox(); combo.addItems(["Sportif", "Financier", "Complet"])
    combo.setMinimumHeight(34); lay.addWidget(combo)
    lst = QListWidget(); lst.addItems([f"Club {i}" for i in range(20)]); lst.setMinimumHeight(120)
    lay.addWidget(lst)
    sa = QScrollArea(); sa.setWidgetResizable(True)
    content = QLabel("ligne\n" * 120); content.setMinimumHeight(1600); sa.setWidget(content)
    lay.addWidget(sa, 1)
    dlg.resize(340, 360); dlg.show(); q.processEvents(); QTest.qWait(140); q.processEvents()
    bad = interactive_drag_widgets(dlg)
    assert not bad, ("zones de drag sur contrôles interactifs", bad)

    # Ascenseur : clic dans la piste -> la valeur défile, le dialogue ne bouge pas.
    sb = sa.verticalScrollBar()
    assert sb is not None and sb.maximum() > 0, sb.maximum()
    assert sb.property("dialogDragArea") in (None, False)
    pos0 = dlg.pos(); before = sb.value()
    QTest.mouseClick(sb, Qt.LeftButton, pos=QPoint(sb.width() // 2, max(4, sb.height() - 10)))
    q.processEvents(); QTest.qWait(80); q.processEvents()
    assert sb.value() > before, (before, sb.value())
    assert dlg.pos() == pos0, (pos0, dlg.pos())

    # Liste : clic sur une ligne -> sélection.
    rect = lst.visualItemRect(lst.item(1))
    QTest.mouseClick(lst.viewport(), Qt.LeftButton, pos=rect.center())
    q.processEvents(); QTest.qWait(60); q.processEvents()
    assert lst.currentRow() == 1, lst.currentRow()

    # Menu déroulant : clic sur un choix -> sélection (et popup refermée).
    QTest.mouseClick(combo, Qt.LeftButton, pos=combo.rect().center())
    q.processEvents(); QTest.qWait(140); q.processEvents()
    pv = combo.view()
    assert combo.currentIndex() == 0
    assert not pv.window().property("dialogDragArea"), "popup marquée zone de drag"
    assert not pv.viewport().property("dialogDragArea"), "viewport popup marqué zone de drag"
    rect = pv.visualRect(pv.model().index(1, 0))
    QTest.mouseMove(pv.viewport(), rect.center()); q.processEvents(); QTest.qWait(60)
    QTest.mouseClick(pv.viewport(), Qt.LeftButton, pos=rect.center())
    q.processEvents(); QTest.qWait(120); q.processEvents()
    assert combo.currentIndex() == 1 and combo.currentText() == "Financier", \
        (combo.currentIndex(), combo.currentText(), pv.isVisible())
    dlg.close(); q.processEvents()

    # Un grand dialogue est borné à l'écran disponible (petits écrans / scaling).
    big = app.QDialog()
    big.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
    big.setAttribute(Qt.WA_DontShowOnScreen, True)
    big.setMinimumSize(1200, 900); big.resize(1280, 940)
    big.show(); q.processEvents(); QTest.qWait(90); q.processEvents()
    av_big = q.primaryScreen().availableGeometry()
    assert big.height() <= av_big.height() + 1, (big.height(), av_big.height())
    if av_big.width() >= 900:
        assert big.width() <= av_big.width() + 1, (big.width(), av_big.width())
    big.close(); q.processEvents()
    print("1) dialogue générique : ascenseur, liste et menu déroulant cliquables sans déplacer la fenêtre ; grand dialogue borné à l'écran")

    # ------------------------------------------------------------ 2) vraie fiche joueur
    w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
    w.resize(1600, 900); w.show(); q.processEvents()
    w.activate_career(DB); q.processEvents()
    w.app_stack.setCurrentWidget(w.game_shell); q.processEvents()
    c = app.db()
    p = c.execute("""SELECT p.*, 'Mouse FC' club_name, 2 club_division,
                            0 scout_knowledge, 0 scout_reports
                     FROM player p WHERE p.club_id=1 ORDER BY id LIMIT 1""").fetchone()
    c.close()
    orig_exec = app.QDialog.exec
    seen = {}

    def fake_profile(d, *a, **k):
        d.setAttribute(Qt.WA_DontShowOnScreen, True)
        d.show(); q.processEvents(); QTest.qWait(140); q.processEvents()
        d.resize(d.width(), 430); q.processEvents(); QTest.qWait(90); q.processEvents()
        tabs = d.findChild(QTabWidget, "ProfileTabs")
        area = tabs.widget(0)
        sb = area.verticalScrollBar()
        bad = interactive_drag_widgets(d)
        pos0 = d.pos(); before = sb.value()
        QTest.mouseClick(sb, Qt.LeftButton, pos=QPoint(sb.width() // 2, max(4, sb.height() - 8)))
        q.processEvents(); QTest.qWait(80); q.processEvents()
        seen["bad"] = bad; seen["scroll"] = (before, sb.value()); seen["moved"] = d.pos() != pos0
        seen["labels"] = button_label_issues(d)
        d.reject(); return QDialog.Rejected

    app.QDialog.exec = fake_profile
    try:
        w.open_player_profile(int(p["id"])); q.processEvents()
    finally:
        app.QDialog.exec = orig_exec
    assert not seen["bad"], seen["bad"]
    assert not seen["labels"], seen["labels"]
    assert seen["scroll"][1] > seen["scroll"][0], seen["scroll"]
    assert not seen["moved"], "le dialogue a bougé au clic sur l'ascenseur"
    print("2) fiche joueur : l'ascenseur défile sans déplacer le dialogue")

    # ------------------------------------------------------------ 3) vrai dialogue partenariat
    part = {}

    def fake_partner(d, *a, **k):
        d.setAttribute(Qt.WA_DontShowOnScreen, True)
        d.show(); q.processEvents(); QTest.qWait(140); q.processEvents()
        bad = interactive_drag_widgets(d)
        combo = d.findChild(QComboBox)
        lst = d.findChild(QListWidget, "PartnerClubList")
        assert combo is not None and lst is not None
        assert lst.count() >= 2, lst.count()
        r = lst.visualItemRect(lst.item(1))
        QTest.mouseClick(lst.viewport(), Qt.LeftButton, pos=r.center())
        q.processEvents(); QTest.qWait(70); q.processEvents()
        row_after = lst.currentRow()
        QTest.mouseClick(combo, Qt.LeftButton, pos=combo.rect().center())
        q.processEvents(); QTest.qWait(130); q.processEvents()
        pv = combo.view()
        rr = pv.visualRect(pv.model().index(1, 0))
        QTest.mouseMove(pv.viewport(), rr.center()); q.processEvents(); QTest.qWait(55)
        QTest.mouseClick(pv.viewport(), Qt.LeftButton, pos=rr.center())
        q.processEvents(); QTest.qWait(110); q.processEvents()
        part["bad"] = bad; part["row"] = row_after; part["idx"] = combo.currentIndex()
        part["txt"] = combo.currentText()
        # Le bouton VALIDER accepte bien une fois le club sélectionné
        btns = [b for b in d.findChildren(app.QPushButton) if "VALIDER" in b.text().upper()]
        part["default"] = bool(btns and btns[0].isDefault())
        part["labels"] = button_label_issues(d)
        if btns: QTest.mouseClick(btns[0], Qt.LeftButton); q.processEvents()
        return d.result()

    app.QDialog.exec = fake_partner
    try:
        created = w.open_partnership_dialog()
    finally:
        app.QDialog.exec = orig_exec
    assert not part["bad"], part["bad"]
    assert not part["labels"], part["labels"]
    assert part["row"] == 1, part
    assert part["idx"] == 1 and part["txt"] == "Financier", part
    assert part["default"], "bouton VALIDER non défini par défaut"
    assert created is True, "le partenariat n'a pas été créé via le bouton VALIDER"
    print("3) partenariat : liste, menu TYPE et bouton VALIDER fonctionnels à la souris")

    # ------------------------------------------------------------ 4) Options (souris + clavier)
    opts = dict(app.load_game_options())
    od = app.GameOptionsDialog(opts, w)
    od.setAttribute(Qt.WA_DontShowOnScreen, True)
    od.show(); q.processEvents(); QTest.qWait(140); q.processEvents()
    assert not interactive_drag_widgets(od), interactive_drag_widgets(od)
    assert not button_label_issues(od), button_label_issues(od)
    av = q.primaryScreen().availableGeometry()
    assert od.height() <= av.height() + 1, (od.height(), av.height())
    save_btn = next(b for b in od.findChildren(QPushButton)
                    if "ENREGISTRER" in b.text().upper())
    cancel_btn = next(b for b in od.findChildren(QPushButton)
                      if "ANNULER" in b.text().upper())
    assert save_btn.isDefault() and not cancel_btn.autoDefault(), "bouton par défaut manquant (Options)"
    # case à cocher cliquable à la souris
    chk = od.sound_enabled_box
    before_chk = chk.isChecked()
    QTest.mouseClick(chk, Qt.LeftButton, pos=QPoint(8, max(2, chk.height() // 2)))
    q.processEvents(); QTest.qWait(40); q.processEvents()
    assert chk.isChecked() != before_chk, "case à cocher non cliquable"
    # onglet cliquable à la souris
    otabs = od.findChild(QTabWidget)
    otb = otabs.tabBar(); target_tab = 1
    QTest.mouseClick(otb, Qt.LeftButton, pos=otb.tabRect(target_tab).center())
    q.processEvents(); QTest.qWait(60); q.processEvents()
    assert otabs.currentIndex() == target_tab, otabs.currentIndex()
    # Échap ferme le dialogue sans souris
    od.setFocus(); QTest.keyClick(od, Qt.Key_Escape); q.processEvents(); QTest.qWait(60)
    assert not od.isVisible() and od.result() == QDialog.Rejected, od.result()
    od.close(); q.processEvents()
    print("4) options : case/onglet cliquables, bouton ENREGISTRER par défaut, Échap ferme")

    # ------------------------------------------------------------ 5) Contrat (contre-proposition)
    terms = {}

    def fake_terms(d, *a, **k):
        d.setAttribute(Qt.WA_DontShowOnScreen, True)
        d.show(); q.processEvents(); QTest.qWait(110); q.processEvents()
        terms["bad"] = interactive_drag_widgets(d)
        terms["labels"] = button_label_issues(d)
        spins = d.findChildren(QSpinBox)
        assert len(spins) >= 2, len(spins)
        amount_box, years_box = spins[0], spins[1]
        send = next(b for b in d.findChildren(QPushButton)
                    if "CONFIRMER" in b.text().upper())
        cancel = next(b for b in d.findChildren(QPushButton)
                      if "ANNULER" in b.text().upper())
        terms["default"] = bool(send.isDefault() and not cancel.autoDefault())
        # Navigation clavier : chaîne de focus Tab (champs + bouton validant)
        chain = []; cur = amount_box
        for _ in range(80):
            cur = cur.nextInFocusChain()
            if cur is amount_box: break
            chain.append(cur)
        terms["tab"] = (amount_box.focusPolicy() != Qt.NoFocus
                        and years_box.focusPolicy() != Qt.NoFocus
                        and send.focusPolicy() != Qt.NoFocus
                        and (years_box in chain or (years_box.lineEdit() in chain))
                        and (send in chain or send.lineEdit() in chain if hasattr(send, "lineEdit") else send in chain))
        # Entrée valide le bouton par défaut sans souris (filtre clavier dialogue)
        amount_box.setFocus(); q.processEvents()
        QTest.keyClick(amount_box, Qt.Key_Return); q.processEvents(); QTest.qWait(60)
        terms["accepted"] = d.result()
        if d.isVisible():
            QTest.mouseClick(send, Qt.LeftButton); q.processEvents()
        return d.result()

    app.QDialog.exec = fake_terms
    try:
        terms_res = w.counter_terms_dialog("Test contrat", "Choisis les termes.", 5000, years=2,
                                           info="Exigence : 5 000 € / mois")
    finally:
        app.QDialog.exec = orig_exec
    assert not terms["bad"], terms["bad"]
    assert not terms["labels"], terms["labels"]
    assert terms["default"], "bouton CONFIRMER non défini par défaut"
    assert terms["tab"], "Tab ne déplace pas le focus"
    assert terms["accepted"] == QDialog.Accepted, "Entrée ne valide pas le contrat"
    assert terms_res == {"amount": 5000, "years": 2}, terms_res
    print("5) contrat : Tab, Entrée valide, bouton par défaut, aucun drag sur les champs")

    # ------------------------------------------------------------ 6) Colonnes de l'effectif
    cols = {}

    def fake_cols(d, *a, **k):
        d.setAttribute(Qt.WA_DontShowOnScreen, True)
        d.show(); q.processEvents(); QTest.qWait(140); q.processEvents()
        cols["bad"] = interactive_drag_widgets(d)
        cols["labels"] = button_label_issues(d)
        body = d.findChild(QScrollArea)
        assert body is not None
        sb = body.verticalScrollBar(); assert sb.maximum() > 0, sb.maximum()
        p0 = d.pos(); b0 = sb.value()
        QTest.mouseClick(sb, Qt.LeftButton, pos=QPoint(sb.width() // 2, max(4, sb.height() - 8)))
        q.processEvents(); QTest.qWait(70); q.processEvents()
        cols["scroll"] = sb.value() > b0 and d.pos() == p0
        # case à cocher : masque/affiche une colonne
        chk = d.findChild(QCheckBox)
        assert chk is not None
        col_name = chk.text()
        tbl = w.roster_table
        col_idx = next((c for c in range(tbl.columnCount())
                        if tbl.horizontalHeaderItem(c) and tbl.horizontalHeaderItem(c).text() == col_name), -1)
        assert col_idx >= 0, (col_name, [tbl.horizontalHeaderItem(c).text() for c in range(tbl.columnCount())])
        was_hidden = tbl.isColumnHidden(col_idx)
        QTest.mouseClick(chk, Qt.LeftButton, pos=QPoint(10, max(2, chk.height() // 2)))
        q.processEvents(); QTest.qWait(80); q.processEvents()
        cols["toggle"] = tbl.isColumnHidden(col_idx) != was_hidden
        close_btn = next(b for b in d.findChildren(QPushButton) if "FERMER" in b.text().upper())
        cols["default"] = close_btn.isDefault()
        QTest.mouseClick(close_btn, Qt.LeftButton); q.processEvents()
        return d.result()

    app.QDialog.exec = fake_cols
    try:
        w.open_roster_columns_dialog()
    finally:
        app.QDialog.exec = orig_exec
    assert not cols["bad"], cols["bad"]
    assert not cols["labels"], cols["labels"]
    assert cols["scroll"], "ascenseur des colonnes inactif ou déplacement du dialogue"
    assert cols["toggle"], "case de colonne non cliquable"
    assert cols["default"], "bouton FERMER non défini par défaut"
    print("6) colonnes : ascenseur, case à cocher et bouton FERMER par défaut")

    # ------------------------------------------------------------ 7) Fiche club
    club = {}

    def fake_club(d, *a, **k):
        d.setAttribute(Qt.WA_DontShowOnScreen, True)
        d.show(); q.processEvents(); QTest.qWait(150); q.processEvents()
        club["bad"] = interactive_drag_widgets(d)
        club["labels"] = button_label_issues(d)
        av2 = q.primaryScreen().availableGeometry()
        club["fit_h"] = d.height() <= av2.height() + 1
        if av2.width() >= 900:
            club["fit_w"] = d.width() <= av2.width() + 1
        tabs_c = d.findChild(QTabWidget)
        assert tabs_c is not None and tabs_c.count() >= 2
        tb = tabs_c.tabBar(); target_c = (tabs_c.currentIndex() + 1) % tabs_c.count()
        QTest.mouseClick(tb, Qt.LeftButton, pos=tb.tabRect(target_c).center())
        q.processEvents(); QTest.qWait(80); q.processEvents()
        club["tab"] = tabs_c.currentIndex() == target_c
        close_c = next(b for b in d.findChildren(QPushButton)
                       if "FERMER LA FICHE" in b.text().upper())
        club["default"] = close_c.isDefault()
        QTest.mouseClick(close_c, Qt.LeftButton); q.processEvents()
        return d.result()

    app.QDialog.exec = fake_club
    try:
        w.show_club_profile(1)
    finally:
        app.QDialog.exec = orig_exec
    assert not club["bad"], club["bad"]
    assert not club["labels"], club["labels"]
    assert club.get("fit_h") and club.get("fit_w", True), ("fiche club hors écran", club)
    assert club["tab"], "onglet de la fiche club non cliquable"
    assert club["default"], "bouton FERMER LA FICHE non défini par défaut"
    print("7) fiche club : onglets cliquables, tient dans l'écran, bouton FERMER par défaut")

    # ------------------------------------------------------------ 8) Sélection de joueur (prêt)
    c = app.db()
    free = c.execute("SELECT id FROM player WHERE is_free_agent=1 ORDER BY id LIMIT 1").fetchone()
    assert free is not None
    c.execute("""UPDATE player SET club_id=1,is_free_agent=0,contract_years=3,age=18,
                        transfer_listed=0,loan_from_club=0,injury_days=0,injury_matches=0
                 WHERE id=?""", (int(free["id"]),))
    c.commit(); c.close()
    loan = {}

    def fake_loan(d, *a, **k):
        d.setAttribute(Qt.WA_DontShowOnScreen, True)
        d.show(); q.processEvents(); QTest.qWait(140); q.processEvents()
        loan["bad"] = interactive_drag_widgets(d)
        loan["labels"] = button_label_issues(d)
        combos = d.findChildren(QComboBox)
        assert len(combos) >= 2, len(combos)
        player_combo = combos[0]
        assert player_combo.count() >= 1
        send = next(b for b in d.findChildren(QPushButton)
                    if "ENVOYER LA DEMANDE" in b.text().upper())
        cancel = next(b for b in d.findChildren(QPushButton)
                      if "ANNULER" in b.text().upper())
        loan["default"] = bool(send.isDefault() and not cancel.autoDefault())
        # Chaîne Tab : le joueur puis le club sont atteignables au clavier
        chain = []; cur = player_combo
        for _ in range(80):
            cur = cur.nextInFocusChain()
            if cur is player_combo: break
            chain.append(cur)
        club_combo = combos[1]
        loan["tab"] = (player_combo.focusPolicy() != Qt.NoFocus
                       and club_combo.focusPolicy() != Qt.NoFocus
                       and send.focusPolicy() != Qt.NoFocus
                       and (club_combo in chain or (club_combo.lineEdit() in chain if hasattr(club_combo, "lineEdit") and club_combo.lineEdit() else False))
                       and send in chain)
        # Échap annule sans envoyer
        d.setFocus(); QTest.keyClick(d, Qt.Key_Escape); q.processEvents(); QTest.qWait(50)
        loan["escape"] = (not d.isVisible()) and d.result() == QDialog.Rejected
        if d.isVisible():
            QTest.mouseClick(cancel, Qt.LeftButton); q.processEvents()
        return d.result()

    app.QDialog.exec = fake_loan
    try:
        sent = w.open_loan_out_dialog()
    finally:
        app.QDialog.exec = orig_exec
    assert not loan["bad"], loan["bad"]
    assert not loan["labels"], loan["labels"]
    assert loan["default"], "bouton ENVOYER LA DEMANDE non défini par défaut"
    assert loan["tab"], "Tab bloqué dans la sélection de joueur"
    assert loan["escape"] and sent is False, ("Échap n'annule pas le prêt", loan, sent)
    print("8) sélection de joueur (prêt) : listes sans drag, Tab, Échap annule, défaut prêt")

    w.close(); q.processEvents()
finally:
    shutil.rmtree(TMP, ignore_errors=True)
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
print("RESULT: ALL OK")
