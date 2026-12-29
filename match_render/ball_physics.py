# -*- coding: utf-8 -*-
"""Physique visuelle du ballon (Phase 4).

Couche strictement visuelle et prédictive : elle lit le `BallFrame` immuable
et produit une position/rotation/écrasement/traînée plus vivants (gravité de
rebond, restitution amortie, léger retard prédictif, effet de courbe, traînée
de vitesse) sans jamais toucher au modèle de match. Les écarts au ballon
simulé sont bornés (< ~0,4 m) et un saut téléporte proprement l'état.
"""
import math
from collections import deque

GRAVITY = 9.81
RESTITUTION = 0.52
RADIUS = 0.112
MAX_LEAD_OFFSET = 0.26
MAX_LEAD_TIME = 0.048
MAX_CURVE = 0.10
TELEPORT_DIST = 4.0
SNAP_DT = 0.20


def ballistic_height(v0, t, g=GRAVITY):
    """Hauteur d'un projectile vertical à l'instant t (sans plancher)."""
    return float(v0) * float(t) - 0.5 * float(g) * float(t) * float(t)


def bounce_apex(v_impact, restitution=RESTITUTION, g=GRAVITY):
    """Hauteur maximale du rebond après un impact vertical."""
    v = abs(float(v_impact)) * float(restitution)
    return (v * v) / (2.0 * max(0.1, float(g)))


def integrate_bounce(height, vz, dt, g=GRAVITY):
    """Intègre un rebond visuel : renvoie (hauteur, vitesse, impact)."""
    dt = max(0.0, min(0.05, float(dt)))
    vz = float(vz) - float(g) * dt
    h = float(height) + vz * dt
    impact = 0.0
    if h <= 0.0:
        if vz < -0.25:
            impact = -vz
        h = 0.0
        vz = 0.0
    return h, vz, impact


class BallVisual:
    __slots__ = ("x", "y", "z", "vx", "vy", "speed", "spin_axis", "spin_angle",
                 "squash", "bounces", "trail", "offset_x", "offset_y", "bounce_h",
                 "pull_x", "pull_y")

    def __init__(self):
        self.x = self.y = self.z = 0.0
        self.vx = self.vy = self.speed = 0.0
        self.spin_axis = (0.0, 1.0, 0.0)
        self.spin_angle = 0.0
        self.squash = 0.0
        self.bounces = 0
        self.trail = []
        self.offset_x = self.offset_y = 0.0
        self.bounce_h = 0.0
        self.pull_x = self.pull_y = 0.0


class BallPhysics:
    """Simulateur visuel du ballon, sans état de match."""

    def __init__(self):
        self.state = BallVisual()
        self.reset()

    def reset(self):
        self._last_now = None
        self._last_src = None
        self._last_src_z = None
        self._last_vx = 0.0
        self._last_vy = 0.0
        self._svx = 0.0
        self._svy = 0.0
        self._offset_x = 0.0
        self._offset_y = 0.0
        self._bounce_h = 0.0
        self._bounce_vz = 0.0
        self._bounce_time = 0.0
        self._bounce_cooldown = 0.0
        self._squash_t = 1.0
        self._trail = deque(maxlen=14)
        self._spin_angle = 0.0
        self._spin_axis = (0.0, 1.0, 0.0)
        self._bounces = 0
        self._last_kick_lock = False
        self._pull_x = 0.0
        self._pull_y = 0.0

    def update(self, frame):
        b = frame.ball
        now = float(frame.now)
        floor_z = RADIUS
        src_x, src_y = float(b.x), float(b.y)
        src_z = max(floor_z, float(b.z))
        dt = 0.0 if self._last_now is None else max(0.0, min(0.05, now - self._last_now))
        vx_src, vy_src = float(b.vx), float(b.vy)
        speed_src = math.hypot(vx_src, vy_src)
        # synchronisation contact pied-ballon : pendant l'armement d'une passe/
        # frappe ou un contrôle, le ballon est ramené visuellement au pied
        # (dans une limite bornée) ; au moment de la frappe, écrasement + poussière.
        kick_lock = False
        kick_pulse = False
        anchor_dx = 0.0
        anchor_dy = 0.0
        anchor_strength = 0.0
        carrier_tight = 0.0
        try:
            poss = getattr(frame, "possession", None)
            best_carrier = None
            best_cd = 1e9
            for pl in (getattr(frame, "players", ()) or ()):
                if not getattr(pl, "shown", True):
                    continue
                act = str(getattr(pl, "action", "") or "")
                px_ = float(getattr(pl, "x", 0.0) or 0.0)
                py_ = float(getattr(pl, "y", 0.0) or 0.0)
                distp = math.hypot(px_ - src_x, py_ - src_y)
                fac_ = float(getattr(pl, "facing", 0.0) or 0.0)
                if act in ("pass", "shot", "receive", "duel", "duel_opp"):
                    ph = float(getattr(pl, "action_phase", 0.0) or 0.0)
                    if distp < 2.4:
                        if act in ("pass", "shot"):
                            if ph < 0.42:
                                kick_lock = True
                                if ph < 0.40:
                                    anchor_dx = px_ + math.cos(fac_) * 0.30 - src_x
                                    anchor_dy = py_ + math.sin(fac_) * 0.30 - src_y
                                    anchor_strength = 1.0 if distp < 1.6 else 0.55
                            else:
                                if self._last_kick_lock:
                                    kick_pulse = True
                                if ph < 0.62 and distp < 1.6:
                                    anchor_dx = px_ + math.cos(fac_) * 0.34 - src_x
                                    anchor_dy = py_ + math.sin(fac_) * 0.34 - src_y
                                    anchor_strength = max(anchor_strength, 0.30)
                        elif ph < 0.72:
                            kick_lock = True
                            if ph < 0.65 and anchor_strength < 0.85:
                                anchor_dx = px_ + math.cos(fac_) * 0.26 - src_x
                                anchor_dy = py_ + math.sin(fac_) * 0.26 - src_y
                                anchor_strength = 0.78
                if poss in ("h", "a") and getattr(pl, "side", None) == poss:
                    if distp < best_cd:
                        best_cd = distp
                        best_carrier = pl
            if (poss in ("h", "a") and best_carrier is not None and best_cd < 1.45
                    and not getattr(best_carrier, "gk", False)):
                carrier_tight = 0.22 if best_cd < 0.85 else 0.50
                if anchor_strength <= 0.0:
                    fac_ = float(getattr(best_carrier, "facing", 0.0) or 0.0)
                    anchor_dx = float(best_carrier.x) + math.cos(fac_) * 0.27 - src_x
                    anchor_dy = float(best_carrier.y) + math.sin(fac_) * 0.27 - src_y
                    anchor_strength = 0.40
        except Exception:
            pass
        if kick_pulse:
            self._squash_t = 0.18
        self._last_kick_lock = kick_lock
        if anchor_strength > 0.0:
            plen = math.hypot(anchor_dx, anchor_dy)
            if plen > 0.65:
                sc_ = 0.65 / plen
                anchor_dx *= sc_
                anchor_dy *= sc_
        else:
            anchor_dx = anchor_dy = 0.0
        teleport = False
        if self._last_src is not None:
            jump = math.hypot(src_x - self._last_src[0], src_y - self._last_src[1])
            if jump > TELEPORT_DIST or (now - self._last_now) > SNAP_DT or dt <= 0.0:
                teleport = True
        if self._last_now is None:
            teleport = True

        if teleport:
            self._svx, self._svy = vx_src, vy_src
            self._offset_x = self._offset_y = 0.0
            self._pull_x = self._pull_y = 0.0
            self._bounce_h = 0.0
            self._bounce_vz = 0.0
            self._bounce_time = 0.0
            self._squash_t = 1.0
            self._trail.clear()
            self._last_src_z = src_z
            self._last_vx, self._last_vy = vx_src, vy_src
        else:
            # détection d'impact : le ballon simulé redescend au sol rapidement
            if self._last_src_z is not None and dt > 1e-4:
                vz_src = (src_z - self._last_src_z) / dt
                if (src_z <= floor_z + 0.025 and self._last_src_z > floor_z + 0.015
                        and vz_src < -1.25 and self._bounce_cooldown <= 0.0):
                    impact = min(6.0, -vz_src)
                    self._bounce_vz = impact * RESTITUTION
                    self._bounce_vz = min(2.9, self._bounce_vz)
                    self._bounce_h = 0.0
                    self._bounce_time = 0.0
                    self._squash_t = 0.0
                    self._bounce_cooldown = 0.10
                    self._bounces += 1
            # rebond balistique visuel
            if self._bounce_vz > 0.0 or self._bounce_h > 0.0:
                if dt > 0.0:
                    self._bounce_time += dt
                    h, vz, _ = integrate_bounce(self._bounce_h, self._bounce_vz, dt)
                    self._bounce_h, self._bounce_vz = h, vz
            # si le ballon simulé remonte, le rebond visuel s'efface vite
            if src_z > floor_z + 0.07:
                fade = max(0.0, 1.0 - dt * 9.0)
                self._bounce_h *= fade
                if self._bounce_h < 0.004:
                    self._bounce_h = 0.0
                    self._bounce_vz = 0.0
            # vitesse lissée pour l'avance prédictive
            k = max(0.0, min(1.0, dt * 14.0))
            self._svx += (vx_src - self._svx) * k
            self._svy += (vy_src - self._svy) * k
            # avance : d'autant plus faible que le ballon va vite (bornée)
            s_speed = math.hypot(self._svx, self._svy)
            blend = max(0.0, min(1.0, (s_speed - 1.5) / 6.5))
            lead = min(MAX_LEAD_TIME, MAX_LEAD_OFFSET / max(s_speed, 0.001)) * (blend * blend * (3 - 2 * blend))
            target_ox = max(-MAX_LEAD_OFFSET, min(MAX_LEAD_OFFSET, self._svx * lead))
            target_oy = max(-MAX_LEAD_OFFSET, min(MAX_LEAD_OFFSET, self._svy * lead))
            if kick_lock:
                target_ox *= 0.10
                target_oy *= 0.10
            elif carrier_tight > 0.0:
                target_ox *= carrier_tight
                target_oy *= carrier_tight
            # léger effet de courbe (force de Magnus) lié au changement de direction
            if dt > 1e-4 and s_speed > 3.0:
                ax = (vx_src - self._last_vx) / dt
                ay = (vy_src - self._last_vy) / dt
                cross = (self._svx * ay - self._svy * ax) / max(1.0, s_speed)
                curve = max(-MAX_CURVE, min(MAX_CURVE, cross * 0.012))
                nx, ny = -self._svy / max(s_speed, 1e-3), self._svx / max(s_speed, 1e-3)
                target_ox = max(-MAX_LEAD_OFFSET, min(MAX_LEAD_OFFSET, target_ox + nx * curve))
                target_oy = max(-MAX_LEAD_OFFSET, min(MAX_LEAD_OFFSET, target_oy + ny * curve))
            kf = max(0.0, min(1.0, dt * (34.0 if kick_lock else 18.0)))
            self._offset_x += (target_ox - self._offset_x) * kf
            self._offset_y += (target_oy - self._offset_y) * kf
            self._last_vx, self._last_vy = vx_src, vy_src
            self._last_src_z = src_z
            if self._bounce_cooldown > 0.0:
                self._bounce_cooldown = max(0.0, self._bounce_cooldown - dt)
        if not teleport:
            kpull = 1.0 - math.exp(-(18.0 if anchor_strength > 0.0 else 26.0) * dt) if dt > 0.0 else 0.0
            self._pull_x += (anchor_dx * anchor_strength - self._pull_x) * kpull
            self._pull_y += (anchor_dy * anchor_strength - self._pull_y) * kpull

        if self._squash_t < 1.0:
            self._squash_t = min(1.0, self._squash_t + dt / 0.14)
        self._last_now = now
        self._last_src = (src_x, src_y)

        # rotation de roulement d'après le déplacement horizontal
        dx_total = 0.0
        dy_total = 0.0
        if self.state.trail:
            lx, ly, _lz = self.state.trail[-1]
            dx_total = src_x - lx
            dy_total = src_y - ly
        # position visuelle = source + avance bornée + attraction pied/porteur + rebond
        px = src_x + self._offset_x + self._pull_x
        py = src_y + self._offset_y + self._pull_y
        pz = src_z + self._bounce_h
        dist_xy = math.hypot(dx_total, dy_total)
        if 0.002 < dist_xy < 3.0 and dt > 1e-4:
            axis = (-dy_total / dist_xy, dx_total / dist_xy, 0.0)
            angle = dist_xy / max(0.02, RADIUS)
            self._spin_angle = (self._spin_angle + angle) % (2.0 * math.pi)
            self._spin_axis = axis

        trail = list(self._trail)
        if not trail or math.hypot(px - trail[-1][0], py - trail[-1][1]) > 0.05 or abs(pz - trail[-1][2]) > 0.03:
            self._trail.append((px, py, pz))
            trail = list(self._trail)
        st = self.state
        st.x, st.y, st.z = px, py, pz
        st.vx, st.vy = self._svx, self._svy
        st.speed = math.hypot(self._svx, self._svy)
        st.spin_axis = self._spin_axis
        st.spin_angle = self._spin_angle
        sq = math.sin(math.pi * self._squash_t) if self._squash_t < 1.0 else 0.0
        st.squash = max(0.0, min(1.0, sq))
        st.bounces = self._bounces
        st.trail = trail
        st.offset_x = self._offset_x
        st.offset_y = self._offset_y
        st.bounce_h = self._bounce_h
        st.pull_x = self._pull_x
        st.pull_y = self._pull_y
        return st

    def deviation_from_source(self, frame):
        st = self.state
        return math.sqrt((st.x - frame.ball.x) ** 2 + (st.y - frame.ball.y) ** 2
                         + (st.z - max(RADIUS, frame.ball.z)) ** 2)
