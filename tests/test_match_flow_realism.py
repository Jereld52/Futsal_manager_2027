# -*- coding: utf-8 -*-
"""Réalisme du jeu : joueurs toujours en mouvement, tactiques et attributs
lisibles sur le terrain, buts construits (passe → tir → filet) et popup retardé."""
import copy
import math
import os
import random
import shutil
import sys
import tempfile
import time

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app
import match_pitch2d as mp
from match_pitch2d import Pitch2DWidget
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest

q = QApplication.instance() or QApplication([])


def people(prefix, speed=70, passing=70, condition=88, stamina=75, dribble=70, technique=70):
    out = [{"id": 100 + (0 if prefix == "h" else 50), "first_name": "G", "last_name": "K",
            "position": "Gardien", "shirt_number": 1, "condition": condition, "age": 26,
            "speed": speed, "passing": passing, "dribble": dribble, "positioning": 70,
            "technique": technique, "finishing": 65, "defense": 65, "stamina": stamina}]
    for i in range(4):
        out.append({"id": 101 + i + (0 if prefix == "h" else 50), "first_name": "J",
                    "last_name": f"{prefix}{i}",
                    "position": ["Défenseur", "Ailier", "Pivot", "Universel"][i],
                    "shirt_number": 2 + i, "condition": condition, "age": 25,
                    "speed": speed, "passing": passing, "dribble": dribble, "positioning": 70,
                    "technique": technique, "finishing": 65, "defense": 65, "stamina": stamina})
    return out


def tacs(h=None, a=None):
    base = {"pressing": 1, "mentality": 1, "preset": "equilibre", "formation": "2-2",
            "style": "equilibre", "block": "Médian", "width": "Normale", "focus": "Axe",
            "tempo": "Normal"}
    hh = dict(base); hh.update(h or {})
    aa = dict(base); aa.update(a or {})
    return {"h": hh, "a": aa}


def state(poss="h", tactics=None, h=None, a=None, elapsed=300):
    return {"elapsed_seconds": elapsed, "hg": 0, "ag": 0, "is_home": True,
            "lineup": h or people("h"), "opponent_lineup": a or people("a"),
            "possession_side": poss, "passes": {"h": 1, "a": 0},
            "players_on": {"h": 5, "a": 5}, "conditions": {}, "opponent_conditions": {},
            "finished": False, "half_time_break": False,
            "tactics_2d": tactics or tacs()}


# ---------------------------------------------------------------- 1) aucun joueur figé
w = Pitch2DWidget(); w.resize(880, 460); w.show(); q.processEvents()
w.reset_teams("Horizon", "Océan", "#2f6fed", "#f0a34e")
w.note_state(state("h"))
paths = {"h": [0.0] * 5, "a": [0.0] * 5}
prev = {s: [list(e["pos"]) for e in w._teams[s]] for s in ("h", "a")}
bprev = list(w._ball["pos"]); bpath = 0.0; max_ball_step = 0.0; max_p_step = 0.0
for _ in range(180):
    w._step()
    for s in ("h", "a"):
        for i, e in enumerate(w._teams[s]):
            d = math.hypot(e["pos"][0] - prev[s][i][0], e["pos"][1] - prev[s][i][1])
            paths[s][i] += d; max_p_step = max(max_p_step, d)
            prev[s][i] = list(e["pos"])
            assert 0.0 <= e["pos"][0] <= 1.0 and 0.0 <= e["pos"][1] <= 1.0
    bd = math.hypot(w._ball["pos"][0] - bprev[0], w._ball["pos"][1] - bprev[1])
    bpath += bd; max_ball_step = max(max_ball_step, bd); bprev = list(w._ball["pos"])
all_paths = paths["h"] + paths["a"]
assert min(all_paths) > 0.025, [round(v, 3) for v in all_paths]
assert sum(1 for v in all_paths if v > 0.06) >= 8, [round(v, 3) for v in all_paths]
assert bpath > 0.10, bpath
assert max_ball_step < 0.07 and max_p_step < 0.05, (max_ball_step, max_p_step)
print("1) mouvement continu : 10 joueurs actifs (min %.3f), ballon fluide (%.2f), pas de saut" %
      (min(all_paths), bpath))

# ---------------------------------------------------------------- 2) tactiques lisibles
def block_mean(block, press, ment, poss="a"):
    p = Pitch2DWidget(); p.resize(880, 460); p.show(); q.processEvents()
    p.reset_teams("H", "A", "#2f6fed", "#f0a34e")
    p.note_state(state(poss, tacs({"block": block, "pressing": press, "mentality": ment})))
    for _ in range(120):
        p._step()
    return sum(e["pos"][0] for e in p._teams["h"][1:]) / 4.0

lo = block_mean("Bas", 0, 0)
hi = block_mean("Haut", 2, 2)
assert hi - lo > 0.05, (lo, hi)

def wing_spread(width, focus):
    p = Pitch2DWidget(); p.resize(880, 460); p.show(); q.processEvents()
    p.reset_teams("H", "A", "#2f6fed", "#f0a34e")
    p.note_state(state("h", tacs({"width": width, "focus": focus})))
    return abs(p._teams["h"][2]["target"][1] - p._teams["h"][1]["target"][1])

assert wing_spread("Large", "Ailes") > wing_spread("Étroite", "Axe") + 0.04

def tempo_delay(tempo):
    p = Pitch2DWidget(); p.resize(880, 460); p.show(); q.processEvents()
    p.reset_teams("H", "A", "#2f6fed", "#f0a34e")
    p.note_state(state("h", tacs({"tempo": tempo})))
    p._phase = "live"; p._build_phase = "build_mid"; p._visual_next = 0.0
    now = time.monotonic()
    p._visual_circulate("h", now)
    return p._visual_next - now

rapide = tempo_delay("Rapide"); patient = tempo_delay("Patient")
assert rapide < patient - 0.15, (rapide, patient)
print("2) tactiques : bloc bas->haut +%.2f, largeur/axe, rythme %.2fs vs %.2fs" % (hi - lo, rapide, patient))

# ---------------------------------------------------------------- 3) buts construits, pas surgis de nulle part
m = Pitch2DWidget(); m.resize(880, 460); m.show(); q.processEvents()
m.reset_teams("Horizon", "Océan", "#2f6fed", "#f0a34e")
m.note_state(state("h")); m.set_pace(600)
m.note_event("h", "pass", "J h1 → J h2")
for _ in range(45):
    m._step()
shooter = m._entity_by_name("h", "J h2")
assert shooter is not None and m._follow_ent is shooter
d_ball = math.hypot(m._ball["pos"][0] - shooter["pos"][0], m._ball["pos"][1] - shooter["pos"][1])
assert d_ball < 0.20, d_ball
m.note_event("h", "shot", "J h2")
shot = m._last_shot
assert shot and shot["shooter"] is shooter, shot
assert m._action_actor and m._action_actor[1] is shooter and m._strike_anim[1] is shooter
assert m._carrier_hold["h"] is shooter
assert 0.15 <= shot["y"] <= 0.85 and m._ball["target"][0] >= 0.99
assert abs(m._ball["target"][1] - shot["y"]) < 1e-6
m.note_event("h", "goal", "J h2")
assert m._goal_info and "J h2" in m._goal_info[0]
assert m._ball["target"][0] > 0.99
assert abs(m._ball["target"][1] - shot["y"]) < 0.03, (m._ball["target"], shot["y"])
assert m._goal_reveal_at > time.monotonic(), "le popup BUT doit attendre l'entrée du ballon"
assert m._goal_flash[1] - m._goal_reveal_at >= 1.2
assert m._celebrate and m._celebrate["side"] == "h"
for _ in range(60):
    m._step()
assert m._ball["pos"][0] > 0.99, m._ball["pos"]
# même à 8x, la célébration reste regardable
fast = Pitch2DWidget(); fast.reset_teams("H", "A", "#2f6fed", "#f0a34e")
fast.note_state(state("h")); fast.set_pace(100)
fast.note_event("h", "goal", "J h2")
assert fast._goal_flash[1] - time.monotonic() >= mp.GOAL_FLASH_MIN_S - 0.15
print("3) buts : passe→receveur au ballon, tir vers un angle, ballon au fond, popup retardé, célébration ≥2,2 s à 8x")

# ---------------------------------------------------------------- 4) stats visibles
p_hi = Pitch2DWidget(); p_hi.reset_teams("H", "A", "#2f6fed", "#f0a34e")
p_hi.note_state(state("h", h=people("h", condition=96, speed=80), a=people("a", condition=96, speed=80)))
p_lo = Pitch2DWidget(); p_lo.reset_teams("H", "A", "#2f6fed", "#f0a34e")
p_lo.note_state(state("h", h=people("h", condition=28, speed=80), a=people("a", condition=28, speed=80)))
assert p_hi._teams["h"][1]["speed_factor"] > p_lo._teams["h"][1]["speed_factor"] + 0.06
assert p_hi._teams["h"][1]["energy"] > p_lo._teams["h"][1]["energy"] + 0.10
assert mp.Pitch2DWidget._pass_scatter(p_hi, 90, 90, 0.12) < mp.Pitch2DWidget._pass_scatter(p_hi, 35, 35, 0.12)
# la qualité de passe réduit l'imprécision, la pression (adversaire proche) l'augmente
assert mp.Pitch2DWidget._pass_scatter(p_hi, 80, 75, 0.05) > mp.Pitch2DWidget._pass_scatter(p_hi, 80, 75, 0.20)
# conduite : dribble/rythme font avancer le porteur
c = p_hi._teams["h"][3]; c["pos"] = [0.45, 0.5]; c["energy"] = 1.0
p_hi._tactics["h"].update({"tempo": "Rapide", "focus": "Axe"})
c["attrs"]["dribble"] = 92.0; c["slot"] = [0.45, 0.5]
xr, _ = p_hi._carrier_target("h", c, 1.0, 0.45, 0.5)
p_hi._tactics["h"].update({"tempo": "Patient", "focus": "Axe"})
c["attrs"]["dribble"] = 25.0
xp, _ = p_hi._carrier_target("h", c, 1.0, 0.45, 0.5)
assert xr - 0.45 > xp - 0.45 + 0.025, (xr, xp)
# consigne individuelle : "Tenter plus de dribbles" pousse le porteur plus haut
c["attrs"]["dribble"] = 70.0; c["instruction"] = ""
p_hi._tactics["h"].update({"tempo": "Normal", "focus": "Axe"})
xi0, _ = p_hi._carrier_target("h", c, 1.0, 0.45, 0.5)
c["instruction"] = "dribble"
xi1, _ = p_hi._carrier_target("h", c, 1.0, 0.45, 0.5)
assert xi1 > xi0 + 0.005, (xi0, xi1)
print("4) stats : condition/énergie, précision de passe selon passe/technique/pression, avancée selon dribble/rythme et consigne individuelle")

# ---------------------------------------------------------------- 5) 2e mi-temps : gardiens du bon côté
p2 = Pitch2DWidget(); p2.reset_teams("H", "A", "#2f6fed", "#f0a34e")
p2.note_state(state("h", elapsed=1300))
for _ in range(120):
    p2._step()
assert p2._teams["h"][0]["pos"][0] > 0.80, p2._teams["h"][0]["pos"]
assert p2._teams["a"][0]["pos"][0] < 0.20, p2._teams["a"][0]["pos"]
p3 = Pitch2DWidget(); p3.reset_teams("H", "A", "#2f6fed", "#f0a34e")
p3.note_state(state("h", elapsed=300))
for _ in range(120):
    p3._step()
assert p3._teams["h"][0]["pos"][0] < 0.20 and p3._teams["a"][0]["pos"][0] > 0.80
print("5) changement de côté : gardiens et blocs cohérents en 1re et 2e mi-temps")

# ---------------------------------------------------------------- 6) moteur : dernier receveur + consigne en direct
TMP = tempfile.mkdtemp(prefix="fm_flow_")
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
    c = app.db()
    fx = c.execute("SELECT id FROM fixture WHERE home_club_id=1 ORDER BY fixture_date LIMIT 1").fetchone()
    cd = c.execute('SELECT career."current_date" cd FROM career WHERE id=1').fetchone()["cd"]
    c.execute("UPDATE fixture SET played=0, fixture_date=? WHERE id=?", (cd, int(fx["id"])))
    c.commit(); c.close()
    q.setStyleSheet(app.style_for_theme("Nuit violette"))
    old_exec = app.QDialog.exec
    app.QDialog.exec = lambda dlg, *a, **k: 1 if "Avant-match" in dlg.windowTitle() else 0
    app.MainWindow.show_game_message = lambda self, *a, **k: True
    try:
        win = app.MainWindow(); win.setAttribute(Qt.WA_DontShowOnScreen, True)
        win.resize(1600, 900); win.show(); q.processEvents()
        win.activate_career(DB); q.processEvents()
        win.game_options["match_view_mode"] = "2d"; win.apply_match_view_mode(); q.processEvents()
        win.app_stack.setCurrentWidget(win.game_shell)
        win.stack.setCurrentIndex(3); q.processEvents()
        assert win._launch_match_after_confirmation() is None
        q.processEvents(); win.timer.stop(); win._live_clock_timer.stop()
        # consigne coach : le terrain l'applique immédiatement
        win.coach_instruction_combo.setCurrentIndex(
            win.coach_instruction_combo.findData("pressing"))
        assert win.apply_match_instruction() is True
        model = win.match_pitch.model
        assert model._tactics["h"].get("block") == win.block_height.currentText(), model._tactics["h"]
        assert model._tactics["h"].get("tempo") == win.tempo.currentText()
        # dernier receveur : favori du tirage du tireur
        outfield = [p for p in win.match_state["lineup"] if p.get("position") != "Gardien"]
        fav_id = outfield[1]["id"]
        win.match_state["last_touch"] = {"h": {"id": fav_id, "name": "J h1"}}
        win.match_rng = random.Random(12345)
        picks = [win.random_scorer("h")[1] for _ in range(300)]
        assert picks.count(fav_id) > 105, (picks.count(fav_id), fav_id, outfield)
        # les passes jouées alimentent last_touch
        win.match_state.pop("last_touch", None)
        win._fast_forward_match = True
        try:
            for _ in range(25):
                win.advance_minute(); q.processEvents()
                if win.match_state.get("last_touch"):
                    break
        finally:
            win._fast_forward_match = False
        assert win.match_state.get("last_touch"), "aucune passe moteur mémorisée"
        # grand popup BUT retardé pour laisser le ballon entrer — en 2D/3D le
        # popup du terrain annonce le but ; l'encadré de page ne sert qu'en
        # mode Texte (terrain masqué), sans double annonce.
        win.goal_celebration("h", "Testeur", "Horizon Futsal")
        assert not win.goal_overlay.isVisible() and win._goal_celebration_delay >= 1
        QTest.qWait(720); q.processEvents()
        if win.pitch_panel.isVisible():
            assert not win.goal_overlay.isVisible(), "en 2D/3D, le popup du terrain annonce le but"
        win.hide_goal_celebration()
        win.game_options["match_view_mode"] = "text"; win.apply_match_view_mode(); q.processEvents()
        win.goal_celebration("h", "Testeur", "Horizon Futsal")
        QTest.qWait(720); q.processEvents()
        assert win.goal_overlay.isVisible(), "en mode Texte, le popup BUT page doit apparaître après le délai"
        win.hide_goal_celebration()
        win.game_options["match_view_mode"] = "2d"; win.apply_match_view_mode(); q.processEvents()
        win.timer.stop(); win._live_clock_timer.stop(); win._stop_key_moment_watch()
        win.close(); q.processEvents()
    finally:
        app.QDialog.exec = old_exec
finally:
    shutil.rmtree(TMP, ignore_errors=True)
print("6) moteur : consigne répercutée, dernier receveur favori, popup BUT différé")
print("RESULT: ALL OK")
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
