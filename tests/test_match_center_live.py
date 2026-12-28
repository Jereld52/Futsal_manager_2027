# -*- coding: utf-8 -*-
"""Chantier 2 — centre de match et rendu 3D.

Couvre :
- les caméras TV / TACTIQUE / DERRIÈRE LE BUT (alias historique « bord »),
  leurs transitions douces et l'absence de mutation du modèle ;
- les replays / temps forts (tampon borné, capture but/occasion/carton,
  incrustation en ralenti, lecture seule stricte) ;
- le rythme du direct (file de commentaire lisible, priorités aux temps forts,
  accents colorés) ;
- les remplacements rapides (rotations conseillées en un clic, dialogue
  présélectionné, feedback immédiat sur le terrain) et les consignes en direct
  (application immédiate à la sélection, halo d'équipe, terrain synchronisé) ;
- l'optimisation 3D (plafond VRAM du FBO, rapport de qualité, libération GPU,
  mémoire estimée) ;
- la charge multi-matchs (plusieurs rencontres simulées sur le moteur visuel,
  tampon de replay borné et rendu stable).
"""
import copy
import inspect
import os
import shutil
import sys
import tempfile
import time

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app
import match_pitch2d as m2
import match_pitch3d as m3
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QPushButton
from PySide6.QtTest import QTest

q = QApplication.instance() or QApplication([])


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

# ---------------------------------------------------------------- 1) caméras TV / tactique / but
model = m2.Pitch2DWidget()
model.reset_teams("DOM", "EXT", "#2f6fed", "#c47220")
model.note_state(copy.deepcopy(STATE))
assert tuple(m3.Pitch3DView.CAMERAS) == ("tactique", "tv", "but")
assert m3.Pitch3DView.CAMERA_LABELS["tv"] == "TV"
assert m3.Pitch3DView.CAMERA_LABELS["but"] == "DERRIÈRE LE BUT"
snap_state = copy.deepcopy(STATE)

view = m3.Pitch3DView(model)
view.resize(800, 450)


def settled_eye(mode):
    v = m3.Pitch3DView(model)
    v.resize(800, 450)
    v.set_camera_mode(mode)
    v._cam_eye = None
    v._update_camera(time.monotonic())
    eye = (v._cam_eye.x(), v._cam_eye.y(), v._cam_eye.z())
    v.close()
    return eye


eyes = {mode: settled_eye(mode) for mode in ("tactique", "tv", "but")}
assert len({tuple(round(c, 2) for c in eye) for eye in eyes.values()}) == 3, eyes
assert view.camera_label() == "TACTIQUE"
assert view.set_camera_mode("bord") == "TV" and view._camera_mode == "tv"
assert view.set_camera_mode("derriere") == "DERRIÈRE LE BUT"
assert view.set_camera_mode("n'importe quoi") == "TACTIQUE"
assert view.set_camera_mode("tv") == "TV"
tbase = time.monotonic()
view._cam_eye = None
view._update_camera(tbase)
e0 = (view._cam_eye.x(), view._cam_eye.y(), view._cam_eye.z())
view.set_camera_mode("tactique")
assert view.camera_is_transitioning(tbase + 0.02)
assert not view.camera_is_transitioning(tbase + 10.0)
view._update_camera(tbase + 0.016)
e1 = (view._cam_eye.x(), view._cam_eye.y(), view._cam_eye.z())
target = eyes["tactique"]
dist0 = sum((target[i] - e0[i]) ** 2 for i in range(3)) ** 0.5
assert dist0 > 1.0
moved = sum((e1[i] - e0[i]) ** 2 for i in range(3)) ** 0.5
assert 0.0 < moved < dist0 * 0.6, (moved, dist0)
for k in range(2, 120):
    view._update_camera(tbase + 0.016 * k)
e2 = (view._cam_eye.x(), view._cam_eye.y(), view._cam_eye.z())
assert sum((e2[i] - target[i]) ** 2 for i in range(3)) ** 0.5 < 0.5, (e2, target)
assert snap_state == STATE, "le rendu/caméra 3D ne doit jamais modifier match_state"
view.close(); q.processEvents()
print("1) caméras TV / TACTIQUE / DERRIÈRE LE BUT : transitions douces, alias bord, état intact")

# ---------------------------------------------------------------- 2) optimisation 3D / VRAM
vq = m3.Pitch3DView(model)
r_all = [vq._capped_render_size(fw, fh, ss) for fw, fh, ss in
         ((3840, 2160, 2.0), (2560, 1440, 2.0), (1920, 1080, 2.0), (800, 450, 2.0))]
for rw, rh, ss in r_all:
    if ss > 1.0:
        assert rw * rh <= vq.MAX_SS_PIXELS + 10000, (rw, rh, ss)
    else:
        assert rw * rh >= vq.MAX_SS_PIXELS, (rw, rh, ss)
    assert 1.0 <= ss <= 2.0
assert r_all[-1] == (1600, 900, 2.0), r_all[-1]
events = []
vq.quality_changed.connect(events.append)
for _ in range(40):
    vq._adapt_quality(22.0)
assert vq.quality_level() == 1 and vq._detail < 1.0 and events == [1], (vq.quality_level(), events)
for _ in range(40):
    vq._adapt_quality(22.0)
assert vq.quality_level() == 2 and events[-1] == 2, (vq.quality_level(), events)
for _ in range(400):
    vq._adapt_quality(2.0)
assert vq.quality_level() == 1 and events[-1] == 1, (vq.quality_level(), events)
report = vq.quality_report()
for key in ("level", "detail", "perf_scale", "perf_ms", "fps_estimate", "frames",
            "gpu_memory_bytes", "gpu_peak_bytes", "ss_size", "camera"):
    assert key in report, key
assert report["fps_estimate"] > 0 and report["detail"] < 1.0


class _FakeVBO:
    def __init__(self, n):
        self._n = int(n)

    def size(self):
        return self._n


class _FakeFBO:
    def __init__(self, w, h):
        self._w, self._h = int(w), int(h)

    def width(self):
        return self._w

    def height(self):
        return self._h

    def release(self):
        pass


vq._dyn_vbo = _FakeVBO(4096)
vq._ss_fbo = _FakeFBO(640, 360)
assert vq.gpu_memory_bytes() == 4096 + 640 * 360 * 8, vq.gpu_memory_bytes()
vq._ss_fbo = None
vq._dyn_vbo = None
src3d = inspect.getsource(m3.Pitch3DView)
assert "_release_ss_fbo" in src3d and "release_gpu_resources" in src3d
assert "MAX_SS_PIXELS" in src3d and "_last_ss_size" in src3d
vq.release_gpu_resources(full=True)
vq.close(); q.processEvents()
print("2) optimisation 3D : FBO plafonné VRAM, paliers de qualité signalés, libération GPU")

# ---------------------------------------------------------------- 3) tampon / incrustation replay
mrep = m2.Pitch2DWidget()
mrep.reset_teams("Horizon", "Océan", "#2f6fed", "#f0a34e")
mrep.note_state(copy.deepcopy(STATE))
mrep.clear_replay_history()
base = time.monotonic() - 2.6
for i in range(420):
    mrep._record_replay_frame(base + i * 0.016)
assert 2 <= mrep.replay_history_size() <= m2.REPLAY_MAX_FRAMES, mrep.replay_history_size()
assert mrep.replay_history_size() == m2.REPLAY_MAX_FRAMES
clip = mrep.capture_replay("goal", "Testeur")
assert clip and clip["label"] == "BUT" and clip["detail"] == "Testeur"
assert clip["id"] == 1 and mrep.last_replay_clip()["id"] == 1
assert 2 <= len(clip["frames"]) <= m2.REPLAY_MAX_FRAMES
assert clip["span"] <= m2.REPLAY_MAX_SECONDS * 1.15
assert clip["speed"] == m2.REPLAY_SPEED
clip_shot = mrep.capture_replay("shot", "Tir cadré")
clip_card = mrep.capture_replay("yellow_card", "Carton")
assert clip_shot["label"] == "OCCASION" and clip_shot["id"] == 2
assert clip_card["label"] == "CARTON JAUNE" and clip_card["id"] == 3
assert mrep.replay_history_size() <= m2.REPLAY_MAX_FRAMES

inset = m2.MatchReplayInset()
inset.setAttribute(Qt.WA_DontShowOnScreen, True)
assert inset.show_clip(clip_card)
assert inset.is_playing() and inset.isVisible()
assert inset.playback_progress() == 0.0 or inset.playback_progress() < 0.2
QTest.qWait(60); q.processEvents()
assert inset.playback_progress() > 0.0
assert not inset.grab().isNull()
inset._started = time.monotonic() - 30.0
inset._on_tick(); q.processEvents()
assert not inset.is_playing() and not inset.isVisible()
inset.stop(); inset.close(); q.processEvents()
print("3) replay : tampon borné (180 images max), but/occasion/carton, incrustation ralenti")

# ---------------------------------------------------------------- 4) centre de match réel
TMP = tempfile.mkdtemp(prefix="fm_center_live_")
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
        w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
        w.resize(1600, 900); w.show(); q.processEvents()
        w.activate_career(DB); q.processEvents()
        w.game_options["match_view_mode"] = "2d"; w.apply_match_view_mode(); q.processEvents()
        w.app_stack.setCurrentWidget(w.game_shell); w.stack.setCurrentIndex(3); q.processEvents()
        assert w._launch_match_after_confirmation() is None
        q.processEvents(); w.timer.stop(); w._live_clock_timer.stop()
        w.show_page(3); QTest.qWait(120); q.processEvents()
        assert w.match_state and not w.match_state.get("finished")
        assert w.match_replay_inset is not None
        assert w.match_replay_inset.parent() is w.match_pitch
        assert w.match_replay_btn.isHidden()

        model = w.match_pitch.model
        # Historique synthétique lisible (3 s de jeu) pour un replay déterministe.
        model.clear_replay_history()
        base = time.monotonic() - 2.7
        for i in range(170):
            model._record_replay_frame(base + i * 0.016)

        # 4a) Replay automatique sur un but (capture différée puis lecture).
        w.match_state.setdefault("goals", []).append(
            {"minute": 1, "second": 0, "team": "h", "scorer": "Testeur", "type": "Jeu"})
        assert w._schedule_match_replay("goal", "00:01 — BUT ! Horizon • Testeur conclut.") is True
        assert w._pending_replay_kind == "goal" and w._replay_schedule_timer.isActive()
        w._replay_schedule_timer.stop()
        snap = copy.deepcopy(w.match_state)
        assert w._start_scheduled_replay() is True
        clip = w._last_replay_clip
        assert clip and clip["label"] == "BUT" and clip["detail"] == "Testeur", (clip or {}).get("label")
        assert w.match_replay_inset.is_playing() and w.match_replay_inset.isVisible()
        assert not w.match_replay_btn.isHidden()
        QTest.qWait(60); q.processEvents()
        assert w.match_replay_inset.playback_progress() > 0.0
        assert not w.match_replay_inset.grab().isNull()
        w.match_replay_inset._started = time.monotonic() - 30.0
        w.match_replay_inset._on_tick(); q.processEvents()
        assert not w.match_replay_inset.isVisible()
        assert w.match_state == snap, "capture/lecture du replay ne doit pas muter match_state"
        # Occasion et carton : mêmes règles, libellés dédiés.
        for cat, label in (("shot", "OCCASION"), ("red", "CARTON ROUGE")):
            assert w._schedule_match_replay(cat, f"Action {cat}") is True
            w._replay_schedule_timer.stop()
            assert w._start_scheduled_replay() is True
            assert w._last_replay_clip["label"] == label, (cat, w._last_replay_clip["label"])
            w.match_replay_inset.stop()
        # Rejeu manuel du dernier temps fort.
        assert w._replay_last_highlight() is True and w.match_replay_inset.is_playing()
        w.match_replay_inset.stop()
        # Mode texte : pas de replay (terrain masqué), bouton caché.
        w.game_options["match_view_mode"] = "text"; w.apply_match_view_mode(); q.processEvents()
        assert w.match_replay_btn.isHidden()
        assert w._schedule_match_replay("goal", "BUT") is False
        w.game_options["match_view_mode"] = "2d"; w.apply_match_view_mode(); q.processEvents()
        print("4) replay en direct : but/occasion/carton, lecture seule, mode texte sans replay")

        # 4b) File de commentaire : le jeu courant attend, les temps forts passent.
        w._clear_commentary_queue()
        w.log_match_event("00:01 — Passe de Test A.", "pass", 1)
        first = w.commentary_label.text()
        assert "Passe de Test A." in first, first
        w.log_match_event("00:01 — Passe de Test B.", "pass", 1)
        assert w.commentary_label.text() == first
        assert len(w._commentary_queue) == 1, w._commentary_queue
        assert "Passe B" not in w.commentary_label.text()
        w._commentary_show_until = 0.0
        w._pump_commentary_queue()
        assert "Test B." in w.commentary_label.text(), w.commentary_label.text()
        assert "Test B." in w.commentary_log.toPlainText()
        w.log_match_event("00:01 — BUT ! Testeur conclut.", "goal", 1)
        assert "BUT" in w.commentary_label.text() and "8fe0a3" in w.commentary_label.styleSheet()
        assert len(w._commentary_queue) == 0
        w._replay_schedule_timer.stop(); w._pending_replay_kind = ""; w._pending_replay_detail = ""
        print("5) commentaire : file lisible, temps fort prioritaire, accent coloré, journal complet")

        # 4c) Remplacements rapides : candidats, exécution immédiate + feedback terrain.
        s = w.match_state
        s["conditions"] = {int(p["id"]): 80.0 for p in s["lineup"] + s["bench"]}
        tired = next(p for p in s["lineup"] if p.get("position") != "Gardien")
        s["conditions"][int(tired["id"])] = 32.0
        fresh = max((p for p in s["bench"] if p.get("position") == tired.get("position")),
                    key=lambda p: int(p.get("id") or 0), default=None)
        if fresh is not None:
            s["conditions"][int(fresh["id"])] = 95.0
        cands = w.quick_substitution_candidates()
        assert cands and len(cands) <= 4
        top = cands[0]
        assert top["out_id"] == tired["id"] and top["in_cond"] >= top["out_cond"], (top, cands)
        assert "⇢" in top["text"]
        lineups_before = [p["id"] for p in s["lineup"]]
        bench_before = [p["id"] for p in s["bench"]]
        assert w.perform_live_substitution(top["out_id"], top["in_id"], source="coach") is True
        assert top["in_id"] in [p["id"] for p in s["lineup"]] and top["out_id"] not in [p["id"] for p in s["lineup"]]
        assert top["out_id"] in [p["id"] for p in s["bench"]]
        assert len(lineups_before) == len(s["lineup"]) and len(bench_before) == len(s["bench"])
        assert model._action_kind == "substitution" and model._action_actor is not None
        assert model._team_pulse is not None and model._team_pulse[0] == "h"
        # Menu express : rotations conseillées + choix manuel, un clic déclenche.
        menu = w.open_live_substitution_menu()
        assert menu is not None
        texts = [a.text() for a in menu.actions()]
        assert any("ROTATION" in t for t in texts) and any("MANUELLEMENT" in t for t in texts), texts
        rot = next(a for a in menu.actions() if "⇢" in a.text())
        used_before = int(s.get("subs_used", 0))
        rot.trigger(); q.processEvents()
        assert int(s.get("subs_used", 0)) == used_before + 1
        menu.close(); q.processEvents()
        # Dialogue : sortant le plus fatigué en tête, remplaçant conseillé présélectionné,
        # bouton de validation par défaut (Entrée).
        s["conditions"] = {int(p["id"]): 80.0 for p in s["lineup"] + s["bench"]}
        tired2 = s["lineup"][-1]
        s["conditions"][int(tired2["id"])] = 25.0
        captured = {}

        def fake_dialog_exec(dlg, *a, **k):
            combos = dlg.findChildren(app.QComboBox)
            combos = [cb for cb in combos if cb.count() > 0]
            captured["combos"] = combos
            captured["out_first"] = combos[0].itemData(0) if combos else None
            captured["in_first"] = combos[1].itemData(0) if len(combos) > 1 else None
            btns = dlg.findChildren(QPushButton)
            captured["default"] = any(b.isDefault() for b in btns)
            return app.QDialog.Rejected

        app.QDialog.exec = fake_dialog_exec
        try:
            assert w.open_live_substitution_dialog() is False
        finally:
            app.QDialog.exec = lambda dlg, *a, **k: 1 if "Avant-match" in dlg.windowTitle() else 0
        assert captured.get("default") is True
        assert captured.get("out_first") == tired2["id"], captured
        expected_in = w._live_sub_candidates_for(tired2["id"])[0]["in_id"]
        assert captured.get("in_first") == expected_in, (captured, expected_in)
        print("6) remplacements : candidats triés, un clic, entrant entouré, dialogue présélectionné")

        # 4d) Consignes plus rapides + feedback terrain immédiat.
        model._team_pulse = None
        idx = w.coach_instruction_combo.findData("pressing")
        w.coach_instruction_combo.setCurrentIndex(idx)
        assert w.apply_match_instruction() is True
        assert model._team_pulse is not None and model._team_pulse[0] == "h"
        assert model._tactics["h"].get("block") == w.block_height.currentText()
        assert model._tactics["h"].get("tempo") == w.tempo.currentText()
        assert w.match_banner.action_label.text() == "CONSIGNE"
        # La sélection dans la liste (signal activated) applique sans second clic.
        idx2 = w.coach_instruction_combo.findData("counter")
        w.coach_instruction_combo.setCurrentIndex(idx2)
        w.coach_instruction_combo.activated.emit(idx2); q.processEvents()
        assert s.get("coach_instruction") == "Bloc bas & contre"
        assert s.get("coach_instruction_remaining") == 5
        # Cri du bord du terrain : même retour visuel d'équipe.
        model._team_pulse = None
        assert w.apply_touchline_shout("reveillez") is True
        assert model._team_pulse is not None and model._team_pulse[0] == "h"
        assert w.match_banner.action_label.text() == "CONSIGNE"
        print("7) consignes/cris : sélection = application immédiate, halo et tactique à jour")

        w._cancel_match_replay(clear_last=True); w._clear_commentary_queue()
        w.finish_match_now(); q.processEvents()
        w.timer.stop(); w._live_clock_timer.stop()
        if getattr(w, "_goal_slow_timer", None):
            w._goal_slow_timer.stop()
        w.close(); q.processEvents()
        w = None
        err_path = app.ERROR_LOG
        assert not os.path.exists(err_path) or os.path.getsize(err_path) == 0, err_path
    finally:
        app.QDialog.exec = old_exec
        if w is not None:
            try:
                w._cancel_match_replay(clear_last=True)
                w.close()
            except Exception:
                pass

    # ------------------------------------------------------------ 5) charge multi-matchs
    MM = m2.Pitch2DWidget()
    MM.reset_teams("H", "A", "#2f6fed", "#f0a34e")
    MM.note_state(copy.deepcopy(STATE))
    MV = m3.Pitch3DView(MM)
    MV.resize(1280, 720)
    cache = {}
    t0 = time.perf_counter()
    mesh_frames = 0
    for match_idx in range(10):
        MM.reset_teams(f"H{match_idx}", f"A{match_idx}", "#2f6fed", "#f0a34e")
        MM.note_state(copy.deepcopy(STATE))
        base = time.monotonic() - 2.8
        for k in range(220):
            MM._record_replay_frame(base + k * 0.016)
        assert MM.replay_history_size() <= m2.REPLAY_MAX_FRAMES
        for k in range(40):
            MM._last_step_mono = time.monotonic() - 0.016
            MM._step()
            MV._update_camera(time.monotonic() + k * 0.016)
            if k % 10 == 0:
                poses = MV._snapshot_poses(time.monotonic())
                dyn, trans = m3._build_dynamic_mesh(MM, time.monotonic(), cache, poses=poses)
                assert len(dyn.data()) % 40 == 0 and len(trans.data()) % 40 == 0
                mesh_frames += 1
        for kind in ("goal", "shot", "yellow_card"):
            c = MM.capture_replay(kind, f"Match {match_idx}")
            assert c and len(c["frames"]) <= m2.REPLAY_MAX_FRAMES
        for mode in ("tactique", "tv", "but"):
            MV.set_camera_mode(mode)
            MV._update_camera(time.monotonic() + 0.016)
        MV._adapt_quality(10.0)
        assert MM.replay_history_size() <= m2.REPLAY_MAX_FRAMES
    load_dt = time.perf_counter() - t0
    assert mesh_frames == 40, mesh_frames
    assert len(MM._last_replay_clip["frames"]) <= m2.REPLAY_MAX_FRAMES
    assert load_dt < 15.0, round(load_dt, 2)
    MV.close(); q.processEvents()
    print("8) charge multi-matchs : 10 rencontres visuelles, %d maillages, %.2f s, tampon borné" %
          (mesh_frames, load_dt))
finally:
    shutil.rmtree(TMP, ignore_errors=True)

print("RESULT: ALL OK")
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
