"""Ambiance sonore et commentaire live de Futsal Manager 2027.

Aucun asset externe : les sons de salle (supporters, but, sifflet, buzzer,
tirs, arrêts, applaudissements) sont de petits WAV synthétisés localement
dans `data/audio`. En mode hors écran ou avec `FM2027_NO_AUDIO=1`, tout est
silencieux et aucun fichier n'est créé.
"""
from __future__ import annotations

import array
import math
import os
import random
import re
import struct
import time
import wave
from pathlib import Path

SAMPLE_RATE = 44100
AUDIO_VERSION = 5

# Banque sonore du direct : noms de fichiers WAV générés localement et
# catégories d'événements correspondantes. Les clés historiques restent
# compatibles (goal, shot, save, whistle, buzzer, crowd, applause).
SOUND_FOR_CATEGORY = {
    "goal": "goal",
    "shot": "shot",
    "save": "save",
    "yellow_card": "whistle",
    "red": "whistle",
    "kickoff": "whistle",
    "foul": "whistle",
    "ten_metre": "whistle",
    "halftime": "buzzer",
    "fulltime": "buzzer",
    "timeout": "buzzer",
    "substitution": "applause",
    "injury": "ooh",
    "corner": "ooh",
    "pass": "pass",
    "interception": "pass",
    "turnover": "pass",
    "applause": "applause",
}

# Équilibre sonore : gains relatifs au volume maître (0..1). La foule reste
# en fond, les effets sont nets sans dominer, le but porte l'émotion.
SOUND_GAINS = {
    "crowd": 0.38,
    "goal": 0.92,
    "whistle": 0.56,
    "buzzer": 0.54,
    "shot": 0.48,
    "save": 0.54,
    "pass": 0.24,
    "post": 0.44,
    "applause": 0.56,
    "ooh": 0.38,
}
# Voix simultanées autorisées par son (les sons courts se superposent sans se couper).
SOUND_VOICES = {
    "pass": 3, "shot": 2, "save": 2, "whistle": 2, "buzzer": 1,
    "goal": 1, "applause": 2, "ooh": 2, "crowd": 1, "post": 2,
}
# Délai minimal (secondes réelles) entre deux lectures d'un même effet.
SOUND_MIN_INTERVAL = {
    "pass": 0.20, "ooh": 0.65, "applause": 0.85, "shot": 0.06,
    "save": 0.06, "whistle": 0.22, "buzzer": 0.35, "goal": 0.45,
    "post": 0.10,
}
AMBIENCE_GAIN = 0.34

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
        self._extra_voices = {}
        self._ambience = None
        self._last_played = {}
        self._duck_token = 0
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

    # --- Synthèse des WAV (v4 : timbres réalistes + réverbération de salle) ---

    @staticmethod
    def _master(samples, peak=0.94, soft=False, dc_block=True):
        """Normalise sans écrêtage dur (liste mono ou couple (L, R)).

        Un filtre anti-DC (coupe-bas ~25 Hz) évite les dérives sourdes ; en
        stéréo, le même gain est appliqué aux deux canaux pour préserver
        l'image stéréo. En mode `soft`, les crêtes sont arrondies puis
        re-normalisées."""
        def _dc_block(values):
            out = [0.0] * len(values)
            px = 0.0; py = 0.0
            for i, x in enumerate(values):
                y = x - px + 0.996 * py
                px = x; py = y
                out[i] = y
            return out

        def _shape(values, top):
            gain = peak / top
            if soft:
                out = []
                for x in values:
                    v = max(-1.5, min(1.5, x * gain))
                    out.append(v - (v * v * v) / 6.0)
                top2 = max((abs(x) for x in out), default=0.0) or 1e-9
                g2 = peak / top2
                return [max(-1.0, min(1.0, x * g2)) for x in out]
            return [max(-1.0, min(1.0, x * gain)) for x in values]

        if isinstance(samples, tuple):
            left, right = samples
            if dc_block:
                left, right = _dc_block(left), _dc_block(right)
            top = max(max((abs(x) for x in left), default=0.0),
                      max((abs(x) for x in right), default=0.0)) or 1e-9
            return _shape(left, top), _shape(right, top)
        values = _dc_block(samples) if dc_block else samples
        top = max((abs(x) for x in values), default=0.0) or 1e-9
        return _shape(values, top)

    def _write(self, name, samples, force=False):
        self.audio_dir.mkdir(parents=True, exist_ok=True)
        path = self.audio_dir / f"{name}.wav"
        if path.exists() and not force:
            return path
        stereo = isinstance(samples, tuple) and len(samples) == 2
        with wave.open(str(path), "wb") as handle:
            handle.setsampwidth(2)
            handle.setframerate(SAMPLE_RATE)
            if stereo:
                left, right = samples
                count = min(len(left), len(right))
                frames = array.array("h")
                append = frames.append
                for i in range(count):
                    append(max(-32767, min(32767, int(left[i] * 32767))))
                    append(max(-32767, min(32767, int(right[i] * 32767))))
                handle.setnchannels(2)
                handle.writeframes(frames.tobytes())
            else:
                frames = array.array("h", (max(-32767, min(32767, int(value * 32767)))
                                           for value in samples))
                handle.setnchannels(1)
                handle.writeframes(frames.tobytes())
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
    def _room_mono(out, amount=0.14, delays=((0.014, 0.50), (0.029, 0.26), (0.051, 0.13))):
        """Queue de salle mono : premières réflexions amorties, sans boucle."""
        try:
            n = len(out)
            for delay_s, decay in delays:
                d = int(delay_s * SAMPLE_RATE)
                if d <= 0 or d >= n:
                    continue
                gain = amount * decay
                for i in range(n - 1, d - 1, -1):
                    out[i] += out[i - d] * gain
        except Exception:
            pass
        return out

    @staticmethod
    def _room_tail(left, right, amount=0.16,
                   delays=((0.017, 0.50), (0.032, 0.28), (0.059, 0.15)), cross=0.35):
        """Queue de salle stéréo : réflexions croisées douces."""
        try:
            n = min(len(left), len(right))
            for delay_s, decay in delays:
                d = int(delay_s * SAMPLE_RATE)
                if d <= 0 or d >= n:
                    continue
                g_main = amount * decay * (1.0 - cross)
                g_cross = amount * decay * cross
                for i in range(n - 1, d - 1, -1):
                    l_src = left[i - d]
                    r_src = right[i - d]
                    left[i] += l_src * g_main + r_src * g_cross
                    right[i] += r_src * g_main + l_src * g_cross
        except Exception:
            pass

    @staticmethod
    def _add_track(left, right, track, start_sec, gain=1.0, pan=0.0):
        """Ajoute une piste mono dans un mixage stéréo (pan -1..+1)."""
        if not track:
            return
        start = int(start_sec * SAMPLE_RATE)
        if start >= len(left):
            return
        angle = (max(-1.0, min(1.0, pan)) + 1.0) * 0.25 * math.pi
        gl = math.cos(angle) * gain
        gr = math.sin(angle) * gain
        n = min(len(track), len(left) - start)
        for i in range(n):
            value = track[i]
            left[start + i] += value * gl
            right[start + i] += value * gr

    @staticmethod
    def _add_clap(left, right, start_sec, amp, pan, rng, brightness=0.50):
        """Clap de main : paumes (deux micro-impulsions) + résonance de salle."""
        start = int(start_sec * SAMPLE_RATE)
        if start >= len(left):
            return
        dur = 0.050
        n = int(SAMPLE_RATE * dur)
        angle = (max(-1.0, min(1.0, pan)) + 1.0) * 0.25 * math.pi
        gl = math.cos(angle) * amp
        gr = math.sin(angle) * amp
        b = max(0.22, min(0.88, float(brightness)))
        b0 = 0.0
        b1 = 0.0035 + rng.random() * 0.0030
        b2 = 0.0085 + rng.random() * 0.0040
        lp = 0.0; hp = 0.0; body = 0.0
        for k in range(n):
            idx = start + k
            if idx >= len(left):
                break
            t = k / SAMPLE_RATE
            env = 0.0
            if t >= b0:
                env = math.exp(-(t - b0) * 82.0)
            if t >= b1:
                e1 = math.exp(-(t - b1) * 88.0) * 0.58
                if e1 > env:
                    env = e1
            if t >= b2:
                e2 = math.exp(-(t - b2) * 100.0) * 0.32
                if e2 > env:
                    env = e2
            env_body = math.exp(-t * 38.0) * 0.28
            x = rng.random() * 2.0 - 1.0
            lp += b * (x - lp)
            hp += 0.06 * (lp - hp)
            band = lp - hp
            body += 0.055 * (x - body)
            # bruit de peau plus doux + corps plus présent (moins agressif)
            val = band * env * 1.55 + body * env_body * 1.65
            left[idx] += val * gl
            right[idx] += val * gr

    def _crowd_loop(self, duration=8.0, gain=0.40, seed=2027, claps=26):
        """Ambiance de salle bouclable (v5) : grondement doux, murmure de
        foule filtré (bandes médium/voix, sans souffle agressif), respiration
        lente et claps épars. Bouclage propre par fondu croisé à puissance
        constante, raccord exact premier/dernier échantillon."""
        rng = random.Random(seed)
        count = int(SAMPLE_RATE * duration)
        left = [0.0] * count
        right = [0.0] * count
        step = 512
        blocks = max(2, count // step + 2)

        def _walk(lo, hi, speed=0.10):
            vals = []; v = rng.uniform(lo, hi)
            for _ in range(blocks):
                v += rng.uniform(-speed, speed) * (hi - lo)
                v = max(lo, min(hi, v)); vals.append(v)
            return vals

        mod_l = _walk(0.66, 1.0, 0.08)
        mod_r = _walk(0.66, 1.0, 0.08)
        breath = _walk(0.50, 1.0, 0.10)
        for ch, out, mod in ((0, left, mod_l), (1, right, mod_r)):
            low = low2 = mid = voice = air = 0.0
            phase = 0.0 if ch == 0 else 1.7
            for i in range(count):
                noise = rng.random() * 2.0 - 1.0
                # 1) grondement sourd (salle)
                low += 0.006 * (noise - low)
                low2 += 0.018 * (low - low2)
                # 2) voix de foule : bande 300-1500 Hz obtenue par différence
                #    de deux passe-bas (timbre chaud, pas de souffle aigu)
                mid += 0.042 * (noise - mid)
                voice += 0.15 * (noise - voice)
                band = voice - mid
                # 3) léger air pour la présence, très atténué
                air += 0.28 * (noise - air)
                upper = air - voice
                ci = i // step
                frac = (i % step) / step
                m = mod[ci] * (1.0 - frac) + mod[ci + 1] * frac
                b = breath[ci] * (1.0 - frac) + breath[ci + 1] * frac
                # respiration lente non périodique + léger balancement
                slow = (0.86 + 0.10 * math.sin(2.0 * math.pi * (i / count) * 2.0 + phase)
                        + 0.04 * math.sin(2.0 * math.pi * (i / count) * 5.0 + phase * 0.7))
                val = (low2 * 1.85 + low * 0.35
                       + band * (0.78 * m + 0.26 * b)
                       + mid * 0.18
                       + upper * 0.16 * m)
                out[i] = val * slow * gain
        for _ in range(max(0, int(claps))):
            tc = rng.uniform(0.15, max(0.20, duration - 0.15))
            self._add_clap(left, right, tc, rng.uniform(0.05, 0.14) * gain * 2.2,
                           rng.uniform(-0.85, 0.85), rng,
                           brightness=rng.uniform(0.32, 0.58))
        # anti-DC AVANT le fondu croisé pour un raccord sans saut
        for arr in (left, right):
            px = 0.0; py = 0.0
            for i in range(count):
                x = arr[i]
                y = x - px + 0.996 * py
                px = x; py = y
                arr[i] = y
        fade = min(int(SAMPLE_RATE * 0.70), count // 4)
        total = count - fade
        for k in range(fade):
            ratio = k / max(1, fade)
            w_out = math.cos(ratio * 0.5 * math.pi)
            w_in = math.sin(ratio * 0.5 * math.pi)
            left[k] = left[k] * w_in + left[total + k] * w_out
            right[k] = right[k] * w_in + right[total + k] * w_out
        loop_l = left[:total]; loop_r = right[:total]
        seam_l = (loop_l[-1] + loop_l[0]) * 0.5
        seam_r = (loop_r[-1] + loop_r[0]) * 0.5
        loop_l[-1] = seam_l; loop_l[0] = seam_l
        loop_r[-1] = seam_r; loop_r[0] = seam_r
        return self._master((loop_l, loop_r), peak=0.80, dc_block=False)

    def _crowd_burst(self, duration=3.4, gain=0.52, seed=2028, claps=140, cheer=True):
        """Explosion de foule (v5) : nappe vocale chaude (formants « ah »),
        grondement, claps denses et retombée organique."""
        rng = random.Random(seed)
        count = int(SAMPLE_RATE * duration)
        left = [0.0] * count
        right = [0.0] * count
        for ch, out in ((0, left), (1, right)):
            low = low2 = f1 = f2 = fmid = air = 0.0
            phase = 0.0 if ch == 0 else 1.3
            for i in range(count):
                pos = i / max(1, count)
                rise = min(1.0, (pos / 0.09) ** 0.65)
                fall = max(0.0, 1.0 - pos) ** 0.72
                wobble = 0.90 + 0.10 * math.sin(2.0 * math.pi * 1.8 * (i / SAMPLE_RATE) + phase)
                swell = rise * fall * wobble
                noise = rng.random() * 2.0 - 1.0
                # grondement
                low += 0.007 * (noise - low)
                low2 += 0.019 * (low - low2)
                # formants de foule : deux bandes chaudes (~450 Hz et ~1100 Hz)
                fmid += 0.036 * (noise - fmid)
                f1 += 0.085 * (noise - f1)
                f2 += 0.20 * (noise - f2)
                vowel = (f1 - fmid) * 0.72 + (f2 - f1) * 0.46
                air += 0.24 * (noise - air)
                upper = air - f2
                if cheer:
                    body = (low2 * 1.85 + low * 0.45
                            + vowel * 1.12 + fmid * 0.18
                            + upper * 0.10)
                else:
                    body = (low2 * 0.75 + low * 0.25
                            + vowel * 0.50 + upper * 0.22)
                out[i] = body * swell * gain
        for _ in range(max(0, int(claps))):
            t = rng.betavariate(1.20, 1.70) * duration * 0.90
            amp = rng.uniform(0.18, 0.52) * gain * 1.9
            self._add_clap(left, right, t, amp, rng.uniform(-0.9, 0.9), rng,
                           brightness=rng.uniform(0.30, 0.62))
        fade = min(int(SAMPLE_RATE * 0.25), count // 5)
        for k in range(fade):
            ratio = k / max(1, fade)
            left[k] *= ratio; right[k] *= ratio
            left[count - 1 - k] *= ratio; right[count - 1 - k] *= ratio
        return left, right

    @staticmethod
    def _referee_whistle(duration=0.84, gain=0.52):
        """Sifflet d'arbitre (v5) : sifflet à pois moins strident (base ~2,4 kHz),
        trille organique du pois, souffle discret, attaque nette et queue de salle."""
        rng = random.Random(421)
        count = int(SAMPLE_RATE * duration)
        out = [0.0] * count
        ph1 = rng.random(); ph2 = rng.random(); ph3 = rng.random()
        lp_noise = 0.0; bp_noise = 0.0; smooth = 0.0
        for i in range(count):
            t = i / SAMPLE_RATE
            pos = i / max(1, count)
            if pos < 0.016:
                env = (pos / 0.016) ** 0.75
            elif pos > 0.80:
                env = max(0.0, (1.0 - pos) / 0.20) ** 1.25
            else:
                env = 0.94 + 0.06 * math.sin(2.0 * math.pi * 3.1 * t)
            # pois : trille irrégulier ~31 Hz, sans coupure brutale
            trill = 0.5 + 0.5 * math.sin(
                2.0 * math.pi * 31.0 * t + 0.55 * math.sin(2.0 * math.pi * 4.1 * t))
            pea = 0.78 + 0.22 * trill
            # légère montée d'attaque puis fléchissement de fin
            pitch = 1.0 + 0.018 * math.exp(-t * 48.0) - 0.012 * max(0.0, (pos - 0.78) / 0.22)
            vib = pitch * (1.0 + 0.006 * math.sin(2.0 * math.pi * 5.3 * t)
                           + 0.003 * math.sin(2.0 * math.pi * 12.0 * t))
            f1 = 2380.0 * vib; f2 = f1 * 1.48; f3 = f1 * 2.02
            ph1 = (ph1 + f1 / SAMPLE_RATE) % 1.0
            ph2 = (ph2 + f2 / SAMPLE_RATE) % 1.0
            ph3 = (ph3 + f3 / SAMPLE_RATE) % 1.0
            s1 = (math.sin(2.0 * math.pi * ph1) + 0.16 * math.sin(4.0 * math.pi * ph1)
                  + 0.08 * math.sin(6.0 * math.pi * ph1))
            s2 = math.sin(2.0 * math.pi * ph2) + 0.12 * math.sin(4.0 * math.pi * ph2)
            s3 = math.sin(2.0 * math.pi * ph3)
            noise = rng.random() * 2.0 - 1.0
            lp_noise += 0.26 * (noise - lp_noise)
            bp_noise += 0.07 * (noise - bp_noise)
            breath = lp_noise - bp_noise
            val = (0.50 * s1 * pea + 0.20 * s2 * (0.62 + 0.38 * pea)
                   + 0.07 * s3 * (0.65 + 0.35 * trill)
                   + 0.10 * breath * (0.45 + 0.55 * trill))
            # lissage : enlève le « cri » métallique des harmoniques hautes
            smooth += 0.58 * (val - smooth)
            out[i] = smooth * env * gain
        ArenaSound._room_mono(out, amount=0.13,
                              delays=((0.019, 0.50), (0.041, 0.28), (0.074, 0.14)))
        return ArenaSound._master(out, peak=0.82, soft=True)

    @staticmethod
    def _arena_buzzer(duration=1.35, gain=0.56):
        """Klaxon de salle (v5) : accord grave chaleureux (trompes de salle),
        attaque douce, léger battement, distorsion feutrée et réverbération."""
        rng = random.Random(911)
        count = int(SAMPLE_RATE * duration)
        out = [0.0] * count
        voices = ((98.0, 0.34), (146.83, 0.30), (146.20, 0.12),
                  (196.0, 0.18), (293.66, 0.10))
        phases = [rng.random() for _ in voices]
        lp = 0.0; lp2 = 0.0; breath = 0.0
        for i in range(count):
            t = i / SAMPLE_RATE
            pos = i / max(1, count)
            if pos < 0.035:
                env = (pos / 0.035) ** 0.80
            elif pos > 0.72:
                env = max(0.0, (1.0 - pos) / 0.28) ** 1.25
            else:
                env = 1.0
            bend = 1.0 - 0.018 * max(0.0, (pos - 0.72) / 0.28)
            s = 0.0
            for idx, (f, wg) in enumerate(voices):
                phases[idx] = (phases[idx] + (f * bend) / SAMPLE_RATE) % 1.0
                p = phases[idx]
                # cuivre adouci : fondamentale + 2e/3e harmoniques faibles
                s += wg * (math.sin(2.0 * math.pi * p)
                           + 0.22 * math.sin(4.0 * math.pi * p)
                           + 0.08 * math.sin(6.0 * math.pi * p))
            s *= 0.90 + 0.10 * math.sin(2.0 * math.pi * 5.4 * t)
            noise = rng.random() * 2.0 - 1.0
            breath += 0.04 * (noise - breath)
            lp += 0.085 * (s - lp)
            lp2 += 0.28 * (lp - lp2)
            drive = max(-1.0, min(1.0, (lp * 0.86 + lp2 * 0.34) * 1.05 + breath * 0.10))
            out[i] = (drive - drive * drive * drive * 0.22) * env * gain
        ArenaSound._room_mono(out, amount=0.16,
                              delays=((0.031, 0.48), (0.053, 0.28), (0.091, 0.14)))
        return ArenaSound._master(out, peak=0.82, soft=True)

    @staticmethod
    def _ball_kick(duration=0.24, gain=0.60, seed=77):
        """Frappe de ballon de futsal (v5) : touche sourde, claquement de
        cuir feutré, léger rebond et courte queue de salle."""
        rng = random.Random(seed)
        count = int(SAMPLE_RATE * duration)
        out = [0.0] * count
        phase = 0.0; lp = 0.0; bp = 0.0; hp = 0.0
        for i in range(count):
            t = i / SAMPLE_RATE
            noise = rng.random() * 2.0 - 1.0
            freq = 72.0 + 58.0 * math.exp(-t * 38.0)
            phase = (phase + freq / SAMPLE_RATE) % 1.0
            thump = math.sin(2.0 * math.pi * phase) * math.exp(-t * 26.0)
            bp += 0.34 * (noise - bp)
            lp += 0.085 * (noise - lp)
            hp += 0.035 * (bp - hp)
            snap = (bp - hp) * 1.10 * math.exp(-t * 95.0)
            leather = lp * 0.55 * math.exp(-t * 28.0)
            out[i] = (0.72 * thump + 0.58 * snap + 0.45 * leather) * gain
        ArenaSound._room_mono(out, amount=0.13,
                              delays=((0.015, 0.48), (0.031, 0.24)))
        fade = min(int(0.045 * SAMPLE_RATE), count // 4)
        for k in range(fade):
            out[count - 1 - k] *= k / max(1, fade)
        return ArenaSound._master(out, peak=0.84, soft=True)

    @staticmethod
    def _ball_pass(duration=0.17, gain=0.55, seed=78):
        """Passe : touche légère du pied, cuir effleuré, sans lourdeur."""
        rng = random.Random(seed)
        count = int(SAMPLE_RATE * duration)
        out = [0.0] * count
        phase = 0.0; lp = 0.0; bp = 0.0
        for i in range(count):
            t = i / SAMPLE_RATE
            noise = rng.random() * 2.0 - 1.0
            freq = 96.0 + 38.0 * math.exp(-t * 46.0)
            phase = (phase + freq / SAMPLE_RATE) % 1.0
            tap = math.sin(2.0 * math.pi * phase) * math.exp(-t * 38.0)
            bp += 0.30 * (noise - bp)
            lp += 0.07 * (noise - lp)
            tick = (bp - lp) * 0.90 * math.exp(-t * 120.0) + lp * 0.38 * math.exp(-t * 40.0)
            out[i] = (0.42 * tap + 0.72 * tick) * gain
        ArenaSound._room_mono(out, amount=0.10, delays=((0.013, 0.42),))
        fade = min(int(0.03 * SAMPLE_RATE), count // 4)
        for k in range(fade):
            out[count - 1 - k] *= k / max(1, fade)
        return ArenaSound._master(out, peak=0.65, soft=True)

    @staticmethod
    def _post_rim(duration=0.58, gain=0.58):
        """Poteau / montant : ping métallique modal + petit choc sourd."""
        count = int(SAMPLE_RATE * duration)
        out = [0.0] * count
        partials = ((430.0, 0.42, 0.16), (790.0, 0.34, 0.20),
                    (1325.0, 0.22, 0.26), (2040.0, 0.14, 0.34))
        for i in range(count):
            t = i / SAMPLE_RATE
            val = 0.0
            for f, amp, decay in partials:
                val += math.sin(2.0 * math.pi * f * t) * math.exp(-t * decay * 9.0) * amp
            thud = math.sin(2.0 * math.pi * (84.0 + 30.0 * math.exp(-t * 30.0)) * t) * math.exp(-t * 34.0) * 0.35
            out[i] = (val + thud) * gain
        ArenaSound._room_mono(out, amount=0.12, delays=((0.021, 0.45), (0.044, 0.22)))
        return ArenaSound._master(out, peak=0.82, soft=True)

    @staticmethod
    def _glove_save(duration=0.40, gain=0.58, seed=99):
        """Arrêt du gardien (v5) : claquement de gant feutré, corps du ballon,
        petit « oh » de la salle et queue de salle."""
        rng = random.Random(seed)
        count = int(SAMPLE_RATE * duration)
        out = [0.0] * count
        phase = 0.0; bp = 0.0; hp = 0.0; low = 0.0; mid = 0.0
        for i in range(count):
            t = i / SAMPLE_RATE
            noise = rng.random() * 2.0 - 1.0
            bp += 0.38 * (noise - bp)
            hp += 0.08 * (bp - hp)
            slap = (bp - hp) * 1.12 * math.exp(-t * 72.0)
            freq = 92.0 + 42.0 * math.exp(-t * 32.0)
            phase = (phase + freq / SAMPLE_RATE) % 1.0
            body = math.sin(2.0 * math.pi * phase) * math.exp(-t * 26.0) * 0.55
            low += 0.04 * (noise - low)
            mid += 0.16 * (noise - mid)
            ooh_env = min(1.0, max(0.0, (t - 0.035) / 0.11)) * math.exp(-max(0.0, t - 0.14) * 10.5)
            ooh = (mid - low * 0.72) * ooh_env * 0.30
            out[i] = (slap + body + ooh) * gain
        ArenaSound._room_mono(out, amount=0.14,
                              delays=((0.018, 0.48), (0.037, 0.24)))
        fade = min(int(0.05 * SAMPLE_RATE), count // 4)
        for k in range(fade):
            out[count - 1 - k] *= k / max(1, fade)
        return ArenaSound._master(out, peak=0.82, soft=True)

    @staticmethod
    def _brass_note(freq, duration, gain=0.26):
        """Note de cuivres douce : harmoniques contrôlées + léger chorus."""
        count = int(SAMPLE_RATE * duration)
        out = [0.0] * count
        pa = 0.0; pb = 0.0
        lp = 0.0
        for i in range(count):
            t = i / SAMPLE_RATE
            pos = i / max(1, count)
            if pos < 0.05:
                env = (pos / 0.05) ** 0.7
            elif pos > 0.72:
                env = max(0.0, (1.0 - pos) / 0.28) ** 1.25
            else:
                env = 1.0
            vib = 1.0 + 0.005 * math.sin(2.0 * math.pi * 5.2 * t) * min(1.0, t * 5.0)
            bright = 0.35 + 0.65 * min(1.0, t / 0.07)
            pa = (pa + freq * vib / SAMPLE_RATE) % 1.0
            pb = (pb + freq * 1.0045 * vib / SAMPLE_RATE) % 1.0
            ta = 2.0 * math.pi * pa
            tb = 2.0 * math.pi * pb
            s = (math.sin(ta) * 0.55 + math.sin(tb) * 0.30
                 + math.sin(2.0 * ta) * 0.25 * bright
                 + math.sin(3.0 * ta) * 0.11 * bright
                 + math.sin(0.5 * ta) * 0.32)
            lp += 0.32 * (s - lp)
            out[i] = lp * env * gain
        return out

    @staticmethod
    def _air_horn(duration=1.25, base=116.5, gain=0.32):
        """Corne de supporters : cuivre grave, léger bend d'attaque, souffle."""
        count = int(SAMPLE_RATE * duration)
        out = [0.0] * count
        pa = 0.0; pb = 0.0; lp = 0.0
        for i in range(count):
            t = i / SAMPLE_RATE
            pos = i / max(1, count)
            if pos < 0.03:
                env = (pos / 0.03) ** 0.7
            elif pos > 0.72:
                env = max(0.0, (1.0 - pos) / 0.28) ** 1.1
            else:
                env = 1.0
            bend = 1.0 + 0.030 * math.exp(-t * 8.0) + 0.002 * math.sin(2.0 * math.pi * 4.5 * t)
            pa = (pa + base * bend / SAMPLE_RATE) % 1.0
            pb = (pb + base * 1.5 * bend / SAMPLE_RATE) % 1.0
            ta = 2.0 * math.pi * pa
            tb = 2.0 * math.pi * pb
            s = (math.sin(ta) * 0.62 + math.sin(2.0 * ta) * 0.26
                 + math.sin(3.0 * ta) * 0.13 + math.sin(tb) * 0.30)
            lp += 0.22 * (s - lp)
            out[i] = lp * env * gain
        return out

    @staticmethod
    def _stadium_horn_chord(duration=1.55, base=146.83, gain=0.34):
        """Corne de salle (v5) : accord grave tenu et chaleureux, attaque douce,
        sans mélodie criarde — utilisé sous la clameur du but."""
        rng = random.Random(315)
        count = int(SAMPLE_RATE * duration)
        out = [0.0] * count
        voices = ((base, 0.42), (base * 1.5, 0.34), (base * 2.0, 0.26),
                  (base * 0.749, 0.20), (base * 1.005, 0.12))
        phases = [rng.random() for _ in voices]
        lp = 0.0; lp2 = 0.0
        for i in range(count):
            t = i / SAMPLE_RATE
            pos = i / max(1, count)
            if pos < 0.07:
                env = (pos / 0.07) ** 0.8
            elif pos > 0.66:
                env = max(0.0, (1.0 - pos) / 0.34) ** 1.35
            else:
                env = 1.0
            bend = 1.0 + 0.018 * math.exp(-t * 12.0) + 0.002 * math.sin(2.0 * math.pi * 4.2 * t)
            s = 0.0
            for idx, (f, wg) in enumerate(voices):
                phases[idx] = (phases[idx] + (f * bend) / SAMPLE_RATE) % 1.0
                p = phases[idx]
                s += wg * (math.sin(2.0 * math.pi * p) + 0.18 * math.sin(4.0 * math.pi * p)
                           + 0.06 * math.sin(6.0 * math.pi * p))
            lp += 0.12 * (s - lp)
            lp2 += 0.35 * (lp - lp2)
            out[i] = (lp2 * 0.78 + lp * 0.42) * env * gain
        ArenaSound._room_mono(out, amount=0.12, delays=((0.028, 0.45), (0.057, 0.20)))
        return ArenaSound._master(out, peak=0.82, soft=True)

    @staticmethod
    def _ooh_crowd(duration=1.35, gain=0.44, seed=2032):
        """Réaction collective « oh / ah » de la salle après une occasion,
        un poteau ou une blessure : nappe vocale douce, sans mots."""
        rng = random.Random(seed)
        count = int(SAMPLE_RATE * duration)
        left = [0.0] * count
        right = [0.0] * count
        for ch, out in ((0, left), (1, right)):
            low = fmid = f1 = f2 = air = 0.0
            phase = 0.0 if ch == 0 else 1.5
            for i in range(count):
                t = i / SAMPLE_RATE
                pos = i / max(1, count)
                rise = min(1.0, (pos / 0.12) ** 0.85)
                fall = max(0.0, 1.0 - pos) ** 1.25
                # voyelle qui retombe légèrement (déception/surprise)
                sweep = 1.0 - 0.15 * min(1.0, pos * 1.2)
                noise = rng.random() * 2.0 - 1.0
                low += 0.030 * (noise - low)
                fmid += 0.052 * (noise - fmid)
                c1 = 0.082 * sweep; c2 = 0.19 * sweep
                f1 += c1 * (noise - f1)
                f2 += c2 * (noise - f2)
                vowel = (f1 - fmid) * 0.80 + (f2 - f1) * 0.42
                air += 0.22 * (noise - air)
                out[i] = (low * 0.22 + vowel * 0.95 + (air - f2) * 0.08) * rise * fall * gain
        # légère queue croisée de salle
        ArenaSound._room_tail(left, right, amount=0.12,
                              delays=((0.025, 0.42), (0.050, 0.20)), cross=0.35)
        return ArenaSound._master((left, right), peak=0.72, soft=True)

    @staticmethod
    def _goal_anthem(duration=2.55, gain=0.34):
        """Courte fanfare de but originale (cuivres + basse + tambours)."""
        count = int(SAMPLE_RATE * duration)
        out = [0.0] * count
        melody = ((392.0, 0.14), (523.25, 0.14), (659.25, 0.16), (783.99, 0.22),
                  (1046.5, 0.46), (987.77, 0.14), (1318.5, 0.58))
        t = 0.0
        for freq, dur in melody:
            note = ArenaSound._brass_note(freq, dur * 0.98, gain)
            start = int(t * SAMPLE_RATE)
            for k, v in enumerate(note):
                if start + k < count:
                    out[start + k] += v
            harm = ArenaSound._brass_note(freq * 0.749, dur * 0.98, gain * 0.34)
            for k, v in enumerate(harm):
                if start + k < count:
                    out[start + k] += v
            t += dur
        # accord final tenu (C majeur)
        final_start = min(t, duration - 1.18)
        for ratio, g in ((0.5, 0.18), (0.749, 0.16), (0.999, 0.20)):
            chord = ArenaSound._brass_note(1046.5 * ratio, 1.16, g)
            start = int(final_start * SAMPLE_RATE)
            for k, v in enumerate(chord):
                if start + k < count:
                    out[start + k] += v
        # tambours de salle sur les temps forts
        for beat in (0.0, 0.27, 0.55, 1.26, 1.48, 1.74):
            start = int((0.05 + beat) * SAMPLE_RATE)
            drum_n = int(0.17 * SAMPLE_RATE)
            ph = 0.0
            for k in range(drum_n):
                if start + k >= count:
                    break
                tt = k / SAMPLE_RATE
                f = 46.0 + 66.0 * math.exp(-tt * 22.0)
                ph = (ph + f / SAMPLE_RATE) % 1.0
                out[start + k] += math.sin(2.0 * math.pi * ph) * math.exp(-tt * 17.0) * 0.24
        # queue stéréo par petits échos + salle
        echo = [0.0] * count
        d1 = int(0.135 * SAMPLE_RATE); d2 = int(0.270 * SAMPLE_RATE)
        for i in range(count):
            value = out[i]
            if i >= d1:
                value += echo[i - d1] * 0.18
            if i >= d2:
                value += echo[i - d2] * 0.09
            echo[i] = value
        ArenaSound._room_mono(echo, amount=0.10, delays=((0.021, 0.5), (0.047, 0.25)))
        return ArenaSound._master(echo, peak=0.90)

    @staticmethod
    def _swish(duration=0.18, gain=0.26, seed=55):
        rng = random.Random(seed)
        count = int(SAMPLE_RATE * duration)
        out = [0.0] * count
        bp = 0.0; lp = 0.0
        for i in range(count):
            x = i / max(1, count)
            env = math.sin(math.pi * x) ** 1.4
            noise = rng.random() * 2.0 - 1.0
            bp += 0.55 * (noise - bp)
            lp += 0.12 * (noise - lp)
            out[i] = (noise - bp) * 0.55 * env * gain + (bp - lp) * 0.35 * env * gain
        return out

    def _needs_rebuild(self):
        expected = ("whistle", "buzzer", "shot", "save", "pass", "post",
                    "goal", "crowd", "applause", "ooh")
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
        whistle = self._referee_whistle(0.84, 0.58)
        buzzer = self._arena_buzzer(1.35, 0.60)
        shot = self._ball_kick(0.24, 0.64)
        save = self._glove_save(0.40, 0.62)
        pass_touch = self._ball_pass(0.17, 0.58)
        post = self._post_rim(0.58, 0.64)
        crowd = self._crowd_loop(duration=8.0, gain=0.42, seed=2027, claps=26)
        applause = self._master(self._crowd_burst(duration=3.0, gain=0.62,
                                                  seed=2030, claps=300, cheer=False),
                                peak=0.86, soft=True)
        ooh = self._ooh_crowd(1.35, 0.48, seed=2032)

        # But (v5) : clameur organique de salle + claps + corne grave + filet.
        # Pas de fanfare synthétique criarde : une explosion chaleureuse qui
        # retombe progressivement, avec une vraie image stéréo.
        goal_dur = 6.2
        goal_n = int(SAMPLE_RATE * goal_dur)
        gl = [0.0] * goal_n; gr = [0.0] * goal_n
        roar_l, roar_r = self._crowd_burst(duration=goal_dur - 0.08, gain=0.56,
                                           seed=2028, claps=380, cheer=True)
        for i in range(min(goal_n, len(roar_l))):
            gl[i] += roar_l[i]; gr[i] += roar_r[i]
        horn = self._stadium_horn_chord(1.60, 146.83, 0.32)
        ArenaSound._add_track(gl, gr, horn, 0.05, gain=0.95, pan=-0.18)
        ArenaSound._add_track(gl, gr, horn, 0.08, gain=0.42, pan=0.34)
        ArenaSound._add_track(gl, gr, self._swish(0.20, 0.22, 55), 0.0, gain=0.85, pan=0.12)
        ArenaSound._add_track(gl, gr, self._ball_kick(0.22, 0.42, seed=79), 0.015, gain=0.72, pan=0.04)
        ArenaSound._room_tail(gl, gr, amount=0.10)
        rng_goal = random.Random(2029)
        for _ in range(260):
            t = rng_goal.uniform(0.35, goal_dur - 0.55)
            amp = rng_goal.uniform(0.12, 0.42) * (0.60 if t > 4.2 else 1.0)
            self._add_clap(gl, gr, t, amp, rng_goal.uniform(-0.9, 0.9), rng_goal,
                           brightness=rng_goal.uniform(0.32, 0.64))
        goal = self._master((gl, gr), peak=0.94, soft=True)

        for name, samples in (("whistle", whistle), ("buzzer", buzzer),
                              ("shot", shot), ("save", save), ("pass", pass_touch),
                              ("post", post), ("goal", goal), ("crowd", crowd),
                              ("applause", applause), ("ooh", ooh)):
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

    def _effect(self, name, slot=0):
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
            if slot == 0 and name in self._effects:
                return self._effects[name]
            extras = self._extra_voices.setdefault(name, [])
            if slot > 0 and (slot - 1) < len(extras):
                return extras[slot - 1]
            try:
                from PySide6.QtCore import QUrl
                from PySide6.QtMultimedia import QSoundEffect
                effect = QSoundEffect()
                effect.setSource(QUrl.fromLocalFile(str(path)))
                effect.setVolume(self._voice_volume(name))
                if slot == 0:
                    self._effects[name] = effect
                else:
                    extras.append(effect)
                return effect
            except Exception:
                self._qt = False
        return None

    def _voice_volume(self, name, volume=None):
        base = self._effective_volume(volume)
        return max(0.0, min(1.0, base * float(SOUND_GAINS.get(str(name or ""), 1.0))))

    def _duck_ambience(self):
        """Baisse brièvement l'ambiance sous le son du but puis la rétablit."""
        if self._ambience is None:
            return
        try:
            self._duck_token = int(getattr(self, "_duck_token", 0) or 0) + 1
            token = self._duck_token
            self._ambience.setVolume(self.volume * AMBIENCE_GAIN * 0.42)
            from PySide6.QtCore import QTimer
            def _restore():
                if token != getattr(self, "_duck_token", token) or self._ambience is None:
                    return
                try:
                    self._ambience.setVolume(self.volume * AMBIENCE_GAIN)
                except Exception:
                    pass
            QTimer.singleShot(1500, _restore)
        except Exception:
            pass

    def play(self, name, volume=None):
        if not self.can_play(name):
            return False
        now = time.monotonic()
        min_gap = float(SOUND_MIN_INTERVAL.get(str(name or ""), 0.0) or 0.0)
        if min_gap > 0.0 and (now - float(self._last_played.get(name, -99.0))) < min_gap:
            return False
        effect = self._effect(name, 0)
        if effect is not None:
            try:
                voices = []
                if name in self._effects:
                    voices.append(self._effects[name])
                voices.extend(self._extra_voices.get(name, []))
                target = None
                for voice in voices:
                    try:
                        if not voice.isPlaying():
                            target = voice; break
                    except Exception:
                        pass
                if target is None:
                    max_voices = max(1, int(SOUND_VOICES.get(str(name), 1) or 1))
                    if len(voices) < max_voices:
                        target = self._effect(name, len(voices))
                    else:
                        target = voices[0] if voices else effect
                if target is None:
                    return False
                target.setVolume(self._voice_volume(name, volume))
                target.play()
                self._last_played[name] = now
                if str(name) == "goal":
                    self._duck_ambience()
                return True
            except Exception:
                pass
        try:
            import winsound
            winsound.PlaySound(str(self.audio_dir / f"{name}.wav"),
                               winsound.SND_FILENAME | winsound.SND_ASYNC)
            self._last_played[name] = now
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
                except Exception:
                    pass
        if self._ambience is not None:
            try:
                self._ambience.setVolume(self.volume * AMBIENCE_GAIN)
                if not self._ambience.isPlaying():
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
            for name, effect in list(self._effects.items()):
                try:
                    effect.setVolume(self._voice_volume(name))
                except Exception:
                    pass
            for name, voices in list(self._extra_voices.items()):
                for effect in list(voices):
                    try:
                        effect.setVolume(self._voice_volume(name))
                    except Exception:
                        pass
            if self._ambience is not None:
                try:
                    self._ambience.setVolume(self.volume * AMBIENCE_GAIN)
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
        all_effects = list(self._effects.values())
        for voices in list(self._extra_voices.values()):
            all_effects.extend(list(voices))
        for effect in all_effects:
            try:
                effect.stop()
            except Exception:
                pass
        self._effects.clear()
        self._extra_voices.clear()
        self._ambience = None
