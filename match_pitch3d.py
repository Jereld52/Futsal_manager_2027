# -*- coding: utf-8 -*-
"""match_pitch3d.py — Salle de futsal 3D OpenGL pour le centre de match.

Le moteur et le déroulement du match restent inchangés : ce module ne fait que
lire le modèle de simulation partagé (`Pitch2DWidget`) et le rendre en 3D via
QOpenGLWidget. En cas d'indisponibilité OpenGL (pilote, hors écran, erreur de
shader), la vue bascule automatiquement sur le terrain 2D existant.
"""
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

    @staticmethod
    def _rgba(color, alpha=1.0):
        if isinstance(color, QColor):
            c = color
        else:
            c = QColor(color) if QColor(color).isValid() else QColor("#ffffff")
        a = max(0.0, min(1.0, float(alpha)))
        return c.redF(), c.greenF(), c.blueF(), a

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
                     top_color=None, alpha=1.0):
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
        if r1 > 0.005:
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
        return struct.pack("<%df" % len(self.v), *self.v)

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


def _build_static_mesh(model):
    b = _MeshBuilder()
    home = QColor((model._colors or {}).get("h", "#2f6fed"))
    away = QColor((model._colors or {}).get("a", "#f0a34e"))
    if not home.isValid(): home = QColor("#2f6fed")
    if not away.isValid(): away = QColor("#f0a34e")
    accent = QColor("#ffd166")
    line = QColor("#e9f4ec")
    # Sol de la salle et zone technique
    b.add_quad((-38, -28, -0.16), (38, -28, -0.16), (38, 28, -0.16), (-38, 28, -0.16),
               QColor("#05080f"), (0, 0, 1))
    b.add_quad((-25, -15, -0.06), (25, -15, -0.06), (25, 15, -0.06), (-25, 15, -0.06),
               QColor("#0a1727"), (0, 0, 1))
    # Parquet de futsal : bandes alternées + pool de lumière central
    strips = 12
    rows = 6
    for i in range(strips):
        x0 = -20.0 + 40.0 * i / strips
        x1 = -20.0 + 40.0 * (i + 1) / strips
        for j in range(rows):
            y0 = -10.0 + 20.0 * j / rows
            y1 = -10.0 + 20.0 * (j + 1) / rows
            base = QColor("#176a4d") if i % 2 == 0 else QColor("#1c7657")
            ny = abs(((j + 0.5) / rows) - 0.5) * 2.0
            nx = abs(((i + 0.5) / strips) - 0.5) * 2.0
            light_pool = max(0.0, 1.0 - math.hypot(nx * 0.72, ny * 0.95))
            factor = 0.80 + 0.26 * light_pool
            col = QColor(min(255, int(base.red() * factor)),
                         min(255, int(base.green() * factor)),
                         min(255, int(base.blue() * factor)))
            b.add_quad((x0, y0, 0.0), (x1, y0, 0.0), (x1, y1, 0.0), (x0, y1, 0.0), col, (0, 0, 1))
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
    # Panneaux LED autour du terrain
    led_cols = (home, QColor("#0d1c30"), accent, QColor("#8fd8ff"), away, QColor("#0d1c30"))
    k = 0
    for y_board in (-11.7, 11.7):
        for i in range(-10, 11):
            c = led_cols[k % len(led_cols)]; k += 1
            b.add_box(i * 2.0, y_board, 0.48, 1.86, 0.12, 0.78,
                      c, top_color=c.lighter(125), side_color=c.darker(150))
    for x_board in (-22.2, 22.2):
        for i in range(-5, 6):
            c = led_cols[k % len(led_cols)]; k += 1
            b.add_box(x_board, i * 2.0, 0.48, 0.12, 1.86, 0.78,
                      c, top_color=c.lighter(125), side_color=c.darker(150))
    # Gradins du fond (côté positif y)
    crowd_cols = (QColor("#e8eef7"), QColor("#ffd166"), QColor("#8fd8ff"),
                  QColor("#c8b6ff"), QColor("#ff9b7a"), QColor("#9fe1b0"),
                  home.lighter(135), away.lighter(135))
    rng = random.Random(2027)
    tiers = 5
    for t in range(tiers):
        y0 = 13.0 + t * 1.55
        z_top = 1.15 + t * 0.72
        seat = _mix(home if t % 2 == 0 else away, "#0b1626", 0.26)
        b.add_box(0, y0 + 0.78, z_top / 2.0, 45.0, 1.55, z_top,
                  QColor("#0b1524"), top_color=QColor("#101d30"), side_color=QColor("#0a1320"))
        b.add_box(0, y0 + 0.08, z_top - 0.06, 45.0, 0.16, 0.12, seat)
        for i in range(24):
            xx = -21.5 + i * 1.85 + rng.uniform(-0.25, 0.25)
            if rng.random() < 0.10:
                continue
            cc = QColor(rng.choice(crowd_cols)).darker(135)
            body = _mix(cc, "#0a1220", 0.55)
            b.add_box(xx, y0 + 0.42, z_top + 0.26, 0.34, 0.34, 0.52, body, top_color=cc)
            head = _mix(rng.choice(("#f2c48d", "#d79b62", "#a86b3d", "#f6d7bd")), "#0a1220", 0.45)
            b.add_box(xx, y0 + 0.42, z_top + 0.62, 0.20, 0.20, 0.18, head, top_color=head)
    # Gradins latéraux
    for sign in (-1, 1):
        for t in range(4):
            x0 = sign * (23.2 + t * 1.55)
            z_top = 1.05 + t * 0.64
            seat = _mix(home if t % 2 == 0 else away, "#0b1626", 0.24)
            b.add_box(x0 + sign * 0.78, 0, z_top / 2.0, 1.55, 38.0, z_top,
                      QColor("#0b1524"), top_color=QColor("#101d30"), side_color=QColor("#0a1320"))
            b.add_box(x0 + sign * 0.08, 0, z_top - 0.06, 0.16, 38.0, 0.12, seat)
            for i in range(12):
                yy = -14.0 + i * 2.55 + rng.uniform(-0.3, 0.3)
                if rng.random() < 0.15:
                    continue
                cc = QColor(rng.choice(crowd_cols)).darker(135)
                body = _mix(cc, "#0a1220", 0.55)
                b.add_box(x0 + sign * 0.45, yy, z_top + 0.26, 0.34, 0.34, 0.52, body, top_color=cc)
                head = _mix(rng.choice(("#f2c48d", "#d79b62", "#a86b3d", "#f6d7bd")), "#0a1220", 0.45)
                b.add_box(x0 + sign * 0.45, yy, z_top + 0.62, 0.20, 0.20, 0.18, head, top_color=head)
    # Gradins côté caméra (3 rangées basses) : premier plan immersif
    for t in range(3):
        y0 = -14.8 - t * 1.45
        z_top = 0.72 + t * 0.56
        seat = _mix(away if t % 2 == 0 else home, "#0b1626", 0.22)
        b.add_box(0, y0 - 0.72, z_top / 2.0, 42.0, 1.45, z_top,
                  QColor("#0b1524"), top_color=QColor("#101d30"), side_color=QColor("#0a1320"))
        b.add_box(0, y0 - 0.06, z_top - 0.06, 42.0, 0.16, 0.12, seat)
        for i in range(19):
            xx = -18.5 + i * 2.05 + rng.uniform(-0.25, 0.25)
            if rng.random() < 0.18:
                continue
            cc = QColor(rng.choice(crowd_cols)).darker(140)
            body = _mix(cc, "#0a1220", 0.58)
            b.add_box(xx, y0 - 0.38, z_top + 0.26, 0.34, 0.34, 0.52, body, top_color=cc)
            head = _mix(rng.choice(("#f2c48d", "#d79b62", "#a86b3d", "#f6d7bd")), "#0a1220", 0.45)
            b.add_box(xx, y0 - 0.38, z_top + 0.62, 0.20, 0.20, 0.18, head, top_color=head)
    # Murs d'enceinte : la salle reste fermée sous tous les angles de caméra
    b.add_box(0, 22.2, 4.0, 48.0, 0.45, 8.0, QColor("#060d17"),
              top_color=QColor("#0a1320"), side_color=QColor("#050a12"))
    b.add_box(0, -22.8, 2.6, 48.0, 0.45, 5.2, QColor("#060d17"),
              top_color=QColor("#0a1320"), side_color=QColor("#050a12"))
    for sign in (-1, 1):
        b.add_box(sign * 31.8, 0, 4.0, 0.45, 46.0, 8.0, QColor("#060d17"),
                  top_color=QColor("#0a1320"), side_color=QColor("#050a12"))
        # coins sombres entre les tribunes
        b.add_box(sign * 27.0, 17.2, 2.3, 9.0, 9.0, 4.6, QColor("#070e18"),
                  top_color=QColor("#0b1524"), side_color=QColor("#050a12"))
    for i in range(-3, 4):
        b.add_box(i * 6.2, 21.95, 7.25, 2.5, 0.18, 0.55,
                  QColor("#f6fbff"), top_color=QColor("#ffffff"))
    # Ruban de club sur le mur du fond
    b.add_box(0, 21.90, 5.4, 41.0, 0.10, 0.30, _mix(home, "#0a1220", 0.55))
    # Bancs de touche côté caméra (discrets)
    for xbench in (-7.5, 7.5):
        b.add_box(xbench, -12.9, 0.36, 6.5, 0.75, 0.55, QColor("#0d1a2b"),
                  top_color=_mix(home, "#15243a", 0.35))
        b.add_box(xbench, -12.9, 0.72, 6.5, 0.85, 0.10, _mix(home, "#0b1524", 0.38))
    return b


def _add_player(builder, shadow_builder, model, side, ent, index, now, palette, skin):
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
        right_attack = model._side_attacks_right(side)
        fx, fy = (1.0, 0.0) if right_attack else (-1.0, 0.0)
    rx, ry = -fy, fx
    gk = bool(ent.get("gk"))
    primary, shorts, trim = palette
    if gk:
        jersey = QColor("#ffd36e")
        shorts = QColor("#1a2334")
    else:
        jersey = primary
    cycle = now * 9.5 + index * 1.7 + (0.0 if side == "h" else 1.4)
    stride = math.sin(cycle) * min(1.0, speed / 3.4)
    bob = abs(math.sin(cycle)) * 0.032 * min(1.0, speed / 3.0)
    celebrating = bool(model._celebrate and model._celebrate.get("side") == side
                       and model._celebrate.get("until", 0.0) > now)
    if celebrating:
        bob += 0.10 + 0.06 * abs(math.sin(now * 9.0 + index))
    base = 0.02
    # ombre portée
    width_shadow = 0.34 if gk else 0.30
    shadow_builder.add_disc(x, y, 0.055, width_shadow + 0.16, QColor("#000000"),
                            segments=10, alpha=0.30)
    def P(rc, fc, zc):
        return (x + rx * rc + fx * fc, y + ry * rc + fy * fc, base + zc + bob)
    # jambes
    for sign in (-1.0, 1.0):
        swing = stride * sign * 0.24
        hip = P(sign * 0.13, 0.0, 0.64)
        foot = P(sign * 0.14, swing, 0.05)
        builder.add_limb(hip, foot, 0.085, 0.065, skin, segments=4, cap=True)
        # chaussette / crampon
        sock_top = P(sign * 0.14, swing * 0.55, 0.26)
        builder.add_limb(sock_top, foot, 0.070, 0.065, shorts.lighter(135), segments=4, cap=False)
        shoe = P(sign * 0.14, swing + 0.05 * (1 if moving else 0), 0.03)
        builder.add_box(shoe[0], shoe[1], shoe[2], 0.10, 0.22, 0.06, QColor("#0b111b"))
    # short
    builder.add_cylinder(x, y, base + 0.40 + bob * 0.2, base + 0.70 + bob, 0.27, 0.25,
                         shorts, segments=6, top_color=shorts.lighter(112))
    # torse (maillot)
    builder.add_cylinder(x, y, base + 0.68 + bob, base + 1.24 + bob, 0.25, 0.30,
                         jersey, segments=6, top_color=trim)
    # bande de poitrine / contraste club
    builder.add_cylinder(x, y, base + 1.02 + bob, base + 1.10 + bob, 0.283, 0.289,
                         trim if not gk else QColor("#fff0c2"), segments=6, top_color=trim)
    # bras
    for sign in (-1.0, 1.0):
        shoulder = P(sign * 0.30, 0.0, 1.18)
        if celebrating:
            hand = P(sign * 0.46, 0.02, 1.72)
        else:
            hand = P(sign * 0.36, -sign * stride * 0.22, 0.78)
        builder.add_limb(shoulder, hand, 0.075, 0.055, jersey, segments=4, cap=True)
    # tête et cou
    head = P(0.0, 0.0, 1.45)
    builder.add_limb(P(0.0, 0.0, 1.20), P(0.0, 0.0, 1.32), 0.075, 0.07, skin, segments=4, cap=False)
    builder.add_sphere(head[0], head[1], head[2], 0.155, skin, segments=6, rings=4)
    # petite chevelure sombre
    hair = P(0.0, -0.015, 1.545)
    builder.add_sphere(hair[0], hair[1], hair[2], 0.145, QColor("#1a1a20"), segments=6, rings=2)
    return x, y, gk, primary


def _build_dynamic_mesh(model, now, palette_cache):
    opaque = _MeshBuilder()
    trans = _MeshBuilder()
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
    # ballon
    try:
        bx = (float(model._ball["pos"][0]) - 0.5) * 40.0
        by = (float(model._ball["pos"][1]) - 0.5) * 20.0
        bz_n = _clamp(float(model._ball.get("z", 0.0) or 0.0), 0.0, 0.8)
        bz = 0.20 + bz_n * 2.0
        trans.add_disc(bx, by, 0.05, 0.24 - bz_n * 0.05, QColor("#000000"), segments=10,
                       alpha=0.30 - bz_n * 0.12)
        # traînée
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
            float light = 0.44 + 0.66 * diff;
            vec3 eyeDir = normalize(uEye - vWorld);
            float rim = pow(1.0 - max(dot(n, eyeDir), 0.0), 2.2) * 0.16;
            vec3 col = vColor.rgb * light + vec3(rim);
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
            center = (bwx * 0.035, bwy * 0.025 + 0.8, 0.0)
            fov = 38.0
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
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setStyleSheet("background:transparent;")
        try:
            view.frame_tick.connect(self.update)
        except Exception:
            pass

    def paintEvent(self, event):
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing, True)
            w, h = float(self.width()), float(self.height())
            if w < 20 or h < 20:
                p.end(); return
            model = self.model
            now = time.monotonic()
            # halos de projecteurs + vignettage
            for cx in (w * 0.08, w * 0.92):
                glow = QRadialGradient(QPointF(cx, -h * 0.05), h * 0.72)
                glow.setColorAt(0.0, QColor(190, 225, 255, 62))
                glow.setColorAt(0.35, QColor(120, 190, 255, 20))
                glow.setColorAt(1.0, QColor(120, 190, 255, 0))
                p.setPen(Qt.NoPen); p.setBrush(glow)
                p.drawEllipse(QPointF(cx, -h * 0.05), h * 0.72, h * 0.72)
            vign = QRadialGradient(QPointF(w * 0.5, h * 0.48), max(w, h) * 0.72)
            vign.setColorAt(0.0, QColor(0, 0, 0, 0)); vign.setColorAt(0.72, QColor(0, 0, 0, 16))
            vign.setColorAt(1.0, QColor(0, 0, 0, 150))
            p.setPen(Qt.NoPen); p.setBrush(vign); p.drawRect(QRectF(0, 0, w, h))
            # numéros des joueurs projetés
            self._paint_player_badges(p, w, h, now)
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
                  "defend": "BLOC DÉFENSIF"}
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
        phase = getattr(model, "_phase", "")
        text = None
        if phase == "prematch": text = "AVANT-MATCH  •  coup d'envoi en attente"
        elif phase == "halft": text = "MI-TEMPS  •  chrono bloqué"
        elif phase == "fullt": text = "FIN DU MATCH"
        if not text:
            return
        f = QFont(self.font()); f.setPixelSize(max(9, int(h * 0.028))); f.setBold(True)
        p.setFont(f); fm = QFontMetrics(f)
        box = QRectF(w / 2.0 - (fm.horizontalAdvance(text) + 32) / 2.0, h * 0.50,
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
