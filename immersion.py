"""Ambiance sonore et commentaire live de Futsal Manager 2027.

Aucun asset externe : les sons de salle (supporters, but, sifflet, buzzer,
tirs, arrêts, applaudissements) sont de petits WAV synthétisés localement
dans `data/audio`. En mode hors écran ou avec `FM2027_NO_AUDIO=1`, tout est
silencieux et aucun fichier n'est créé.
"""
from __future__ import annotations

import math
import os
import random
import re
import struct
import wave
from pathlib import Path

SAMPLE_RATE = 22050
AUDIO_VERSION = 2

SOUND_FOR_CATEGORY = {
    "goal": "goal",
    "shot": "shot",
    "save": "save",
    "yellow_card": "whistle",
    "red": "whistle",
    "kickoff": "whistle",
    "halftime": "buzzer",
    "fulltime": "buzzer",
    "timeout": "buzzer",
    "substitution": "crowd",
    "injury": "crowd",
    "corner": "crowd",
    "applause": "applause",
}

COMMENTARY_PREFIX = {
    "goal": "La salle explose !",
    "shot": "Ça chauffe devant le but.",
    "save": "Quel arrêt !",
    "yellow_card": "Le carton tombe.",
    "red": "Le match bascule.",
    "kickoff": "Coup d'envoi.",
    "halftime": "C'est la pause.",
    "fulltime": "Coup de sifflet final.",
    "timeout": "Temps mort.",
    "substitution": "Changement sur le banc.",
    "injury": "Inquiétude sur le terrain.",
    "corner": "Corner à suivre.",
    "interception": "Récupération.",
    "pass": "Le ballon circule.",
    "turnover": "Ballon rendu.",
    "coach": "Sur le banc.",
    "ten_metre": "Coup franc à 10 mètres.",
    "instruction": "Consigne du coach.",
    "lineup": "Composition.",
}


def _clean_event(text):
    text = re.sub(r"<br\s*/?>", " ", str(text or ""), flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"^\s*\d{1,2}:\d{2}\s*[—–-]\s*", "", text)
    return re.sub(r"\s+", " ", text).strip()


def commentary_line(category, text):
    """Ligne de commentaire courte et vivante à partir d'un événement."""
    clean = _clean_event(text)
    if not clean:
        return ""
    prefix = COMMENTARY_PREFIX.get(str(category or "").lower(), "")
    if not prefix:
        return clean
    if clean.lower().startswith(prefix.lower()[:12]):
        return clean
    return f"{prefix} {clean}"


class ArenaSound:
    """Sons de salle synthétisés, sans dépendance à des fichiers externes.

    Options :
    - `enabled` : interrupteur général (bouton SON du match ou Options) ;
    - `crowd_enabled` : ambiance des supporters / applaudissements ;
    - `goal_enabled` : son de but ;
    - `effects_enabled` : sifflet, buzzer, tirs, arrêts ;
    - `volume` : volume général 0.0 à 1.0.
    """

    def __init__(self, data_dir, enabled=True, volume=0.55,
                 crowd_enabled=True, goal_enabled=True, effects_enabled=True):
        self.audio_dir = Path(data_dir) / "audio"
        self.volume = max(0.0, min(1.0, float(volume or 0.0)))
        self.silent = (os.environ.get("QT_QPA_PLATFORM", "") == "offscreen"
                       or os.environ.get("FM2027_NO_AUDIO", "") == "1")
        self.master_enabled = bool(enabled)
        self.enabled = self.master_enabled and not self.silent
        self.crowd_enabled = bool(crowd_enabled)
        self.goal_enabled = bool(goal_enabled)
        self.effects_enabled = bool(effects_enabled)
        self._effects = {}
        self._ambience = None
        self._qt = False
        try:
            from PySide6.QtMultimedia import QSoundEffect  # noqa: F401
            self._qt = True
        except Exception:
            self._qt = False
        if self.enabled:
            try:
                self._ensure_assets()
            except Exception:
                self.enabled = False

    # --- Synthèse des WAV -----------------------------------------------------
    def _write(self, name, samples, force=False):
        self.audio_dir.mkdir(parents=True, exist_ok=True)
        path = self.audio_dir / f"{name}.wav"
        if path.exists() and not force:
            return path
        with wave.open(str(path), "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(SAMPLE_RATE)
            handle.writeframes(b"".join(
                struct.pack("<h", max(-32767, min(32767, int(value * 32767))))
                for value in samples))
        return path

    @staticmethod
    def _envelope(index, total, attack=0.02, release=0.25):
        if total <= 0:
            return 0.0
        pos = index / total
        if pos < attack:
            return pos / max(1e-6, attack)
        if pos > 1.0 - release:
            return max(0.0, (1.0 - pos) / max(1e-6, release))
        return 1.0

    @staticmethod
    def _mix(*tracks):
        length = max((len(track) for track in tracks), default=0)
        out = [0.0] * length
        for track in tracks:
            for index, value in enumerate(track):
                out[index] += value
        return [max(-1.0, min(1.0, value)) for value in out]

    def _tone(self, freq, duration, gain=0.5, wobble=0.0, noise=0.0,
              harmonics=0.0, attack=0.012, release=0.35):
        import random as _random
        rng = _random.Random(int(freq) + int(duration * 1000))
        count = int(SAMPLE_RATE * duration)
        data = []
        for i in range(count):
            t = i / SAMPLE_RATE
            value = math.sin(2 * math.pi * freq * t)
            if harmonics:
                value += harmonics * math.sin(2 * math.pi * freq * 2 * t)
                value += harmonics * 0.5 * math.sin(2 * math.pi * freq * 3 * t)
            if wobble:
                value = 0.7 * value + 0.3 * math.sin(
                    2 * math.pi * (freq + wobble * math.sin(2 * math.pi * 7 * t)) * t)
            value *= gain * self._envelope(i, count, attack, release)
            if noise:
                value += (rng.random() * 2 - 1) * noise * self._envelope(i, count, 0.01, 0.5)
            data.append(value)
        return data

    def _horn(self, duration=0.55, base=196.0, gain=0.30):
        count = int(SAMPLE_RATE * duration)
        out = []
        for i in range(count):
            t = i / SAMPLE_RATE
            value = (0.55 * math.sin(2 * math.pi * base * t)
                     + 0.24 * math.sin(2 * math.pi * base * 1.5 * t)
                     + 0.14 * math.sin(2 * math.pi * base * 2.0 * t))
            out.append(value * gain * self._envelope(i, count, 0.015, 0.32))
        return out

    @staticmethod
    def _crowd(duration, gain, burst=False, seed=2027, claps=0):
        rng = random.Random(seed)
        count = int(SAMPLE_RATE * duration)
        data = []
        smoothed = 0.0
        smoothed2 = 0.0
        schedules = sorted(rng.uniform(0.02, max(0.05, duration - 0.18))
                           for _ in range(max(0, int(claps))))
        schedule_i = 0
        clap_level = 0.0
        for i in range(count):
            t = i / SAMPLE_RATE
            noise = rng.random() * 2 - 1
            smoothed = 0.94 * smoothed + 0.06 * noise
            smoothed2 = 0.80 * smoothed2 + 0.20 * smoothed
            pos = i / max(1, count)
            if burst:
                # Montée rapide puis longue retombée : "la salle explose".
                swell = math.sin(math.pi * min(1.0, pos * 1.18))
                env = (0.48 + 0.52 * swell) * max(0.0, 1.0 - pos) ** 0.45
            else:
                # Murmure de salle qui boucle proprement (2 cycles + respiration).
                env = 0.72 + 0.18 * math.sin(2 * math.pi * pos) + 0.10 * math.sin(
                    2 * math.pi * 2 * pos + 0.6)
            while schedule_i < len(schedules) and t >= schedules[schedule_i]:
                clap_level = max(clap_level, rng.uniform(0.45, 0.95))
                schedule_i += 1
            value = (smoothed * 1.65 + smoothed2 * 0.75 + noise * 0.10) * gain * env
            if clap_level > 0.001:
                value += (rng.random() * 2 - 1) * clap_level * gain * 0.55
                clap_level *= 0.9975
            data.append(max(-1.0, min(1.0, value)))
        if not burst and count > SAMPLE_RATE * 0.5:
            # Fondu croisé début/fin pour éviter un clic à chaque boucle.
            fade = int(SAMPLE_RATE * 0.25)
            for k in range(fade):
                ratio = k / max(1, fade)
                data[count - fade + k] = data[count - fade + k] * (1.0 - ratio) + data[k] * ratio
        elif burst and count > SAMPLE_RATE * 0.12:
            fade = int(SAMPLE_RATE * 0.04)
            for k in range(fade):
                data[k] *= k / max(1, fade)
                data[count - 1 - k] *= k / max(1, fade)
        return data

    def _needs_rebuild(self):
        expected = ("whistle", "buzzer", "shot", "save", "goal", "crowd", "applause")
        try:
            marker = self.audio_dir / "version.txt"
            if not marker.exists():
                return True
            if marker.read_text(encoding="ascii").strip() != str(AUDIO_VERSION):
                return True
            return any(not (self.audio_dir / f"{name}.wav").exists() for name in expected)
        except Exception:
            return True

    def _ensure_assets(self):
        self.audio_dir.mkdir(parents=True, exist_ok=True)
        if not self._needs_rebuild():
            return
        whistle = self._mix(
            self._tone(2050, 0.55, 0.38, wobble=90, noise=0.04),
            self._tone(2380, 0.55, 0.16, wobble=130, noise=0.02),
        )
        buzzer = self._tone(155, 0.8, 0.40, wobble=3, noise=0.02, harmonics=0.18)
        shot = self._mix(
            self._tone(82, 0.18, 0.42, noise=0.45),
            self._tone(190, 0.07, 0.20, noise=0.30),
        )
        save = self._mix(
            self._tone(150, 0.20, 0.38, noise=0.35),
            self._tone(520, 0.06, 0.16, noise=0.20),
        )
        crowd = self._crowd(duration=6.0, gain=0.30, burst=False, seed=2027, claps=22)
        applause = self._crowd(duration=1.7, gain=0.42, burst=True, seed=2030, claps=48)
        goal = self._mix(
            self._crowd(duration=2.8, gain=0.60, burst=True, seed=2028, claps=72),
            self._horn(duration=0.62, base=196.0, gain=0.30),
            self._crowd(duration=1.9, gain=0.34, burst=True, seed=2029, claps=55),
        )
        for name, samples in (("whistle", whistle), ("buzzer", buzzer),
                              ("shot", shot), ("save", save),
                              ("goal", goal), ("crowd", crowd),
                              ("applause", applause)):
            self._write(name, samples, force=True)
        try:
            (self.audio_dir / "version.txt").write_text(str(AUDIO_VERSION), encoding="ascii")
        except Exception:
            pass

    # --- Options et lecture ---------------------------------------------------
    def can_play(self, name):
        """Vrai si le son est autorisé par les options et le mode silencieux."""
        if not self.enabled:
            return False
        key = str(name or "")
        if key == "goal":
            return bool(self.goal_enabled)
        if key in ("crowd", "applause"):
            return bool(self.crowd_enabled)
        return bool(self.effects_enabled)

    def _effective_volume(self, volume=None):
        if volume is None:
            return self.volume
        return max(0.0, min(1.0, float(volume)))

    def _effect(self, name):
        if not self.enabled:
            return None
        path = self.audio_dir / f"{name}.wav"
        if not path.exists():
            try:
                self._ensure_assets()
            except Exception:
                return None
        if not path.exists():
            return None
        if self._qt:
            if name in self._effects:
                return self._effects[name]
            try:
                from PySide6.QtCore import QUrl
                from PySide6.QtMultimedia import QSoundEffect
                effect = QSoundEffect()
                effect.setSource(QUrl.fromLocalFile(str(path)))
                effect.setVolume(self.volume)
                self._effects[name] = effect
                return effect
            except Exception:
                self._qt = False
        return None

    def play(self, name, volume=None):
        if not self.can_play(name):
            return False
        effect = self._effect(name)
        if effect is not None:
            try:
                effect.setVolume(self._effective_volume(volume))
                effect.play()
                return True
            except Exception:
                pass
        try:
            import winsound
            winsound.PlaySound(str(self.audio_dir / f"{name}.wav"),
                               winsound.SND_FILENAME | winsound.SND_ASYNC)
            return True
        except Exception:
            return False

    def start_ambience(self):
        if not self.enabled or not self.crowd_enabled:
            return
        if self._ambience is None:
            self._ambience = self._effect("crowd")
            if self._ambience is not None:
                try:
                    from PySide6.QtMultimedia import QSoundEffect
                    self._ambience.setLoopCount(QSoundEffect.Infinite)
                    self._ambience.setVolume(self.volume * 0.45)
                except Exception:
                    pass
        if self._ambience is not None:
            try:
                self._ambience.setVolume(self.volume * 0.45)
                self._ambience.play()
            except Exception:
                pass

    def stop_ambience(self):
        if self._ambience is not None:
            try:
                self._ambience.stop()
            except Exception:
                pass

    def set_options(self, enabled=None, volume=None, crowd_enabled=None,
                    goal_enabled=None, effects_enabled=None):
        if enabled is not None:
            self.master_enabled = bool(enabled)
            self.enabled = self.master_enabled and not getattr(self, "silent", False)
        if volume is not None:
            self.volume = max(0.0, min(1.0, float(volume)))
            for effect in list(self._effects.values()):
                try:
                    effect.setVolume(self.volume)
                except Exception:
                    pass
            if self._ambience is not None:
                try:
                    self._ambience.setVolume(self.volume * 0.45)
                except Exception:
                    pass
        if crowd_enabled is not None:
            self.crowd_enabled = bool(crowd_enabled)
        if goal_enabled is not None:
            self.goal_enabled = bool(goal_enabled)
        if effects_enabled is not None:
            self.effects_enabled = bool(effects_enabled)
        if self.enabled:
            try:
                self._ensure_assets()
            except Exception:
                self.enabled = False
        if not self.enabled or not self.crowd_enabled or self.volume <= 0.0:
            self.stop_ambience()

    def set_enabled(self, enabled):
        self.set_options(enabled=enabled)

    def set_volume(self, volume):
        self.set_options(volume=volume)

    def close(self):
        self.stop_ambience()
        for effect in list(self._effects.values()):
            try:
                effect.stop()
            except Exception:
                pass
        self._effects.clear()
        self._ambience = None
