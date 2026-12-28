# -*- coding: utf-8 -*-
"""Fiche joueur : 5 onglets scrollables, contenus répartis, aucun débordement horizontal."""
import os
import shutil
import sys
import tempfile

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app

TMP = tempfile.mkdtemp(prefix="fm_proftabs_")
try:
    os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
    DB = os.path.join(TMP, "saves", "p.db")
    app.SAVE_DIR = os.path.join(TMP, "saves"); app.DEFAULT_DB_PATH = DB; app.DB_PATH = DB
    app.DATA_DIR = TMP; app.BASE_DIR = TMP; app.OPTIONS_FILE = os.path.join(TMP, "o.json")
    app.active_save_path = lambda: DB
    app.set_active_save_path = lambda p: None
    app.init_db(fresh_universe=True, selected_division=2,
                identity={"name": "Horizon Futsal", "arena_name": "Arena Horizon",
                          "color1": "#2f6fed", "color2": "#14171f", "division": 2})

    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication, QLabel, QScrollArea, QTabWidget, QDialog, QProgressBar
    from PySide6.QtTest import QTest
    q = QApplication.instance() or QApplication([])
    q.setStyleSheet(app.style_for_theme("Nuit violette"))
    app.MainWindow.show_game_message = lambda self, *a, **k: True
    w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
    w.resize(1600, 900); w.show(); q.processEvents()
    w.activate_career(DB); q.processEvents()
    w.show_page(1); q.processEvents()

    conn = app.db()
    p = conn.execute("SELECT * FROM player WHERE club_id=1 LIMIT 1").fetchone()
    conn.close()

    seen = {}
    orig_exec = QDialog.exec

    def fake_exec(dlg):
        dlg.setAttribute(Qt.WA_DontShowOnScreen, True)
        dlg.show(); q.processEvents()
        seen["dlg"] = dlg
        return 0

    QDialog.exec = fake_exec
    try:
        w.show_player_profile(p)
        q.processEvents()
    finally:
        QDialog.exec = orig_exec

    dlg = seen["dlg"]
    tabs = dlg.findChild(QTabWidget, "ProfileTabs")
    assert tabs is not None, "QTabWidget ProfileTabs manquant"
    labels = [tabs.tabText(i) for i in range(tabs.count())]
    assert labels == ["PROFIL", "ATTRIBUTS", "STATISTIQUES", "CARRIÈRE", "GESTION"], labels
    assert dlg.height() <= 760 + 2, dlg.height()
    assert dlg.minimumWidth() >= 900, dlg.minimumWidth()
    print("1) fiche joueur en 5 onglets :", " / ".join(labels))

    def texts(widget):
        return " | ".join(lab.text() for lab in widget.findChildren(QLabel))

    tabs.setCurrentIndex(0); q.processEvents()
    prof = tabs.widget(0)
    attr = tabs.widget(1)
    stats = tabs.widget(2)
    career = tabs.widget(3)
    gest = tabs.widget(4)

    assert isinstance(prof, QScrollArea) and isinstance(attr, QScrollArea)
    assert isinstance(stats, QScrollArea) and isinstance(gest, QScrollArea)

    t_prof = texts(prof)
    assert "FORME & DISPONIBILITÉ" in t_prof and "PROFIL DE JEU" in t_prof
    assert "CONTRAT" not in t_prof and "GESTION DU JOUEUR" not in t_prof
    assert "ATTRIBUTS" not in t_prof
    t_attr = texts(attr)
    assert "ATTRIBUTS" in t_attr and "MENTAL CACHÉ" in t_attr, "attributs et traits dans ATTRIBUTS"
    assert "STATISTIQUES DÉTAILLÉES" not in t_attr
    t_stats = texts(stats)
    assert "STATISTIQUES DÉTAILLÉES" in t_stats and "COMPÉTITION" in t_stats
    assert "RENDEMENT DE LA SAISON" in t_stats
    t_gest = texts(gest)
    assert "GESTION DU JOUEUR" in t_gest and "CONTRAT" in t_gest and "VALEUR" in t_gest
    assert "CONSEIL DU STAFF" in t_gest
    assert career is not None and career.findChildren(QLabel), "onglet CARRIÈRE vide"
    radar = dlg.findChild(app.PlayerRadarWidget)
    assert radar is not None and len(radar.labels) == 6 and len(radar.values) == 6
    assert all(v > 0 for v in radar.values) and radar.height() >= 200
    # Modernisation : plus aucune barre de statistiques, des chiffres 1-20 lisibles.
    for tab_name, tab in (("PROFIL", prof), ("ATTRIBUTS", attr), ("STATISTIQUES", stats)):
        assert not tab.findChildren(QProgressBar), (tab_name, "barres de stats encore présentes")
    prof_vals = [lbl.text() for lbl in prof.findChildren(QLabel)
                 if lbl.text().isdigit() and 1 <= int(lbl.text()) <= 20]
    assert len(prof_vals) >= 4, prof_vals
    assert sum(1 for lbl in prof.findChildren(QLabel) if lbl.text().strip() == "/20") >= 4
    attr_vals = [lbl.text() for lbl in attr.findChildren(QLabel)
                 if lbl.text().isdigit() and 1 <= int(lbl.text()) <= 20]
    assert len(attr_vals) >= 10, attr_vals
    assert sum(1 for lbl in attr.findChildren(QLabel) if lbl.text().strip() == "/20") >= 10
    all_texts = " | ".join(lbl.text() for lbl in dlg.findChildren(QLabel))
    assert "NIVEAU" in all_texts and "POTENTIEL" in all_texts
    assert "CONTRAT" not in t_prof and "GESTION DU JOUEUR" not in t_prof
    # Potentiel de NOTRE équipe : étoiles seules, aucun chiffre /20.
    score = dlg.findChild(app.QFrame, "HeroScore")
    assert score is not None
    assert score.findChild(QLabel, "ProfilePotentialCaption") is not None
    pot_stars = score.findChild(app.StarRatingWidget, "ProfilePotentialStars")
    assert pot_stars is not None and "/20" not in pot_stars.toolTip()
    assert sum(1 for lbl in score.findChildren(QLabel) if lbl.text().strip() == "/20") == 1, \
        [lbl.text() for lbl in score.findChildren(QLabel)]
    print("2b) potentiel de notre équipe : étoiles seules, sans chiffre /20")
    print("2) contenus répartis : pods numériques 1-20 + radar, attributs sans barres, stats, carrière, gestion")

    # Chaque onglet défile verticalement et ne déborde jamais horizontalement.
    for idx in range(tabs.count()):
        tabs.setCurrentIndex(idx); q.processEvents()
        tab = tabs.widget(idx)
        areas = tab.findChildren(QScrollArea) if not isinstance(tab, QScrollArea) else [tab]
        assert areas, ("aucun QScrollArea", idx)
        for sa in areas:
            assert sa.widgetResizable()
            assert sa.horizontalScrollBarPolicy() == Qt.ScrollBarAlwaysOff, (idx, sa.horizontalScrollBarPolicy())
            assert sa.verticalScrollBarPolicy() == Qt.ScrollBarAsNeeded
            page = sa.widget()
            assert page.width() <= sa.viewport().width() + 2, (
                tabs.tabText(idx), "débordement horizontal", page.width(), sa.viewport().width())
            assert sa.horizontalScrollBar().maximum() == 0
    print("3) aucun débordement horizontal sur les 5 onglets")

    # Le défilement vertical fonctionne dès que le contenu dépasse la hauteur visible.
    checked = 0
    for idx, sa in ((0, prof), (1, attr), (2, stats), (4, gest)):
        tabs.setCurrentIndex(idx); q.processEvents()
        page = sa.widget()
        old_min = page.minimumHeight()
        page.setMinimumHeight(sa.viewport().height() + 500)
        q.processEvents()
        sb = sa.verticalScrollBar()
        assert sb.maximum() > 0, (tabs.tabText(idx), "scrollbar inactif")
        sb.setValue(sb.maximum()); q.processEvents()
        assert sb.value() > 0, (tabs.tabText(idx), sb.value())
        assert sb.isVisible(), (tabs.tabText(idx), "scrollbar masquée")
        sb.setValue(0); page.setMinimumHeight(old_min); q.processEvents()
        checked += 1
    assert checked == 4
    print("4) ascenseur vertical opérationnel dans PROFIL / ATTRIBUTS / STATISTIQUES / GESTION")

    # Écran contraint (portable 1366×768 / mise à l'échelle) : le dialogue est
    # borné à l'écran et le contenu de l'onglet défile par l'ascenseur.
    tabs.setCurrentIndex(0); q.processEvents()
    dlg.resize(dlg.width(), 430); q.processEvents()
    sb_cap = prof.verticalScrollBar()
    assert sb_cap.maximum() > 0, ("contenu plus haut que le dialogue", sb_cap.maximum())
    sb_cap.setValue(sb_cap.maximum()); q.processEvents()
    assert sb_cap.value() == sb_cap.maximum() and sb_cap.value() > 0
    sb_cap.setValue(0); q.processEvents()
    print("4b) dialogue borné à l'écran : l'ascenseur descend jusqu'au bas du contenu")

    dlg.close(); q.processEvents()

    # Fiche d'un joueur d'un AUTRE club : potentiel masqué (ni bloc, ni étoiles).
    _c2 = app.db()
    _other_id = int(_c2.execute("SELECT id FROM player WHERE club_id<>1 ORDER BY id LIMIT 1").fetchone()["id"])
    _c2.close()
    seen2 = {}
    orig_exec2 = QDialog.exec
    def fake_exec2(d2, *a, **k):
        d2.setAttribute(Qt.WA_DontShowOnScreen, True)
        d2.show(); q.processEvents(); QTest.qWait(80); q.processEvents()
        seen2["dlg"] = d2
        return 0
    QDialog.exec = fake_exec2
    try:
        w.open_club_player_profile(_other_id); q.processEvents()
    finally:
        QDialog.exec = orig_exec2
    d2 = seen2.get("dlg")
    assert d2 is not None, "fiche joueur adverse non ouverte"
    assert d2.findChild(QLabel, "ProfilePotentialCaption") is None, "potentiel visible pour un autre club"
    assert d2.findChild(app.StarRatingWidget, "ProfilePotentialStars") is None, "étoiles potentiel visibles pour un autre club"
    _txt2 = " | ".join(lbl.text() for lbl in d2.findChildren(QLabel))
    assert "POTENTIEL" not in _txt2, [t for t in _txt2.split(" | ") if "POTENTIEL" in t]
    d2.close(); q.processEvents()
    print("4c) joueur d'un autre club : potentiel entièrement masqué")

    w.close(); q.processEvents()
finally:
    shutil.rmtree(TMP, ignore_errors=True)

print("OK Fiche joueur : onglets scrollables sans débordement")
print("RESULT: ALL OK")
