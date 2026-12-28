# -*- coding: utf-8 -*-
"""Bloc « CARRIÈRE — AUJOURD'HUI » de la sidebar : aéré, lisible, sans
chevauchement ni texte tronqué, en 1600x900, 1360x900 et 768p/720p (défilement)."""
import os
import shutil
import sys
import tempfile

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QLabel
from PySide6.QtTest import QTest

q = QApplication.instance() or QApplication([])
CAPS = r"C:\FM2027V2\tests\captures"
os.makedirs(CAPS, exist_ok=True)
TMP = tempfile.mkdtemp(prefix="fm_sidebar_career_")
try:
    os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
    DB = os.path.join(TMP, "saves", "p.db")
    app.SAVE_DIR = os.path.join(TMP, "saves"); app.DEFAULT_DB_PATH = DB; app.DB_PATH = DB
    app.DATA_DIR = TMP; app.BASE_DIR = TMP; app.OPTIONS_FILE = os.path.join(TMP, "game_options.json")
    app.active_save_path = lambda: DB
    app.set_active_save_path = lambda p: None
    app.init_db(fresh_universe=True, selected_division=2,
                identity={"name": "Horizon Futsal", "arena_name": "Arena Horizon",
                          "color1": "#2f6fed", "color2": "#14171f", "division": 2})
    c = app.db()
    fx = c.execute("SELECT id FROM fixture WHERE home_club_id=1 ORDER BY fixture_date LIMIT 1").fetchone()
    cd = c.execute('SELECT career."current_date" cd FROM career WHERE id=1').fetchone()["cd"]
    c.execute("UPDATE fixture SET played=0, fixture_date=? WHERE id=?", (cd, int(fx["id"])))
    c.commit(); c.close()
    q.setStyleSheet(app.style_for_theme("Nuit violette"))
    app.MainWindow.show_game_message = lambda self, *a, **k: True
    w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
    w.resize(1600, 900); w.show(); q.processEvents()
    w.activate_career(DB); q.processEvents()
    w.game_options["match_view_mode"] = "2d"; w.apply_match_view_mode(); q.processEvents()
    w.app_stack.setCurrentWidget(w.game_shell)
    w.show_page(0); QTest.qWait(260); q.processEvents(); QTest.qWait(80); q.processEvents()

    panel = w.advance_button.parentWidget()
    assert panel is w.play_matchday_btn.parentWidget() and panel.objectName() == "DayPanel", panel.objectName()
    labels = [l for l in panel.findChildren(QLabel) if l.isVisible()]
    texts = [l.text() for l in labels]
    assert any("CARRIÈRE" in t and "AUJOURD'HUI" in t for t in texts), texts
    assert w.advance_button.text() == "CONTINUER", w.advance_button.text()
    assert w.play_matchday_btn.isVisible() and "OUVRIR LE MATCH" in w.play_matchday_btn.text(), w.play_matchday_btn.text()
    assert "J" in w.play_matchday_btn.text(), w.play_matchday_btn.text()
    assert w.side_date_label.text() == app.fmt_date_fr(cd), (w.side_date_label.text(), cd)
    assert w.side_opponent_meta.text().startswith(("DOMICILE", "EXTÉRIEUR")), w.side_opponent_meta.text()
    assert w.side_opponent_name.text() and "\n" not in w.side_opponent_name.text()
    assert w.side_opponent_name.wordWrap() and w.match_countdown_text.wordWrap()
    print("1) contenu : titre, date inline, affiche du match, CONTINUER et OUVRIR LE MATCH")

    def check_layout(tag):
        panel = w.advance_button.parentWidget()
        adv = w.advance_button; play = w.play_matchday_btn
        card = w.side_opponent_meta.parentWidget()
        pg = panel.geometry(); cg = card.geometry(); ag = adv.geometry(); gg = play.geometry()
        # Aération : cartes et boutons séparés, rien ne se chevauche
        assert cg.top() >= 0 and cg.bottom() < ag.top(), (tag, cg, ag)
        assert ag.bottom() + 3 <= gg.top(), (tag, ag, gg)
        assert gg.bottom() <= pg.height() - 6, (tag, gg, pg)
        assert ag.left() >= 8 and ag.right() <= pg.width() - 8, (tag, ag, pg)
        assert gg.left() >= 8 and gg.right() <= pg.width() - 8, (tag, gg, pg)
        # Boutons confortables et pleine largeur
        assert 32 <= ag.height() <= 38 and 32 <= gg.height() <= 38, (tag, ag.height(), gg.height())
        assert ag.width() >= pg.width() - 30 and gg.width() >= pg.width() - 30, (tag, ag.width(), gg.width())
        assert ag.width() >= adv.sizeHint().width() and gg.width() >= play.sizeHint().width()
        # Le panneau respire et reste dans la sidebar
        assert pg.height() >= 172, (tag, pg.height())
        side = panel.parentWidget()
        assert pg.bottom() <= side.height(), (tag, pg, side.height())
        # Styles distincts : vert pour continuer, bleu pour ouvrir le match
        assert "#2c815c" in adv.styleSheet() or "#2b5f8d" in adv.styleSheet()
        assert "1e4569" in play.styleSheet() or "2b5f8d" in play.styleSheet()
        # Libellés non tronqués quand le texte tient sur une ligne
        for lab in (w.side_date_label, w.side_opponent_name, w.match_countdown_text,
                    w.side_opponent_meta):
            assert lab.isVisible() and lab.height() >= 8 and lab.width() >= 100, (tag, lab.text(), lab.geometry())
        # Date sur la même ligne que le titre
        date_top = w.side_date_label.mapTo(panel, w.side_date_label.rect().topLeft()).y()
        assert 0 <= date_top <= 18, (tag, date_top)
        # Textes des boutons lisibles dans la largeur
        for btn in (adv, play):
            need = btn.fontMetrics().horizontalAdvance(btn.text())
            assert btn.width() >= need + 8, (tag, btn.text(), btn.width(), need)

    for W, H, tag in ((1600, 900, "1600x900"), (1360, 900, "1360x900")):
        w.resize(W, H); QTest.qWait(200); q.processEvents(); w.show_page(0); QTest.qWait(150); q.processEvents()
        check_layout(tag)
        assert not w.grab().isNull()
        print("2) %s : bloc aéré, boutons 34px espacés, date alignée, aucun chevauchement" % tag)

    # Capture de preuve (environnement hors écran)
    w.resize(1600, 900); QTest.qWait(160); q.processEvents(); w.show_page(0); QTest.qWait(140); q.processEvents()
    w.grab().save(os.path.join(CAPS, "sidebar_career_1600.png"))

    # 768p et 720p : le bloc reste lisible et le défilement est propre
    for W, H, tag in ((1366, 768, "768p"), (1280, 720, "720p")):
        w.resize(W, H); QTest.qWait(200); q.processEvents(); w.show_page(0); QTest.qWait(160); q.processEvents()
        panel = w.advance_button.parentWidget()
        assert panel.isVisible() and panel.geometry().bottom() <= w.height(), (tag, panel.geometry(), w.height())
        assert w.advance_button.isVisible() and w.play_matchday_btn.isVisible()
        nav_max = w._nav_scroll.verticalScrollBar().maximum()
        main_max = w.main_scroll.verticalScrollBar().maximum()
        assert nav_max >= 0 and main_max >= 0
        if H <= 768:
            assert nav_max > 0 or main_max > 0, (tag, nav_max, main_max)
        assert not w.grab().isNull()
    print("3) 768p/720p : bloc visible, défilement navigation/contenu opérationnel")
    w.close(); q.processEvents()
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print("RESULT: ALL OK")
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
