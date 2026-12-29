# -*- coding: utf-8 -*-
"""Caméras de retransmission et réalisateur simplifié (Phase 3)."""
import math
import time
import numpy as np

from .math3d import look_at, perspective, normalize
from .director import TVDirector

FLASH_MS = 2200


class MatchCamera:
    CAMERAS = ("tactique", "tv", "but")
    EXTRA_CAMERAS = ("panoramique", "ballon", "celebration")
    DIRECTOR_MODE = "realisation"
    REPLAY_MODE = "replay"
    ALL_CAMERAS = CAMERAS + EXTRA_CAMERAS
    TV_CAMERAS = ("tactique", "tv", "but", DIRECTOR_MODE)
    CAMERA_LABELS = {
        "tactique": "TACTIQUE", "tv": "TV", "but": "DERRIÈRE LE BUT",
        "panoramique": "PANORAMIQUE", "ballon": "BALLON", "celebration": "CÉLÉBRATION",
        "realisation": "RÉALISATION TV", "replay": "REPLAY",
    }
    CAMERA_ALIASES = {
        "bord": "tv", "bord de salle": "tv", "bord_de_salle": "tv",
        "tactical": "tactique", "aerial": "tactique", "aerien": "tactique",
        "behind": "but", "derriere": "but", "derrière": "but",
        "panorama": "panoramique", "pan": "panoramique",
        "close": "ballon", "ball": "ballon", "ballon": "ballon",
        "celebrate": "celebration", "célébration": "celebration", "celebration": "celebration",
        "réalisation": "realisation", "realisation tv": "realisation", "tv réalisation": "realisation",
        "auto": "realisation", "director": "realisation", "directeur": "realisation",
        "realisateur": "realisation", "réalisateur": "realisation",
        "realisateur tv": "realisation", "réalisateur tv": "realisation",
        "ralenti": "replay", "replay": "replay",
    }
    CAMERA_TRANSITION_S = 0.85

    def __init__(self):
        self._camera_mode = "tactique"
        self._shot_mode = "tactique"
        self.director = TVDirector()
        self._cam_eye = None
        self._cam_center = None
        self._cam_fov = None
        self._cam_last = time.monotonic()
        self._cam_transition_until = 0.0
        self._cam_transitions = 0
        self._eye = np.array([0.0, -27.0, 24.0], dtype="f4")
        self.aspect = 1.6
        self.vp = np.eye(4, dtype="f4")
        self.view = np.eye(4, dtype="f4")
        self.proj = np.eye(4, dtype="f4")
        # la lumière principale est fixe : matrice d'ombre calculée une seule fois
        self._shadow_vp_cache = self._compute_shadow_light_matrix()

    def normalize_mode(self, mode):
        m = str(mode or "tactique").strip().lower()
        m = self.CAMERA_ALIASES.get(m, m)
        if m in (self.DIRECTOR_MODE, self.REPLAY_MODE) or m in self.ALL_CAMERAS:
            return m
        return "tactique"

    def camera_label(self):
        return self.CAMERA_LABELS.get(self._camera_mode, "TACTIQUE")

    def active_shot(self):
        """Plan réellement utilisé (en mode réalisation, plan du réalisateur)."""
        return self._shot_mode if self._camera_mode == self.DIRECTOR_MODE else self._camera_mode

    def is_director_mode(self):
        return self._camera_mode == self.DIRECTOR_MODE

    def director_report(self, now=None):
        snap = self.director.snapshot(now)
        snap["camera_mode"] = self._camera_mode
        snap["active_shot"] = self.active_shot()
        return snap

    def set_camera_mode(self, mode, now=None):
        mode = self.normalize_mode(mode)
        changed = mode != self._camera_mode
        now = time.monotonic() if now is None else float(now)
        self._camera_mode = mode
        if mode == self.DIRECTOR_MODE:
            if changed:
                self.director.reset(now)
            self._shot_mode = self.director.current_shot()
        else:
            self._shot_mode = mode
        if changed:
            self._cam_transition_until = now + float(self.CAMERA_TRANSITION_S)
            self._cam_transitions += 1
        return self.camera_label(), changed

    def cycle_camera(self, extended=False, now=None):
        seq = self.ALL_CAMERAS if extended else self.CAMERAS
        try:
            idx = seq.index(self._camera_mode)
        except ValueError:
            idx = len(seq) - 1
        return self.set_camera_mode(seq[(idx + 1) % len(seq)], now)

    def cycle_tv_camera(self, now=None):
        """Cycle utilisateur : TACTIQUE → TV → DERRIÈRE LE BUT → RÉALISATION TV."""
        seq = self.TV_CAMERAS
        try:
            idx = seq.index(self._camera_mode)
        except ValueError:
            idx = len(seq) - 1
        return self.set_camera_mode(seq[(idx + 1) % len(seq)], now)

    def camera_is_transitioning(self, now=None):
        now = time.monotonic() if now is None else float(now)
        return now < float(self._cam_transition_until or 0.0)

    def _focus_point(self, frame, now):
        ball = frame.ball
        fx, fy = ball.x, ball.y
        focus = None
        if frame.action_actor_id:
            for p in frame.players:
                if p.ent_id == frame.action_actor_id and p.shown:
                    focus = p
                    break
        if focus is None and frame.possession:
            best = None; best_d = 1e9
            for p in frame.players:
                if p.side == frame.possession and p.shown and not p.gk:
                    d = (p.x - ball.x) ** 2 + (p.y - ball.y) ** 2
                    if d < best_d:
                        best_d = d; best = p
            focus = best
        if focus is None and frame.celebrate:
            for p in frame.players:
                if p.side == frame.celebrate.get("side") and p.shown and p.celebrating:
                    focus = p
                    break
        if focus is not None:
            fx = ball.x * 0.58 + focus.x * 0.42
            fy = ball.y * 0.58 + focus.y * 0.42
        # anticipation du ballon (avance sur la trajectoire, bornée)
        fx += max(-3.8, min(3.8, ball.vx * 0.34))
        fy += max(-1.8, min(1.8, ball.vy * 0.28))
        return fx, fy

    def _targets(self, frame, now, fx, fy):
        tension = max(0.0, min(1.0, (abs(fx) - 8.5) / 10.5))
        for p in frame.players:
            if p.shown and p.action in ("shot", "dive", "duel") and p.action_phase < 0.75:
                tension = min(1.0, tension + 0.28)
                break
        flash = frame.goal_flash
        if flash and now < float(flash.get("until", 0.0) or 0.0):
            tension = 1.0
        sway = math.sin(now * 0.37) * 0.10 + math.sin(now * 0.83 + 1.2) * 0.035
        sway2 = math.cos(now * 0.29 + 0.4) * 0.05
        shake_x = shake_y = 0.0
        if flash:
            age = (FLASH_MS / 1000.0) - (float(flash["until"]) - now)
            if 0.0 <= age < 0.65:
                decay = 1.0 - age / 0.65
                shake_x = math.sin(age * 54.0) * 0.075 * decay
                shake_y = math.cos(age * 47.0) * 0.055 * decay
        mode = self._shot_mode
        if mode == "tv":
            eye = (fx * 0.56 + sway + shake_x, -20.9 - fy * 0.07, 11.9 - 1.0 * tension + sway2 * 0.4)
            center = (fx * 0.50 + shake_x * 0.3, fy * 0.32 + 0.8 + shake_y, 1.35)
            fov = 41.0 - 4.2 * tension
            rates = (5.8, 7.4, 4.7)
        elif mode == "but":
            eye = (-27.8 + fx * 0.06 + shake_x * 0.4, fy * 0.34 + sway + shake_y, 9.6 - 0.9 * tension)
            center = (fx * 0.20 + 0.4 + shake_x, fy * 0.26, 1.3)
            fov = 45.0 - 3.5 * tension
            rates = (4.6, 6.4, 4.0)
        elif mode == "panoramique":
            pan = math.sin(now * 0.085) * 7.5
            eye = (pan, -25.8 - math.cos(now * 0.06) * 1.6, 15.6 + math.sin(now * 0.05) * 0.7)
            center = (pan * 0.72, 0.8, 1.9)
            fov = 50.0
            rates = (2.2, 2.8, 2.2)
        elif mode == "ballon":
            eye = (fx * 0.78 + sway, fy * 0.56 - 9.4, 7.4 - 0.8 * tension + sway2 * 0.3)
            center = (fx * 0.90 + shake_x, fy * 0.72 + 0.2 + shake_y, 1.05)
            fov = 37.5 - 4.0 * tension
            rates = (7.8, 9.0, 5.5)
        elif mode == "replay":
            # caméra de ralenti : suit le ballon avec anticipation et cadre large
            eye = (fx * 0.56 + sway * 0.25, fy * 0.32 - 10.6, 6.2 + sway2 * 0.25)
            center = (fx * 0.84, fy * 0.58 + 0.10, 1.08)
            fov = 40.0
            rates = (2.6, 3.4, 2.8)
        elif mode == "celebration":
            cel = frame.celebrate or {}
            cx, cy = fx, fy
            for p in frame.players:
                if p.celebrating and p.shown and (not cel or p.side == cel.get("side")):
                    cx, cy = p.x, p.y
                    break
            side_sign = -1.0 if cx > 5 else 1.0
            # cadrage un peu plus large : évite de couper les têtes/bras levés
            eye = (cx + side_sign * 5.4, cy - 5.9 + sway * 0.4, 2.85 + 0.2 * sway2)
            center = (cx, cy, 1.02)
            fov = 37.5
            rates = (3.8, 5.0, 3.4)
        else:
            # inclut le mode tactique et le plan par défaut
            eye = (fx * 0.18 + sway + shake_x, -29.0 + fy * 0.07, 25.2 - 1.5 * tension + sway2 * 0.5)
            center = (fx * 0.15 + shake_x * 0.2, fy * 0.18 + 0.6 + shake_y, 2.3)
            fov = 44.0 - 3.5 * tension
            rates = (5.0, 6.8, 4.2)
        return np.asarray(eye, dtype="f4"), np.asarray(center, dtype="f4"), float(fov), rates

    def update(self, frame, now, aspect):
        aspect = max(0.2, float(aspect))
        self.aspect = aspect
        prev_shot = self._shot_mode
        if self._camera_mode == self.DIRECTOR_MODE:
            self._shot_mode = self.director.observe(frame, now)
        else:
            self._shot_mode = self._camera_mode
        hard_cut = (self._camera_mode == self.DIRECTOR_MODE
                    and self._shot_mode != prev_shot)
        fx, fy = self._focus_point(frame, now)
        eye, center, fov, rates = self._targets(frame, now, fx, fy)
        dt = max(0.0005, min(0.08, now - float(self._cam_last or now)))
        self._cam_last = now
        if hard_cut or self._cam_eye is None or self._cam_center is None or self._cam_fov is None:
            self._cam_eye = eye.copy()
            self._cam_center = center.copy()
            self._cam_fov = fov
        else:
            ke = 1.0 - math.exp(-rates[0] * dt)
            kc = 1.0 - math.exp(-rates[1] * dt)
            kf = 1.0 - math.exp(-rates[2] * dt)
            self._cam_eye = self._cam_eye + (eye - self._cam_eye) * ke
            self._cam_center = self._cam_center + (center - self._cam_center) * kc
            self._cam_fov = float(self._cam_fov) + (fov - float(self._cam_fov)) * kf
        self._eye = np.asarray(self._cam_eye, dtype="f4")
        self.view = look_at(self._eye, self._cam_center, (0.0, 0.0, 1.0))
        self.proj = perspective(self._cam_fov, aspect, 0.4, 160.0)
        self.vp = self.proj @ self.view
        return self.vp

    def project(self, x, y, z, width, height):
        try:
            p = self.vp @ np.array([float(x), float(y), float(z), 1.0], dtype="f4")
            w = float(p[3])
            if abs(w) < 1e-6:
                return None
            nx, ny, nz = float(p[0]) / w, float(p[1]) / w, float(p[2]) / w
            if nz < -1.0 or nz > 1.0:
                return None
            sx = (nx * 0.5 + 0.5) * float(width)
            sy = (0.5 - ny * 0.5) * float(height)
            if sx < -80 or sy < -80 or sx > float(width) + 80 or sy > float(height) + 80:
                return None
            return sx, sy
        except Exception:
            return None

    def _compute_shadow_light_matrix(self):
        light_dir = normalize(np.array([0.32, -0.42, 0.85], dtype="f4"))
        eye = light_dir * 38.0
        view = look_at(eye, np.array([0.0, 0.0, 1.0], dtype="f4"), (0.0, 0.0, 1.0))
        proj = _ortho(-24.0, 24.0, -15.0, 15.0, 1.0, 80.0)
        return (proj @ view).astype("f4")

    def shadow_light_matrix(self):
        """Matrice vue/projection orthographique de la lumière principale (en cache)."""
        return self._shadow_vp_cache


def _ortho(left, right, bottom, top, near, far):
    from .math3d import ortho
    return ortho(left, right, bottom, top, near, far)
