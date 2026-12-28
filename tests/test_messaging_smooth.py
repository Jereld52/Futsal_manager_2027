# -*- coding: utf-8 -*-
"""Messagerie lissée : rail allégé, liste aérée, lecture épurée, mode étroit
sans chevauchement, défilement fluide et conservation de la sélection."""
import json
import os
import shutil
import sys
import tempfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["FM2027_NO_AUDIO"] = "1"
sys.path.insert(0, r"C:\FM2027V2")
import app
import ui_components

TMP = tempfile.mkdtemp(prefix="fm_msgsmooth_")
os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
DB = os.path.join(TMP, "saves", "p.db")
app.SAVE_DIR = os.path.join(TMP, "saves")
app.DEFAULT_DB_PATH = os.path.join(TMP, "never_default.db")
app.DB_PATH = DB
app.DATA_DIR = TMP
app.BASE_DIR = TMP
app.OPTIONS_FILE = os.path.join(TMP, "game_options.json")
app.active_save_path = lambda: DB
app.set_active_save_path = lambda p: None
app.init_db(fresh_universe=True, selected_division=2,
            identity={"name": "Mail FC", "arena_name": "Halle", "color1": "#2f6fed",
                      "color2": "#14171f", "division": 2})

DAY = "2026-09-12"
CORPUS = [
    ("contract_offer", "Contrat • contre-offre reçue",
     "L'agent de Yanis Moreau réclame 2 600 €/mois sur 3 ans avant de signer.",
     "2026-09-12", "ready", "", {"player_id": 2, "player_name": "Yanis Moreau",
                                 "offer_salary": 2600, "offer_years": 3}, False),
    ("contract_offer", "Mercato • signature manquée",
     "Yanis Moreau a signé à ES Amsterdam. Ton offre est annulée.",
     "2026-09-11", "ready", "rival", {"player_id": 2, "player_name": "Yanis Moreau"}, True),
    ("transfer_sale", "Offre reçue de CS Berlin",
     "CS Berlin propose 120 000 € pour Alexis Janssens, avec un contrat de 2 600 €/mois sur 3 ans.",
     "2026-09-10", "ready", "", {"player_id": 1, "player_name": "Alexis Janssens",
                                  "buyer_name": "CS Berlin", "fee": 120000,
                                  "interest_reason": "Haut de tableau • objectif top 3"}, False),
    ("scout_digest", "Rapport mensuel • Recrutement (septembre)",
     "Le staff a observé 4 joueurs en septembre.",
     "2026-09-10", "handled", "", {"players_info": [
         {"name": "Amadou Diomandé", "club": "SC Paris", "division": 2, "position": "Pivot",
          "age": 23, "knowledge": 78, "value": 42000}]}, True),
    ("match_report", "Rapport de match • Mail FC 3-2 SC Paris",
     "Victoire 3-2 au terme d'un match engagé.", "2026-09-09", "ready", "", {}, True),
    ("training_injury", "Blessure à l'entraînement",
     "Yanis Moreau sera absent 4 jours.", "2026-09-09", "handled", "",
     {"player_ids": [2], "days": 4}, True),
    ("market_offer", "Négociation en cours",
     "Le club vendeur étudie ton offre pour Ivan Petrov (90 000 €).",
     "2026-09-08", "waiting", "", {"player_id": 4, "player_name": "Ivan Petrov",
                                   "buyer_name": "SC Paris", "fee": 90000}, True),
    ("club_news", "Le président vous fait confiance",
     "Le board valide votre projet pour la saison.", "2026-09-08", "handled", "", {}, True),
    ("job_offer", "Offre confidentielle • Real Munich",
     "Un club de Ligue 1 vous propose un entretien.", "2026-09-07", "ready", "",
     {"club_name": "Real Munich"}, True),
    ("media", "La presse en parle",
     "Votre début de saison intrigue.", "2026-09-07", "handled", "", {}, True),
    ("season_summary", "Bilan de la saison",
     "Le club termine 4e de Ligue 2.", "2026-09-06", "handled", "", {}, True),
    ("system", "Sauvegarde effectuée",
     "La partie a été sauvegardée automatiquement.", "2026-09-06", "handled", "", {}, True),
]

c = app.db()
c.execute("DELETE FROM manager_message")
c.commit()
for kind, title, body, day, status, outcome, data, read in reversed(CORPUS):
    payload = dict(data)
    if outcome:
        payload["outcome"] = outcome
    app.queue_manager_message(c, kind, title, body, day, day, payload,
                              is_read=read, ready=(status == "ready"))
    c.commit()
    mid = int(c.execute("SELECT id FROM manager_message ORDER BY id DESC LIMIT 1").fetchone()["id"])
    c.execute("UPDATE manager_message SET status=? WHERE id=?", (status, mid))
    c.commit()
c.close()

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QApplication, QFrame, QPushButton, QToolButton, QAbstractItemView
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
    w.show_page(6); q.processEvents(); QTest.qWait(160); w._fit_mail_layout(); q.processEvents()
    w.game_options["msg_media"] = True
    w._refresh_messages_ui(); q.processEvents()

    # ------------------------------------------------------------ 1) structure allégée
    assert w.action_message_list.count() == 12, w.action_message_list.count()
    assert ui_components.MessageListDelegate.ROW_HEIGHT == 64
    for i in range(w.action_message_list.count()):
        assert w.action_message_list.item(i).sizeHint().height() == 64
    assert w.action_message_list.verticalScrollMode() == QAbstractItemView.ScrollPerPixel
    assert w.action_message_list.hasMouseTracking(), "survol fluide inactif"
    assert w.msg_search.placeholderText() == "Rechercher…", w.msg_search.placeholderText()
    assert w.findChild(QFrame, "MailStats") is None, "encart de stats redondant encore présent"
    assert w.mail_rail.width() <= 230, w.mail_rail.width()
    sheet = w.pages[6].styleSheet()
    assert "QFrame#MailRule" in sheet and "QTextBrowser#MailView" in sheet
    print("1) structure allégée : 12 lignes de 64 px, scroll pixel, rail 224 px, sans encart ni compteurs redondants")

    # ------------------------------------------------------------ 2) grand écran 1600
    assert w.mail_rail.isVisible() and w.mail_folder_title.isVisible() and w.inbox_subtitle.isVisible()
    assert w.msg_mark_all_btn.isVisible() and w.msg_sort.isVisible()
    assert not w.mail_overflow_btn.isVisible() and not w.msg_sort_btn.isVisible()
    assert not w.mail_folder_combo.isVisible()
    assert w.action_message_list.width() >= 360, w.action_message_list.width()
    assert w.action_message_detail.width() >= 540, w.action_message_detail.width()
    assert w.mail_folder_title.width() >= 170, w.mail_folder_title.width()
    title_right = w.mail_folder_title.mapTo(w, w.mail_folder_title.rect().topRight()).x()
    btn_left = w.msg_mark_all_btn.mapTo(w, w.msg_mark_all_btn.rect().topLeft()).x()
    assert title_right < btn_left, ("titre et TOUT LU se chevauchent", title_right, btn_left)
    assert w.inbox_subtitle.text() == "12 messages", w.inbox_subtitle.text()
    print("2) 1600×900 : rail + titre complet + liste", w.action_message_list.width(),
          "px + lecture", w.action_message_detail.width(), "px")

    # ------------------------------------------------------------ 3) lecture épurée
    row_offer = next(i for i in range(w.action_message_list.count())
                     if w.action_message_list.item(i).data(app.MessageListDelegate.ROLE_TITLE) == "Offre reçue de CS Berlin")
    w.action_message_list.setCurrentRow(row_offer); q.processEvents()
    html = w.action_message_detail.toHtml()
    plain = w.action_message_detail.toPlainText()
    assert "Alexis Janssens" in plain and "120 000" in plain and "CS Berlin" in plain
    assert "À TRAITER" in html
    assert "width='4'" not in html, "barre colorée de l'ancienne lecture encore présente"
    assert plain.count("Envoyé à") == 1, plain.count("Envoyé à")
    assert html.count("contact@cs-berlin.fm") == 1, html.count("contact@cs-berlin.fm")
    assert html.count("direction@mail-fc.fm") == 1, html.count("direction@mail-fc.fm")
    assert "reçu le" not in plain, "date répétée dans la ligne meta"
    for label in ("JOUEUR", "CLUB", "MONTANT", "PROJET DU CLUB"):
        assert label in plain, label
    buttons = [b.text() for b in w.msg_action_bar.parentWidget().findChildren(QPushButton) if b.isVisible()]
    assert "ACCEPTER" in buttons and "REFUSER" in buttons, buttons
    assert any(isinstance(b, QToolButton) and b.text() == "PLUS" and b.isVisible()
               for b in w.msg_action_bar.parentWidget().findChildren(QToolButton))
    assert "VENTE" in w.msg_detail_hint.text()
    # Le message non lu est passé lu et le compteur a suivi.
    conn = app.db()
    is_read = conn.execute("SELECT is_read FROM manager_message WHERE id=?",
                           (int(w.action_message_list.currentItem().data(Qt.UserRole)),)).fetchone()["is_read"]
    conn.close()
    assert int(is_read) == 1
    print("3) lecture épurée : expéditeur une fois, faits groupés, pastille, boutons, plus de barre colorée")

    # ------------------------------------------------------------ 4) défilement conservé
    last = w.action_message_list.count() - 1
    w.action_message_list.setCurrentRow(last); q.processEvents()
    bar = w.action_message_list.verticalScrollBar()
    assert bar.maximum() > 0, "liste non défilable au format test"
    before_scroll = bar.value()
    current_id = int(w.action_message_list.currentItem().data(Qt.UserRole))
    w._mark_message_unread(current_id); q.processEvents()
    assert int(w.action_message_list.currentItem().data(Qt.UserRole)) == current_id
    assert bar.value() == before_scroll, (bar.value(), before_scroll)
    conn = app.db()
    state = conn.execute("SELECT is_read FROM manager_message WHERE id=?", (current_id,)).fetchone()["is_read"]
    conn.close()
    assert int(state) == 0
    print("4) marquer non lu : sélection et position de défilement conservées")

    # ------------------------------------------------------------ 5) filtre sans sélection : actions nettoyées
    w._set_message_filter("all"); q.processEvents()
    row_offer = next(i for i in range(w.action_message_list.count())
                     if w.action_message_list.item(i).data(app.MessageListDelegate.ROLE_KIND) == "VENTE")
    w.action_message_list.setCurrentRow(row_offer); q.processEvents()
    w._set_message_filter("systeme"); q.processEvents()
    assert w.action_message_list.count() == 1
    stale = [b.text() for b in w.msg_action_bar.parentWidget().findChildren(QPushButton) if b.isVisible()]
    assert not stale, ("actions du message précédent conservées", stale)
    assert "Sélectionne un message" in w.action_message_detail.toPlainText()
    w.msg_search.setText("introuvable-xyz"); q.processEvents()
    assert w.action_message_list.count() == 0
    assert "Aucun message ici" in w.action_message_detail.toPlainText()
    assert w.msg_detail_hint.text() == "Aucun message"
    w.msg_search.clear(); w._set_message_filter("all"); q.processEvents()
    print("5) changement de dossier / recherche vide : lecture et boutons remis à zéro")

    # ------------------------------------------------------------ 6) 1360×900
    w.resize(1360, 900); q.processEvents(); QTest.qWait(180); w._fit_mail_layout(); q.processEvents()
    assert w.mail_rail.isVisible() and w.msg_sort.isVisible() and not w.msg_sort_btn.isVisible()
    assert w.msg_sort.width() == 146, w.msg_sort.width()
    assert w.mail_folder_title.width() >= 150, ("titre tronqué en 1360", w.mail_folder_title.width())
    title_right = w.mail_folder_title.mapTo(w, w.mail_folder_title.rect().topRight()).x()
    btn_left = w.msg_mark_all_btn.mapTo(w, w.msg_mark_all_btn.rect().topLeft()).x()
    assert title_right < btn_left, ("titre et TOUT LU se chevauchent en 1360", title_right, btn_left)
    assert w.action_message_list.width() >= 280, w.action_message_list.width()
    assert w.action_message_detail.width() >= 400, w.action_message_detail.width()
    print("6) 1360×900 : titre complet, liste", w.action_message_list.width(),
          "px + lecture", w.action_message_detail.width(), "px")

    # ------------------------------------------------------------ 7) mode étroit 1000×720
    w.resize(1000, 720); q.processEvents(); QTest.qWait(220); w._fit_mail_layout(); q.processEvents()
    assert not w.mail_rail.isVisible() and w.mail_folder_combo.isVisible()
    assert w.mail_overflow_btn.isVisible() and w.msg_sort_btn.isVisible()
    assert not w.mail_folder_title.isVisible() and not w.msg_sort.isVisible()
    assert not w.msg_mark_all_btn.isVisible(), "TOUT LU doit passer dans le menu en étroit"
    menu_actions = [a.text() for a in w.mail_overflow_btn.menu().actions() if not a.isSeparator()]
    assert "Tout marquer comme lu" in menu_actions and "Historique" in menu_actions \
        and "Purger la boîte" in menu_actions, menu_actions
    combo_right = w.mail_folder_combo.mapTo(w, w.mail_folder_combo.rect().topRight()).x()
    overflow_left = w.mail_overflow_btn.mapTo(w, w.mail_overflow_btn.rect().topLeft()).x()
    assert combo_right < overflow_left, ("sélecteur et menu se chevauchent", combo_right, overflow_left)
    assert w.action_message_list.width() >= 240, w.action_message_list.width()
    assert w.action_message_detail.width() >= 330, w.action_message_detail.width()
    # La liste reste utilisable et la lecture lisible avec le message ouvert.
    w.mail_folder_combo.setCurrentIndex(w.mail_folder_combo.findData("all")); q.processEvents()
    row_offer = next(i for i in range(w.action_message_list.count())
                     if w.action_message_list.item(i).data(app.MessageListDelegate.ROLE_TITLE) == "Offre reçue de CS Berlin")
    w.action_message_list.setCurrentRow(row_offer); q.processEvents()
    assert "CS Berlin" in w.action_message_detail.toPlainText()
    assert w.action_message_detail.width() >= 330
    assert not w.grab().isNull()
    w.grab().save(os.path.join(CAPS, "messaging_smooth_1000.png"))
    print("7) 1000×720 : rail masqué, sélecteur et menu sans chevauchement, lecture",
          w.action_message_detail.width(), "px")

    # ------------------------------------------------------------ 8) retour 1600 + capture
    w.resize(1600, 900); q.processEvents(); QTest.qWait(200); w._fit_mail_layout(); q.processEvents()
    assert w.mail_rail.isVisible() and w.msg_mark_all_btn.isVisible()
    pm = w.grab(); assert not pm.isNull()
    pm.save(os.path.join(CAPS, "messaging_smooth_1600.png"))
    print("8) capture 1600×900 enregistrée")

    w.close(); q.processEvents()
finally:
    shutil.rmtree(TMP, ignore_errors=True)
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
print("RESULT: ALL OK")
