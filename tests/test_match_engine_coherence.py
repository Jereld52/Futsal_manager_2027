# -*- coding: utf-8 -*-
"""Cohérence du moteur de match visuel : buts cadrés entre les poteaux (2D/3D),
finition dans le dernier tiers, ballon toujours près des joueurs, circulation
lisible (pas de ballon collé à une ligne ni de joueurs qui errent), pressing
du bon côté en 2e mi-temps, et but confirmé par le tick moteur sans dérive."""
import math
import os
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


class _Clock:
    now = 1000.0

    def monotonic(self):
        return self.now


clock = _Clock()
_real_time = mp.time
mp.time = clock


def step(w, n=1):
    for _ in range(n):
        w._last_step_mono = clock.now - 0.016
        clock.now += 0.016
        w._step()


def people(prefix, speed=70, passing=70, condition=88, stamina=75, dribble=70, technique=70):
    base = 100 if prefix == "h" else 200
    out = [{"id": base, "first_name": "G", "last_name": "K",
            "position": "Gardien", "shirt_number": 1, "condition": condition, "age": 26,
            "speed": speed, "passing": passing, "dribble": dribble, "positioning": 70,
            "technique": technique, "finishing": 65, "defense": 65, "stamina": stamina}]
    roles = ["Défenseur", "Ailier", "Pivot", "Universel"]
    for i in range(4):
        out.append({"id": base + 1 + i, "first_name": "J", "last_name": f"{prefix}{i}",
                    "position": roles[i], "shirt_number": 2 + i, "condition": condition,
                    "age": 25, "speed": speed, "passing": passing, "dribble": dribble,
                    "positioning": 70, "technique": technique, "finishing": 65,
                    "defense": 65, "stamina": stamina})
    return out


def tacs(pressing=1, mentality=1):
    return {"pressing": pressing, "mentality": mentality, "preset": "equilibre",
            "formation": "2-2", "style": "equilibre", "block": "Médian",
            "width": "Normale", "focus": "Axe", "tempo": "Normal"}


def make_state(poss="h", elapsed=300):
    return {"elapsed_seconds": elapsed, "hg": 0, "ag": 0, "is_home": True,
            "lineup": people("h"), "opponent_lineup": people("a"),
            "possession_side": poss, "passes": {"h": 1, "a": 0},
            "players_on": {"h": 5, "a": 5}, "conditions": {}, "opponent_conditions": {},
            "finished": False, "half_time_break": False,
            "tactics_2d": {"h": tacs(), "a": tacs()}}


def new_pitch(side="h", elapsed=300, poss=None):
    w = Pitch2DWidget(); w.resize(880, 460)
    w.reset_teams("Horizon", "Océan", "#2f6fed", "#f0a34e")
    w.note_state(make_state(poss or side, elapsed))
    w._timer.stop()
    return w


try:
    # ------------------------------------------------------------ 1) géométrie cage
    assert abs(mp.GOAL_MOUTH_HALF_Y - 1.5 / 20.0) < 1e-9, mp.GOAL_MOUTH_HALF_Y
    assert mp.GOAL_SAFE_MIN > 0.5 - mp.GOAL_MOUTH_HALF_Y
    assert mp.GOAL_SAFE_MAX < 0.5 + mp.GOAL_MOUTH_HALF_Y
    for y in (mp.GOAL_SAFE_MIN, mp.GOAL_SAFE_MAX):
        assert abs((y - 0.5) * 20.0) <= 1.5 - 0.15, ("monde 3D hors poteaux", y)
    print("1) cage : poteaux 2D/3D à ±1,50 m, marge ballon respectée (%.3f..%.3f)" %
          (mp.GOAL_SAFE_MIN, mp.GOAL_SAFE_MAX))

    # ------------------------------------------------------------ 2) tirs cadrés + dernier tiers
    checked_shots = 0
    for side in ("h", "a"):
        for elapsed in (300, 1300):
            for cnt in range(1, 6):
                w = new_pitch(side, elapsed)
                w._carriers[side] = cnt
                shooter = w._entity_by_name(side, f"J {side}2")
                assert shooter is not None
                # ballon et tireur loin du but (dans leur moitié) avant la frappe
                w._ball["pos"] = [0.12, 0.50]; w._ball["target"] = [0.12, 0.50]
                w._ball_lock_until = 0.0; w._last_shot = None
                shooter["pos"] = [0.12, 0.50]; shooter["vx"] = shooter["vy"] = 0.0
                clock.now += 1.0
                w.note_event(side, "shot", shooter["name"])
                shot = w._last_shot
                assert shot and shot["side"] == side and shot["shooter"] is shooter
                assert mp.GOAL_SAFE_MIN <= shot["y"] <= mp.GOAL_SAFE_MAX, (side, elapsed, shot)
                att = w._side_attacks_right(side)
                assert w._ball["target"][0] == (1.0 if att else 0.0), w._ball["target"]
                assert abs(w._ball["target"][1] - shot["y"]) < 1e-9
                prog_shooter = w._progress_of(side, shooter["pos"][0])
                prog_ball = w._progress_of(side, w._ball["pos"][0])
                assert prog_shooter >= 0.78, (side, elapsed, prog_shooter)
                assert prog_ball >= 0.75, (side, elapsed, prog_ball)
                assert abs(w._ball["pos"][0] - shooter["pos"][0]) < 0.08
                checked_shots += 1
    print("2) %d frappes : cadrées entre les poteaux, frappées depuis le dernier tiers" % checked_shots)

    # ------------------------------------------------------------ 3) buts : bonne cage, bon côté, bonne ordonnée
    checked_goals = 0
    for side in ("h", "a"):
        for elapsed in (300, 1300):
            w = new_pitch(side, elapsed)
            scorer = w._entity_by_name(side, f"J {side}2")
            att = w._side_attacks_right(side)
            # cible polluée volontairement (coin / mauvais côté) avant le but
            w._ball["pos"] = [0.45, 0.50]
            w._ball["target"] = [0.0 if att else 1.0, 0.06]
            w._last_shot = None
            clock.now += 1.0
            w.note_event(side, "goal", scorer["name"])
            tx, ty = w._ball["target"]
            assert (tx > 1.0) if att else (tx < 0.0), (side, elapsed, att, w._ball["target"])
            assert mp.GOAL_SAFE_MIN <= ty <= mp.GOAL_SAFE_MAX, (side, elapsed, ty)
            assert abs((ty - 0.5) * 20.0) <= 1.5 - 0.15, ("cage 3D à côté", ty)
            assert w._progress_of(side, scorer["pos"][0]) >= 0.78, scorer["pos"]
            assert w._progress_of(side, w._ball["pos"][0]) >= 0.80, w._ball["pos"]
            step(w, 45)
            bx, by = w._ball["pos"]
            assert (bx > 0.99) if att else (bx < 0.01), (side, elapsed, att, w._ball["pos"])
            assert mp.GOAL_SAFE_MIN - 0.015 <= by <= mp.GOAL_SAFE_MAX + 0.015, by
            assert w._goal_info and scorer["name"] in w._goal_info[0]
            assert w._celebrate and w._celebrate["side"] == side
            w._timer.stop(); w.close()
            checked_goals += 1
    print("3) %d buts (1re/2e mi-temps, dom/ext) : ballon dans la bonne cage, entre les poteaux" % checked_goals)

    # ------------------------------------------------------------ 4) tir à côté : hors cadre mais dans la salle
    w = new_pitch("h", 300)
    shooter = w._entity_by_name("h", "J h2")
    clock.now += 1.0
    w.note_event("h", "shot_miss", shooter["name"])
    ty = w._ball["target"][1]
    assert abs(ty - 0.5) > mp.GOAL_MOUTH_HALF_Y, ty
    assert 0.10 <= ty <= 0.90, ty
    step(w, 35)
    assert w._ball["pos"][0] <= 0.995, w._ball["pos"]
    assert abs(w._ball["pos"][1] - 0.5) > mp.GOAL_MOUTH_HALF_Y - 0.02
    w._timer.stop(); w.close()
    print("4) tir à côté : ballon hors du cadre, jamais compté comme but")

    # ------------------------------------------------------------ 5) arrêt : plongeon au bon endroit
    w = new_pitch("h", 300)
    shooter = w._entity_by_name("h", "J h2")
    clock.now += 1.0
    w.note_event("h", "shot", shooter["name"])
    shot_y = w._last_shot["y"]
    w.note_event("a", "save", "Arrêt")
    keeper = w._keeper_entity("a")
    assert w._dive and w._dive["ent"] is keeper
    assert abs(w._dive["y"] - shot_y) < 1e-6, (w._dive, shot_y)
    assert abs(w._ball["target"][0] - keeper["pos"][0]) < 0.06
    w._timer.stop(); w.close()
    print("5) arrêt : le gardien plonge sur la trajectoire cadrée")

    # ------------------------------------------------------------ 6) but confirmé par le tick moteur : aucune dérive
    w = new_pitch("h", 300)
    scorer = w._entity_by_name("h", "J h2")
    clock.now += 1.0
    w.note_event("h", "goal", scorer["name"])
    target0 = tuple(w._ball["target"])
    reveal0 = w._goal_reveal_at
    flash0 = w._goal_flash[1]
    cele0 = dict(w._celebrate)
    st = make_state("h", 300); st["hg"] = 1; st["ag"] = 0
    clock.now += 0.05
    w.note_state(st)
    assert tuple(w._ball["target"]) == target0, (w._ball["target"], target0)
    assert abs(w._goal_reveal_at - reveal0) < 1e-9
    assert abs(w._goal_flash[1] - flash0) < 1e-9
    assert w._celebrate and w._celebrate["side"] == cele0["side"]
    print("6) but : le tick moteur qui rattrape le score ne déplace pas la cible")

    # ------------------------------------------------------------ 7) circulation lisible (60 s de jeu)
    clock.now = 5000.0
    w = new_pitch("h", 60)
    w.set_pace(600)
    w.note_event("h", "kickoff")
    w._timer.stop()
    samples = []
    max_p = 0.0; max_b = 0.0
    prev_pos = {s: [list(e["pos"]) for e in w._teams[s]] for s in ("h", "a")}
    prev_ball = list(w._ball["pos"])
    for f in range(3600):
        step(w, 1)
        bx, by = w._ball["pos"]
        max_b = max(max_b, math.hypot(bx - prev_ball[0], by - prev_ball[1]))
        prev_ball = [bx, by]
        for s in ("h", "a"):
            for i, e in enumerate(w._teams[s]):
                p = e["pos"]
                max_p = max(max_p, math.hypot(p[0] - prev_pos[s][i][0], p[1] - prev_pos[s][i][1]))
                prev_pos[s][i] = list(p)
                assert 0.0 <= p[0] <= 1.0 and 0.0 <= p[1] <= 1.0, p
        assert 0.0 <= bx <= 0.995, w._ball["pos"]
        assert 0.03 <= by <= 0.97, w._ball["pos"]
        if f and f % 60 == 0:
            samples.append((bx, by))
    xs = [p[0] for p in samples]; ys = [p[1] for p in samples]
    assert min(xs) <= 0.55 and max(xs) >= 0.78, (min(xs), max(xs))
    assert sum(1 for x in xs if 0.35 <= x <= 0.80) >= len(xs) * 0.25, xs
    assert sum(1 for x in xs if x > 0.90) <= len(xs) * 0.35, xs  # pas collé à la ligne
    assert min(ys) <= 0.45 and max(ys) >= 0.55, (min(ys), max(ys))
    assert max_p < 0.045 and max_b < 0.045, (max_p, max_b)
    print("7) circulation 60 s : x %.2f..%.2f, y %.2f..%.2f, pas max joueur %.3f / ballon %.3f" %
          (min(xs), max(xs), min(ys), max(ys), max_p, max_b))
    w._timer.stop(); w.close()

    # ------------------------------------------------------------ 8) pressing du bon côté (1re et 2e mi-temps)
    for elapsed, second_half in ((300, False), (1300, True)):
        clock.now = 6000.0
        w = Pitch2DWidget(); w.resize(880, 460)
        w.reset_teams("Horizon", "Océan", "#2f6fed", "#f0a34e")
        st = make_state("h", elapsed)
        st["tactics_2d"]["a"] = tacs(pressing=2, mentality=1)
        w.note_state(st)
        w._timer.stop()
        w._phase = "live"; w._possession = "h"
        w._ball["pos"] = [0.50, 0.50]; w._ball["target"] = [0.50, 0.50]
        w._visual_next = clock.now + 1e9; w._ball_lock_until = 0.0
        w._follow_ent = None; w._follow_until = 0.0
        # le porteur reste sur place pour isoler le placement du presseur
        for _e in w._teams["h"]:
            if not _e.get("gk"):
                _e["speed_factor"] = 0.01; _e["accel_factor"] = 0.01
        step(w, 45)
        bx, _by = w._ball["pos"]
        a_out = [e for e in w._teams["a"] if e.get("shown") and not e.get("gk")]
        nearest = min(a_out, key=lambda e: math.hypot(e["pos"][0] - bx, e["pos"][1] - _by))
        if second_half:
            # en 2e période "a" attaque à droite : son but est à gauche, le
            # presseur doit se placer côté but (donc à gauche du ballon)
            assert nearest["pos"][0] <= bx - 0.004, (elapsed, nearest["pos"], w._ball["pos"])
        else:
            # en 1re période "a" attaque à gauche : son but est à droite
            assert nearest["pos"][0] >= bx + 0.004, (elapsed, nearest["pos"], w._ball["pos"])
        w._timer.stop(); w.close()
    print("8) pressing : le défenseur presse côté but en 1re comme en 2e mi-temps")

    # ------------------------------------------------------------ 9) match complet : tous les buts cadrés
    TMP = tempfile.mkdtemp(prefix="fm_engine_coh_")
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
            w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
            w.resize(1600, 900); w.show(); q.processEvents()
            w.activate_career(DB); q.processEvents()
            w.game_options["match_view_mode"] = "2d"; w.apply_match_view_mode(); q.processEvents()
            w.app_stack.setCurrentWidget(w.game_shell); w.stack.setCurrentIndex(3); q.processEvents()
            assert w._launch_match_after_confirmation() is None
            q.processEvents(); w.show_page(3); q.processEvents()
            w.timer.stop(); w._live_clock_timer.stop()
            if getattr(w, "_goal_slow_timer", None):
                w._goal_slow_timer.stop()
            inner = w.match_pitch.model
            inner._timer.stop()
            # Le test avance le rendu à la main, y compris après le coup de
            # sifflet final où la page match peut avoir été quittée : garder le
            # modèle animable même masqué (sinon un but au tick 40:00 ne bouge pas).
            inner._force_animate = True
            inner.set_pace(600)
            goals_seen = []
            shot_seen = []
            orig_note = inner.note_event

            def spy_note(side, kind, detail=""):
                orig_note(side, kind, detail)
                if kind == "goal":
                    att = inner._side_attacks_right(side)
                    tx, ty = inner._ball["target"]
                    goals_seen.append({"side": side, "att": att, "tx": tx, "ty": ty,
                                       "elapsed": w.match_state.get("elapsed_seconds", 0),
                                       "ball": list(inner._ball["pos"])})
                elif kind == "shot":
                    shot_seen.append(dict(inner._last_shot or {}))
            inner.note_event = spy_note
            clock.now = 8000.0
            for tick in range(120):
                before = (w.match_state["hg"], w.match_state["ag"])
                w.advance_minute()
                if getattr(w, "_goal_slow_timer", None):
                    w._goal_slow_timer.stop()
                w._goal_pause_active = False
                clock.now += 0.05
                step(inner, 45)   # 0,72 s : le ballon entre au fond du filet
                after = (w.match_state["hg"], w.match_state["ag"])
                if after != before:
                    assert goals_seen, "but sans évènement visuel"
                    g = goals_seen[-1]
                    assert g["att"] and inner._ball["pos"][0] > 0.985 if g["att"] else inner._ball["pos"][0] < 0.015
                    assert mp.GOAL_SAFE_MIN - 0.02 <= inner._ball["pos"][1] <= mp.GOAL_SAFE_MAX + 0.02, g
                    assert abs((g["ty"] - 0.5) * 20.0) <= 1.5 - 0.1, g
                    assert (g["tx"] > 1.0) if g["att"] else (g["tx"] < 0.0), g
                    # pause de célébration puis remise en jeu (comme en direct)
                    step(inner, 260)
                    inner.release_kickoff(0.6)
                    clock.now += 0.6
                    step(inner, 45)
                bx, by = inner._ball["pos"]
                assert -0.02 <= bx <= 1.02 and 0.0 <= by <= 1.0, (tick, inner._ball["pos"])
            assert inner._score == (w.match_state["hg"], w.match_state["ag"])
            for s in shot_seen:
                if s:
                    assert mp.GOAL_SAFE_MIN <= s["y"] <= mp.GOAL_SAFE_MAX, s
            assert all(g["ty"] >= mp.GOAL_SAFE_MIN and g["ty"] <= mp.GOAL_SAFE_MAX for g in goals_seen)
            print("9) match complet : %d but(s) tous cadrés dans la bonne cage, %d tirs cadrés, score %s" %
                  (len(goals_seen), len(shot_seen), inner._score))
            inner._timer.stop(); w.timer.stop(); w._live_clock_timer.stop()
            w.close(); q.processEvents()
        finally:
            app.QDialog.exec = old_exec
    finally:
        shutil.rmtree(TMP, ignore_errors=True)

finally:
    mp.time = _real_time

print("RESULT: ALL OK")
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
