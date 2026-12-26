# -*- coding: utf-8 -*-
"""match_pitch3d.py — Salle de futsal 3D OpenGL pour le centre de match.

Le moteur et le déroulement du match restent inchangés : ce module ne fait que
lire le modèle de simulation partagé (`Pitch2DWidget`) et le rendre en 3D via
QOpenGLWidget. En cas d'indisponibilité OpenGL (pilote, hors écran, erreur de
shader), la vue bascule automatiquement sur le terrain 2D existant.
"""
import array as _array
import math
import os
import struct
import sys
import time
import random

from PySide6.QtCore import Qt, QTimer, QPointF, QRectF, Signal
from PySide6.QtGui import (QColor, QFont, QFontMetrics, QPainter, QPen, QBrush,
                           QLinearGradient, QRadialGradient, QOpenGLFunctions,
                           QMatrix4x4, QVector3D, QPainterPath, QPolygonF)
from PySide6.QtWidgets import QWidget, QSizePolicy, QStackedLayout, QLabel
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtOpenGL import QOpenGLShaderProgram, QOpenGLShader, QOpenGLBuffer

from match_pitch2d import (Pitch2DWidget, display_team_colors, MARKER_MS, FLASH_MS,
                           ACTION_TEXT)


GL_COLOR_BUFFER_BIT = 0x4000
GL_DEPTH_BUFFER_BIT = 0x0100
GL_DEPTH_TEST = 0x0B71
GL_LEQUAL = 0x0203
GL_BLEND = 0x0BE2
GL_SRC_ALPHA = 0x0302
GL_ONE_MINUS_SRC_ALPHA = 0x0303
GL_FLOAT = 0x1406
GL_TRIANGLES = 0x0004


def _clamp(v, low, high):
    return low if v < low else (high if v > high else v)


def _norm3(x, y, z):
    length = math.sqrt(x * x + y * y + z * z)
    if length < 1e-9:
        return 0.0, 0.0, 1.0
    return x / length, y / length, z / length


class _MeshBuilder:
    """Accumulateur de triangles colorés (position + normale + couleur)."""

    def __init__(self):
        self.v = []
        self.triangles = 0
        self._color_cache = {}

    def _rgba(self, color, alpha=1.0):
        try:
            key = (color.rgba(), alpha) if isinstance(color, QColor) else (color, alpha)
        except Exception:
            key = (str(color), alpha)
        hit = self._color_cache.get(key)
        if hit is not None:
            return hit
        if isinstance(color, QColor):
            c = color
        else:
            c = QColor(color) if QColor(color).isValid() else QColor("#ffffff")
        a = max(0.0, min(1.0, float(alpha)))
        out = (c.redF(), c.greenF(), c.blueF(), a)
        self._color_cache[key] = out
        return out

    def add_tri(self, p0, p1, p2, color, normal=None, alpha=1.0):
        if normal is None:
            ux, uy, uz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
            vx, vy, vz = p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2]
            nx, ny, nz = _norm3(uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
        else:
            nx, ny, nz = normal
        r, g, b, a = self._rgba(color, alpha)
        v = self.v
        for p in (p0, p1, p2):
            v.extend((p[0], p[1], p[2], nx, ny, nz, r, g, b, a))
        self.triangles += 1

    def add_quad(self, p0, p1, p2, p3, color, normal=None, alpha=1.0):
        self.add_tri(p0, p1, p2, color, normal, alpha)
        self.add_tri(p0, p2, p3, color, normal, alpha)

    def add_box(self, cx, cy, cz, sx, sy, sz, color, top_color=None,
                side_color=None, alpha=1.0):
        x0, x1 = cx - sx / 2.0, cx + sx / 2.0
        y0, y1 = cy - sy / 2.0, cy + sy / 2.0
        z0, z1 = cz - sz / 2.0, cz + sz / 2.0
        top = top_color if top_color is not None else color
        side = side_color if side_color is not None else color
        self.add_quad((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), top, (0, 0, 1), alpha)
        self.add_quad((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), side, (0, -1, 0), alpha)
        self.add_quad((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1), side, (0, 1, 0), alpha)
        self.add_quad((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), side, (-1, 0, 0), alpha)
        self.add_quad((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1), side, (1, 0, 0), alpha)

    def add_cylinder(self, cx, cy, z0, z1, r0, r1, color, segments=8,
                     top_color=None, alpha=1.0, cap=True):
        top = top_color if top_color is not None else color
        pts = []
        for i in range(segments):
            a = 2.0 * math.pi * i / segments
            ca, sa = math.cos(a), math.sin(a)
            pts.append(((cx + ca * r0, cy + sa * r0, z0), (cx + ca * r1, cy + sa * r1, z1),
                        (ca, sa, 0.0)))
        for i in range(segments):
            b0, t0, n0 = pts[i]
            b1, t1, n1 = pts[(i + 1) % segments]
            nx, ny, nz = _norm3((n0[0] + n1[0]) * 0.5, (n0[1] + n1[1]) * 0.5,
                                (r0 - r1) / max(0.01, z1 - z0))
            self.add_quad(b0, b1, t1, t0, color, (nx, ny, nz), alpha)
        if cap and r1 > 0.005:
            center = (cx, cy, z1)
            for i in range(segments):
                t0 = pts[i][1]
                t1 = pts[(i + 1) % segments][1]
                self.add_tri(center, t0, t1, top, (0, 0, 1), alpha)

    def add_sphere(self, cx, cy, cz, radius, color, segments=7, rings=4,
                   panel_color=None, alpha=1.0):
        pts = []
        for r in range(rings + 1):
            lat = -math.pi / 2.0 + math.pi * r / rings
            cl, sl = math.cos(lat), math.sin(lat)
            row = []
            for s in range(segments + 1):
                lon = 2.0 * math.pi * s / segments
                nx, ny, nz = cl * math.cos(lon), cl * math.sin(lon), sl
                row.append(((cx + nx * radius, cy + ny * radius, cz + nz * radius),
                            (nx, ny, nz)))
            pts.append(row)
        for r in range(rings):
            for s in range(segments):
                p00, n00 = pts[r][s]
                p10, n10 = pts[r][s + 1]
                p11, n11 = pts[r + 1][s + 1]
                p01, n01 = pts[r + 1][s]
                nx, ny, nz = _norm3((n00[0] + n10[0] + n11[0] + n01[0]) / 4.0,
                                    (n00[1] + n10[1] + n11[1] + n01[1]) / 4.0,
                                    (n00[2] + n10[2] + n11[2] + n01[2]) / 4.0)
                col = panel_color if (panel_color is not None and (s + r) % 2 == 0) else color
                if r == 0:
                    self.add_tri(p00, p11, p01, col, (nx, ny, nz), alpha)
                elif r == rings - 1:
                    self.add_tri(p00, p10, p11, col, (nx, ny, nz), alpha)
                else:
                    self.add_quad(p00, p10, p11, p01, col, (nx, ny, nz), alpha)

    def add_limb(self, p0, p1, r0, r1, color, segments=4, cap=True, alpha=1.0):
        ax, ay, az = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
        length = math.sqrt(ax * ax + ay * ay + az * az)
        if length < 1e-6:
            return
        ax, ay, az = ax / length, ay / length, az / length
        # base orthonormée autour de l'axe
        if abs(az) < 0.9:
            ux, uy, uz = _norm3(-ay, ax, 0.0)
        else:
            ux, uy, uz = _norm3(1.0, 0.0, 0.0)
        vx, vy, vz = ay * uz - az * uy, az * ux - ax * uz, ax * uy - ay * ux
        ring0, ring1 = [], []
        for i in range(segments):
            a = 2.0 * math.pi * i / segments
            ca, sa = math.cos(a), math.sin(a)
            dx, dy, dz = ux * ca + vx * sa, uy * ca + vy * sa, uz * ca + vz * sa
            ring0.append((p0[0] + dx * r0, p0[1] + dy * r0, p0[2] + dz * r0, dx, dy, dz))
            ring1.append((p1[0] + dx * r1, p1[1] + dy * r1, p1[2] + dz * r1, dx, dy, dz))
        for i in range(segments):
            a0, a1 = ring0[i], ring0[(i + 1) % segments]
            b0, b1 = ring1[i], ring1[(i + 1) % segments]
            nx, ny, nz = _norm3(a0[3] + a1[3], a0[4] + a1[4], a0[5] + a1[5])
            self.add_quad(a0[:3], a1[:3], b1[:3], b0[:3], color, (nx, ny, nz), alpha)
        if cap:
            for i in range(segments):
                b0, b1 = ring1[i], ring1[(i + 1) % segments]
                self.add_tri(p1, b0[:3], b1[:3], color, (ax, ay, az), alpha)

    def add_disc(self, cx, cy, z, radius, color, segments=12, alpha=1.0):
        center = (cx, cy, z)
        for i in range(segments):
            a0 = 2.0 * math.pi * i / segments
            a1 = 2.0 * math.pi * (i + 1) / segments
            p0 = (cx + math.cos(a0) * radius, cy + math.sin(a0) * radius, z)
            p1 = (cx + math.cos(a1) * radius, cy + math.sin(a1) * radius, z)
            self.add_tri(center, p0, p1, color, (0, 0, 1), alpha)

    def add_ring(self, cx, cy, z, r_in, r_out, color, segments=24, alpha=1.0,
                 start_angle=0.0, end_angle=None):
        if end_angle is None:
            end_angle = start_angle + 2.0 * math.pi
        for i in range(segments):
            t0 = i / float(segments)
            t1 = (i + 1) / float(segments)
            a0 = start_angle + (end_angle - start_angle) * t0
            a1 = start_angle + (end_angle - start_angle) * t1
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)
            self.add_quad((cx + c0 * r_in, cy + s0 * r_in, z),
                          (cx + c0 * r_out, cy + s0 * r_out, z),
                          (cx + c1 * r_out, cy + s1 * r_out, z),
                          (cx + c1 * r_in, cy + s1 * r_in, z),
                          color, (0, 0, 1), alpha)

    def add_line_2d(self, x1, y1, x2, y2, width, z, color):
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        if length < 1e-6:
            return
        nx, ny = -dy / length * width * 0.5, dx / length * width * 0.5
        self.add_quad((x1 + nx, y1 + ny, z), (x2 + nx, y2 + ny, z),
                      (x2 - nx, y2 - ny, z), (x1 - nx, y1 - ny, z),
                      color, (0, 0, 1))

    def data(self):
        if not self.v:
            return b""
        return _array.array("f", self.v).tobytes()

    def vertex_count(self):
        return len(self.v) // 10


def _mix(c1, c2, ratio):
    a = QColor(c1) if not isinstance(c1, QColor) else c1
    b = QColor(c2) if not isinstance(c2, QColor) else c2
    if not a.isValid(): a = QColor("#2f6fed")
    if not b.isValid(): b = QColor("#0b1220")
    ratio = _clamp(float(ratio), 0.0, 1.0)
    return QColor(int(a.red() * ratio + b.red() * (1 - ratio)),
                  int(a.green() * ratio + b.green() * (1 - ratio)),
                  int(a.blue() * ratio + b.blue() * (1 - ratio)))


def _team_palette(model, side):
    """Couleurs maillot / short / contraste d'une équipe (à partir du kit)."""
    fallback_primary = QColor("#2f6fed") if side == "h" else QColor("#f0a34e")
    try:
        raw = (model._colors or {}).get(side, fallback_primary)
        primary = QColor(raw) if not isinstance(raw, QColor) else QColor(raw)
        if not primary.isValid(): primary = fallback_primary
    except Exception:
        primary = fallback_primary
    secondary = None
    try:
        pix = (getattr(model, "_kits", {}) or {}).get(side)
        if pix is not None and not pix.isNull():
            img = pix.toImage().scaled(24, 24, Qt.IgnoreAspectRatio, Qt.FastTransformation)
            buckets = {}
            for gy in range(0, 24, 2):
                for gx in range(0, 24, 2):
                    c = img.pixelColor(gx, gy)
                    if c.alpha() < 120:
                        continue
                    dist = abs(c.red() - primary.red()) + abs(c.green() - primary.green()) + abs(c.blue() - primary.blue())
                    if dist < 90:
                        continue
                    key = (c.red() // 24, c.green() // 24, c.blue() // 24)
                    entry = buckets.setdefault(key, [0, 0, 0, 0])
                    entry[0] += 1; entry[1] += c.red(); entry[2] += c.green(); entry[3] += c.blue()
            if buckets:
                best = max(buckets.values(), key=lambda e: e[0])
                n = max(1, best[0])
                secondary = QColor(best[1] // n, best[2] // n, best[3] // n)
    except Exception:
        secondary = None
    if secondary is None or not secondary.isValid():
        if primary.lightness() > 145:
            secondary = QColor("#182235")
        else:
            secondary = _mix(primary, "#ffffff", 0.30)
    shorts = secondary
    trim = _mix(primary, "#ffffff", 0.62)
    return primary, shorts, trim


def _skin_color(ent, index, side):
    tones = ("#f2c48d", "#d79b62", "#a86b3d", "#7a4a2a", "#f6d7bd", "#c98c58")
    seed = index * 7 + (3 if side == "a" else 0)
    try:
        seed += int(ent.get("number") or 0) * 13
    except Exception:
        pass
    return QColor(tones[seed % len(tones)])


def _hair_color(index, side):
    hairs = ("#1b1a1f", "#2c1f17", "#4a2c18", "#6a4a2a", "#c9a15a", "#8c8c92")
    return QColor(hairs[(index * 5 + (2 if side == "a" else 0)) % len(hairs)])


_CROWD_CACHE = {}
_CROWD_SKINS = ("#f2c48d", "#d79b62", "#a86b3d", "#7a4a2a", "#f6d7bd", "#c98c58", "#5e3a22")
_CROWD_HAIRS = ("#17161c", "#2b1d14", "#4a2d18", "#6a4a2a", "#c9a15a", "#8a8a8f")
_SPONSOR_PALETTE = ("#ffd166", "#66c8ff", "#ff8c78", "#8fe0b0", "#c8b6ff",
                    "#f6f2e6", "#ffb36b", "#7fe0e6", "#f28fb8", "#a8e86a")
_SPONSOR_BACK_X = (-16.0, -8.0, 0.0, 8.0, 16.0)
_SPONSOR_FRONT_X = (-14.0, -6.0, 2.0, 10.0, 18.0)
_SPONSOR_SIDE_Y = (-6.0, 0.0, 6.0)
_BANNER_X = (-15.5, -9.3, -3.1, 3.1, 9.3, 15.5)


def _sponsor_color(name, index=0):
    """Couleur de marque déterministe pour un sponsor."""
    text = str(name or "Sponsor")
    seed = sum((i + 1) * ord(ch) for i, ch in enumerate(text)) + index * 17
    col = QColor(_SPONSOR_PALETTE[seed % len(_SPONSOR_PALETTE)])
    return col if col.isValid() else QColor("#ffd166")


def _led_board_color(model, home, away, x, y):
    """Panneaux LED : clubs + couleurs de marque des sponsors de la salle."""
    sponsors = list(getattr(model, "_sponsors", ()) or ())
    if sponsors:
        if abs(abs(y) - 11.7) < 0.25:
            xs = _SPONSOR_BACK_X if y > 0 else _SPONSOR_FRONT_X
            for i, sx in enumerate(xs):
                if abs(x - sx) < 0.25:
                    return _sponsor_color(sponsors[(i + (0 if y > 0 else 2)) % len(sponsors)], i)
        if abs(abs(x) - 22.2) < 0.25:
            for i, sy in enumerate(_SPONSOR_SIDE_Y):
                if abs(y - sy) < 0.25:
                    off = 1 if x < 0 else 3
                    return _sponsor_color(sponsors[(i + off) % len(sponsors)], i + 5)
    cols = (home, QColor("#0d1c30"), QColor("#ffd166"), QColor("#8fd8ff"),
            away, QColor("#0d1c30"))
    return cols[int(round(x + y)) % len(cols)]


def _banner_color(model, home, away, bx):
    sponsors = list(getattr(model, "_sponsors", ()) or ())
    if sponsors:
        try:
            idx = _BANNER_X.index(bx)
        except ValueError:
            idx = 0
        return _sponsor_color(sponsors[(idx + 1) % len(sponsors)], idx + 2)
    return home if int(round(bx)) % 2 == 0 else away


def _model_fill(model):
    try:
        if hasattr(model, "_atmosphere_fill"):
            return float(model._atmosphere_fill())
    except Exception:
        pass
    return 0.78


def _arena_theme(model, home, away):
    """Identité de la salle : couleurs du club hôte, niveau, éclairage, VIP, vidéo."""
    def _col(value, fallback):
        try:
            c = QColor(value) if not isinstance(value, QColor) else QColor(value)
            return c if c.isValid() else QColor(fallback)
        except Exception:
            return QColor(fallback)
    home = _col(home, "#2f6fed"); away = _col(away, "#f0a34e")
    raw = getattr(model, "_arena_colors", None)
    _cache_key = (repr(raw), getattr(model, "_arena_level", 1), getattr(model, "_arena_lighting", 1),
                  getattr(model, "_arena_vip", 0), getattr(model, "_arena_video", 0),
                  str(getattr(model, "_arena_club", "") or ""), str(getattr(model, "_arena_name", "") or ""),
                  str(getattr(model, "_arena_division", 0) or 0), home.rgb(), away.rgb())
    _cached = getattr(model, "_arena_theme_cache", None)
    if isinstance(_cached, tuple) and len(_cached) == 2 and _cached[0] == _cache_key:
        return _cached[1]
    c1 = c2 = None
    if isinstance(raw, dict):
        c1 = raw.get("color1") or raw.get("primary"); c2 = raw.get("color2") or raw.get("secondary")
    elif isinstance(raw, (list, tuple)) and len(raw) >= 2:
        c1, c2 = raw[0], raw[1]
    elif isinstance(raw, str) and raw:
        c1 = raw
    v1 = _col(c1, home.name()) if c1 else QColor(home)
    v2 = _col(c2, away.name()) if c2 else QColor(away)
    if v2.rgb() == v1.rgb():
        v2 = _mix(v1, "#0b1220", 0.45)
    if v2.lightness() < 16:
        v2 = _mix(v1, "#0b1220", 0.35)
    try: level = max(1, min(8, int(getattr(model, "_arena_level", 1) or 1)))
    except (TypeError, ValueError): level = 1
    try: lighting = max(1, min(8, int(getattr(model, "_arena_lighting", 1) or 1)))
    except (TypeError, ValueError): lighting = 1
    try: video = max(0, min(3, int(getattr(model, "_arena_video", 0) or 0)))
    except (TypeError, ValueError): video = 0
    try: vip = bool(int(getattr(model, "_arena_vip", 0) or 0))
    except (TypeError, ValueError): vip = bool(getattr(model, "_arena_vip", 0))
    club = str(getattr(model, "_arena_club", "") or "").strip()
    name = str(getattr(model, "_arena_name", "") or "").strip()
    initials = "".join(w[0] for w in club.split()[:2]).upper() if club else ""
    try: division = max(0, min(6, int(getattr(model, "_arena_division", 0) or 0)))
    except (TypeError, ValueError): division = 0
    rating = max(1.0, min(5.0, 1.0 + (level - 1) / 7.0 * 4.0
                          + (0.25 if vip else 0.0) + (0.20 if video >= 2 else 0.0)))
    _result = {"v1": v1, "v2": v2, "level": level, "lighting": lighting, "vip": vip,
               "video": video, "club": club, "name": name, "initials": initials[:3],
               "division": division, "rating": rating}
    try:
        model._arena_theme_cache = (_cache_key, _result)
    except Exception:
        pass
    return _result


def _crowd_layout(home, away, fill=0.78):
    """Répartition déterministe des spectateurs : tribunes du fond, latérales
    et tribune basse côté caméra (ultras debout). Le nombre de spectateurs
    visibles suit l'affluence attendue (`fill` = remplissage 0..1)."""
    home = QColor(home) if not isinstance(home, QColor) else home
    away = QColor(away) if not isinstance(away, QColor) else away
    if not home.isValid():
        home = QColor("#2f6fed")
    if not away.isValid():
        away = QColor("#f0a34e")
    try:
        fill_q = max(0.0, min(1.0, float(fill)))
    except Exception:
        fill_q = 0.78
    key = (home.rgb(), away.rgb(), int(round(fill_q * 20)))
    hit = _CROWD_CACHE.get(key)
    if hit is not None:
        return hit
    rng = random.Random(2027)
    palette = (
        _mix(home, "#ffffff", 0.20), _mix(away, "#ffffff", 0.20),
        _mix(home, "#ffffff", 0.44), _mix(away, "#ffffff", 0.44),
        QColor("#e9eef7"), QColor("#ffd166"), QColor("#8fd8ff"),
        QColor("#ff9b7a"), QColor("#9fe1b0"), QColor("#c8b6ff"),
        QColor("#f1f4fa"), QColor("#7fb7e8"),
    )
    out = []

    def add_spot(x, y, z, section, force_stand=False, bias=None, tier=0):
        scale = rng.uniform(0.90, 1.08)
        if bias == "h" and rng.random() < 0.42:
            base = QColor(rng.choice((home, _mix(home, "#ffffff", 0.22))))
        elif bias == "a" and rng.random() < 0.42:
            base = QColor(rng.choice((away, _mix(away, "#ffffff", 0.22))))
        else:
            base = QColor(rng.choice(palette))
        shirt = _mix(base, "#0b1220", rng.uniform(0.0, 0.09))
        skin = QColor(rng.choice(_CROWD_SKINS))
        hair = QColor(rng.choice(_CROWD_HAIRS))
        standing = bool(force_stand or rng.random() < (0.34 if section == "front" else 0.10))
        arms_up = bool(rng.random() < (0.30 if section == "front" else 0.06))
        out.append({"x": x, "y": y, "z": z, "shirt": shirt, "skin": skin,
                    "hair": hair, "scale": scale, "standing": standing,
                    "arms_up": arms_up, "section": section, "bias": bias,
                    "tier": tier, "priority": rng.random()})
    # Gradins du fond (côté positif y), avec allées entre les blocs
    aisles_x = (-13.2, -4.4, 4.4, 13.2)
    for t in range(5):
        y0 = 13.0 + t * 1.55
        z_top = 1.15 + t * 0.72
        for i in range(22):
            xx = -21.0 + i * 2.0 + rng.uniform(-0.16, 0.16)
            if any(abs(xx - ax) < 0.62 for ax in aisles_x):
                continue
            if rng.random() < 0.09:
                continue
            add_spot(xx, y0 + 0.42, z_top, "back", bias="h" if t <= 2 else "a", tier=t)
    # Gradins latéraux
    aisles_y = (-8.2, 0.0, 8.2)
    for sign in (-1, 1):
        for t in range(4):
            x0 = sign * (23.2 + t * 1.55)
            z_top = 1.05 + t * 0.64
            for i in range(12):
                yy = -13.4 + i * 2.45 + rng.uniform(-0.22, 0.22)
                if any(abs(yy - ay) < 0.65 for ay in aisles_y):
                    continue
                if rng.random() < 0.14:
                    continue
                add_spot(x0 + sign * 0.45, yy, z_top, "side",
                         bias="h" if sign < 0 else "a", tier=t)
    # Tribune basse côté caméra : ultras debout, drapeaux de club
    for t in range(3):
        y0 = -14.8 - t * 1.45
        z_top = 0.72 + t * 0.56
        for i in range(18):
            xx = -18.7 + i * 2.2 + rng.uniform(-0.20, 0.20)
            if abs(xx) < 0.95:
                continue
            if rng.random() < 0.12:
                continue
            add_spot(xx, y0 - 0.38, z_top, "front", force_stand=(t == 0),
                     bias="h" if (i + t) % 3 else "a", tier=t)
    total = len(out)
    visible = max(6, min(total, int(round(total * (0.04 + 0.94 * fill_q))))) if total else 0
    if visible < total:
        def _rank(sp):
            bonus = 0.0
            if sp["section"] == "front":
                bonus += 0.14
            if sp.get("bias") == "h":
                bonus += 0.08
            if int(sp.get("tier", 0)) <= 1:
                bonus += 0.05
            return sp["priority"] + bonus
        out = sorted(out, key=_rank, reverse=True)[:visible]
    if len(_CROWD_CACHE) > 48:
        _CROWD_CACHE.clear()
    _CROWD_CACHE[key] = out
    return out


def _cheer_spots(home, away, fill=0.78):
    spots = _crowd_layout(home, away, fill)
    fans = [sp for sp in spots
            if sp["section"] == "front" and sp["standing"] and not sp["arms_up"]]
    if len(fans) < 10:
        fans = [sp for sp in spots if sp["section"] == "front"]
    if not fans:
        fans = spots
    step = max(1, len(fans) // 14)
    return fans[::step][:14]


def _add_spectator(b, x, y, z, shirt, skin, hair, scale=1.0,
                   standing=False, arms_up=False):
    """Spectateur low-poly lisible : buste galbé, tête sphérique, chevelure,
    bras (levés pour encourager) et jambes pour les fans debout."""
    s = float(scale)
    if standing:
        leg_col = _mix(shirt, "#0a1220", 0.68)
        for sign in (-1.0, 1.0):
            b.add_limb((x + sign * 0.075 * s, y, z + 0.52 * s),
                       (x + sign * 0.085 * s, y, z + 0.02 * s),
                       0.064 * s, 0.048 * s, leg_col, segments=3, cap=True)
        torso_bot = z + 0.50 * s
        torso_top = z + 0.98 * s
        shoulder_z = z + 0.91 * s
        head_z = z + 1.13 * s
        hair_z = z + 1.185 * s
    else:
        torso_bot = z + 0.03 * s
        torso_top = z + 0.48 * s
        shoulder_z = z + 0.41 * s
        head_z = z + 0.63 * s
        hair_z = z + 0.685 * s
    b.add_cylinder(x, y, torso_bot, torso_top, 0.135 * s, 0.175 * s, shirt,
                   segments=4, top_color=shirt.lighter(112))
    for sign in (-1.0, 1.0):
        sh = (x + sign * 0.17 * s, y, shoulder_z)
        if arms_up:
            hand = (x + sign * 0.25 * s, y - 0.02, shoulder_z + 0.36 * s)
        else:
            hand = (x + sign * 0.20 * s, y - 0.025,
                    shoulder_z - (0.26 if standing else 0.20) * s)
        b.add_limb(sh, hand, 0.048 * s, 0.036 * s,
                   shirt.lighter(118) if arms_up else shirt,
                   segments=3, cap=True)
    b.add_limb((x, y, torso_top - 0.03 * s), (x, y, head_z - 0.06 * s),
               0.045 * s, 0.042 * s, skin, segments=3, cap=False)
    b.add_sphere(x, y, head_z, 0.108 * s, skin, segments=5, rings=3)
    b.add_sphere(x, y + 0.018 * s, hair_z, 0.100 * s, hair, segments=5, rings=2)


def _referee_positions(model):
    """Arbitres sur les lignes de touche, qui suivent le ballon."""
    bx = 0.0
    try:
        bx = (float(model._ball["pos"][0]) - 0.5) * 40.0
    except Exception:
        bx = 0.0
    x1 = _clamp(bx * 0.55, -15.0, 15.0)
    x2 = _clamp(bx * 0.38 + 4.2, -13.0, 13.0)
    return [(x1, 10.85), (x2, -10.85)]


def _add_referee(builder, shadow_builder, x, y, now, index):
    """Arbitre low-poly en tenue noire et jaune, léger déplacement latéral."""
    shadow_builder.add_disc(x + 0.04, y + 0.08, 0.055, 0.32, QColor("#000000"),
                            segments=10, alpha=0.28)
    cycle = now * 7.0 + index * 2.1
    stride = math.sin(cycle) * 0.45
    bob = abs(math.sin(cycle)) * 0.018
    base = 0.02
    skin = QColor("#d79b62")
    jersey = QColor("#20262f")
    trim = QColor("#ffd166")
    shorts = QColor("#11151d")
    sock = QColor("#1a1f28")
    shoe = QColor("#070a0f")
    fx, fy = 1.0, 0.0
    rx, ry = 0.0, 1.0

    def P(rc, fc, zc):
        return (x + rx * rc + fx * fc, y + ry * rc + fy * fc, base + zc + bob)
    for sign in (-1.0, 1.0):
        sw = stride * sign
        hip = P(sign * 0.10, 0.0, 0.62)
        knee = P(sign * 0.11, sw * 0.10, 0.34)
        foot = P(sign * 0.12, sw * 0.22, 0.06)
        builder.add_limb(hip, knee, 0.078, 0.062, skin, segments=4, cap=True)
        builder.add_limb(knee, foot, 0.060, 0.048, sock, segments=3, cap=False)
        toe = (foot[0] + fx * 0.11, foot[1] + fy * 0.11, max(0.025, foot[2] - 0.012))
        builder.add_limb(foot, toe, 0.058, 0.040, shoe, segments=3, cap=True)
    builder.add_limb(P(0.0, 0.0, 0.42), P(0.0, 0.0, 0.70), 0.22, 0.23, shorts,
                     segments=5, cap=True)
    builder.add_limb(P(0.0, 0.0, 0.68), P(0.0, 0.0, 1.20), 0.215, 0.265, jersey,
                     segments=5, cap=True)
    builder.add_limb(P(0.0, 0.0, 0.98), P(0.0, 0.0, 1.06), 0.252, 0.260, trim,
                     segments=5, cap=False)
    for sign in (-1.0, 1.0):
        sh = P(sign * 0.27, 0.0, 1.14)
        hand = P(sign * 0.33, -stride * sign * 0.10, 0.82)
        elbow = ((sh[0] + hand[0]) * 0.5, (sh[1] + hand[1]) * 0.5,
                 (sh[2] + hand[2]) * 0.5 - 0.02)
        builder.add_limb(sh, elbow, 0.070, 0.055, jersey, segments=4, cap=True)
        builder.add_limb(elbow, hand, 0.052, 0.042, skin, segments=4, cap=True)
    builder.add_limb(P(0.0, 0.0, 1.20), P(0.0, 0.0, 1.31), 0.064, 0.060, skin,
                     segments=4, cap=False)
    head = P(0.0, 0.0, 1.45)
    builder.add_sphere(head[0], head[1], head[2], 0.142, skin, segments=6, rings=4)
    hair = P(0.0, 0.0, 1.51)
    builder.add_sphere(hair[0] - 0.02, hair[1], hair[2], 0.134, QColor("#1b1a1f"),
                       segments=5, rings=2)


def _build_static_mesh(model):
    b = _MeshBuilder()
    home = QColor((model._colors or {}).get("h", "#2f6fed"))
    away = QColor((model._colors or {}).get("a", "#f0a34e"))
    if not home.isValid(): home = QColor("#2f6fed")
    if not away.isValid(): away = QColor("#f0a34e")
    accent = QColor("#ffd166")
    line = QColor("#e9f4ec")
    theme = _arena_theme(model, home, away)
    v1, v2 = theme["v1"], theme["v2"]
    lvl, light, vip, video = theme["level"], theme["lighting"], theme["vip"], theme["video"]
    # Sol de la salle et zone technique
    b.add_quad((-38, -28, -0.16), (38, -28, -0.16), (38, 28, -0.16), (-38, 28, -0.16),
               QColor("#05080f"), (0, 0, 1))
    b.add_quad((-25, -15, -0.06), (25, -15, -0.06), (25, 15, -0.06), (-25, 15, -0.06),
               QColor("#0a1727"), (0, 0, 1))
    # Parquet de futsal : lames nuancées + pool de lumière central
    strips = 16
    rows = 8
    for i in range(strips):
        x0 = -20.0 + 40.0 * i / strips
        x1 = -20.0 + 40.0 * (i + 1) / strips
        for j in range(0, rows, 2):
            y0 = -10.0 + 20.0 * j / rows
            y1 = -10.0 + 20.0 * min(rows, j + 2) / rows
            base = QColor("#176a4d") if i % 2 == 0 else QColor("#1c7657")
            ny = abs(((j + 1.0) / rows) - 0.5) * 2.0
            nx = abs(((i + 0.5) / strips) - 0.5) * 2.0
            light_pool = max(0.0, 1.0 - math.hypot(nx * 0.72, ny * 0.95))
            plank = 0.955 + 0.075 * (((i * 7 + j * 5) % 7) / 6.0)
            factor = (0.80 + 0.26 * light_pool) * plank
            col = QColor(min(255, int(base.red() * factor)),
                         min(255, int(base.green() * factor)),
                         min(255, int(base.blue() * factor)))
            b.add_quad((x0, y0, 0.0), (x1, y0, 0.0), (x1, y1, 0.0), (x0, y1, 0.0), col, (0, 0, 1))
            # joint discret entre les lames
            if y0 > -10.0:
                b.add_line_2d(x0, y0, x1, y0, 0.025, 0.006, QColor("#0e4b37"))
    # emblème central peint au sol (couleurs du club hôte de la salle)
    b.add_disc(0, 0, 0.010, 1.28, _mix(v1, "#0f3a2c", 0.60), segments=30)
    b.add_ring(0, 0, 0.013, 1.19, 1.27, _mix(v1, "#ffffff", 0.42), segments=30)
    b.add_ring(0, 0, 0.014, 0.78, 0.84, _mix(v2, "#ffffff", 0.28), segments=24)
    # Lignes de terrain
    zl = 0.028
    width = 0.13
    for (x1, y1, x2, y2) in ((-20, -10, 20, -10), (-20, 10, 20, 10),
                              (-20, -10, -20, 10), (20, -10, 20, 10),
                              (0, -10, 0, 10)):
        b.add_line_2d(x1, y1, x2, y2, width, zl, line)
    b.add_ring(0, 0, zl, 2.72, 2.72 + width, line, segments=40)
    b.add_disc(0, 0, zl, 0.18, line, segments=10)
    for sign in (-1, 1):
        # zone de 6 m
        x_zone = sign * 14.0
        b.add_line_2d(sign * 20, -5, x_zone, -5, width, zl, line)
        b.add_line_2d(sign * 20, 5, x_zone, 5, width, zl, line)
        b.add_line_2d(x_zone, -5, x_zone, 5, width, zl, line)
        b.add_disc(x_zone, 0, zl, 0.14, line, segments=8)
        b.add_disc(sign * 10, 0, zl, 0.12, line, segments=8)
        # arcs de corner : vrais quarts de cercle tournés vers l'intérieur du terrain
        corner_arcs = {(-20, -10): (0.0, math.pi / 2.0),
                       (20, -10): (math.pi / 2.0, math.pi),
                       (20, 10): (math.pi, 3.0 * math.pi / 2.0),
                       (-20, 10): (3.0 * math.pi / 2.0, 2.0 * math.pi)}
        for (cx, cy), (a0, a1) in corner_arcs.items():
            b.add_ring(cx, cy, zl, 0.72, 0.72 + width, line, segments=8,
                       start_angle=a0, end_angle=a1)
    # Buts et filets
    net_col = QColor("#aebdce")
    for sign in (-1, 1):
        for y in (-1.5, 1.5):
            b.add_box(sign * 20, y, 1.0, 0.14, 0.14, 2.0, QColor("#f4f8ff"))
            b.add_box(sign * 21, y, 1.0, 0.10, 0.10, 2.0, QColor("#d7e2f0"))
        b.add_box(sign * 20, 0, 2.0, 0.14, 3.14, 0.14, QColor("#f4f8ff"))
        b.add_box(sign * 21, 0, 2.0, 0.10, 3.14, 0.10, QColor("#d7e2f0"))
        # filets : montants et travers
        for i in range(-3, 4):
            yy = i * 0.5
            b.add_box(sign * 21, yy, 1.0, 0.035, 0.035, 2.0, net_col)
        for zz in (0.5, 1.0, 1.5, 2.0):
            b.add_box(sign * 21, 0, zz, 0.035, 3.0, 0.035, net_col)
            for y in (-1.5, 1.5):
                b.add_box(sign * 20.5, y, zz, 1.0, 0.035, 0.035, net_col)
        for y in (-1.5, 1.5):
            for i in range(1, 4):
                b.add_box(sign * (20 + i * 0.25), y, 1.0, 0.03, 0.03, 2.0, net_col)
    # Panneaux LED autour du terrain (couleurs clubs + marques partenaires)
    for y_board in (-11.7, 11.7):
        for i in range(-10, 11):
            xb = i * 2.0
            c = _led_board_color(model, v1, v2, xb, y_board)
            b.add_box(xb, y_board, 0.48, 1.86, 0.12, 0.78,
                      c, top_color=c.lighter(125), side_color=c.darker(150))
    for x_board in (-22.2, 22.2):
        for i in range(-5, 6):
            yb = i * 2.0
            c = _led_board_color(model, v1, v2, x_board, yb)
            b.add_box(x_board, yb, 0.48, 0.12, 1.86, 0.78,
                      c, top_color=c.lighter(125), side_color=c.darker(150))
    # Gradins du fond (côté positif y), avec allées entre les blocs
    for t in range(5):
        y0 = 13.0 + t * 1.55
        z_top = 1.15 + t * 0.72
        seat = _mix(v1 if t % 2 == 0 else v2, "#0b1626", 0.26)
        b.add_box(0, y0 + 0.78, z_top / 2.0, 45.0, 1.55, z_top,
                  QColor("#0b1524"), top_color=QColor("#101d30"), side_color=QColor("#0a1320"))
        b.add_box(0, y0 + 0.08, z_top - 0.06, 45.0, 0.16, 0.12, seat)
        for ax in (-13.2, -4.4, 4.4, 13.2):
            b.add_box(ax, y0 + 0.78, z_top + 0.015, 1.05, 1.55, 0.03,
                      QColor("#08111e"), top_color=QColor("#0b1626"))
    # Gradins latéraux
    for sign in (-1, 1):
        for t in range(4):
            x0 = sign * (23.2 + t * 1.55)
            z_top = 1.05 + t * 0.64
            seat = _mix(v1 if t % 2 == 0 else v2, "#0b1626", 0.24)
            b.add_box(x0 + sign * 0.78, 0, z_top / 2.0, 1.55, 38.0, z_top,
                      QColor("#0b1524"), top_color=QColor("#101d30"), side_color=QColor("#0a1320"))
            b.add_box(x0 + sign * 0.08, 0, z_top - 0.06, 0.16, 38.0, 0.12, seat)
            for ay in (-8.2, 0.0, 8.2):
                b.add_box(x0 + sign * 0.78, ay, z_top + 0.015, 1.55, 1.15, 0.03,
                          QColor("#08111e"), top_color=QColor("#0b1626"))
    # Gradins côté caméra (3 rangées basses) : premier plan immersif
    for t in range(3):
        y0 = -14.8 - t * 1.45
        z_top = 0.72 + t * 0.56
        seat = _mix(v2 if t % 2 == 0 else v1, "#0b1626", 0.22)
        b.add_box(0, y0 - 0.72, z_top / 2.0, 42.0, 1.45, z_top,
                  QColor("#0b1524"), top_color=QColor("#101d30"), side_color=QColor("#0a1320"))
        b.add_box(0, y0 - 0.06, z_top - 0.06, 42.0, 0.16, 0.12, seat)
    # Spectateurs détaillés : densité pilotée par l'affluence attendue
    crowd_fill = _model_fill(model)
    for sp in _crowd_layout(v1, v2, crowd_fill):
        _add_spectator(b, sp["x"], sp["y"], sp["z"], sp["shirt"], sp["skin"], sp["hair"],
                       sp["scale"], sp["standing"], sp["arms_up"])
    # Drapeaux supporters dans la tribune basse (côté caméra)
    for fx, fy, fz, fc in ((-11.5, -14.3, 2.55, v1), (10.3, -15.7, 2.35, v2),
                            (-4.0, -17.1, 2.65, v2), (14.6, -14.3, 2.45, v1),
                            (-16.0, -15.7, 2.30, v2), (4.8, -17.1, 2.55, v1)):
        col = QColor(fc)
        b.add_box(fx, fy, fz, 0.06, 0.06, 1.8, QColor("#c9d4e3"))
        b.add_box(fx + 0.42, fy, fz + 0.55, 0.80, 0.04, 0.55, col,
                  top_color=col.lighter(118))
        b.add_box(fx + 0.42, fy - 0.025, fz + 0.55, 0.22, 0.02, 0.22, col.lighter(150))
    # Murs d'enceinte : la salle reste fermée sous tous les angles de caméra
    b.add_box(0, 22.2, 5.3, 48.0, 0.45, 10.6, QColor("#060d17"),
              top_color=QColor("#0a1320"), side_color=QColor("#050a12"))
    b.add_box(0, -22.8, 2.6, 48.0, 0.45, 5.2, QColor("#060d17"),
              top_color=QColor("#0a1320"), side_color=QColor("#050a12"))
    for sign in (-1, 1):
        b.add_box(sign * 31.8, 0, 5.3, 0.45, 46.0, 10.6, QColor("#060d17"),
                  top_color=QColor("#0a1320"), side_color=QColor("#050a12"))
        # coins sombres entre les tribunes
        b.add_box(sign * 27.0, 17.2, 2.3, 9.0, 9.0, 4.6, QColor("#070e18"),
                  top_color=QColor("#0b1524"), side_color=QColor("#050a12"))
    for i in range(-3, 4):
        b.add_box(i * 6.2, 21.94, 10.52, 1.7, 0.18, 0.18,
                  QColor("#fff3c8") if light >= 4 else QColor("#cfe2f8"), top_color=QColor("#ffffff"))
    # Ruban de club sur le mur du fond + bannières supporters
    b.add_box(0, 21.90, 5.4, 41.0, 0.10, 0.30, _mix(v1, "#0a1220", 0.55))
    for bx in _BANNER_X:
        c1 = _banner_color(model, v1, v2, bx); c2 = _mix(c1, "#ffffff", 0.30)
        b.add_quad((bx - 2.4, 21.91, 5.72), (bx + 2.4, 21.91, 5.72),
                   (bx + 2.4, 21.91, 7.02), (bx - 2.4, 21.91, 7.02), c1, (0, -1, 0))
        b.add_box(bx, 21.89, 6.92, 4.8, 0.05, 0.10, c2)
        b.add_box(bx - 2.38, 21.89, 6.37, 0.08, 0.05, 1.30, QColor("#f4f8ff"))
        b.add_box(bx + 2.38, 21.89, 6.37, 0.08, 0.05, 1.30, QColor("#f4f8ff"))
    # --- Identité de la salle : enseigne, coque diamantée, écrans et loge VIP
    sign_y = 21.945
    b.add_box(0, 21.97, 8.02, 23.8, 0.16, 1.18, _mix(v2, "#07111e", 0.55),
              top_color=_mix(v1, "#ffffff", 0.18), side_color=_mix(v1, "#0a1424", 0.35))
    b.add_box(0, sign_y, 8.63, 24.2, 0.07, 0.09, accent)
    b.add_box(0, sign_y, 7.41, 24.2, 0.07, 0.09, accent)
    for sgn in (-1, 1):
        bx = sgn * 12.55
        b.add_box(bx, sign_y, 8.02, 1.45, 0.10, 1.00, _mix(v2, v1, 0.30),
                  top_color=v1.lighter(130), side_color=v2.lighter(118))
        b.add_box(bx, sign_y - 0.05, 8.56, 1.52, 0.06, 0.07, accent)
        b.add_box(bx, sign_y - 0.05, 7.48, 1.52, 0.06, 0.07, accent)
    # couronne de losanges (plus de rangs selon le niveau de l'arène)
    crown_rows = 1 if lvl <= 3 else (2 if lvl <= 5 else 3)
    rows_cols = 17 + min(5, lvl // 2)
    z_base, z_span = 8.82, 1.64
    cell_h = z_span / float(crown_rows)
    tones = [v1.lighter(133), _mix(v1, QColor("#ffffff"), 0.34), v2.lighter(142), QColor("#ffd166"),
             _mix(v1, v2, 0.46), _mix(v2, QColor("#8fd8ff"), 0.30)]
    for rr in range(crown_rows):
        zc = z_base + cell_h * (rr + 0.5)
        hh = cell_h * 0.47
        shift = 0.5 if rr % 2 else 0.0
        for ci in range(rows_cols):
            xc = -22.2 + (ci + shift) * (44.4 / rows_cols)
            if xc < -23.2 or xc > 23.2:
                continue
            hw = (44.4 / rows_cols) * 0.46
            c = tones[(ci + rr * 2 + (lvl % 3)) % len(tones)]
            yq = 21.94 - rr * 0.004
            b.add_quad((xc, yq, zc + hh), (xc + hw, yq, zc), (xc, yq, zc - hh), (xc - hw, yq, zc),
                       c, (0, -1, 0))
    # losanges, bandeau lumineux et grands écrans sur les murs latéraux
    for sgn in (-1, 1):
        xw = sgn * 31.555
        nxs = 12 + min(4, lvl // 2)
        for rr in range(2):
            zc = 9.12 + rr * 0.76
            shift = 0.5 if rr % 2 else 0.0
            for ci in range(nxs):
                yc = -21.0 + (ci + shift) * (42.0 / nxs)
                if yc < -22.0 or yc > 22.0:
                    continue
                hw = (42.0 / nxs) * 0.45; hh = 0.32
                c = tones[(ci + rr + sgn + lvl) % len(tones)]
                b.add_quad((xw, yc, zc + hh), (xw, yc + hw, zc), (xw, yc, zc - hh), (xw, yc - hw, zc),
                           c, (-sgn, 0, 0))
        b.add_box(sgn * 31.52, 0.0, 8.42, 0.08, 44.0, 0.20,
                  _mix(v1 if sgn < 0 else v2, "#ffffff", 0.25), top_color=accent)
        scr_main = _mix(QColor("#0f4c88"), QColor("#58b8ff"), 0.25 + 0.08 * min(3, video)) if video > 0 else _mix(v2, "#0a1220", 0.35)
        b.add_box(sgn * 31.44, 0.0, 6.85, 0.16, 12.2, 2.75, scr_main,
                  top_color=scr_main.lighter(135), side_color=_mix(scr_main, "#000000", 0.35))
        b.add_box(sgn * 31.34, 0.0, 8.28, 0.07, 12.6, 0.10, accent)
        b.add_box(sgn * 31.34, 0.0, 5.42, 0.07, 12.6, 0.10, accent)
        if video > 0:
            for k in range(-2, 3):
                b.add_box(sgn * 31.35, k * 2.3, 6.85 + (video - 2) * 0.18, 0.05, 1.8, 0.12,
                          QColor("#d6f0ff") if (k + video) % 2 else QColor("#8fd8ff"))
    if vip:
        # loge VIP dorée sur la tribune du fond
        b.add_box(0, 15.25, 2.62, 13.4, 2.0, 0.20, QColor("#2a2110"),
                  top_color=QColor("#ffdf9a"), side_color=QColor("#171207"))
        b.add_box(0, 14.21, 2.92, 13.2, 0.12, 0.94, QColor("#191f2c"),
                  top_color=accent, side_color=_mix(accent, "#2a2110", 0.45))
        for k in range(-3, 4):
            b.add_box(k * 1.95, 14.15, 2.92, 0.11, 0.08, 0.94, accent)
        for k in range(4):
            b.add_box(-4.8 + k * 3.2, 14.14, 3.16, 1.5, 0.06, 0.36, QColor("#ffe8b0"))
        for sx in (-6.9, 6.9):
            b.add_box(sx, 14.15, 2.92, 0.22, 0.12, 1.12, accent, top_color=QColor("#fff3c8"))
    # éclairage de toit supplémentaire selon le niveau d'éclairage
    n_roof = 4 if light >= 7 else 3 if light >= 4 else 2
    for k in range(n_roof):
        xl = (-18.0 + (36.0 * k / float(max(1, n_roof - 1)))) if n_roof > 1 else 0.0
        c_roof = QColor("#fff2c2") if light >= 4 else QColor("#cfe2f8")
        b.add_box(xl, 21.55, 10.42, 1.5, 0.32, 0.20, c_roof, top_color=QColor("#ffffff"))
    if light >= 5:
        for k in range(-8, 9):
            b.add_box(k * 2.55, 21.925, 8.74, 1.65, 0.05, 0.08,
                      accent if k % 2 else _mix(v1, "#ffffff", 0.45))
    if video > 0:
        b.add_box(0, 21.90, 7.18, 34.0, 0.07, 0.16, _mix(v1, QColor("#8fd8ff"), 0.35))
    # Bancs de touche : remplaçants assis et entraîneur debout
    for xbench, team_col, bib in ((-7.5, home, QColor("#ffd166")),
                                  (7.5, away, QColor("#8fd8ff"))):
        b.add_box(xbench, -12.9, 0.36, 6.5, 0.75, 0.55, QColor("#0d1a2b"),
                  top_color=_mix(team_col, "#15243a", 0.35))
        b.add_box(xbench, -12.9, 0.72, 6.5, 0.85, 0.10, _mix(team_col, "#0b1524", 0.38))
        for k in range(4):
            sx = xbench - 2.1 + k * 1.25
            shirt = bib if k % 2 == 0 else _mix(team_col, "#ffffff", 0.26)
            skin = QColor(_CROWD_SKINS[k % 4])
            hair = QColor(_CROWD_HAIRS[k % 4])
            _add_spectator(b, sx, -12.66, 0.70, shirt, skin, hair, 1.0, False, False)
        _add_spectator(b, xbench + 3.30, -12.42, 0.0,
                       _mix(team_col, "#0b1220", 0.36),
                       QColor("#d79b62"), QColor("#2b1d14"), 1.04, True, False)
    return b


def _add_player(builder, shadow_builder, model, side, ent, index, now, palette, skin):
    """Joueur low-poly articulé : torse galbé avec bande de club, short, bras
    avec manches et avant-bras, jambes avec genoux, chaussettes et crampons,
    tête avec chevelure. S'anime en course, en frappe, en célébration et en
    plongeon pour le gardien."""
    try:
        ux, uy = float(ent["pos"][0]), float(ent["pos"][1])
    except Exception:
        return None
    x = (ux - 0.5) * 40.0
    y = (uy - 0.5) * 20.0
    vx = float(ent.get("vx", 0.0) or 0.0) * 40.0
    vy = float(ent.get("vy", 0.0) or 0.0) * 20.0
    speed = math.hypot(vx, vy)
    moving = speed > 0.35
    if moving:
        fx, fy = vx / speed, vy / speed
    else:
        fx, fy = None, None
        try:
            bx = (float(model._ball["pos"][0]) - 0.5) * 40.0
            by = (float(model._ball["pos"][1]) - 0.5) * 20.0
            dx, dy = bx - x, by - y
            dl = math.hypot(dx, dy)
            if dl > 0.05:
                fx, fy = dx / dl, dy / dl
        except Exception:
            fx = None
        if fx is None:
            right_attack = model._side_attacks_right(side)
            fx, fy = (1.0, 0.0) if right_attack else (-1.0, 0.0)
    rx, ry = -fy, fx
    gk = bool(ent.get("gk"))
    primary, shorts, trim = palette
    if gk:
        jersey = QColor("#ffd36e")
        shorts = QColor("#1a2334")
        trim = QColor("#fff3c9")
    else:
        jersey = primary
    cycle = now * 9.5 + index * 1.7 + (0.0 if side == "h" else 1.4)
    run_amt = min(1.0, speed / 3.4)
    stride = math.sin(cycle) * run_amt
    bob = abs(math.sin(cycle)) * 0.032 * min(1.0, speed / 3.0)
    celebrating = bool(model._celebrate and model._celebrate.get("side") == side
                       and model._celebrate.get("until", 0.0) > now)
    if celebrating:
        bob += 0.10 + 0.06 * abs(math.sin(now * 9.0 + index))
    strike = getattr(model, "_strike_anim", None)
    kicking = bool(strike and strike[1] is ent and now < strike[2])
    dive = getattr(model, "_dive", None)
    diving = bool(dive and dive.get("ent") is ent and now < dive.get("until", 0.0))
    dive_dir = 0.0
    dive_angle = 0.0
    if diving:
        try:
            dive_y = (float(dive.get("y", 0.5)) - 0.5) * 20.0
        except Exception:
            dive_y = y
        dive_dir = 1.0 if dive_y >= y else -1.0
        total = max(0.2, 1.05 * float(getattr(model, "_pace_k", 1.0) or 1.0))
        prog = 1.0 - max(0.0, min(1.0, (float(dive.get("until", now)) - now) / total))
        dive_angle = math.radians(16.0 + 58.0 * min(1.0, prog * 2.4))
    base = 0.02
    # ombre portée décalée selon la lumière
    shadow_builder.add_disc(x + 0.06, y + 0.10, 0.055,
                            0.34 + 0.12 * run_amt + (0.16 if diving else 0.0),
                            QColor("#000000"), segments=12, alpha=0.30)

    def A(rc, zc):
        lx = x + rx * rc
        ly = y + ry * rc
        lz = base + zc + bob
        if diving and dive_angle > 0.001:
            lz = base + math.cos(dive_angle) * zc + bob
            ly += math.sin(dive_angle) * zc * dive_dir
        return lx, ly, lz

    def P(rc, fc, zc):
        lx, ly, lz = A(rc, zc)
        return lx + fx * fc, ly + fy * fc, lz

    sock_col = _mix(jersey, "#ffffff", 0.38) if not gk else QColor("#fff0c2")
    shoe_col = QColor("#0b111b")
    # jambes : cuisse, short, genou, tibia, chaussette, crampon
    for sign in (-1.0, 1.0):
        if diving:
            hip = A(sign * 0.11, 0.62)
            knee = A(sign * 0.11, 0.34)
            foot = A(sign * 0.11, 0.06)
            sock_top = A(sign * 0.11, 0.22)
        elif kicking and sign > 0:
            hip = A(0.13, 0.65)
            knee = P(0.13, 0.22, 0.42)
            foot = P(0.14, 0.50, 0.24)
            sock_top = (knee[0] * 0.45 + foot[0] * 0.55,
                        knee[1] * 0.45 + foot[1] * 0.55,
                        knee[2] * 0.45 + foot[2] * 0.55)
        else:
            sw = stride * sign
            lift = max(0.0, sw) * 0.11 * run_amt
            hip = A(sign * 0.125, 0.65)
            knee = P(sign * 0.135, sw * 0.14, 0.36 + lift * 0.60)
            foot = P(sign * 0.14, sw * 0.30, 0.06 + lift)
            sock_top = (knee[0] + (foot[0] - knee[0]) * 0.46,
                        knee[1] + (foot[1] - knee[1]) * 0.46,
                        knee[2] + (foot[2] - knee[2]) * 0.46)
        builder.add_limb(hip, knee, 0.086, 0.068, skin, segments=4, cap=True)
        builder.add_limb(A(sign * 0.12, 0.66), A(sign * 0.135, 0.47),
                         0.095, 0.082, shorts, segments=4, cap=False)
        builder.add_limb(knee, foot, 0.066, 0.050, skin, segments=4, cap=True)
        builder.add_limb(sock_top, foot, 0.062, 0.052, sock_col, segments=3, cap=False)
        toe = (foot[0] + fx * 0.14, foot[1] + fy * 0.14, max(0.025, foot[2] - 0.012))
        builder.add_limb(foot, toe, 0.064, 0.044, shoe_col, segments=3, cap=True)
    # short et ceinture
    builder.add_limb(A(0.0, 0.42), A(0.0, 0.70), 0.245, 0.255, shorts, segments=6, cap=True)
    builder.add_limb(A(0.0, 0.68), A(0.0, 0.72), 0.255, 0.258,
                     trim if not gk else QColor("#fff0c2"), segments=6, cap=False)
    # torse galbé (maillot) et bande de poitrine du club
    builder.add_limb(A(0.0, 0.68), A(0.0, 1.22), 0.235, 0.285, jersey, segments=6, cap=True)
    builder.add_limb(A(0.0, 1.00), A(0.0, 1.09), 0.270, 0.278,
                     trim if not gk else QColor("#fff0c2"), segments=6, cap=False)
    # bras : manche maillot, avant-bras et main (gants clairs pour le gardien)
    for sign in (-1.0, 1.0):
        shoulder = A(sign * 0.285, 1.16)
        if celebrating:
            hand = P(sign * 0.44, 0.04, 1.70)
        elif diving:
            hand = A(sign * 0.42, 1.38)
        elif kicking:
            hand = P(sign * 0.36, -sign * 0.18, 0.88)
        else:
            asw = -stride * sign
            hand = P(sign * 0.35, asw * 0.20, 0.80 + max(0.0, asw) * 0.08)
        elbow = ((shoulder[0] + hand[0]) * 0.5 + rx * sign * 0.045,
                 (shoulder[1] + hand[1]) * 0.5 + ry * sign * 0.045,
                 (shoulder[2] + hand[2]) * 0.5 - 0.02)
        builder.add_limb(shoulder, elbow, 0.078, 0.062, jersey, segments=4, cap=True)
        builder.add_limb(elbow, hand, 0.058, 0.047, skin, segments=4, cap=True)
        if gk:
            builder.add_sphere(hand[0], hand[1], hand[2], 0.068, QColor("#fff0c2"),
                               segments=4, rings=2)
    # cou, tête et chevelure
    builder.add_limb(A(0.0, 1.22), A(0.0, 1.33), 0.070, 0.066, skin,
                     segments=4, cap=False)
    head = A(0.0, 1.47)
    builder.add_sphere(head[0], head[1], head[2], 0.150, skin, segments=6, rings=4)
    hair = A(0.0, 1.535)
    builder.add_sphere(hair[0] - fx * 0.022, hair[1] - fy * 0.022, hair[2], 0.142,
                       _hair_color(index, side), segments=6, rings=2)
    return x, y, gk, primary


def _build_dynamic_mesh(model, now, palette_cache):
    opaque = _MeshBuilder()
    trans = _MeshBuilder()
    home = QColor((model._colors or {}).get("h", "#2f6fed"))
    away = QColor((model._colors or {}).get("a", "#f0a34e"))
    if not home.isValid(): home = QColor("#2f6fed")
    if not away.isValid(): away = QColor("#f0a34e")
    # halos de possession / acteur de l'action
    try:
        if model._action_actor and now < model._action_until:
            side, actor = model._action_actor[0], model._action_actor[1]
            for ent in model._teams.get(side, []):
                if ent is actor and ent.get("shown"):
                    ax = (ent["pos"][0] - 0.5) * 40.0
                    ay = (ent["pos"][1] - 0.5) * 20.0
                    trans.add_ring(ax, ay, 0.065, 0.48, 0.60, QColor("#ffd166"), segments=20, alpha=0.85)
        poss = getattr(model, "_possession", None)
        if poss in ("h", "a"):
            holder = model._carrier_entity(poss)
            if holder and holder.get("shown"):
                hx = (holder["pos"][0] - 0.5) * 40.0
                hy = (holder["pos"][1] - 0.5) * 20.0
                col = QColor(model._colors.get(poss, "#ffffff"))
                trans.add_ring(hx, hy, 0.06, 0.40, 0.48, col.lighter(125), segments=18, alpha=0.55)
    except Exception:
        pass
    # joueurs
    for side in ("h", "a"):
        key = (side, id((getattr(model, "_kits", {}) or {}).get(side)), str(model._colors.get(side)))
        palette = palette_cache.get(key)
        if palette is None:
            palette = _team_palette(model, side)
            if len(palette_cache) > 24:
                palette_cache.clear()
            palette_cache[key] = palette
        team = model._teams.get(side) or []
        for i, ent in enumerate(team):
            if not ent.get("shown"):
                continue
            off_slot = getattr(model, "_sent_off_slot", {}).get(side)
            if off_slot is not None and i == off_slot:
                continue
            _add_player(opaque, trans, model, side, ent, i, now, palette, _skin_color(ent, i, side))
    # arbitres sur les lignes de touche (suivent le ballon)
    try:
        for ri, (rx, ry) in enumerate(_referee_positions(model)):
            _add_referee(opaque, trans, rx, ry, now, ri)
    except Exception:
        pass
    # célébration : supporters debout qui lèvent les bras + confettis
    try:
        flash = getattr(model, "_goal_flash", None)
        goal_live = bool(flash and now < flash[1])
        crowd_fill = _model_fill(model)
        if goal_live:
            vtheme = _arena_theme(model, home, away)
            for i, sp in enumerate(_cheer_spots(vtheme["v1"], vtheme["v2"], crowd_fill)):
                s = sp["scale"]
                x, y, z = sp["x"], sp["y"], sp["z"]
                sh_z = z + 0.91 * s
                wave = math.sin(now * 11.0 + i * 1.3)
                arm_col = sp["shirt"].lighter(130)
                for sign in (-1.0, 1.0):
                    sh = (x + sign * 0.17 * s, y, sh_z)
                    hand = (x + sign * 0.27 * s, y - 0.02,
                            sh_z + (0.38 + 0.10 * wave) * s)
                    opaque.add_limb(sh, hand, 0.050 * s, 0.038 * s, arm_col,
                                    segments=3, cap=True)
            conf_cols = (home.lighter(145), away.lighter(145), QColor("#ffd166"),
                         QColor("#f8fbff"), QColor("#8fd8ff"), QColor("#ff9b7a"))
            for i in range(44):
                cx = -18.0 + 36.0 * ((i * 0.754877) % 1.0)
                cy = -10.0 + 22.0 * ((i * 0.569840) % 1.0)
                phase = (now * (0.45 + (i % 5) * 0.07) + i * 0.173) % 1.0
                cz = max(0.18, 7.2 * (1.0 - phase))
                cx += math.sin(now * 2.4 + i) * 0.40
                c = conf_cols[i % len(conf_cols)]
                ang = now * 3.0 + i
                dx = math.cos(ang) * 0.13
                dy = math.sin(ang) * 0.07
                trans.add_tri((cx - dx, cy - dy, cz), (cx + dx, cy + dy, cz + 0.04),
                              (cx - dy, cy + dx, cz - 0.06), c, (0, 0, 1), alpha=0.9)
                trans.add_tri((cx + dx, cy + dy, cz + 0.04), (cx - dy, cy + dx, cz - 0.06),
                              (cx + dx, cy - dy, cz + 0.02), c, (0, 0, 1), alpha=0.85)
    except Exception:
        pass
    # ballon
    try:
        bx = (float(model._ball["pos"][0]) - 0.5) * 40.0
        by = (float(model._ball["pos"][1]) - 0.5) * 20.0
        bz_n = _clamp(float(model._ball.get("z", 0.0) or 0.0), 0.0, 0.8)
        bz = 0.20 + bz_n * 2.0
        trans.add_disc(bx, by, 0.05, 0.24 - bz_n * 0.05, QColor("#000000"), segments=10,
                       alpha=0.30 - bz_n * 0.12)
        for tx, ty, stamp in list(getattr(model, "_ball_trail", []) or []):
            age = now - stamp
            if age < 0 or age >= 0.40:
                continue
            life = 1.0 - age / 0.40
            txw = (tx - 0.5) * 40.0; tyw = (ty - 0.5) * 20.0
            trans.add_disc(txw, tyw, 0.07, 0.16 + 0.12 * life, QColor("#dbe9fa"),
                           segments=8, alpha=0.34 * life)
        opaque.add_sphere(bx, by, bz, 0.22, QColor("#f8fbff"), segments=8, rings=5,
                          panel_color=QColor("#1c2636"))
    except Exception:
        pass
    return opaque, trans


class Pitch3DView(QOpenGLWidget):
    """Vue 3D OpenGL de la salle : terrain, tribunes, éclairage et joueurs stylisés."""

    fallback_requested = Signal(str)
    frame_tick = Signal()
    camera_changed = Signal(str)

    CAMERAS = ("tactique", "bord", "but")
    CAMERA_LABELS = {"tactique": "TACTIQUE", "bord": "BORD DE SALLE", "but": "DERRIÈRE LE BUT"}

    def __init__(self, model, parent=None):
        super().__init__(parent)
        self.model = model
        self.setObjectName("Pitch3D")
        self.setMinimumSize(420, 250)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setUpdateBehavior(QOpenGLWidget.PartialUpdate)
        self.gl_ok = False
        self.gl_failed = False
        self.fallback_reason = ""
        self._fallback_sent = False
        self._static_dirty = True
        self._static_vbo = None
        self._static_count = 0
        self._dyn_vbo = None
        self._trans_vbo = None
        self._prog = None
        self._gl = None
        self._palette_cache = {}
        self._camera_mode = "tactique"
        self._mvp = QMatrix4x4()
        self._view = QMatrix4x4()
        self._proj = QMatrix4x4()
        self._eye = QVector3D(0, -27, 24)
        self._cam_eye = None
        self._cam_center = None
        self._cam_fov = None
        self._cam_last = time.monotonic()
        self._aspect = 1.6
        self._clock = time.monotonic()
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        self._timer.timeout.connect(self._on_frame)
        self._frame_serial = 0

    # ------------------------------------------------------------------ cycle de vie
    def initializeGL(self):
        try:
            self._gl = QOpenGLFunctions()
            self._gl.initializeOpenGLFunctions()
            self._init_shaders()
            self._init_buffers()
            self.gl_ok = True
            self.gl_failed = False
            self._static_dirty = True
        except Exception as exc:
            self._fail("initialisation OpenGL : %s" % exc)

    def _init_shaders(self):
        prog = QOpenGLShaderProgram(self)
        vertex = """
        #version 330 core
        layout(location=0) in vec3 aPos;
        layout(location=1) in vec3 aNormal;
        layout(location=2) in vec4 aColor;
        uniform mat4 uMVP;
        out vec3 vNormal;
        out vec4 vColor;
        out vec3 vWorld;
        void main(){
            vNormal = aNormal;
            vColor = aColor;
            vWorld = aPos;
            gl_Position = uMVP * vec4(aPos, 1.0);
        }
        """
        fragment = """
        #version 330 core
        in vec3 vNormal;
        in vec4 vColor;
        in vec3 vWorld;
        uniform vec3 uLightDir;
        uniform vec3 uEye;
        out vec4 FragColor;
        void main(){
            vec3 n = normalize(vNormal);
            vec3 l = normalize(uLightDir);
            float diff = max(dot(n, l), 0.0);
            vec3 eyeDir = normalize(uEye - vWorld);
            float hemi = 0.44 + 0.10 * (n.z * 0.5 + 0.5);
            float light = hemi + 0.62 * diff;
            float rim = pow(1.0 - max(dot(n, eyeDir), 0.0), 2.2) * 0.16;
            vec3 h = normalize(l + eyeDir);
            float spec = pow(max(dot(n, h), 0.0), 26.0) * 0.16;
            vec3 col = vColor.rgb * light + vec3(spec) + vec3(rim);
            FragColor = vec4(col, vColor.a);
        }
        """
        if not prog.addShaderFromSourceCode(QOpenGLShader.Vertex, vertex):
            raise RuntimeError("shader vertex: " + str(prog.log()))
        if not prog.addShaderFromSourceCode(QOpenGLShader.Fragment, fragment):
            raise RuntimeError("shader fragment: " + str(prog.log()))
        if not prog.link():
            raise RuntimeError("link shader: " + str(prog.log()))
        self._prog = prog

    def _init_buffers(self):
        self._static_vbo = QOpenGLBuffer(QOpenGLBuffer.VertexBuffer)
        self._dyn_vbo = QOpenGLBuffer(QOpenGLBuffer.VertexBuffer)
        self._trans_vbo = QOpenGLBuffer(QOpenGLBuffer.VertexBuffer)
        for vbo in (self._static_vbo, self._dyn_vbo, self._trans_vbo):
            if not vbo.create():
                raise RuntimeError("buffer OpenGL non créé")
            vbo.setUsagePattern(QOpenGLBuffer.DynamicDraw if vbo is not self._static_vbo else QOpenGLBuffer.StaticDraw)

    def _fail(self, reason):
        self.gl_ok = False
        self.gl_failed = True
        self.fallback_reason = str(reason)
        try: self._timer.stop()
        except Exception: pass
        if not self._fallback_sent:
            self._fallback_sent = True
            try:
                QTimer.singleShot(0, lambda r=self.fallback_reason: self.fallback_requested.emit(r))
            except Exception:
                pass

    def start(self):
        if not self.gl_failed and not self._timer.isActive():
            self._timer.start()

    def stop(self):
        try: self._timer.stop()
        except Exception: pass

    def invalidate_scene(self):
        self._static_dirty = True
        self._palette_cache.clear()
        try: self.update()
        except Exception: pass

    def showEvent(self, event):
        super().showEvent(event)
        self.start()
        QTimer.singleShot(650, self._check_context)

    def hideEvent(self, event):
        self.stop()
        super().hideEvent(event)

    def _check_context(self):
        if self.gl_failed or self.gl_ok:
            return
        try:
            if not self.isValid():
                self._fail("contexte OpenGL indisponible")
        except Exception:
            pass

    def _on_frame(self):
        if not self.isVisible():
            return
        self._frame_serial += 1
        self.update()
        try: self.frame_tick.emit()
        except Exception:
            pass

    # ------------------------------------------------------------------ caméra
    def camera_label(self):
        return self.CAMERA_LABELS.get(self._camera_mode, "TACTIQUE")

    def set_camera_mode(self, mode):
        mode = str(mode or "tactique").lower()
        if mode not in self.CAMERAS:
            mode = "tactique"
        self._camera_mode = mode
        try: self.camera_changed.emit(self.camera_label())
        except Exception: pass
        try: self.update()
        except Exception: pass
        return self.camera_label()

    def cycle_camera(self):
        idx = self.CAMERAS.index(self._camera_mode) if self._camera_mode in self.CAMERAS else 0
        return self.set_camera_mode(self.CAMERAS[(idx + 1) % len(self.CAMERAS)])

    def _update_camera(self, now):
        w = max(1, self.width()); h = max(1, self.height())
        self._aspect = max(0.2, float(w) / float(h))
        bx, by = 0.5, 0.5
        try:
            bx = float(self.model._ball["pos"][0]); by = float(self.model._ball["pos"][1])
        except Exception:
            pass
        bwx = (bx - 0.5) * 40.0; bwy = (by - 0.5) * 20.0
        sway = math.sin(now * 0.35) * 0.12
        mode = self._camera_mode
        if mode == "bord":
            eye = (bwx * 0.12 + sway, -18.5, 10.0)
            center = (bwx * 0.08, bwy * 0.05 + 1.4, 1.5)
            fov = 48.0
        elif mode == "but":
            eye = (-28.0 + bwx * 0.05, bwy * 0.15 + sway, 9.8)
            center = (0.5, 0.0, 1.25)
            fov = 45.0
        else:
            eye = (bwx * 0.05 + sway * 0.6, -27.5, 24.0)
            center = (bwx * 0.035, bwy * 0.025 + 0.8, 2.5)
            fov = 44.0
        target_eye = QVector3D(*eye)
        target_center = QVector3D(*center)
        dt = max(0.001, min(0.08, now - getattr(self, "_cam_last", now)))
        self._cam_last = now
        if (self._cam_eye is None or self._cam_center is None or self._cam_fov is None
                or (target_eye - self._cam_eye).length() > 65.0):
            self._cam_eye = target_eye
            self._cam_center = target_center
            self._cam_fov = float(fov)
        else:
            k = 1.0 - math.exp(-6.0 * dt)
            self._cam_eye = QVector3D(
                self._cam_eye.x() + (target_eye.x() - self._cam_eye.x()) * k,
                self._cam_eye.y() + (target_eye.y() - self._cam_eye.y()) * k,
                self._cam_eye.z() + (target_eye.z() - self._cam_eye.z()) * k)
            self._cam_center = QVector3D(
                self._cam_center.x() + (target_center.x() - self._cam_center.x()) * k,
                self._cam_center.y() + (target_center.y() - self._cam_center.y()) * k,
                self._cam_center.z() + (target_center.z() - self._cam_center.z()) * k)
            self._cam_fov = self._cam_fov + (float(fov) - self._cam_fov) * k
        self._eye = QVector3D(self._cam_eye)
        self._view.setToIdentity()
        self._view.lookAt(self._eye, QVector3D(self._cam_center), QVector3D(0.0, 0.0, 1.0))
        self._proj.setToIdentity()
        self._proj.perspective(self._cam_fov, self._aspect, 0.5, 140.0)
        self._mvp = self._proj * self._view

    def project(self, x, y, z):
        """Projette un point monde vers l'écran (coordonnées logiques du widget)."""
        try:
            p = self._mvp.map(QVector3D(float(x), float(y), float(z)))
            if p.z() < -1.0 or p.z() > 1.0:
                return None
            sx = (p.x() * 0.5 + 0.5) * self.width()
            sy = (0.5 - p.y() * 0.5) * self.height()
            if sx < -80 or sy < -80 or sx > self.width() + 80 or sy > self.height() + 80:
                return None
            return sx, sy
        except Exception:
            return None

    # ------------------------------------------------------------------ rendu GL
    def _upload(self, vbo, builder, usage_dynamic=True):
        data = builder.data()
        if not data:
            vbo.bind()
            vbo.allocate(b"", 0)
            vbo.release()
            return 0
        vbo.bind()
        vbo.allocate(data, len(data))
        vbo.release()
        return builder.vertex_count()

    def _draw(self, vbo, count):
        if count <= 0 or self._prog is None or self._gl is None:
            return
        prog = self._prog
        vbo.bind()
        prog.enableAttributeArray(0)
        prog.enableAttributeArray(1)
        prog.enableAttributeArray(2)
        stride = 40
        prog.setAttributeBuffer(0, GL_FLOAT, 0, 3, stride)
        prog.setAttributeBuffer(1, GL_FLOAT, 12, 3, stride)
        prog.setAttributeBuffer(2, GL_FLOAT, 24, 4, stride)
        self._gl.glDrawArrays(GL_TRIANGLES, 0, int(count))
        prog.disableAttributeArray(0)
        prog.disableAttributeArray(1)
        prog.disableAttributeArray(2)
        vbo.release()

    def paintGL(self):
        gl = self._gl
        if not self.gl_ok or gl is None or self._prog is None:
            try:
                if gl is not None:
                    gl.glClearColor(0.02, 0.035, 0.06, 1.0)
                    gl.glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
            except Exception:
                pass
            return
        try:
            f = gl
            f.glViewport(0, 0, max(1, int(self.width() * self.devicePixelRatioF())),
                         max(1, int(self.height() * self.devicePixelRatioF())))
            f.glClearColor(0.018, 0.030, 0.052, 1.0)
            f.glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
            f.glEnable(GL_DEPTH_TEST)
            f.glDepthFunc(GL_LEQUAL)
            f.glDisable(0x0B44)  # GL_CULL_FACE
            now = time.monotonic()
            self._update_camera(now)
            if self._static_dirty or self._static_vbo is None or self._static_count == 0:
                static = _build_static_mesh(self.model)
                self._static_count = self._upload(self._static_vbo, static, usage_dynamic=False)
                self._static_dirty = False
            dyn, trans = _build_dynamic_mesh(self.model, now, self._palette_cache)
            dyn_count = self._upload(self._dyn_vbo, dyn, usage_dynamic=True)
            trans_count = self._upload(self._trans_vbo, trans, usage_dynamic=True)
            prog = self._prog
            prog.bind()
            prog.setUniformValue("uMVP", self._mvp)
            prog.setUniformValue("uLightDir", QVector3D(0.38, -0.58, 0.72).normalized())
            prog.setUniformValue("uEye", self._eye)
            self._draw(self._static_vbo, self._static_count)
            if trans_count > 0:
                f.glEnable(GL_BLEND)
                f.glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
                f.glDepthMask(False)
                self._draw(self._trans_vbo, trans_count)
                f.glDepthMask(True)
                f.glDisable(GL_BLEND)
            self._draw(self._dyn_vbo, dyn_count)
            prog.release()
        except Exception as exc:
            try:
                print("[pitch3d] paint:", exc, file=sys.stderr)
            except Exception:
                pass
            self._fail("rendu OpenGL : %s" % exc)

    def resizeGL(self, w, h):
        self._aspect = max(0.2, float(w) / max(1, h))


class Pitch3DOverlay(QWidget):
    """HUD transparent par-dessus la vue 3D : numéros, phases, but et ambiance."""

    def __init__(self, view, parent=None):
        super().__init__(parent)
        self.view = view
        self.model = view.model
        self._font_cache = {}
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setStyleSheet("background:transparent;")
        try:
            view.frame_tick.connect(self.update)
        except Exception:
            pass

    def _font(self, px, bold=True):
        key = (int(max(6, px)), bool(bold))
        f = self._font_cache.get(key)
        if f is None:
            f = QFont(self.font()); f.setPixelSize(key[0]); f.setBold(key[1])
            if len(self._font_cache) > 64:
                self._font_cache.clear()
            self._font_cache[key] = f
        return f

    def paintEvent(self, event):
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing, True)
            w, h = float(self.width()), float(self.height())
            if w < 20 or h < 20:
                p.end(); return
            model = self.model
            now = time.monotonic()
            # halos de projecteurs (intensité liée à l'éclairage de la salle) + vignettage
            try:
                _lv = getattr(model, "_arena_lighting", 1) or 1
                _lv = max(1, min(8, int(_lv)))
            except Exception:
                _lv = 1
            _ga = 40 + 6 * _lv
            _gb = 10 + 2 * _lv
            for cx in (w * 0.08, w * 0.92):
                glow = QRadialGradient(QPointF(cx, -h * 0.05), h * 0.72)
                glow.setColorAt(0.0, QColor(190, 225, 255, min(150, _ga)))
                glow.setColorAt(0.35, QColor(120, 190, 255, min(90, _gb)))
                glow.setColorAt(1.0, QColor(120, 190, 255, 0))
                p.setPen(Qt.NoPen); p.setBrush(glow)
                p.drawEllipse(QPointF(cx, -h * 0.05), h * 0.72, h * 0.72)
            vign = QRadialGradient(QPointF(w * 0.5, h * 0.48), max(w, h) * 0.72)
            vign.setColorAt(0.0, QColor(0, 0, 0, 0)); vign.setColorAt(0.72, QColor(0, 0, 0, 16))
            vign.setColorAt(1.0, QColor(0, 0, 0, 150))
            p.setPen(Qt.NoPen); p.setBrush(vign); p.drawRect(QRectF(0, 0, w, h))
            # fines particules lumineuses qui flottent dans les faisceaux
            try:
                p.setPen(Qt.NoPen)
                for k in range(16):
                    px = w * (0.10 + 0.80 * ((k * 0.6180339) % 1.0)) + math.sin(now * 0.65 + k * 1.3) * w * 0.010
                    py = h * (0.08 + 0.68 * ((k * 0.381966) % 1.0)) + math.cos(now * 0.48 + k * 0.9) * h * 0.018
                    a = int(18 + 24 * (0.5 + 0.5 * math.sin(now * 1.5 + k * 1.7)))
                    p.setBrush(QColor(214, 234, 255, a))
                    rr = 0.9 + (0.7 if k % 4 == 0 else 0.0)
                    p.drawEllipse(QPointF(px, py), rr, rr)
            except Exception:
                pass
            # numéros des joueurs projetés
            self._paint_player_badges(p, w, h, now)
            # sponsors peints sur les panneaux LED et bandeaux, HUD d'ambiance
            self._paint_arena_branding(p, w, h)
            self._paint_atmosphere_hud(p, w, h)
            self._paint_mini_scoreboard(p, w, h)
            # phare de phase, action, but et phase de match
            self._paint_action_chip(p, w, h, now)
            self._paint_phase_badge(p, w, h)
            self._paint_goal_overlay(p, w, h, now)
            self._paint_match_phase(p, w, h)
            # repère caméra discret
            try:
                cam = self.view.camera_label()
                f = QFont(self.font()); f.setPixelSize(max(7, int(h * 0.018))); f.setBold(True); p.setFont(f)
                txt = f"CAMÉRA 3D  •  {cam}"
                pad_x, pad_y = 10, 4
                fm = QFontMetrics(f)
                box = QRectF(w - fm.horizontalAdvance(txt) - pad_x * 2 - 10, h - fm.height() - pad_y * 2 - 10,
                             fm.horizontalAdvance(txt) + pad_x * 2, fm.height() + pad_y * 2)
                p.setPen(Qt.NoPen); p.setBrush(QColor(6, 12, 22, 165)); p.drawRoundedRect(box, 7, 7)
                p.setPen(QColor(190, 210, 234, 220)); p.drawText(box, Qt.AlignCenter, txt)
            except Exception:
                pass
            p.end()
        except Exception:
            pass

    def _panel_text(self, p, corners, text, fg, shadow=True, max_px=28, height_factor=0.48, min_px=6):
        """Texte projeté sur un panneau 3D (panneau LED, bandeau mural)."""
        try:
            view = self.view
            proj = []
            for (x, y, z) in corners:
                pr = view.project(x, y, z)
                if pr is None:
                    return
                proj.append(pr)
            cx = sum(pt[0] for pt in proj) / 4.0
            cy = sum(pt[1] for pt in proj) / 4.0
            w_top = math.hypot(proj[1][0] - proj[0][0], proj[1][1] - proj[0][1])
            w_bot = math.hypot(proj[2][0] - proj[3][0], proj[2][1] - proj[3][1])
            h_left = math.hypot(proj[3][0] - proj[0][0], proj[3][1] - proj[0][1])
            h_right = math.hypot(proj[2][0] - proj[1][0], proj[2][1] - proj[1][1])
            panel_w = max(w_top, w_bot)
            panel_h = max(h_left, h_right)
            if panel_w < 24 or panel_h < 5:
                return
            angle = math.degrees(math.atan2(proj[1][1] - proj[0][1],
                                           proj[1][0] - proj[0][0]))
            while angle > 90.0:
                angle -= 180.0
            while angle < -90.0:
                angle += 180.0
            px = max(min_px, min(max_px, int(panel_h * height_factor)))
            font = QFont(self.font()); font.setBold(True); font.setPixelSize(px)
            fm = QFontMetrics(font)
            tw = fm.horizontalAdvance(text)
            if tw > panel_w * 0.86 and tw > 0:
                px = max(5, int(px * panel_w * 0.86 / float(tw)))
                font.setPixelSize(px); fm = QFontMetrics(font)
                tw = fm.horizontalAdvance(text)
            if px < 5:
                return
            p.save()
            p.translate(cx, cy)
            if abs(angle) > 2.0 and abs(angle) < 62.0:
                p.rotate(angle)
            rect = QRectF(-tw / 2.0 - 2, -fm.height() / 2.0 - 1,
                          tw + 4, fm.height() + 2)
            p.setFont(font)
            if shadow:
                p.setPen(QColor(0, 0, 0, 160))
                p.drawText(rect.translated(1.0, 1.2), Qt.AlignCenter, text)
            p.setPen(fg)
            p.drawText(rect, Qt.AlignCenter, text)
            p.restore()
        except Exception:
            pass

    def _paint_arena_branding(self, p, w, h):
        """Sponsors du club et identité de la salle (enseigne, écusson, écrans, loge VIP)."""
        try:
            view = self.view
            model = self.model
            if not getattr(view, "gl_ok", False):
                return
            home = QColor((model._colors or {}).get("h", "#2f6fed"))
            away = QColor((model._colors or {}).get("a", "#f0a34e"))
            theme = _arena_theme(model, home, away)
            sponsors = list(getattr(model, "_sponsors", ()) or ())
            if sponsors:
                n = len(sponsors)
                # bandeaux muraux du fond
                for i, bx in enumerate(_BANNER_X):
                    name = str(sponsors[(i + 1) % n])
                    c = _sponsor_color(name, i + 2)
                    fg = QColor("#0b1220") if c.lightness() > 150 else QColor("#ffffff")
                    self._panel_text(p, ((bx - 2.1, 21.84, 6.82), (bx + 2.1, 21.84, 6.82),
                                         (bx + 2.1, 21.84, 5.88), (bx - 2.1, 21.84, 5.88)),
                                     name.upper(), fg, shadow=False)
                # panneaux LED côté fond et côté caméra
                for y_face, xs, off in ((11.61, _SPONSOR_BACK_X, 0),
                                        (-11.61, _SPONSOR_FRONT_X, 2)):
                    for i, sx in enumerate(xs):
                        name = str(sponsors[(i + off) % n])
                        c = _sponsor_color(name, i + off)
                        fg = QColor("#07111d") if c.lightness() > 155 else QColor("#f8fbff")
                        self._panel_text(p, ((sx - 0.84, y_face, 0.72), (sx + 0.84, y_face, 0.72),
                                             (sx + 0.84, y_face, 0.24), (sx - 0.84, y_face, 0.24)),
                                         name.upper(), fg, shadow=False)
                # panneaux LED latéraux
                for x_face, sign in ((22.11, 1.0), (-22.11, -1.0)):
                    for i, sy in enumerate(_SPONSOR_SIDE_Y):
                        off = 1 if sign < 0 else 3
                        name = str(sponsors[(i + off) % n])
                        c = _sponsor_color(name, i + 5)
                        fg = QColor("#07111d") if c.lightness() > 155 else QColor("#f8fbff")
                        self._panel_text(p, ((x_face, sy - 0.84, 0.72), (x_face, sy + 0.84, 0.72),
                                             (x_face, sy + 0.84, 0.24), (x_face, sy - 0.84, 0.24)),
                                         name.upper(), fg, shadow=False)
            # --- identité du club hôte (notre arène ou celle de l'adversaire à l'extérieur)
            initials = theme["initials"] or "".join(x[0] for x in str(theme["club"] or "").split()[:2]).upper() or "FC"
            name = str(theme["name"] or theme["club"] or "").strip().upper()
            if name:
                self._panel_text(p, ((-9.8, 21.80, 8.34), (9.8, 21.80, 8.34),
                                     (9.8, 21.80, 7.64), (-9.8, 21.80, 7.64)),
                                 name[:24], QColor("#f6faff"), shadow=True,
                                 max_px=max(10, int(h * 0.045)), height_factor=1.15, min_px=7)
            for sgn in (-1, 1):
                bx = sgn * 12.55
                self._panel_text(p, ((bx - 0.50, 21.80, 8.36), (bx + 0.50, 21.80, 8.36),
                                     (bx + 0.50, 21.80, 7.68), (bx - 0.50, 21.80, 7.68)),
                                 initials[:2], QColor("#fff4d0"), shadow=False,
                                 max_px=max(9, int(h * 0.028)), height_factor=1.05, min_px=6)
            for sgn in (-1, 1):
                x_face = sgn * 31.31
                if theme["video"] > 0:
                    txt = (initials + "  •  DIRECT") if initials else "DIRECT"
                    fg = QColor("#f4fbff")
                else:
                    txt = (theme["club"] or name or initials)[:18].upper()
                    fg = QColor("#cfe0f4")
                if txt:
                    self._panel_text(p, ((x_face, -5.4, 7.82), (x_face, 5.4, 7.82),
                                         (x_face, 5.4, 5.86), (x_face, -5.4, 5.86)),
                                     txt, fg, shadow=bool(theme["video"] > 0))
            if theme["vip"]:
                self._panel_text(p, ((-5.6, 14.05, 3.20), (5.6, 14.05, 3.20),
                                     (5.6, 14.05, 2.60), (-5.6, 14.05, 2.60)),
                                 "LOGE VIP", QColor("#ffe7a8"), shadow=True)
        except Exception:
            pass

    def _paint_atmosphere_hud(self, p, w, h):
        """HUD ambiance : salle (écusson, niveau, étoiles), affluence et partenaires."""
        try:
            model = self.model
            att = getattr(model, "_attendance", None)
            cap = getattr(model, "_capacity", None)
            arena = str(getattr(model, "_arena_name", "") or "").strip()
            sponsors = list(getattr(model, "_sponsors", ()) or ())
            if not att and not arena and not sponsors:
                return
            home = QColor((model._colors or {}).get("h", "#2f6fed"))
            away = QColor((model._colors or {}).get("a", "#f0a34e"))
            theme = _arena_theme(model, home, away)
            v1, v2 = theme["v1"], theme["v2"]
            has_theme = bool(getattr(model, "_arena_colors", None) or theme["club"] or theme["name"]
                             or theme["level"] > 1 or theme["vip"] or theme["video"] > 0)
            if has_theme and (arena or theme["level"] > 1 or theme["vip"] or theme["video"] > 0):
                ft = self._font(max(8, int(h * 0.028)), True)
                fs = self._font(max(7, int(h * 0.022)), True)
                fmb = QFontMetrics(ft); fms = QFontMetrics(fs)
                title = (arena or theme["name"] or theme["club"] or "SALLE").upper()[:24]
                lvl_txt = f"NIV. {theme['level']}/8"
                sub_txt = ""
                if att and cap:
                    pct = int(round(att * 100.0 / max(1, cap)))
                    sub_txt = f"AFFLUENCE {att:,} / {cap:,} ({pct} %)".replace(",", " ")
                crest = 22.0; gap = 7.0
                star_sz = max(8.0, float(int(h * 0.023)))
                stars_w = star_sz * 1.06 * 5.0
                max_title = max(36.0, w - 20.0 - 24.0 - crest - gap * 3.0 - fms.horizontalAdvance(lvl_txt) - stars_w)
                if fmb.horizontalAdvance(title) > max_title:
                    title = fmb.elidedText(title, Qt.ElideRight, int(max_title))
                title_w = fmb.horizontalAdvance(title)
                lvl_w = fms.horizontalAdvance(lvl_txt) + 12.0
                top_w = crest + gap + title_w + gap + lvl_w + gap + stars_w
                sub_w = fms.horizontalAdvance(sub_txt) if sub_txt else 0.0
                card_w = min(w - 16.0, max(top_w, sub_w) + 24.0)
                card_h = 8.0 + crest + ((4.0 + fms.height() + 3.0 + 3.0 + 7.0) if sub_txt else 6.0)
                box = QRectF(w - card_w - 10.0, 10.0, card_w, card_h)
                bg = QLinearGradient(box.topLeft(), box.bottomRight())
                bg.setColorAt(0.0, QColor(11, 22, 38, 226))
                bg.setColorAt(0.55, QColor(8, 17, 30, 216))
                bg.setColorAt(1.0, QColor(6, 12, 22, 226))
                p.setPen(QPen(QColor(v1.red(), v1.green(), v1.blue(), 155), 1.0))
                p.setBrush(bg); p.drawRoundedRect(box, 9, 9)
                p.setPen(QPen(QColor(v1.red(), v1.green(), v1.blue(), 230), 2.0))
                p.drawLine(QPointF(box.left() + 9, box.top() + 1.5), QPointF(box.left() + 52, box.top() + 1.5))
                x0 = box.left() + 11.0; y0 = box.top() + 8.0
                crest_rect = QRectF(x0, y0, crest, crest)
                cg = QLinearGradient(crest_rect.topLeft(), crest_rect.bottomRight())
                cg.setColorAt(0.0, v1.lighter(128)); cg.setColorAt(1.0, v2)
                p.setPen(QPen(QColor(255, 226, 150, 225), 1.3)); p.setBrush(cg)
                p.drawRoundedRect(crest_rect, 6, 6)
                initials = theme["initials"] or "".join(x[0] for x in str(theme["club"] or title).split()[:2]).upper() or "FC"
                fi = QFont(self.font()); fi.setPixelSize(max(7, int(crest * 0.46))); fi.setBold(True); p.setFont(fi)
                p.setPen(QColor("#fff8e8")); p.drawText(crest_rect, Qt.AlignCenter, initials[:2])
                tx = x0 + crest + gap
                p.setFont(ft); p.setPen(QColor("#f6faff"))
                p.drawText(QRectF(tx, y0, title_w + 2, crest), Qt.AlignVCenter | Qt.AlignLeft, title)
                lx = tx + title_w + gap
                lvl_rect = QRectF(lx, y0 + (crest - fms.height() - 6.0) / 2.0, lvl_w, fms.height() + 6.0)
                p.setPen(Qt.NoPen); p.setBrush(QColor(v1.red(), v1.green(), v1.blue(), 85))
                p.drawRoundedRect(lvl_rect, 6, 6)
                p.setFont(fs); p.setPen(QColor("#eef6ff")); p.drawText(lvl_rect, Qt.AlignCenter, lvl_txt)
                sx0 = lx + lvl_w + gap
                sy0 = y0 + (crest - star_sz) / 2.0
                for i in range(5):
                    cx = sx0 + star_sz * 1.06 * i + star_sz * 0.5
                    cy = sy0 + star_sz * 0.5
                    path = QPainterPath()
                    for k in range(10):
                        ang = -math.pi / 2.0 + k * math.pi / 5.0
                        rr = star_sz * 0.5 if k % 2 == 0 else star_sz * 0.21
                        px = cx + math.cos(ang) * rr; py = cy + math.sin(ang) * rr
                        if k == 0: path.moveTo(px, py)
                        else: path.lineTo(px, py)
                    path.closeSubpath()
                    p.setPen(QPen(QColor(150, 176, 206, 160), 0.8)); p.setBrush(QColor(12, 22, 36, 205))
                    p.drawPath(path)
                    fill = max(0.0, min(1.0, theme["rating"] - i))
                    if fill > 0.01:
                        p.save(); p.setClipRect(QRectF(cx - star_sz * 0.55, cy - star_sz * 0.55, star_sz * 1.1 * fill, star_sz * 1.1))
                        p.setPen(Qt.NoPen); p.setBrush(QColor("#ffd166")); p.drawPath(path); p.restore()
                if sub_txt:
                    p.setFont(fs); p.setPen(QColor("#c9dbef"))
                    y_sub = y0 + crest + 4.0
                    p.drawText(QRectF(x0, y_sub, card_w - 22.0, fms.height()), Qt.AlignVCenter | Qt.AlignLeft, sub_txt)
                    bar = QRectF(x0, y_sub + fms.height() + 3.0, card_w - 22.0, 3.0)
                    p.setPen(Qt.NoPen); p.setBrush(QColor(255, 255, 255, 36)); p.drawRoundedRect(bar, 1.5, 1.5)
                    frac = max(0.03, min(1.0, float(att) / float(max(1, cap))))
                    p.setBrush(v1.lighter(130)); p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * frac, bar.height()), 1.5, 1.5)
            else:
                f = QFont(self.font()); f.setPixelSize(max(7, int(h * 0.022))); f.setBold(True)
                fm = QFontMetrics(f); p.setFont(f)
                lines = []
                if arena:
                    lines.append(arena.upper()[:28])
                if att and cap:
                    pct = int(round(att * 100.0 / max(1, cap)))
                    lines.append(f"AFFLUENCE {att:,} / {cap:,} ({pct} %)".replace(",", " "))
                if lines:
                    txt = "  •  ".join(lines)
                    tw = fm.horizontalAdvance(txt)
                    box = QRectF(w - tw - 30, 10, tw + 20, fm.height() + 10)
                    p.setPen(QPen(QColor(255, 255, 255, 45), 1.0))
                    p.setBrush(QColor(6, 12, 22, 190))
                    p.drawRoundedRect(box, 7, 7)
                    p.setPen(QColor("#e4eefb")); p.drawText(box, Qt.AlignCenter, txt)
                    if att and cap:
                        bar = QRectF(box.left() + 10, box.bottom() + 2, tw, 3.0)
                        p.setPen(Qt.NoPen); p.setBrush(QColor(12, 20, 34, 210)); p.drawRoundedRect(bar, 1.5, 1.5)
                        frac = max(0.03, min(1.0, att / float(max(1, cap))))
                        p.setBrush(v1.lighter(120)); p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * frac, bar.height()), 1.5, 1.5)
            if sponsors:
                st = "PARTENAIRES  •  " + "  •  ".join(str(s).upper() for s in sponsors[:3])
                f2 = QFont(self.font()); f2.setPixelSize(max(7, int(h * 0.020))); f2.setBold(True)
                fm2 = QFontMetrics(f2); tw2 = fm2.horizontalAdvance(st)
                box2 = QRectF(10, h - fm2.height() - 22, tw2 + 20, fm2.height() + 10)
                p.setFont(f2); p.setPen(Qt.NoPen); p.setBrush(QColor(6, 12, 22, 175))
                p.drawRoundedRect(box2, 7, 7)
                p.setPen(QColor("#cfe0f4")); p.drawText(box2, Qt.AlignCenter, st)
        except Exception:
            pass

    def _paint_mini_scoreboard(self, p, w, h):
        """Petit tableau d'affichage intégré en haut au centre de la salle 3D."""
        try:
            if w < 760:
                return
            model = self.model
            names = list(getattr(model, "_names", ("DOMICILE", "EXTÉRIEUR")) or ("DOMICILE", "EXTÉRIEUR"))
            while len(names) < 2:
                names.append("—")
            colors = getattr(model, "_colors", {}) or {}
            score = getattr(model, "_score", (0, 0)) or (0, 0)
            clock = str(getattr(model, "_clock", "00:00") or "00:00")

            def initials(n):
                parts = [x for x in str(n or "").split() if x]
                return ("".join(x[0] for x in parts[:2]) or "FC").upper()

            fh = self._font(max(7, int(h * 0.021)), True)
            fs = self._font(max(11, int(h * 0.040)), True)
            fmh = QFontMetrics(fh); fms = QFontMetrics(fs)
            sc_txt = f"{int(score[0])}  —  {int(score[1])}"
            sw = fms.horizontalAdvance(sc_txt)
            badge = max(18.0, min(24.0, h * 0.058))
            gap = 6.0; pad = 9.0
            box_w = pad * 2.0 + badge * 2.0 + gap * 2.0 + max(sw + 4.0, 38.0)
            box_h = fms.height() + fmh.height() + 10.0
            box = QRectF(w * 0.5 - box_w / 2.0, 8.0, box_w, box_h)
            bg = QLinearGradient(box.topLeft(), box.bottomLeft())
            bg.setColorAt(0.0, QColor(11, 20, 34, 228)); bg.setColorAt(1.0, QColor(5, 10, 18, 218))
            p.setPen(QPen(QColor(255, 255, 255, 46), 1.0)); p.setBrush(bg); p.drawRoundedRect(box, 9, 9)
            p.setPen(QPen(QColor(255, 214, 120, 165), 1.6))
            p.drawLine(QPointF(box.left() + 16, box.top() + 1.2), QPointF(box.right() - 16, box.top() + 1.2))
            cy = box.center().y()
            for idx, (side, xl) in enumerate((("h", box.left() + pad), ("a", box.right() - pad - badge))):
                col = QColor(colors.get(side, "#2f6fed"))
                if not col.isValid():
                    col = QColor("#2f6fed")
                br = QRectF(xl, cy - badge / 2.0, badge, badge)
                cg = QLinearGradient(br.topLeft(), br.bottomRight())
                cg.setColorAt(0.0, col.lighter(145)); cg.setColorAt(1.0, col.darker(140))
                p.setPen(QPen(col.lighter(168), 1.1)); p.setBrush(cg); p.drawRoundedRect(br, 5, 5)
                fi = self._font(max(7, int(badge * 0.45)), True)
                p.setFont(fi); p.setPen(QColor("#fffaf0"))
                p.drawText(br, Qt.AlignCenter, initials(names[idx])[:2])
            mid_x = box.left() + pad + badge + gap
            mid_w = box.width() - 2.0 * (pad + badge + gap)
            p.setFont(fs); p.setPen(QColor("#f8fbff"))
            score_rect = QRectF(mid_x, box.top() + 3.0, mid_w, fms.height() + 1.0)
            p.drawText(score_rect, Qt.AlignCenter, sc_txt)
            p.setFont(fh); p.setPen(QColor("#c9b8ff"))
            clock_rect = QRectF(mid_x, score_rect.bottom() - 1.0, mid_w, fmh.height() + 1.0)
            p.drawText(clock_rect, Qt.AlignCenter, clock)
        except Exception:
            pass

    def _paint_player_badges(self, p, w, h, now):
        model = self.model; view = self.view
        if not getattr(view, "gl_ok", False):
            return
        radius = max(8.0, h * 0.018)
        font = QFont(self.font()); font.setPixelSize(max(7, int(radius * 1.15))); font.setBold(True)
        p.setFont(font); fm = QFontMetrics(font)
        focus_ent = None
        try:
            if getattr(model, "_action_actor", None) and now < getattr(model, "_action_until", 0.0):
                focus_ent = model._action_actor[1]
            if focus_ent is None and getattr(model, "_possession", None) in ("h", "a"):
                focus_ent = model._carrier_entity(model._possession)
        except Exception:
            focus_ent = None
        for side in ("h", "a"):
            col = QColor(model._colors.get(side, "#ffffff"))
            if not col.isValid(): col = QColor("#ffffff")
            for i, ent in enumerate(model._teams.get(side) or []):
                if not ent.get("shown"):
                    continue
                off_slot = getattr(model, "_sent_off_slot", {}).get(side)
                if off_slot is not None and i == off_slot:
                    continue
                x = (ent["pos"][0] - 0.5) * 40.0
                y = (ent["pos"][1] - 0.5) * 20.0
                proj = view.project(x, y, 1.96)
                if not proj:
                    continue
                sx, sy = proj
                txt = str(ent.get("number") or "•")
                r = radius * (1.12 if ent.get("gk") else 1.0)
                p.setPen(QPen(QColor("#ffd36e") if ent.get("gk") else col.lighter(145), 1.6))
                p.setBrush(QColor(8, 13, 22, 205))
                if side == "h":
                    p.drawEllipse(QPointF(sx, sy), r, r)
                else:
                    p.drawPolygon(QPolygonF([QPointF(sx, sy - r), QPointF(sx + r, sy),
                                             QPointF(sx, sy + r), QPointF(sx - r, sy)]))
                p.setPen(QColor("#ffffff"))
                p.setFont(font)
                p.drawText(QRectF(sx - r - 2, sy - r, r * 2 + 4, r * 2), Qt.AlignCenter, txt)
                if ent is focus_ent:
                    try:
                        full_name = str(ent.get("name") or "").strip()
                        short = full_name.split()[-1].upper() if full_name else ""
                    except Exception:
                        short = ""
                    if short:
                        fn = QFont(self.font()); fn.setPixelSize(max(7, int(radius * 0.92))); fn.setBold(True)
                        fmn = QFontMetrics(fn); tw = fmn.horizontalAdvance(short)
                        pill = QRectF(sx - tw / 2.0 - 7, sy - r - radius * 1.65, tw + 14, radius * 2.25)
                        if pill.top() < 3:
                            pill.moveTop(sy + r + radius * 0.45)
                        p.setFont(fn)
                        p.setPen(QPen(col.lighter(145), 1.0))
                        p.setBrush(QColor(6, 12, 22, 210))
                        p.drawRoundedRect(pill, pill.height() / 2.0, pill.height() / 2.0)
                        p.setPen(QColor("#ffffff")); p.drawText(pill, Qt.AlignCenter, short)

    def _paint_action_chip(self, p, w, h, now):
        model = self.model
        ev = getattr(model, "_last_event", None)
        if not ev:
            return
        try:
            if model._goal_flash and model._goal_flash[1] > now:
                return
        except Exception:
            pass
        label, side, until = ev[:3]
        remaining = until - now
        if remaining <= 0:
            model._last_event = None; model._last_event_detail = ""
            return
        started = ev[3] if len(ev) > 3 else (until - MARKER_MS / 1000.0)
        detail = str(getattr(model, "_last_event_detail", "") or "").strip()
        if len(detail) > 50:
            detail = detail[:48] + "…"
        col = QColor(model._colors.get(side, "#8fa2b8"))
        fade_in = min(1.0, max(0.0, (now - started) / 0.12))
        fade_out = min(1.0, max(0.0, remaining / 0.35))
        alpha = int(255 * fade_in * fade_out)
        label_px = max(10, int(h / 24.0)); detail_px = max(8, int(h / 36.0))
        fl = QFont(self.font()); fl.setPixelSize(label_px); fl.setBold(True)
        fd = QFont(self.font()); fd.setPixelSize(detail_px)
        fml = QFontMetrics(fl); fmd = QFontMetrics(fd)
        text_w = max(fml.horizontalAdvance(label), fmd.horizontalAdvance(detail) if detail else 0)
        pad = max(8, int(h / 48.0))
        box_w = min(w * 0.86, text_w + pad * 4 + 12)
        box_h = pad * 2 + label_px + (detail_px + 3 if detail else 0)
        box = QRectF(w / 2.0 - box_w / 2.0, h * 0.025, box_w, box_h)
        p.setPen(Qt.NoPen); p.setBrush(QColor(7, 12, 22, int(205 * alpha / 255)))
        p.drawRoundedRect(box, box_h / 2.6, box_h / 2.6)
        border = QColor(col); border.setAlpha(int(210 * alpha / 255))
        p.setPen(QPen(border, 1.4)); p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(box.adjusted(1, 1, -1, -1), box_h / 2.6, box_h / 2.6)
        p.setFont(fl); p.setPen(QColor(255, 255, 255, int(242 * alpha / 255)))
        p.drawText(QRectF(box.left() + pad * 2, box.top() + pad * 0.6, box.width() - pad * 4, label_px + 2),
                   Qt.AlignCenter, label)
        if detail:
            p.setFont(fd); p.setPen(QColor(col).lighter(140))
            p.drawText(QRectF(box.left() + pad * 2, box.top() + pad * 0.6 + label_px + 1,
                              box.width() - pad * 4, detail_px + 4), Qt.AlignCenter, detail)

    def _paint_phase_badge(self, p, w, h):
        model = self.model
        if getattr(model, "_phase", "") != "live":
            return
        phase = getattr(model, "_build_phase", "build_mid") or "build_mid"
        labels = {"build_low": "CONSTRUCTION BASSE", "build_mid": "CONSTRUCTION",
                  "progress": "PROGRESSION", "final_third": "DERNIER TIERS",
                  "transition": "TRANSITION", "set_piece": "PHASE ARRÊTÉE",
                  "kickoff": "COUP D'ENVOI", "defend": "BLOC DÉFENSIF"}
        label = labels.get(phase, "CONSTRUCTION")
        side = getattr(model, "_build_phase_side", "h")
        if side not in ("h", "a"): side = "h"
        col = QColor(model._colors.get(side, "#8fa2b8"))
        f = QFont(self.font()); f.setPixelSize(max(7, int(h * 0.020))); f.setBold(True)
        p.setFont(f); fm = QFontMetrics(f)
        box = QRectF(12, 12, fm.horizontalAdvance(label) + 20, fm.height() + 10)
        p.setPen(QPen(QColor(255, 255, 255, 42), 1.0))
        p.setBrush(QColor(8, 15, 27, 195)); p.drawRoundedRect(box, 7, 7)
        p.setPen(QPen(col)); p.drawText(box, Qt.AlignCenter, label)

    def _paint_goal_overlay(self, p, w, h, now):
        model = self.model
        flash = getattr(model, "_goal_flash", None)
        if not flash:
            return
        side, until = flash[0], flash[1]
        if until <= now:
            try:
                model._goal_flash = None; model._goal_info = None
            except Exception:
                pass
            return
        prog = 1.0 - max(0.0, min(1.0, (until - now) * 1000.0 / FLASH_MS))
        col = QColor(model._colors.get(side, "#ffffff"))
        # liseré lumineux du côté du but
        bar = QColor(col); bar.setAlpha(int(120 * (1.0 - prog) + 35))
        if model._side_attacks_right(side):
            p.fillRect(QRectF(w * 0.80, 0, w * 0.20, h), bar)
        else:
            p.fillRect(QRectF(0, 0, w * 0.20, h), bar)
        # popup central
        names = getattr(model, "_names", ("DOMICILE", "EXTÉRIEUR"))
        club = str(names[0] if side == "h" else names[1])
        scorer = ""
        info = getattr(model, "_goal_info", None)
        if info:
            scorer = str(info[0] or "")
            if scorer == "BUT": scorer = ""
        head = "BUT !   " + club
        blink = (int(now * 3.0) % 2) == 0
        f = QFont(self.font()); f.setPixelSize(max(18, int(h * 0.060))); f.setBold(True)
        fm = QFontMetrics(f)
        head_w = min(w * 0.84, fm.horizontalAdvance(head) + 44)
        fs = QFont(self.font()); fs.setPixelSize(max(12, int(h * 0.034))); fs.setBold(True)
        fsm = QFontMetrics(fs)
        who_w = min(w * 0.80, fsm.horizontalAdvance(scorer) + 44) if scorer else 0
        box_w = max(head_w, who_w)
        box_h = fm.height() + (fsm.height() + 6 if scorer else 0) + 28
        box = QRectF(w / 2.0 - box_w / 2.0, h * 0.36, box_w, box_h)
        p.setPen(Qt.NoPen); p.setBrush(QColor(8, 13, 22, 218))
        p.drawRoundedRect(box, 13, 13)
        border = QColor(col).lighter(140); border.setAlpha(190 if blink else 95)
        p.setPen(QPen(border, 2.2)); p.setBrush(Qt.NoBrush); p.drawRoundedRect(box.adjusted(1.5, 1.5, -1.5, -1.5), 12, 12)
        p.setFont(f); p.setPen(QColor(col).lighter(145) if blink else QColor("#ffffff"))
        p.drawText(QRectF(box.left() + 16, box.top() + 10, box.width() - 32, fm.height() + 4), Qt.AlignCenter, head)
        if scorer:
            p.setFont(fs); p.setPen(QColor("#ffffff") if blink else QColor(col).lighter(135))
            p.drawText(QRectF(box.left() + 16, box.top() + 14 + fm.height(), box.width() - 32, fsm.height() + 4),
                       Qt.AlignCenter, scorer)

    def _paint_match_phase(self, p, w, h):
        model = self.model
        now = time.monotonic()
        phase = getattr(model, "_phase", "")
        text = None
        if phase == "prematch": text = "AVANT-MATCH  •  coup d'envoi en attente"
        elif phase == "halft": text = "MI-TEMPS  •  chrono bloqué"
        elif phase == "fullt": text = "FIN DU MATCH"
        elif now < getattr(model, "_restart_badge_until", 0.0):
            text = "REMISE EN JEU  •  ROND CENTRAL"
        elif getattr(model, "_paused", False):
            text = "PAUSE  •  temps arrêté"
        if not text:
            return
        f = QFont(self.font()); f.setPixelSize(max(9, int(h * 0.028))); f.setBold(True)
        p.setFont(f); fm = QFontMetrics(f)
        top_y = h * 0.105 if text.startswith("REMISE EN JEU") else h * 0.50
        box = QRectF(w / 2.0 - (fm.horizontalAdvance(text) + 32) / 2.0, top_y,
                     fm.horizontalAdvance(text) + 32, fm.height() + 14)
        p.setPen(QPen(QColor(255, 255, 255, 60), 1.0)); p.setBrush(QColor(8, 13, 22, 205))
        p.drawRoundedRect(box, 9, 9)
        p.setPen(QColor("#e4eefb")); p.drawText(box, Qt.AlignCenter, text)


class MatchPitchView(QWidget):
    """Façade commune Texte / 2D / 3D avec repli automatique sur la 2D.

    Expose l'API historique de Pitch2DWidget (reset_teams, note_state, note_event,
    set_team_kits, set_pace, reset_all, attributs _ball/_teams…) par délégation
    au modèle de simulation partagé : le moteur et les tests ne changent pas."""

    view_mode_changed = Signal(str)
    fallback_occurred = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("MatchPitchView")
        self.setMinimumSize(420, 250)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._fallback_locked = False
        self._fallback_reason = ""
        self._requested_mode = "2d"
        self.effective_mode = "2d"
        self.model = Pitch2DWidget()
        self.pitch2d = self.model
        self.pitch3d = Pitch3DView(self.model)
        self.overlay3d = Pitch3DOverlay(self.pitch3d)
        self.view3d_container = QWidget()
        self._stack3d = QStackedLayout(self.view3d_container)
        self._stack3d.setContentsMargins(0, 0, 0, 0)
        self._stack3d.setStackingMode(QStackedLayout.StackAll)
        self._stack3d.addWidget(self.pitch3d)
        self._stack3d.addWidget(self.overlay3d)
        self.overlay3d.raise_()
        self._layout = QStackedLayout(self)
        self._layout.setContentsMargins(0, 0, 0, 0)
        self._layout.addWidget(self.model)
        self._layout.addWidget(self.view3d_container)
        self._layout.setCurrentIndex(0)
        self.pitch3d.fallback_requested.connect(self._on_3d_fallback)
        self.pitch3d.camera_changed.connect(lambda _label: None)

    def showEvent(self, event):
        super().showEvent(event)
        if getattr(self, "effective_mode", "2d") == "3d":
            try:
                self.model.set_force_animate(True)
                self.pitch3d.start()
            except Exception:
                pass

    def hideEvent(self, event):
        try:
            self.pitch3d.stop()
            if getattr(self, "effective_mode", "2d") == "3d":
                self.model.set_force_animate(False)
        except Exception:
            pass
        super().hideEvent(event)

    def __getattr__(self, name):
        model = self.__dict__.get("model")
        if model is None:
            raise AttributeError(name)
        return getattr(model, name)

    # --- API simulation (délégation + invalidation du décor 3D) ---
    def reset_teams(self, home_name, away_name, home_color, away_color):
        self.model.reset_teams(home_name, away_name, home_color, away_color)
        self.pitch3d.invalidate_scene()
        if self.effective_mode == "3d":
            self.model.set_force_animate(True)

    def set_team_kits(self, home_pix=None, away_pix=None):
        self.model.set_team_kits(home_pix, away_pix)
        self.pitch3d.invalidate_scene()

    def set_pace(self, interval_ms):
        self.model.set_pace(interval_ms)

    def set_atmosphere(self, attendance=None, capacity=None, sponsors=None,
                       arena_name="", arena_colors=None, arena_level=None,
                       arena_lighting=None, arena_vip=None, arena_video=None,
                       arena_club="", arena_division=None):
        self.model.set_atmosphere(attendance, capacity, sponsors, arena_name,
                                  arena_colors=arena_colors, arena_level=arena_level,
                                  arena_lighting=arena_lighting, arena_vip=arena_vip,
                                  arena_video=arena_video, arena_club=arena_club,
                                  arena_division=arena_division)
        self.pitch3d.invalidate_scene()
        try: self.overlay3d.update()
        except Exception: pass

    def set_paused(self, paused):
        self.model.set_paused(paused)
        try: self.overlay3d.update()
        except Exception: pass

    def release_kickoff(self, hold=0.9):
        try:
            self.model.release_kickoff(hold)
        except Exception:
            pass

    def note_state(self, state, animate=True):
        self.model.note_state(state, animate=animate)
        if self.effective_mode == "3d" and not self.model._timer.isActive():
            self.model.set_force_animate(True)

    def note_event(self, side, kind, detail=""):
        self.model.note_event(side, kind, detail)

    def reset_all(self):
        self.model.reset_all()
        self.pitch3d.invalidate_scene()

    def repaint_soon(self):
        self.model.repaint_soon()
        if self.effective_mode == "3d":
            try: self.pitch3d.update()
            except Exception: pass

    # --- modes d'affichage ---
    def camera_label(self):
        return self.pitch3d.camera_label()

    def cycle_camera(self):
        return self.pitch3d.cycle_camera()

    def fallback_reason(self):
        return self._fallback_reason

    def _on_3d_fallback(self, reason):
        self._fallback_locked = True
        self._fallback_reason = str(reason or "OpenGL indisponible")
        self.pitch3d.stop()
        try:
            self._layout.setCurrentIndex(0)
            self.view3d_container.setVisible(False)
        except Exception:
            pass
        self.effective_mode = "2d"
        self.model.set_force_animate(False)
        try: self.model._wake()
        except Exception: pass
        try: QTimer.singleShot(0, self.model._wake)
        except Exception: pass
        try: self.fallback_occurred.emit(self._fallback_reason)
        except Exception:
            pass
        try: self.view_mode_changed.emit("2d")
        except Exception:
            pass

    def set_view_mode(self, mode):
        mode = str(mode or "2d").lower()
        if mode not in ("text", "2d", "3d"):
            mode = "2d"
        self._requested_mode = mode
        if mode == "3d":
            if self._fallback_locked or self.pitch3d.gl_failed:
                self.effective_mode = "2d"
                self._layout.setCurrentIndex(0)
                self.pitch3d.stop()
                self.model.set_force_animate(False)
                return self.effective_mode
            if (os.environ.get("QT_QPA_PLATFORM", "") == "offscreen"
                    and os.environ.get("FM2027_ALLOW_3D_OFFSCREEN", "") != "1"):
                # Environnement de test / sans affichage : repli direct 2D.
                self._fallback_locked = True
                self._fallback_reason = "mode hors écran"
                self.effective_mode = "2d"
                self._layout.setCurrentIndex(0)
                self.pitch3d.stop()
                self.model.set_force_animate(False)
                return self.effective_mode
            self._layout.setCurrentIndex(1)
            self.view3d_container.setVisible(True)
            self.overlay3d.raise_()
            self.model.set_force_animate(True)
            self.pitch3d.start()
            self.pitch3d.update()
            self.effective_mode = "3d"
            return self.effective_mode
        if mode == "2d":
            self.pitch3d.stop()
            self._layout.setCurrentIndex(0)
            self.view3d_container.setVisible(False)
            self.effective_mode = "2d"
            self.model.set_force_animate(False)
            try: self.model._wake()
            except Exception: pass
            try: QTimer.singleShot(0, self.model._wake)
            except Exception: pass
            return self.effective_mode
        # texte uniquement : le parent masque le panneau ; on coupe l'animation lourde
        self.pitch3d.stop()
        self.model.set_force_animate(False)
        self.effective_mode = "text"
        return self.effective_mode
