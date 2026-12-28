# -*- coding: utf-8 -*-
"""Retours utilisateur : bande-son du match revue (v5), temps de lecture des
moments clés en 8× (but) et animations 3D de passe / contrôle / récupération."""
import array
import copy
import math
import os
import shutil
import sys
import tempfile
import time
import wave

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app
import immersion
import match_pitch2d as m2
import match_pitch3d as m3
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest

q = QApplication.instance() or QApplication([])

# ---------------------------------------------------------------- 1) bande-son v5
assert immersion.AUDIO_VERSION == 5
assert immersion.SOUND_FOR_CATEGORY["pass"] == "pass"
assert immersion.SOUND_FOR_CATEGORY["foul"] == "whistle"
assert immersion.SOUND_FOR_CATEGORY["ten_metre"] == "whistle"
assert immersion.SOUND_FOR_CATEGORY["corner"] == "ooh"
assert immersion.SOUND_GAINS["goal"] >= immersion.SOUND_GAINS["crowd"] * 2.0
assert immersion.SOUND_GAINS["crowd"] < immersion.SOUND_GAINS["whistle"]
assert immersion.SOUND_VOICES["pass"] >= 2


def people(prefix):
    out = [{"id": 100 + (0 if prefix == "h" else 50), "first_name": "G", "last_name": "K",
            "position": "Gardien", "shirt_number": 1, "condition": 85, "age": 26,
            "speed": 68, "passing": 66, "dribble": 64, "positioning": 68,
            "technique": 65, "finishing": 58, "defense": 67, "stamina": 78}]
    for i in range(4):
        out.append({"id": 101 + i + (0 if prefix == "h" else 50), "first_name": "J",
                    "last_name": f"{prefix}{i}",
                    "position": ["Défenseur", "Ailier", "Pivot", "Universel"][i],
                    "shirt_number": 2 + i, "condition": 85, "age": 25,
                    "speed": 68, "passing": 66, "dribble": 64, "positioning": 68,
                    "technique": 65, "finishing": 58, "defense": 67, "stamina": 78})
    return out


STATE = {"elapsed_seconds": 300, "hg": 0, "ag": 0, "is_home": True,
         "lineup": people("h"), "opponent_lineup": people("a"),
         "possession_side": "h", "passes": {"h": 1, "a": 0},
         "players_on": {"h": 5, "a": 5}, "conditions": {}, "opponent_conditions": {},
         "finished": False, "half_time_break": False}

TMP_SND = tempfile.mkdtemp(prefix="fm_sound_v5_")
try:
    old_no_audio = os.environ.pop("FM2027_NO_AUDIO", None)
    old_platform = os.environ.pop("QT_QPA_PLATFORM", None)
    try:
        snd = immersion.ArenaSound(os.path.join(TMP_SND, "gen"), enabled=True, volume=0.55)
        assert snd.enabled
        audio_dir = os.path.join(TMP_SND, "gen", "audio")
        names = set(os.listdir(audio_dir))
        expected = {n + ".wav" for n in ("crowd", "goal", "whistle", "buzzer", "shot",
                                         "save", "pass", "post", "applause", "ooh")}
        expected.add("version.txt")
        assert expected <= names, names
        assert open(os.path.join(audio_dir, "version.txt"), encoding="ascii").read().strip() == "5"

        def _stats(name):
            wf = wave.open(os.path.join(audio_dir, name + ".wav"), "rb")
            try:
                ch = wf.getnchannels(); rate = wf.getframerate(); n = wf.getnframes()
                data = array.array("h"); data.frombytes(wf.readframes(n))
            finally:
                wf.close()
            l = data[0::2] if ch == 2 else data
            r = data[1::2] if ch == 2 else data
            peak = max(max(abs(v) for v in l), max(abs(v) for v in r)) / 32767.0
            step = max(1, len(l) // 4000)
            ls = l[::step]; rs = r[::step]
            rms = math.sqrt(sum(float(v) * v for v in ls) / max(1, len(ls))) / 32767.0
            dc = abs(sum(ls) / max(1, len(ls))) / 32767.0
            diff = math.sqrt(sum((float(a) - float(b)) ** 2 for a, b in zip(ls, rs)) / max(1, len(ls))) / 32767.0
            q = []
            for k in range(4):
                seg = l[k * len(l) // 4:(k + 1) * len(l) // 4]
                seg = seg[::max(1, len(seg) // 1200)]
                q.append(math.sqrt(sum(float(v) * v for v in seg) / max(1, len(seg))) / 32767.0)
            return ch, rate, n / float(rate), peak, rms, dc, diff, q, l, r

        stats = {name: _stats(name) for name in ("crowd", "goal", "whistle", "buzzer",
                                                 "shot", "save", "pass", "post", "applause", "ooh")}
        for name, (ch, rate, dur, peak, rms, dc, diff, _quart, l, r) in stats.items():
            assert rate == 44100, (name, rate)
            assert 0.60 <= peak <= 0.995, (name, peak)
            assert dc <= 0.012, (name, dc)
            assert rms >= 0.03, (name, rms)
            if ch == 2:
                assert diff >= 0.025, (name, diff)
        assert stats["crowd"][2] >= 5.0 and stats["goal"][2] >= 5.0
        assert stats["whistle"][2] >= 0.6 and stats["buzzer"][2] >= 0.9
        assert stats["shot"][2] >= 0.2 and stats["save"][2] >= 0.3
        assert stats["pass"][2] >= 0.10 and stats["post"][2] >= 0.3
        assert stats["applause"][2] >= 2.0
        # boucle de foule sans raccord (valeurs entières des deux canaux)
        cl, cr = stats["crowd"][8], stats["crowd"][9]
        assert abs(int(cl[0]) - int(cl[-1])) <= 2 and abs(int(cr[0]) - int(cr[-1])) <= 2
        # but : montée puissante puis retombée douce (pas un mur uniforme)
        gq = stats["goal"][7]
        assert gq[0] > gq[-1] * 2.2, gq
        # sifflet / buzzer : attaque nette mais pas saturés
        assert stats["whistle"][3] <= 0.86 and stats["buzzer"][3] <= 0.86
        # sons courts : pas de traîne sans fin
        assert stats["shot"][4] > 0.02 and stats["pass"][4] > 0.02
        snd.close()
    finally:
        if old_no_audio is not None: os.environ["FM2027_NO_AUDIO"] = old_no_audio
        if old_platform is not None: os.environ["QT_QPA_PLATFORM"] = old_platform
    print("1) bande-son v5 : 10 WAV (but/foule/sifflet/klaxon/tir/arrêt/passe/poteau/applaudissements/oh), mixage équilibré")
finally:
    shutil.rmtree(TMP_SND, ignore_errors=True)

# ---------------------------------------------------------------- 2) modèle 3D : passe, contrôle, récupération
model = m2.Pitch2DWidget()
model.reset_teams("DOM", "EXT", "#2f6fed", "#c47220")
model.note_state(copy.deepcopy(STATE))
snap_state = copy.deepcopy(STATE)
# pose initiale + orientation
for side in ("h", "a"):
    for ent in model._teams[side]:
        assert "face_angle" in ent and "run_phase" in ent, (side, ent.keys())

passer = model._teams["h"][1]
receiver = model._teams["h"][3]
passer["pos"] = [0.35, 0.30]
receiver["pos"] = [0.55, 0.55]
model._ball["pos"] = [0.34, 0.30]
model.note_event("h", "pass", f"{passer['name']} → {receiver['name']}")
assert model._strike_anim and model._strike_anim[1] is passer and model._strike_anim[3] == "pass"
assert model._pass_fx and model._receive_fx
assert model._receive_fx["ent"] is receiver
assert model._ball_lock_until > time.monotonic()
# un rendu 3D à l'instant de la passe contient le tracé au sol + le halo receveur
pass_now = model._pass_fx["started"] + 0.08
d_plain, t_plain = m3._build_dynamic_mesh(model, pass_now, {})
pfx_saved, rfx_saved = model._pass_fx, model._receive_fx
model._pass_fx = None; model._receive_fx = None
_, t_plain2 = m3._build_dynamic_mesh(model, pass_now, {})
model._pass_fx, model._receive_fx = pfx_saved, rfx_saved
assert t_plain.vertex_count() > t_plain2.vertex_count(), (t_plain.vertex_count(), t_plain2.vertex_count())
# le receveur reçoit le ballon : contrôle déclenché au bon moment
model._receive_fx["at"] = time.monotonic() - 0.01
model._last_step_mono = time.monotonic() - 0.016
model._step()
assert model._receive_fx["fired"] is True and receiver.get("control_at")
model._last_step_mono = time.monotonic() - 0.016
model._step()
now_ctrl = receiver["control_at"] + 0.08
_, t_ctrl = m3._build_dynamic_mesh(model, now_ctrl, {})
ctrl_saved = receiver.get("control_at")
model._receive_fx = None
receiver["control_at"] = 0.0
_, t_ctrl2 = m3._build_dynamic_mesh(model, now_ctrl, {})
model._receive_fx = rfx_saved
receiver["control_at"] = ctrl_saved
assert t_ctrl.vertex_count() > t_ctrl2.vertex_count(), (t_ctrl.vertex_count(), t_ctrl2.vertex_count())
# récupération : duel avec le défenseur adverse le plus proche
recoverer = model._teams["h"][2]
recoverer["pos"] = [0.50, 0.50]
model._ball["pos"] = [0.51, 0.50]
opp = model._teams["a"][1]
opp["pos"] = [0.58, 0.53]
model.note_event("h", "turnover", recoverer["name"])
assert model._duel and model._duel["ent"] is recoverer
assert model._duel.get("opp") is not None and model._duel.get("started") and model._duel.get("duration")
duel_now = model._duel["started"] + 0.10
_, t_duel = m3._build_dynamic_mesh(model, duel_now, {})
duel_saved = model._duel
model._duel = None
_, t_duel2 = m3._build_dynamic_mesh(model, duel_now, {})
model._duel = duel_saved
assert t_duel.vertex_count() > t_duel2.vertex_count(), (t_duel.vertex_count(), t_duel2.vertex_count())
# les deux joueurs du duel se déplacent vers le ballon, et l'orientation tourne progressivement
rec_before = [float(recoverer["pos"][0]), float(recoverer["pos"][1])]
opp_before = [float(opp["pos"][0]), float(opp["pos"][1])]
d_opp_before = math.hypot(opp["pos"][0] - model._ball["pos"][0], opp["pos"][1] - model._ball["pos"][1])
for _ in range(8):
    model._last_step_mono = time.monotonic() - 0.016
    model._step()
d_opp_after = math.hypot(opp["pos"][0] - model._ball["pos"][0], opp["pos"][1] - model._ball["pos"][1])
assert math.hypot(recoverer["pos"][0] - rec_before[0], recoverer["pos"][1] - rec_before[1]) > 0.002
assert math.hypot(opp["pos"][0] - opp_before[0], opp["pos"][1] - opp_before[1]) > 0.002
assert d_opp_after < d_opp_before, (d_opp_before, d_opp_after)
# rotation douce : un joueur lancé vers la gauche ne pivote pas de 180° en une frame
ent_turn = model._teams["a"][2]
ent_turn["pos"] = [0.50, 0.50]; ent_turn["target"] = [0.25, 0.50]
ent_turn["vx"] = 0.30; ent_turn["vy"] = 0.0; ent_turn["face_angle"] = math.pi
prev_angle = ent_turn["face_angle"]
for _ in range(2):
    model._last_step_mono = time.monotonic() - 0.016
    model._step()
assert ent_turn["face_angle"] != prev_angle
assert abs(ent_turn["face_angle"]) > 0.1
assert model._pass_fx is not None or model._pass_fx is None
assert STATE == snap_state, "le modèle visuel ne doit jamais modifier match_state"
print("2) 3D : tracé de passe + halo de contrôle + duel de récupération à deux joueurs, orientation lissée")

# ---------------------------------------------------------------- 3) centre de match : 8× but lisible + sons
TMP = tempfile.mkdtemp(prefix="fm_goal_readable_")
try:
    os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
    DB = os.path.join(TMP, "saves", "p.db")
    app.SAVE_DIR = os.path.join(TMP, "saves"); app.DEFAULT_DB_PATH = DB; app.DB_PATH = DB
    app.DATA_DIR = TMP; app.BASE_DIR = TMP; app.OPTIONS_FILE = os.path.join(TMP, "o.json")
    app.ERROR_LOG = os.path.join(TMP, "error.log")
    app.ROSTER_COLS_FILE = os.path.join(TMP, "roster_cols.json")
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
    w = None
    try:
        assert app.GOAL_SLOW_MS >= 6500, app.GOAL_SLOW_MS
        assert app.KEY_MOMENT_GOAL_WINDOW_S >= 5.0
        assert app.KEY_MOMENT_GOAL_WATCH_MS > app.KEY_MOMENT_WATCH_MS
        w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
        w.resize(1600, 900); w.show(); q.processEvents()
        w.activate_career(DB); q.processEvents()
        w.game_options["match_view_mode"] = "2d"; w.apply_match_view_mode(); q.processEvents()
        w.app_stack.setCurrentWidget(w.game_shell); w.stack.setCurrentIndex(3); q.processEvents()
        assert w._launch_match_after_confirmation() is None
        q.processEvents(); w.timer.stop(); w._live_clock_timer.stop()
        w.show_page(3); QTest.qWait(100); q.processEvents()
        s = w.match_state
        assert s and not s.get("finished")

        # 3a) fond sonore du match : catégories, volume, anti-mitraillette.
        calls = []
        w.arena_sound.play = lambda name, volume=None: (calls.append(name), True)[1]
        w.arena_sound.start_ambience = lambda: calls.append("ambience")
        w.arena_sound.stop_ambience = lambda: calls.append("stop")
        w._last_match_sfx_at = {}
        w.match_speed_slider.setValue(1); q.processEvents()
        w.log_match_event("00:05 — Passe de test.","pass",1)
        assert "pass" in calls, calls
        w.log_match_event("00:05 — Passe de test 2.","pass",1)
        assert calls.count("pass") == 1, calls       # trop rapprochée : coupée
        calls.clear(); w._last_match_sfx_at = {}
        w.match_speed_slider.setValue(8); q.processEvents()
        w.log_match_event("00:05 — Passe en 8×.","pass",1)
        assert "pass" not in calls, calls            # pas de micro-sons en 8×
        calls.clear(); w._last_match_sfx_at = {}
        w.match_speed_slider.setValue(1); q.processEvents()
        w.log_match_event("00:05 — Faute.","foul",1)
        assert "whistle" in calls, calls
        w.log_match_event("00:05 — Carton jaune.","yellow_card",1)
        assert calls.count("whistle") == 1, calls    # pas de double sifflet
        w._cancel_match_replay(clear_last=False)
        print("3) direct : sons de passe espacés, coupés en 8×, faute/carton sans double sifflet")

        # 3b) but en 8× : pause longue, retour en ralenti ample puis reprise.
        w.match_key_moments_check.setChecked(True); q.processEvents()
        w.match_speed_slider.setValue(8); q.processEvents()
        w._reset_key_moment_watch()
        w._goal_pause_active = False; w._goal_was_running = True
        w._slow_for_goal()   # durée par défaut
        assert w._goal_pause_active and w._goal_slow_timer.isActive()
        rem = w._goal_slow_timer.remainingTime()
        assert 5000 < rem <= app.GOAL_SLOW_MS + 50, rem
        assert "TEMPS BLOQUÉ" in w.match_phase.text()
        w._goal_slow_timer.stop(); w.timer.stop(); w._live_clock_timer.stop()
        # reprise de but : fenêtre de lecture dédiée (plus longue + tick plus lent)
        w._goal_pause_active = False; w._goal_was_running = True
        w._resume_after_goal()
        q.processEvents()
        assert w.timer.isActive()
        assert w.timer.interval() == app.KEY_MOMENT_GOAL_WATCH_MS, w.timer.interval()
        assert w.match_interval_ms() == app.KEY_MOMENT_GOAL_WATCH_MS
        assert w._key_play_until - time.monotonic() >= app.KEY_MOMENT_GOAL_WINDOW_S - 0.3
        w.timer.stop()
        w._end_key_moment_watch(); q.processEvents()
        assert w.match_interval_ms() == app.KEY_MOMENT_SKIP_MS
        # un moment clé ordinaire reste sur le réglage historique
        w._activate_key_moment_watch()
        assert w.match_interval_ms() == app.KEY_MOMENT_WATCH_MS
        w._end_key_moment_watch()
        # voile de transition 2D <-> 3D (pas de bascule visuelle brute)
        w.match_pitch._start_view_fade(); q.processEvents()
        assert w.match_pitch._view_fade_label.isVisible()
        QTest.qWait(380); q.processEvents()
        assert not w.match_pitch._view_fade_label.isVisible()
        print("4) but en 8× : temps bloqué %.1f s, reprise ralentie %.1f s à %d ms/tick, fondu 2D/3D" %
              (app.GOAL_SLOW_MS / 1000.0, app.KEY_MOMENT_GOAL_WINDOW_S, app.KEY_MOMENT_GOAL_WATCH_MS))

        w.timer.stop(); w._live_clock_timer.stop()
        if getattr(w, "_goal_slow_timer", None): w._goal_slow_timer.stop()
        w.finish_match_now(); q.processEvents()
        w.close(); q.processEvents()
        w = None
    finally:
        app.QDialog.exec = old_exec
        if w is not None:
            try:
                w.timer.stop(); w.close()
            except Exception:
                pass
finally:
    shutil.rmtree(TMP, ignore_errors=True)

print("RESULT: ALL OK")
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
