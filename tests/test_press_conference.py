# -*- coding: utf-8 -*-
"""Conférence de presse interactive : trois questions contextualisées,
journalistes nommés, relation presse persistante, écho en messagerie,
et voie déléguée à l'adjoint."""
import os
import sys
import tempfile

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QPushButton, QDialog
from PySide6.QtTest import QTest

q = QApplication.instance() or QApplication([])
TMP = tempfile.mkdtemp(prefix="fm_press_")
os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
DB = os.path.join(TMP, "saves", "p.db")
app.SAVE_DIR = os.path.join(TMP, "saves"); app.DEFAULT_DB_PATH = DB; app.DB_PATH = DB
app.DATA_DIR = TMP; app.BASE_DIR = TMP; app.OPTIONS_FILE = os.path.join(TMP, "o.json")
app.active_save_path = lambda: DB
app.set_active_save_path = lambda p: None
app.init_db(fresh_universe=True, selected_division=2,
            identity={"name": "Presse FC", "arena_name": "Halle", "color1": "#2f6fed",
                      "color2": "#14171f", "division": 2})
try:
    open(r"C:\FM2027V2\data\error.log", "r+b").truncate(0)
except FileNotFoundError:
    open(r"C:\FM2027V2\data\error.log", "wb").close()
q.setStyleSheet(app.style_for_theme("Nuit violette"))
app.MainWindow.show_game_message = lambda self, *a, **k: True
w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
w.resize(1400, 900); w.show(); q.processEvents()

conn = app.db()
p1 = conn.execute("SELECT id,first_name,last_name,position FROM player WHERE club_id=1 ORDER BY id LIMIT 1").fetchone()
morale0 = float(conn.execute("SELECT AVG(morale) m FROM player WHERE club_id=1").fetchone()["m"] or 70)
_fr = conn.execute("SELECT value FROM meta WHERE key='fan_confidence'").fetchone()
fans0 = int(_fr["value"]) if _fr else 55
conn.close()
STATE = {"hg": 3, "ag": 1, "is_home": True, "current_date": "2026-09-12",
         "home": "Presse FC", "away": "Adversaire FC",
         "player_goals": {int(p1["id"]): 2}, "momentum": 6,
         "lineup": [{"id": int(p1["id"]), "first_name": p1["first_name"],
                     "last_name": p1["last_name"], "position": p1["position"]}]}

# ------------------------------------------------------------ 1) question contextuelle : doublé
_topic, _q, _answers = w._press_context_question({"outcome": "VICTOIRE"}, STATE, "VICTOIRE")
assert _topic == "doublé" and p1["last_name"] in _q and len(_answers) == 3, (_topic, _q)
_state_red = dict(STATE); _state_red["red_h"] = 1; _state_red["player_goals"] = {}
_topic2, _q2, _a2 = w._press_context_question({"outcome": "DÉFAITE"}, _state_red, "DÉFAITE")
assert _topic2 == "arbitrage" and len(_a2) == 3, (_topic2, _q2)
print("1) questions contextuelles: doublé du buteur, arbitrage si carton rouge")

# ------------------------------------------------------------ 2) conférence pilotée au clic
_orig_exec = QDialog.exec
_clicks = {"n": 0}


def _fake_exec(dlg):
    if dlg.windowTitle() != "Conférence de presse":
        return _orig_exec(dlg)
    dlg.show(); q.processEvents(); QTest.qWait(120); q.processEvents()
    for _ in range(12):
        btns = [b for b in dlg.findChildren(QPushButton)
                if b.isVisible() and b.isEnabled() and not b.text().startswith("TERMINER")]
        if not btns:
            break
        btns[0].click(); _clicks["n"] += 1
        q.processEvents(); QTest.qWait(60); q.processEvents()
        if not dlg.isVisible():
            break
    return QDialog.Accepted


app.QDialog.exec = _fake_exec
try:
    w._show_postmatch_interview({"outcome": "VICTOIRE"}, STATE)
finally:
    app.QDialog.exec = _orig_exec
conn = app.db()
rel = conn.execute("SELECT value FROM meta WHERE key='media_relation'").fetchone()
fans = conn.execute("SELECT value FROM meta WHERE key='fan_confidence'").fetchone()
morale1 = float(conn.execute("SELECT AVG(morale) m FROM player WHERE club_id=1").fetchone()["m"] or 70)
echo = conn.execute("SELECT title,body FROM manager_message WHERE kind='media' ORDER BY id DESC LIMIT 1").fetchone()
conn.close()
# 1res réponses cliquées : féliciter (+2 moral, +2 fans, presse +1),
# doublé « LE PLACER EN VALEUR » (+2/+1/+2), merci supporters (+1/+2/+2).
assert _clicks["n"] == 3, _clicks
assert rel and int(rel["value"]) == 60, rel
assert fans and int(fans["value"]) == fans0 + 5, (fans0, fans)
assert abs((morale1 - morale0) - 5) < 0.6, (morale0, morale1)
assert echo and "VICTOIRE 3-1" in echo["title"] and p1["last_name"] in echo["body"], dict(echo) if echo else None
print("2) conférence 3 questions: relation 55→60, supporters 55→60, moral +5, écho presse en boîte")

# ------------------------------------------------------------ 3) voie déléguée à l'adjoint
conn = app.db()
conn.execute("DELETE FROM meta WHERE key='media_relation'")
conn.commit(); conn.close()
assert w.hire_generic_staff("adjoint_hired", "adjoint", 18000)
w._set_delegation("postmatch_interview", True)


def _boom(dlg):
    raise AssertionError("la conférence déléguée ne doit pas ouvrir de dialogue")


app.QDialog.exec = _boom
try:
    w._show_postmatch_interview({"outcome": "VICTOIRE"}, STATE)
finally:
    app.QDialog.exec = _orig_exec
conn = app.db()
rel = conn.execute("SELECT value FROM meta WHERE key='media_relation'").fetchone()
n_echo = conn.execute("SELECT COUNT(*) n FROM manager_message WHERE kind='media'").fetchone()["n"]
conn.close()
# adjoint : humble (+2 presse, moral +1) + remerciement délégué (+1) = 58
assert rel and int(rel["value"]) == 58, rel
assert int(n_echo) >= 2, n_echo
print("3) délégation: pas de dialogue, relation 55→58, écho presse conservé")

w.close(); q.processEvents()
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
print("RESULT: ALL OK")
