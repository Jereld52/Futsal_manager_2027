# -*- coding: utf-8 -*-
"""Direction sportive : miniature du complexe + note en étoiles de son statut."""
import hashlib
import os
import shutil
import sys
import tempfile

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app

TMP = tempfile.mkdtemp(prefix="fm_dashmini_")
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
    from PySide6.QtWidgets import QApplication, QLabel
    from PySide6.QtTest import QTest
    q = QApplication.instance() or QApplication([])
    q.setStyleSheet(app.style_for_theme("Nuit violette"))
    app.MainWindow.show_game_message = lambda self, *a, **k: True
    w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
    w.resize(1600, 900); w.show(); q.processEvents()
    w.activate_career(DB); q.processEvents()
    w.game_options["match_view_mode"] = "2d"; w.apply_match_view_mode(); q.processEvents()
    w.show_page(0); QTest.qWait(120); q.processEvents(); w.refresh_all(); q.processEvents()

    card = w.dashboard_complex_card
    thumb = w.dashboard_complex_thumb
    stars_w = w.dashboard_complex_stars
    assert isinstance(card, app.ComplexCard)
    assert isinstance(thumb, app.ComplexMiniView)
    assert isinstance(stars_w, app.StarRatingView)
    assert card.isVisible()
    assert thumb.width() == 250 and thumb.height() == 140
    assert card.height() >= 150 and stars_w.width() >= 120
    # Grande tuile sur la moitié droite de la page, à côté du climat du club.
    assert card.width() >= 430, card.width()
    _hero = card.parentWidget()
    assert card.x() + card.width() // 2 > _hero.width() // 2, (card.x(), _hero.width())

    def thumb_digest():
        pix = thumb.grab()
        assert not pix.isNull()
        img = pix.toImage()
        cols = {img.pixel(x, y) & 0xFFFFFF for y in range(0, img.height(), 4) for x in range(0, img.width(), 4)}
        assert len(cols) >= 16, len(cols)
        return hashlib.md5(bytes(img.constBits())).hexdigest()

    def check_labels_fit():
        for lab in card.findChildren(QLabel):
            if not lab.isVisible() or not lab.text():
                continue
            assert lab.fontMetrics().horizontalAdvance(lab.text()) <= lab.width() + 2, (lab.text(), lab.width())

    # 1) état de départ : étoiles + statut + textes lisibles
    r0 = stars_w.rating()
    assert 0.5 <= r0 <= 5.0, r0
    assert card.rating_label.text() == ("%.1f / 5" % r0).replace(".", ","), card.rating_label.text()
    statuts = {"EXCEPTIONNEL", "TRÈS BON", "SOLIDE", "CORRECT", "À DÉVELOPPER"}
    assert card.status_label.text() in statuts, card.status_label.text()
    assert card.summary_label.text().startswith("Tribunes ")
    assert "équip." in card.summary_label.text()
    check_labels_fit()
    h0 = thumb_digest()
    print("1) cartouche complexe présent : %.1f/5 %s • %s" % (r0, card.status_label.text(), card.summary_label.text()))

    # 2) complexe au minimum puis au maximum : la note et la miniature évoluent
    c = app.db()
    # retire l'historique de niveaux (plafonds mémorisés) pour repartir du minimum
    c.execute("DELETE FROM meta WHERE key LIKE 'facility_max_%'")
    c.execute("DELETE FROM facility_project")
    c.execute("""UPDATE facility SET arena_level=1, medical_level=1, youth_level=1, marketing_level=1,
                 lighting_level=1, parking_level=1, has_bar=0, has_shop=0, has_vip=0, has_fan_zone=0,
                 video_level=0, volunteer_level=0, restaurant_level=0, ticket_price=12 WHERE id=1""")
    c.commit(); c.close()
    w.refresh_all(); q.processEvents()
    low = stars_w.rating(); low_status = card.status_label.text(); h_low = thumb_digest()
    assert low == 1.0, low
    assert low_status == "À DÉVELOPPER", low_status
    assert card.summary_label.text() == "Tribunes 1/8 • 0/7 équip.", card.summary_label.text()

    c = app.db()
    c.execute("""UPDATE facility SET arena_level=8, medical_level=8, youth_level=8, marketing_level=8,
                 lighting_level=8, parking_level=8, has_bar=1, has_shop=1, has_vip=1, has_fan_zone=1,
                 video_level=3, volunteer_level=3, restaurant_level=3, ticket_price=15 WHERE id=1""")
    c.commit(); c.close()
    w.refresh_all(); q.processEvents()
    high = stars_w.rating(); high_status = card.status_label.text(); h_high = thumb_digest()
    assert high == 5.0, high
    assert high_status == "EXCEPTIONNEL", high_status
    assert card.summary_label.text() == "Tribunes 8/8 • 7/7 équip.", card.summary_label.text()
    assert card.rating_label.text() == "5,0 / 5", card.rating_label.text()
    assert h_low != h_high and h0 != h_high, "la miniature doit refléter le complexe"
    check_labels_fit()

    # 3) réactivité de la miniature aux équipements et à l'éclairage
    c = app.db(); c.execute("UPDATE facility SET has_vip=0 WHERE id=1"); c.commit(); c.close()
    w.refresh_all(); q.processEvents()
    assert thumb_digest() != h_high, "la miniature doit changer sans loge VIP"
    c = app.db(); c.execute("UPDATE facility SET has_vip=1, lighting_level=5 WHERE id=1"); c.commit(); c.close()
    w.refresh_all(); q.processEvents()
    h_night = thumb_digest()
    c = app.db(); c.execute("DELETE FROM meta WHERE key='facility_max_lighting_level'")
    c.execute("UPDATE facility SET lighting_level=1 WHERE id=1"); c.commit(); c.close()
    w.refresh_all(); q.processEvents()
    assert thumb_digest() != h_night, "la miniature doit changer entre jour et nuit"
    c = app.db(); c.execute("UPDATE facility SET lighting_level=8 WHERE id=1"); c.commit(); c.close()
    w.refresh_all(); q.processEvents()
    print("2) notation en étoiles : minimum 1,0/5 → maximum 5,0/5, statuts et miniature mis à jour")

    # 4) clic sur le cartouche : ouvre la page Infrastructure
    w.show_page(0); QTest.qWait(80); q.processEvents()
    assert w.stack.currentIndex() == 0
    QTest.mouseClick(card, Qt.LeftButton)
    QTest.qWait(120); q.processEvents()
    assert w.stack.currentIndex() == 5, w.stack.currentIndex()
    print("3) clic sur la miniature : navigation vers Infrastructure")

    # 5) 1360x900 : la page tient sans défilement et le cartouche reste lisible
    w.resize(1360, 900); QTest.qWait(120); q.processEvents()
    w.show_page(0); QTest.qWait(120); q.processEvents(); w.refresh_all(); q.processEvents()
    page = w.stack.currentWidget()
    assert page.height() <= w.stack.height() + 2, (page.height(), w.stack.height())
    assert card.width() >= 430 and card.x() + card.width() // 2 > card.parentWidget().width() // 2
    check_labels_fit()
    print("4) 1360x900 : page Direction sportive sans défilement, cartouche lisible")
    w.close(); q.processEvents()
finally:
    shutil.rmtree(TMP, ignore_errors=True)

print("OK Direction sportive : miniature du complexe + note en étoiles")
print("RESULT: ALL OK")
