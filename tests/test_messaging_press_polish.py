# -*- coding: utf-8 -*-
"""Chantier 4 — Messagerie et presse : états fiables, recherche enrichie,
articles signés, mémoire des journalistes, historique lisible et purge sûre."""
import json
import os
import shutil
import sys
import tempfile
from datetime import timedelta

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["FM2027_NO_AUDIO"] = "1"
sys.path.insert(0, r"C:\FM2027V2")
import app
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QPushButton, QDialog

q = QApplication.instance() or QApplication([])
try:
    ACTIVE_SAVE_SNAPSHOT = open(r"C:\FM2027V2\data\active_save.txt", "rb").read()
except OSError:
    ACTIVE_SAVE_SNAPSHOT = None
TMP = tempfile.mkdtemp(prefix="fm_msgpress_")
os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
DB = os.path.join(TMP, "saves", "p.db")
app.SAVE_DIR = os.path.join(TMP, "saves")
app.DEFAULT_DB_PATH = DB
app.DB_PATH = DB
app.DATA_DIR = TMP
app.BASE_DIR = TMP
app.ERROR_LOG = os.path.join(TMP, "error.log")
app.OPTIONS_FILE = os.path.join(TMP, "game_options.json")
app.ROSTER_COLS_FILE = os.path.join(TMP, "roster_columns.json")
app.active_save_path = lambda: DB
app.set_active_save_path = lambda p: None
app.init_db(fresh_universe=True, selected_division=2,
            identity={"name": "Presse FC", "arena_name": "Halle", "color1": "#2f6fed",
                      "color2": "#14171f", "division": 2})
q.setStyleSheet(app.style_for_theme("Nuit violette"))

_msgs = []


def fake_message(self, *args, **kwargs):
    _msgs.append((args, kwargs))
    return True


app.MainWindow.show_game_message = fake_message
w = app.MainWindow()
w.setAttribute(Qt.WA_DontShowOnScreen, True)
w.resize(1440, 900)
w.show()
q.processEvents()
w.app_stack.setCurrentWidget(w.game_shell)
q.processEvents()


def insert(kind, title, body, status="handled", outcome="", data=None,
           read=False, day="2026-09-12", due="2026-09-14"):
    payload = dict(data or {})
    if outcome:
        payload["outcome"] = outcome
    c = app.db()
    cur = c.execute(
        "INSERT INTO manager_message(kind,title,body,created_date,due_date,status,action_data,is_read) "
        "VALUES(?,?,?,?,?,?,?,?)",
        (kind, title, body, day, due, status, json.dumps(payload, ensure_ascii=False), int(read)))
    mid = int(cur.lastrowid)
    c.commit()
    c.close()
    return mid


def row_by_id(mid):
    c = app.db()
    row = c.execute("SELECT * FROM manager_message WHERE id=?", (int(mid),)).fetchone()
    c.close()
    return row


def select_mid(mid):
    for i in range(w.action_message_list.count()):
        if int(w.action_message_list.item(i).data(Qt.UserRole)) == int(mid):
            w.action_message_list.setCurrentRow(i)
            q.processEvents()
            return True
    return False


try:
    c = app.db()
    c.execute("DELETE FROM manager_message")
    c.execute("DELETE FROM manager_message_archive")
    c.commit()
    c.close()

    # ------------------------------------------------------------ 1) états fiables
    offer_id = insert("market_offer", "Offre de transfert • SC Paris",
                      "SC Paris propose 12 000 € pour Amadou Diomandé.", "ready",
                      data={"player_id": 1, "player_name": "Amadou Diomandé",
                            "buyer_name": "SC Paris", "fee": 12000}, read=False)
    waiting_id = insert("market_offer", "Négociation en cours",
                        "Le club vendeur étudie ton offre.", "waiting",
                        data={"player_id": 2, "player_name": "Ivan Petrov",
                              "buyer_name": "SC Paris", "fee": 90000}, read=True)
    legacy_media = insert("media", "La presse en parle",
                          "Votre début de saison intrigue.", "ready", read=False)
    legacy_club = insert("club_news", "Le président vous fait confiance",
                         "Le board valide votre projet.", "waiting", read=False)
    closed_id = insert("transfer_sale", "Offre rejetée • Stade Brestois",
                       "Le club a refusé l'offre.", "ready", outcome="refused",
                       data={"buyer_name": "Stade Brestois", "player_name": "Théo Petit"}, read=True)
    report_id = insert("match_report", "Rapport de match • Presse FC 3-1 Adv FC",
                       "Victoire solide.", "ready", read=False)
    w.game_options = dict(w.game_options or {})
    w.game_options["msg_media"] = True
    w.show_page(6)
    q.processEvents()

    assert w._message_status_code(row_by_id(legacy_media)) == "done"
    assert w._message_status_code(row_by_id(legacy_club)) == "done"
    assert w._message_status_code(row_by_id(report_id)) == "report"
    assert w._message_is_actionable(row_by_id(offer_id)) is True
    assert w.msg_folder_counts["action"].text() == "1", w.msg_folder_counts["action"].text()
    w._set_message_filter("all")
    q.processEvents()
    assert select_mid(legacy_media)
    html = w.action_message_detail.toHtml()
    assert "PRESSE" in html and "À TRAITER" not in html, "article presse mal étiqueté"
    assert select_mid(legacy_club)
    html = w.action_message_detail.toHtml()
    assert "INFO" in html and "EN ATTENTE" not in html and "À TRAITER" not in html, "info club mal étiquetée"
    assert select_mid(report_id)
    html = w.action_message_detail.toHtml()
    assert "RAPPORT" in html and "À TRAITER" not in html, "rapport de match mal étiqueté"
    w.msg_sort.setCurrentText("Prioritaires")
    q.processEvents()
    first_title = w.action_message_list.item(0).data(app.MessageListDelegate.ROLE_TITLE)
    assert first_title == "Offre de transfert • SC Paris", first_title
    w.msg_sort.setCurrentText("Plus récents")
    q.processEvents()
    print("1) états : presse/info/rapport ne sont plus « à traiter », tri prioritaire sûr")

    # ------------------------------------------------------------ 2) purge sûre
    _msgs.clear()
    w.delete_all_messages()
    q.processEvents()
    c = app.db()
    remaining = {int(r["id"]) for r in c.execute("SELECT id FROM manager_message").fetchall()}
    c.close()
    assert offer_id in remaining and waiting_id in remaining, remaining
    assert legacy_media not in remaining and legacy_club not in remaining
    assert closed_id not in remaining and report_id not in remaining
    confirm_text = _msgs[-2][0][1] if len(_msgs) >= 2 else ""
    assert "2 dossier(s) en cours" in confirm_text and "4 message(s)" in confirm_text, confirm_text
    print("2) purge : les dossiers actifs sont protégés, les messages traités partent")

    # ------------------------------------------------------------ 3) recherche enrichie
    c = app.db()
    c.execute("DELETE FROM manager_message")
    c.commit()
    c.close()
    media_id = insert("media", "Rumeur de transfert • Amadou Diomandé",
                      "Un club étranger surveille le pivot.", "handled",
                      data={"article_type": "rumour", "journalist": "Camille Durand",
                            "outlet": "Futsal Hebdo", "relation": 55,
                            "player_id": 1, "player_name": "Amadou Diomandé"},
                      read=True, day="2026-09-12")
    offer_id = insert("contract_offer", "Contrat • Yanis Moreau",
                      "L'agent de Yanis Moreau propose 2 600 € par mois.", "ready",
                      data={"player_id": 2, "player_name": "Yanis Moreau",
                            "offer_salary": 2600, "offer_years": 3},
                      read=False, day="2026-09-11")
    w.show_page(6)
    q.processEvents()
    w._set_message_filter("all")

    def search_results(text):
        w.msg_search.setText(text)
        q.processEvents()
        return [w.action_message_list.item(i).data(Qt.UserRole)
                for i in range(w.action_message_list.count())]

    assert search_results("camille") == [media_id], search_results("camille")
    assert search_results("futsal hebdo") == [media_id], search_results("futsal hebdo")
    assert search_results("12/09/2026") == [media_id], search_results("12/09/2026")
    assert search_results("camille amadou") == [media_id], search_results("camille amadou")
    found = search_results("diomande")
    assert media_id in found and offer_id not in found, found
    found_plain = search_results("yanis")
    assert offer_id in found_plain and media_id not in found_plain, found_plain
    w.msg_search.clear()
    q.processEvents()
    print("3) recherche : expéditeur, rédaction, date, accent et plusieurs mots")

    # ------------------------------------------------------------ 4) lecture d'un article signé
    assert select_mid(media_id)
    plain = w.action_message_detail.toPlainText()
    html = w.action_message_detail.toHtml()
    for expected in ("Camille Durand", "Futsal Hebdo", "SIGNATURE", "RÉDACTION",
                     "RELATION PRESSE", "Neutre", "Rumeur de transfert"):
        assert expected in plain, (expected, plain[:300])
    assert "PRESSE" in html and "À TRAITER" not in html
    buttons = [b.text() for b in w.msg_action_bar.parentWidget().findChildren(QPushButton) if b.isVisible()]
    assert not any("ACCEPTER" in t or "REFUSER" in t for t in buttons), buttons
    print("4) article signé : expéditeur, rédaction et relation presse lisibles")

    # ------------------------------------------------------------ 5) presse générée : avant-match signé et dédoublonné
    w.game_options = dict(w.game_options or {})
    w.game_options["msg_media"] = True
    c = app.db()
    fx = c.execute("""SELECT id,fixture_date,home_club_id,away_club_id
                      FROM fixture WHERE played=0 AND (home_club_id=1 OR away_club_id=1)
                      ORDER BY fixture_date LIMIT 1""").fetchone()
    c.execute("DELETE FROM manager_message WHERE kind='media'")
    c.commit()
    assert fx is not None, "aucun match à venir pour générer l'avant-match"
    preview_day = (app.parse_iso(fx["fixture_date"]) - timedelta(days=1)).isoformat()
    w.generate_media_messages(c, preview_day)
    c.commit()
    n1 = int(c.execute("SELECT COUNT(*) n FROM manager_message WHERE kind='media' AND created_date=?",
                       (preview_day,)).fetchone()["n"])
    w.generate_media_messages(c, preview_day)
    c.commit()
    n2 = int(c.execute("SELECT COUNT(*) n FROM manager_message WHERE kind='media' AND created_date=?",
                       (preview_day,)).fetchone()["n"])
    assert n1 >= 1 and n2 == n1, (preview_day, n1, n2)
    preview = c.execute("""SELECT * FROM manager_message
                           WHERE kind='media' AND title LIKE 'Avant-match%' AND created_date=?""",
                        (preview_day,)).fetchone()
    c.close()
    assert preview is not None, "article avant-match absent"
    assert preview["status"] == "handled", preview["status"]
    preview_data = json.loads(preview["action_data"] or "{}")
    assert preview_data.get("article_type") == "preview"
    assert preview_data.get("journalist") and preview_data.get("outlet"), preview_data
    assert isinstance(preview_data.get("relation"), int), preview_data
    p_sender, p_address, _, _ = w._message_sender(preview)
    assert p_sender == preview_data["journalist"] and "@" in p_address, (p_sender, p_address)
    assert w._mail_slug(preview_data["outlet"]) in p_address, p_address
    assert "Demain" in preview["body"], preview["body"][:200]
    print("5) avant-match : article signé, daté du lendemain de match, sans doublon")

    # ------------------------------------------------------------ 6) mémoire des journalistes et écho
    assert w._press_relation_label(85) == "Bienveillante"
    assert w._press_relation_label(70) == "Favorable"
    assert w._press_relation_label(50) == "Neutre"
    assert w._press_relation_label(30) == "Fragile"
    assert w._press_relation_label(10) == "Hostile"
    journo = {"name": "Camille Durand", "outlet": "Futsal Hebdo", "style": "analytique"}
    c = app.db()
    c.execute("DELETE FROM meta WHERE key LIKE 'press_journalist_%'")
    c.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('media_relation','72')")
    c.commit()
    c.close()
    assert w._journalist_relation(journo) == 50
    assert w._apply_journalist_delta(journo, 3) == 53
    assert w._journalist_relation(journo) == 53
    assert w._apply_journalist_delta(journo, 200) == 100
    w._queue_press_echo({"outcome": "VICTOIRE"},
                        {"hg": 3, "ag": 1, "is_home": True, "current_date": "2026-09-12",
                         "home": "Presse FC", "away": "Adv FC"},
                        "VICTOIRE", ["« Camille a été énorme. »"])
    c = app.db()
    echo = c.execute("SELECT * FROM manager_message WHERE kind='media' ORDER BY id DESC LIMIT 1").fetchone()
    c.close()
    assert echo is not None and "VICTOIRE 3-1" in echo["title"], dict(echo) if echo else None
    assert echo["status"] == "handled"
    echo_data = json.loads(echo["action_data"] or "{}")
    assert echo_data.get("article_type") == "echo" and echo_data.get("outcome") == "VICTOIRE"
    assert echo_data.get("journalist") and echo_data.get("outlet") and echo_data.get("relation") == 72
    assert "Bienveillante" in echo["body"] or "Favorable" in echo["body"], echo["body"]
    assert "Camille a été énorme" in echo["body"]
    assert w._message_status_code(echo) == "done"
    print("6) relation presse : libellés, confiance par journaliste et écho signé")

    # ------------------------------------------------------------ 7) conférence : mémoire mise à jour
    c = app.db()
    c.execute("DELETE FROM meta WHERE key LIKE 'press_journalist_%'")
    c.commit()
    c.close()
    _orig_exec = app.QDialog.exec

    def _fake_conf(dlg):
        if dlg.windowTitle() != "Conférence de presse":
            return _orig_exec(dlg)
        dlg.show()
        q.processEvents()
        for _ in range(8):
            btns = [b for b in dlg.findChildren(QPushButton)
                    if b.isVisible() and b.isEnabled() and not b.text().startswith("TERMINER")]
            if not btns:
                break
            btns[0].click()
            q.processEvents()
            if not dlg.isVisible():
                break
        return QDialog.Accepted

    app.QDialog.exec = _fake_conf
    try:
        w._show_postmatch_interview({"outcome": "VICTOIRE"},
                                    {"hg": 3, "ag": 1, "is_home": True,
                                     "current_date": "2026-09-13", "home": "Presse FC",
                                     "away": "Adv FC"})
    finally:
        app.QDialog.exec = _orig_exec
    c = app.db()
    trust_rows = c.execute("SELECT key,value FROM meta WHERE key LIKE 'press_journalist_%'").fetchall()
    c.close()
    assert len(trust_rows) == 3, [dict(r) for r in trust_rows]
    values = [int(r["value"]) for r in trust_rows]
    assert all(0 <= int(v) <= 100 for v in values) and any(int(v) != 50 for v in values), values
    print("7) conférence : la confiance des trois journalistes interrogés évolue")

    # ------------------------------------------------------------ 8) historique modernisé
    c = app.db()
    c.execute("DELETE FROM manager_message")
    c.execute("DELETE FROM manager_message_archive")
    c.execute("INSERT INTO manager_message(kind,title,body,created_date,due_date,status,action_data,is_read) "
              "VALUES('media','Vieille info','Archive possible.','2026-08-01','2026-08-01','waiting','{}',1)")
    c.execute("INSERT INTO manager_message(kind,title,body,created_date,due_date,status,action_data,is_read) "
              "VALUES('market_offer','Dossier ouvert','Réponse attendue.','2026-08-01','2026-09-01','waiting','{}',1)")
    c.commit()
    archived = app.archive_old_history(c, "2026-09-15", keep_days=0)
    c.commit()
    assert archived == 1, archived
    assert c.execute("SELECT 1 FROM manager_message WHERE title='Dossier ouvert'").fetchone() is not None
    assert c.execute("SELECT 1 FROM manager_message WHERE title='Vieille info'").fetchone() is None
    assert c.execute("SELECT 1 FROM manager_message_archive WHERE title='Vieille info'").fetchone() is not None
    c.execute("DELETE FROM manager_message_archive")
    c.execute("""INSERT INTO manager_message_archive(kind,title,body,created_date,due_date,status,action_data,is_read,archived_date)
                 VALUES('transfer_sale','Ancienne offre','Souvenir de transfert à conserver.','2026-08-01','2026-08-01','handled',?,1,'2026-09-01')""",
              (json.dumps({"buyer_name": "SC Paris", "player_name": "Amadou Diomandé"}, ensure_ascii=False),))
    c.execute("""INSERT INTO manager_message_archive(kind,title,body,created_date,due_date,status,action_data,is_read,archived_date)
                 VALUES('media','Vieille presse','Un article ancien.','2026-08-02','2026-08-02','handled','{}',1,'2026-09-01')""")
    c.commit()
    rows = c.execute("SELECT * FROM manager_message_archive ORDER BY id DESC LIMIT 200").fetchall()
    c.close()
    dlg = w._build_message_archive_dialog(rows)
    dlg.setAttribute(Qt.WA_DontShowOnScreen, True)
    dlg.show()
    q.processEvents()
    assert dlg.archive_list.count() == 2, dlg.archive_list.count()
    dlg.archive_search.setText("sc paris")
    q.processEvents()
    visible = [dlg.archive_list.item(i) for i in range(dlg.archive_list.count())
               if not dlg.archive_list.item(i).isHidden()]
    assert len(visible) == 1, len(visible)
    dlg.archive_list.setCurrentItem(visible[0])
    q.processEvents()
    archive_plain = dlg.archive_detail.toPlainText()
    assert "Ancienne offre" in archive_plain and "Souvenir de transfert" in archive_plain
    assert "Archivé le" in archive_plain and "SC Paris" in archive_plain, archive_plain[:300]
    dlg.archive_search.setText("introuvable-xyz")
    q.processEvents()
    assert "Aucun message" in dlg.archive_detail.toPlainText(), dlg.archive_detail.toPlainText()
    dlg.close()
    dlg.deleteLater()
    q.processEvents()
    print("8) historique : recherche, expéditeur, lecture et date d'archivage")

    w.close()
    q.processEvents()
    assert not os.path.exists(app.ERROR_LOG) or os.path.getsize(app.ERROR_LOG) == 0
    assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
    try:
        now_active = open(r"C:\FM2027V2\data\active_save.txt", "rb").read()
    except OSError:
        now_active = None
    assert now_active == ACTIVE_SAVE_SNAPSHOT, "data/active_save.txt modifié"
    print("RESULT: ALL OK")
finally:
    shutil.rmtree(TMP, ignore_errors=True)
