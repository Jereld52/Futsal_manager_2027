# -*- coding: utf-8 -*-
"""Sons du match : supporters, but, catégories et options audio."""
import os
import sys
import tempfile

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["FM2027_NO_AUDIO"] = "1"
sys.path.insert(0, r"C:\FM2027V2")
import app
from immersion import ArenaSound, AUDIO_VERSION

TMP = tempfile.mkdtemp(prefix="fm_audio_opts_")
os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
app.SAVE_DIR = os.path.join(TMP, "saves")
app.DEFAULT_DB_PATH = os.path.join(TMP, "x.db")
app.DB_PATH = os.path.join(TMP, "saves", "p.db")
app.DATA_DIR = TMP
app.BASE_DIR = TMP
app.OPTIONS_FILE = os.path.join(TMP, "game_options.json")
app.active_save_path = lambda: app.DB_PATH
app.set_active_save_path = lambda p: None
app.init_db(fresh_universe=True, selected_division=2,
            identity={"name": "Audio FC", "arena_name": "Halle", "color1": "#2f6fed",
                      "color2": "#14171f", "division": 2})

# 1) Synthèse locale : les sons essentiels sont générés avec une version.
old_no_audio = os.environ.pop("FM2027_NO_AUDIO", None)
old_platform = os.environ.pop("QT_QPA_PLATFORM", None)
try:
    sound = ArenaSound(os.path.join(TMP, "gen"), enabled=True, volume=0.55)
    assert sound.enabled and not sound.silent
    audio_dir = os.path.join(TMP, "gen", "audio")
    names = sorted(os.listdir(audio_dir))
    for needed in ("whistle.wav", "buzzer.wav", "shot.wav", "save.wav",
                   "goal.wav", "crowd.wav", "applause.wav", "version.txt"):
        assert needed in names, (needed, names)
    assert open(os.path.join(audio_dir, "version.txt"), encoding="ascii").read().strip() == str(AUDIO_VERSION)
    assert os.path.getsize(os.path.join(audio_dir, "goal.wav")) > 100_000
    assert os.path.getsize(os.path.join(audio_dir, "crowd.wav")) > 150_000
    assert sound.can_play("goal") and sound.can_play("crowd") and sound.can_play("whistle")
    sound.set_options(crowd_enabled=False)
    assert not sound.can_play("crowd") and not sound.can_play("applause") and sound.can_play("goal")
    sound.set_options(goal_enabled=False)
    assert not sound.can_play("goal") and sound.can_play("whistle")
    sound.set_options(effects_enabled=False)
    assert not sound.can_play("whistle") and not sound.can_play("shot")
    sound.set_options(enabled=False)
    assert not sound.enabled and not sound.can_play("goal")
    sound.set_options(enabled=True, volume=0.8, crowd_enabled=True, goal_enabled=True, effects_enabled=True)
    assert sound.enabled and abs(sound.volume - 0.8) < 1e-6
    assert sound.can_play("goal") and sound.can_play("crowd") and sound.can_play("whistle")
    sound.close()
finally:
    if old_no_audio is not None: os.environ["FM2027_NO_AUDIO"] = old_no_audio
    if old_platform is not None: os.environ["QT_QPA_PLATFORM"] = old_platform
print("1) sons locaux : 7 WAV + version", AUDIO_VERSION, "| catégories activables séparément")

# 2) Options par défaut : les nouveaux réglages audio existent.
defaults = app.load_game_options()
for key in ("sound_enabled", "sound_volume", "sound_crowd", "sound_goal", "sound_effects"):
    assert key in defaults, key
assert defaults["sound_enabled"] and defaults["sound_volume"] == 55
assert defaults["sound_crowd"] and defaults["sound_goal"] and defaults["sound_effects"]
print("2) options par défaut : son actif, volume 55 %, supporters + but + effets")

from PySide6.QtWidgets import QApplication, QTabWidget
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
q = QApplication.instance() or QApplication([])
q.setStyleSheet(app.style_for_theme("Nuit violette"))

# 3) Dialogue Options : onglet AUDIO complet et lisible.
dlg = app.GameOptionsDialog(dict(defaults), None, sound_cb=lambda *a: None)
tabs = dlg.findChild(QTabWidget)
labels = [tabs.tabText(i) for i in range(tabs.count())]
assert "AUDIO" in labels, labels
tabs.setCurrentIndex(labels.index("AUDIO")); q.processEvents()
assert dlg.sound_enabled_box.isChecked()
assert dlg.sound_volume.value() == 55 and dlg.sound_volume_label.text() == "55 %"
assert dlg.sound_crowd_box.isChecked() and dlg.sound_goal_box.isChecked() and dlg.sound_effects_box.isChecked()
dlg.sound_volume.setValue(80); q.processEvents()
assert dlg.sound_volume_label.text() == "80 %"
dlg.sound_crowd_box.setChecked(False); dlg.sound_goal_box.setChecked(False)
vals = dlg.values()
assert vals["sound_volume"] == 80
assert vals["sound_crowd"] is False and vals["sound_goal"] is False and vals["sound_effects"] is True
dlg.sound_enabled_box.setChecked(False); q.processEvents()
assert not dlg.sound_crowd_box.isEnabled() and not dlg.sound_volume.isEnabled()
dlg.sound_enabled_box.setChecked(True); q.processEvents()
assert dlg.sound_crowd_box.isEnabled() and dlg.sound_volume.isEnabled()
dlg.close(); q.processEvents()
print("3) options audio : interrupteur général, volume, supporters, but et effets")

# 4) Application en direct et branchement sur les événements du match.
app.MainWindow.show_game_message = lambda self, *a, **k: True
w = app.MainWindow()
w.setAttribute(Qt.WA_DontShowOnScreen, True)
w.resize(1400, 900); w.show(); q.processEvents()
w.app_stack.setCurrentWidget(w.game_shell); q.processEvents()
assert w.arena_sound.crowd_enabled and w.arena_sound.goal_enabled and w.arena_sound.effects_enabled
w.game_options.update({"sound_enabled": True, "sound_crowd": False, "sound_goal": True,
                       "sound_effects": False, "sound_volume": 70})
w.apply_sound_options()
assert w.arena_sound.crowd_enabled is False
assert w.arena_sound.goal_enabled is True
assert w.arena_sound.effects_enabled is False
assert abs(w.arena_sound.volume - 0.70) < 1e-6
assert w.match_sound_btn.text() in ("SON : ON", "SON : MUET")
calls = []
w.arena_sound.play = lambda name, volume=None: (calls.append(("play", name)), True)[1]
w.arena_sound.start_ambience = lambda: calls.append(("start",))
w.arena_sound.stop_ambience = lambda: calls.append(("stop",))
w.match_state = {"elapsed_seconds": 0, "timeline": [], "finished": False}
w.log_match_event("<b>00:00 - Coup d'envoi</b>", "kickoff")
assert ("start",) in calls and ("play", "whistle") in calls, calls
calls.clear()
w.match_state["elapsed_seconds"] = 120
w.log_match_event("<b>02:00 - BUT !</b> Testeur conclut l'action.", "goal")
assert ("play", "goal") in calls, calls
calls.clear()
w.log_match_event("<b>40:00 - Fin du match</b>", "fulltime")
assert ("stop",) in calls and ("play", "buzzer") in calls, calls
print("4) match : coup d'envoi -> ambiance + sifflet, but -> son de but, fin -> buzzer")

# 5) Le bouton SON du match reste synchronisé avec l'option enregistrée.
w.game_options["sound_enabled"] = False
w.apply_sound_options()
assert "MUET" in w.match_sound_btn.text(), w.match_sound_btn.text()
w.close(); q.processEvents()
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
print("RESULT: ALL OK")
