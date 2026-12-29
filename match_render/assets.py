# -*- coding: utf-8 -*-
"""Génération d'assets 3D (Phase 3 : procédural PBR, pipeline prêt pour glTF).

Tout est produit en numpy/QPainter une seule fois par thème de salle, puis
uploadé en GPU par le renderer. Aucun accès au modèle de match.
"""
import math
import random
import numpy as np
from PySide6.QtCore import Qt, QPointF, QRectF
from PySide6.QtGui import (QColor, QImage, QPainter, QPen, QBrush, QLinearGradient,
                           QFont, QFontMetrics, QPolygonF)

MESH_FMT = "3f 3f 3f 2f"  # pos3 normal3 color3 uv2
FX_FMT = "3f 3f 4f"      # pos3 normal3 rgba4 (non éclairé)


def _color(c):
    return (float(c[0]), float(c[1]), float(c[2]))


def _mix(a, b, r):
    r = max(0.0, min(1.0, float(r)))
    return (a[0] * r + b[0] * (1 - r), a[1] * r + b[1] * (1 - r), a[2] * r + b[2] * (1 - r))


def _qcolor(c, a=1.0):
    return QColor(int(max(0, min(255, c[0] * 255))), int(max(0, min(255, c[1] * 255))),
                  int(max(0, min(255, c[2] * 255))), int(max(0, min(255, a * 255))))


class MeshBuilder:
    """Accumulateur de triangles : pos3 + normal3 + couleur3 + uv2."""

    def __init__(self):
        self.parts = []

    def add_triangle(self, p0, p1, p2, color, normal=None, uv0=(0.0, 0.0), uv1=(0.0, 0.0), uv2=(0.0, 0.0)):
        p0 = np.asarray(p0, dtype="f4"); p1 = np.asarray(p1, dtype="f4"); p2 = np.asarray(p2, dtype="f4")
        if normal is None:
            n = np.cross(p1 - p0, p2 - p0)
            ln = float(np.linalg.norm(n))
            n = n / ln if ln > 1e-9 else np.array([0.0, 0.0, 1.0], dtype="f4")
        else:
            n = np.asarray(normal, dtype="f4")
        arr = np.zeros((3, 11), dtype="f4")
        arr[0, 0:3] = p0; arr[1, 0:3] = p1; arr[2, 0:3] = p2
        arr[:, 3:6] = n
        arr[:, 6:9] = _color(color)
        arr[0, 9:11] = uv0; arr[1, 9:11] = uv1; arr[2, 9:11] = uv2
        self.parts.append(arr)

    def add_quad(self, p0, p1, p2, p3, color, normal=None, uvs=None):
        if normal is None:
            p0a = np.asarray(p0, dtype="f4"); p1a = np.asarray(p1, dtype="f4"); p3a = np.asarray(p3, dtype="f4")
            n = np.cross(p1a - p0a, p3a - p0a)
            ln = float(np.linalg.norm(n))
            n = n / ln if ln > 1e-9 else np.array([0.0, 0.0, 1.0], dtype="f4")
        else:
            n = np.asarray(normal, dtype="f4")
        uv = uvs or ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))
        # 2 triangles : p0,p1,p2 et p0,p2,p3
        self.add_triangle(p0, p1, p2, color, n, uv[0], uv[1], uv[2])
        self.add_triangle(p0, p2, p3, color, n, uv[0], uv[2], uv[3])

    def add_box(self, cx, cy, cz, sx, sy, sz, color, top_color=None, side_color=None, bottom=False):
        x0, x1 = cx - sx / 2.0, cx + sx / 2.0
        y0, y1 = cy - sy / 2.0, cy + sy / 2.0
        z0, z1 = cz - sz / 2.0, cz + sz / 2.0
        c = _color(color)
        top = _color(top_color) if top_color is not None else c
        side = _color(side_color) if side_color is not None else c
        # top (+Z)
        self.add_quad((x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1), top, (0, 0, 1))
        # front (-Y)
        self.add_quad((x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1), side, (0, -1, 0))
        # back (+Y)
        self.add_quad((x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1), side, (0, 1, 0))
        # left (-X)
        self.add_quad((x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1), side, (-1, 0, 0))
        # right (+X)
        self.add_quad((x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1), side, (1, 0, 0))
        if bottom:
            self.add_quad((x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0), side, (0, 0, -1))

    def add_low_sphere(self, cx, cy, cz, radius, color, seg=6, rings=3, scale=(1.0, 1.0, 1.0)):
        grid = []
        for r in range(rings + 1):
            lat = -math.pi / 2.0 + math.pi * r / rings
            cl, sl = math.cos(lat), math.sin(lat)
            row = []
            for s in range(seg + 1):
                lon = 2.0 * math.pi * s / seg
                nx, ny, nz = cl * math.cos(lon), cl * math.sin(lon), sl
                row.append(((cx + nx * radius * scale[0], cy + ny * radius * scale[1], cz + nz * radius * scale[2]), (nx, ny, nz)))
            grid.append(row)
        for r in range(rings):
            for s in range(seg):
                p00, n00 = grid[r][s]; p10, n10 = grid[r][s + 1]
                p11, n11 = grid[r + 1][s + 1]; p01, n01 = grid[r + 1][s]
                if r == 0:
                    self._tri_n(p00, p11, p01, n00, n11, n01, color)
                elif r == rings - 1:
                    self._tri_n(p00, p10, p11, n00, n10, n11, color)
                else:
                    self._tri_n(p00, p10, p11, n00, n10, n11, color)
                    self._tri_n(p00, p11, p01, n00, n11, n01, color)

    def _tri_n(self, p0, p1, p2, n0, n1, n2, color):
        arr = np.zeros((3, 11), dtype="f4")
        arr[0, 0:3] = p0; arr[1, 0:3] = p1; arr[2, 0:3] = p2
        arr[0, 3:6] = n0; arr[1, 3:6] = n1; arr[2, 3:6] = n2
        arr[:, 6:9] = _color(color)
        self.parts.append(arr)

    def add_cylinder(self, cx, cy, z0, z1, r0, r1, color, segments=10, top_color=None):
        c = _color(color); tc = _color(top_color) if top_color is not None else c
        prev = None
        for i in range(segments + 1):
            a = 2 * math.pi * i / segments
            ca, sa = math.cos(a), math.sin(a)
            b = np.array([cx + ca * r0, cy + sa * r0, z0], dtype="f4")
            t = np.array([cx + ca * r1, cy + sa * r1, z1], dtype="f4")
            n = np.array([ca, sa, 0.0], dtype="f4")
            if prev is not None:
                pb, pt = prev
                self.add_triangle(pb, b, t, c, n, (0, 0), (0, 0), (0, 0))
                self.add_triangle(pb, t, pt, c, n, (0, 0), (0, 0), (0, 0))
            prev = (b, t)
        # cap
        center = np.array([cx, cy, z1], dtype="f4")
        for i in range(segments):
            a0 = 2 * math.pi * i / segments; a1 = 2 * math.pi * (i + 1) / segments
            p0 = np.array([cx + math.cos(a0) * r1, cy + math.sin(a0) * r1, z1], dtype="f4")
            p1 = np.array([cx + math.cos(a1) * r1, cy + math.sin(a1) * r1, z1], dtype="f4")
            self.add_triangle(center, p0, p1, tc, (0, 0, 1))

    def add_fx_triangle(self, p0, p1, p2, rgba):
        pass

    def build(self):
        if not self.parts:
            return np.zeros((0, 11), dtype="f4")
        return np.vstack(self.parts).astype("f4")


def _floor_mesh():
    # 2 triangles, UV 0..1 (u=x, v=y)
    arr = np.zeros((6, 11), dtype="f4")
    p = [(-20, -10, 0.0), (20, -10, 0.0), (20, 10, 0.0), (-20, -10, 0.0), (20, 10, 0.0), (-20, 10, 0.0)]
    uv = [(0, 0), (1, 0), (1, 1), (0, 0), (1, 1), (0, 1)]
    for i, (pt, u) in enumerate(zip(p, uv)):
        arr[i, 0:3] = pt; arr[i, 3:6] = (0, 0, 1); arr[i, 6:9] = (1, 1, 1); arr[i, 9:11] = u
    return arr


def _build_crowd(mesh, arena):
    rng = random.Random(2027)
    home = arena.h_color; away = arena.a_color; v1 = arena.v1; v2 = arena.v2
    palette = [_mix(home, (1, 1, 1), 0.20), _mix(away, (1, 1, 1), 0.20),
               _mix(home, (1, 1, 1), 0.44), _mix(away, (1, 1, 1), 0.44),
               (0.91, 0.93, 0.97), (1.0, 0.82, 0.40), (0.56, 0.85, 1.0),
               (1.0, 0.64, 0.48), (0.62, 0.88, 0.69), (0.78, 0.71, 1.0),
               (0.94, 0.95, 0.98), (0.50, 0.72, 0.91)]
    skins = ((0.95, 0.77, 0.55), (0.84, 0.61, 0.38), (0.66, 0.42, 0.24),
             (0.48, 0.29, 0.16), (0.96, 0.84, 0.74), (0.79, 0.55, 0.35), (0.37, 0.23, 0.13))
    hairs = ((0.09, 0.09, 0.11), (0.17, 0.11, 0.08), (0.29, 0.18, 0.09),
             (0.42, 0.29, 0.16), (0.79, 0.63, 0.35), (0.54, 0.54, 0.56))
    spots = []

    def add_spot(x, y, z, section, bias=None, stand=False, tier=0):
        shirt = rng.choice([v for v in palette if v not in (home, away)] or palette)
        if bias == "h" and rng.random() < 0.42:
            shirt = rng.choice((home, _mix(home, (1, 1, 1), 0.22)))
        elif bias == "a" and rng.random() < 0.42:
            shirt = rng.choice((away, _mix(away, (1, 1, 1), 0.22)))
        spots.append({"x": x, "y": y, "z": z, "shirt": shirt, "skin": rng.choice(skins),
                      "hair": rng.choice(hairs), "scale": rng.uniform(0.9, 1.08),
                      "standing": bool(stand or rng.random() < (0.34 if section == "front" else 0.10)),
                      "section": section, "priority": rng.random(), "tier": tier,
                      "bias": bias})
    aisles_x = (-13.2, -4.4, 4.4, 13.2)
    # tribunes plus denses (gradins du fond, côtés, tribune face caméra)
    for t in range(5):
        y0 = 13.0 + t * 1.55; z_top = 1.15 + t * 0.72
        for i in range(30):
            xx = -20.7 + i * 1.42 + rng.uniform(-0.16, 0.16)
            if any(abs(xx - ax) < 0.55 for ax in aisles_x):
                continue
            if rng.random() < 0.06:
                continue
            add_spot(xx, y0 + 0.42, z_top, "back", "h" if t <= 2 else "a", False, t)
    for sign in (-1, 1):
        for t in range(4):
            x0 = sign * (23.2 + t * 1.55); z_top = 1.05 + t * 0.64
            for i in range(16):
                yy = -14.2 + i * 1.84 + rng.uniform(-0.16, 0.16)
                if any(abs(yy - ay) < 0.58 for ay in (-8.2, 0.0, 8.2)):
                    continue
                if rng.random() < 0.08:
                    continue
                add_spot(x0 + sign * 0.45, yy, z_top, "side", "h" if sign < 0 else "a", False, t)
    for t in range(3):
        y0 = -14.8 - t * 1.45; z_top = 0.72 + t * 0.56
        for i in range(22):
            xx = -17.6 + i * 1.66 + rng.uniform(-0.14, 0.14)
            if abs(xx) < 0.90:
                continue
            if rng.random() < 0.07:
                continue
            add_spot(xx, y0 - 0.38, z_top, "front", "h" if i % 3 else "a", t == 0, t)
    total = len(spots)
    visible = max(6, min(total, int(round(total * (0.05 + 0.92 * arena.fill))))) if total else 0
    if visible < total:
        spots.sort(key=lambda sp: (sp["priority"] + (0.14 if sp["section"] == "front" else 0)
                                   + (0.08 if sp["bias"] == "h" else 0)), reverse=True)
        spots = spots[:visible]
    for sp in spots:
        x, y, z = sp["x"], sp["y"], sp["z"]; s = sp["scale"]
        shirt = sp["shirt"]; skin = sp["skin"]; hair = sp["hair"]
        if sp["standing"]:
            leg = _mix(shirt, (0.03, 0.04, 0.06), 0.68)
            for sign in (-1, 1):
                mesh.add_box(x + sign * 0.07 * s, y, z + 0.26 * s, 0.10 * s, 0.12 * s, 0.5 * s, leg)
            torso_z = z + 0.72 * s; head_z = z + 1.12 * s
        else:
            torso_z = z + 0.25 * s; head_z = z + 0.63 * s
        mesh.add_box(x, y, torso_z, 0.36 * s, 0.24 * s, 0.46 * s, shirt,
                     top_color=_mix(shirt, (1, 1, 1), 0.16), side_color=_mix(shirt, (0, 0, 0), 0.18))
        mesh.add_low_sphere(x, y, head_z, 0.105 * s, skin, seg=6, rings=3, scale=(1.0, 1.0, 1.08))
        mesh.add_low_sphere(x, y + 0.015 * s, head_z + 0.05 * s, 0.10 * s, hair, seg=6, rings=2, scale=(1.0, 1.0, 0.75))
        # bras : levés pour les ultras/spectateurs debout, sinon le long du corps
        raised = sp["standing"] and (sp["section"] == "front" or sp["priority"] > 0.76)
        for sign in (-1, 1):
            if raised:
                mesh.add_box(x + sign * 0.19 * s, y - 0.02 * s, torso_z + 0.44 * s,
                             0.075 * s, 0.09 * s, 0.52 * s,
                             skin if sp["priority"] > 0.88 else shirt)
            else:
                mesh.add_box(x + sign * 0.205 * s, y + 0.01 * s, torso_z - 0.03 * s,
                             0.075 * s, 0.11 * s, 0.38 * s, shirt)
        # écharpe / maillot de supporter dans la tribune face caméra
        if sp["section"] == "front" and s > 0.95:
            mesh.add_box(x, y, torso_z + 0.05 * s, 0.42 * s, 0.20 * s, 0.10 * s, _mix(home, (1, 1, 1), 0.35))


def _build_static_mesh(arena, static, crowd, net, led):
    home = arena.h_color; away = arena.a_color; v1 = arena.v1; v2 = arena.v2
    level = arena.level; lighting = arena.lighting; vip = arena.vip; video = arena.video
    # Sol de salle, zone technique, pourtour bois
    static.add_quad((-36, -27, -0.08), (36, -27, -0.08), (36, 27, -0.08), (-36, 27, -0.08),
                    (0.018, 0.025, 0.045), (0, 0, 1))
    static.add_quad((-25, -15, -0.04), (25, -15, -0.04), (25, 15, -0.04), (-25, 15, -0.04),
                    (0.035, 0.07, 0.12), (0, 0, 1))
    # bordure boisée autour du terrain
    wood_a = _mix(v2, (0.20, 0.13, 0.08), 0.56)
    wood_b = _mix(v1, (0.20, 0.13, 0.08), 0.42)
    for i in range(10):
        xa = -21.2 + 42.4 * i / 10.0; xb = -21.2 + 42.4 * (i + 1) / 10.0
        col = wood_b if i % 2 == 0 else wood_a
        static.add_quad((xa, -11.25, 0.0), (xb, -11.25, 0.0), (xb, -10.0, 0.0), (xa, -10.0, 0.0), col, (0, 0, 1))
        static.add_quad((xa, 10.0, 0.0), (xb, 10.0, 0.0), (xb, 11.25, 0.0), (xa, 11.25, 0.0), col, (0, 0, 1))
    for i in range(5):
        ya = -10.0 + 20.0 * i / 5.0; yb = -10.0 + 20.0 * (i + 1) / 5.0
        for sx in (-1, 1):
            col = wood_b if sx < 0 else wood_a
            x0 = -21.2 if sx < 0 else 20.0; x1 = -20.0 if sx < 0 else 21.2
            static.add_quad((x0, ya, 0.0), (x1, ya, 0.0), (x1, yb, 0.0), (x0, yb, 0.0), col, (0, 0, 1))
    # Gradins fond (y+)
    for t in range(5):
        y0 = 13.0 + t * 1.55; z_top = 1.15 + t * 0.72
        seat = _mix(v1 if t % 2 == 0 else v2, (0.03, 0.05, 0.08), 0.38)
        static.add_box(0, y0 + 0.78, z_top / 2.0, 45.0, 1.55, z_top,
                       (0.035, 0.055, 0.085), top_color=(0.055, 0.09, 0.14), side_color=(0.03, 0.05, 0.08))
        static.add_box(0, y0 + 0.08, z_top - 0.06, 45.0, 0.16, 0.12, seat)
        for ax in (-13.2, -4.4, 4.4, 13.2):
            static.add_box(ax, y0 + 0.78, z_top + 0.015, 1.05, 1.55, 0.03,
                           (0.025, 0.04, 0.06), top_color=(0.04, 0.065, 0.095))
    # Gradins latéraux
    for sign in (-1, 1):
        for t in range(4):
            x0 = sign * (23.2 + t * 1.55); z_top = 1.05 + t * 0.64
            seat = _mix(v1 if t % 2 == 0 else v2, (0.03, 0.05, 0.08), 0.36)
            static.add_box(x0 + sign * 0.78, 0, z_top / 2.0, 1.55, 38.0, z_top,
                           (0.035, 0.055, 0.085), top_color=(0.055, 0.09, 0.14), side_color=(0.03, 0.05, 0.08))
            static.add_box(x0 + sign * 0.08, 0, z_top - 0.06, 0.16, 38.0, 0.12, seat)
            for ay in (-8.2, 0.0, 8.2):
                static.add_box(x0 + sign * 0.78, ay, z_top + 0.015, 1.55, 1.15, 0.03,
                               (0.025, 0.04, 0.06), top_color=(0.04, 0.065, 0.095))
    # Gradins côté caméra
    for t in range(3):
        y0 = -14.8 - t * 1.45; z_top = 0.72 + t * 0.56
        seat = _mix(v2 if t % 2 == 0 else v1, (0.03, 0.05, 0.08), 0.34)
        static.add_box(0, y0 - 0.72, z_top / 2.0, 42.0, 1.45, z_top,
                       (0.035, 0.055, 0.085), top_color=(0.055, 0.09, 0.14), side_color=(0.03, 0.05, 0.08))
        static.add_box(0, y0 - 0.06, z_top - 0.06, 42.0, 0.16, 0.12, seat)
    # Garde-corps
    rail = (0.35, 0.45, 0.58)
    static.add_box(0, 12.28, 1.46, 44.6, 0.055, 0.055, rail)
    for k in range(-10, 11):
        static.add_box(k * 2.2, 12.28, 1.12, 0.045, 0.045, 0.64, rail)
    for sgn in (-1, 1):
        xr = sgn * 22.52
        static.add_box(xr, 0, 1.36, 0.055, 34.4, 0.055, rail)
        for k in range(-8, 9):
            static.add_box(xr, k * 2.2, 1.04, 0.045, 0.045, 0.60, rail)
    # Charpente / toit partiel (laissant la caméra tactique voir le terrain)
    truss = (0.05, 0.10, 0.18)
    static.add_box(0, 21.55, 10.68, 47.0, 0.34, 0.22, truss, top_color=(0.12, 0.22, 0.34))
    for xt in (-16.0, -8.0, 0.0, 8.0, 16.0):
        static.add_box(xt, 21.55, 10.50, 0.22, 0.46, 0.36, (0.07, 0.13, 0.22))
    for sgn in (-1, 1):
        static.add_box(sgn * 24.2, 21.55, 10.20, 0.42, 0.58, 1.05, (0.04, 0.08, 0.14))
        static.add_box(sgn * 31.7, 0.0, 10.35, 0.35, 44.0, 0.30, (0.04, 0.08, 0.14))
    # Piliers et murs latéraux
    for sgn in (-1, 1):
        for yy in (-18.4, -13.6, 13.6, 18.4):
            static.add_box(sgn * 31.25, yy, 7.55, 0.30, 0.30, 5.4, (0.035, 0.065, 0.11),
                           top_color=(0.07, 0.12, 0.19))
        static.add_box(sgn * 31.8, 0, 5.3, 0.45, 46.0, 10.6, (0.025, 0.045, 0.075),
                       top_color=(0.04, 0.07, 0.11))
    static.add_box(0, 22.2, 5.3, 48.0, 0.45, 10.6, (0.025, 0.045, 0.075), top_color=(0.04, 0.07, 0.11))
    static.add_box(0, -23.0, 2.5, 48.0, 0.45, 5.0, (0.025, 0.045, 0.075))
    for sgn in (-1, 1):
        static.add_box(sgn * 27.0, 17.2, 2.3, 9.0, 9.0, 4.6, (0.025, 0.04, 0.06))
    # Enseigne / bannières mur du fond
    accent = (1.0, 0.82, 0.40)
    static.add_box(0, 21.90, 5.4, 41.0, 0.10, 0.30, _mix(v1, (0.04, 0.08, 0.14), 0.45))
    for bx in (-15.5, -9.3, -3.1, 3.1, 9.3, 15.5):
        c1 = home if int(round(bx)) % 2 == 0 else away
        if arena.sponsors:
            idx = (-15.5, -9.3, -3.1, 3.1, 9.3, 15.5).index(bx)
            c1 = (0.85, 0.55, 0.20) if idx % 2 == 0 else (0.25, 0.50, 0.75)
        c2 = _mix(c1, (1, 1, 1), 0.35)
        static.add_quad((bx - 2.4, 21.91, 5.72), (bx + 2.4, 21.91, 5.72),
                        (bx + 2.4, 21.91, 7.02), (bx - 2.4, 21.91, 7.02), c1, (0, -1, 0))
        static.add_box(bx, 21.89, 6.92, 4.8, 0.05, 0.10, c2)
    # Couronne / diamonds selon niveau
    crown_rows = 1 if level <= 3 else (2 if level <= 5 else 3)
    rows_cols = 17 + min(5, level // 2)
    z_base, z_span = 8.82, 1.64
    cell_h = z_span / float(crown_rows)
    tones = [_mix(v1, (1, 1, 1), 0.28), v1, _mix(v2, (1, 1, 1), 0.22), accent, _mix(v1, v2, 0.5), _mix(v2, (0.56, 0.85, 1.0), 0.30)]
    for rr in range(crown_rows):
        zc = z_base + cell_h * (rr + 0.5); hh = cell_h * 0.47; shift = 0.5 if rr % 2 else 0.0
        for ci in range(rows_cols):
            xc = -22.2 + (ci + shift) * (44.4 / rows_cols)
            if xc < -23.2 or xc > 23.2:
                continue
            hw = (44.4 / rows_cols) * 0.46
            c = tones[(ci + rr * 2 + level) % len(tones)]
            yq = 21.94 - rr * 0.004
            static.add_quad((xc, yq, zc + hh), (xc + hw, yq, zc), (xc, yq, zc - hh), (xc - hw, yq, zc), c, (0, -1, 0))
    # Ecran video / loge VIP
    if video > 0:
        screen_c = _mix((0.06, 0.28, 0.52), (0.35, 0.72, 1.0), 0.35 + 0.1 * min(3, video))
        static.add_box(0, 21.78, 7.95, 13.8, 0.10, 2.45, screen_c, top_color=_lighten_np(screen_c, 0.35))
        static.add_box(0, 21.72, 9.20, 14.4, 0.08, 0.10, accent)
        static.add_box(0, 21.72, 6.70, 14.4, 0.08, 0.10, accent)
    if vip:
        static.add_box(0, 15.25, 2.62, 13.4, 2.0, 0.20, (0.16, 0.12, 0.05),
                       top_color=(1.0, 0.88, 0.58), side_color=(0.09, 0.07, 0.03))
        static.add_box(0, 14.21, 2.94, 13.2, 0.12, 0.92, (0.09, 0.11, 0.16),
                       top_color=accent, side_color=_mix(accent, (0.16, 0.12, 0.05), 0.45))
        for k in range(4):
            static.add_box(-4.8 + k * 3.2, 14.14, 3.18, 1.5, 0.06, 0.34, (1.0, 0.91, 0.68))
        for sx in (-6.9, 6.9):
            static.add_box(sx, 14.15, 2.94, 0.22, 0.12, 1.10, accent)
    # Projecteurs de plafond (visuels)
    n_roof = 4 if lighting >= 7 else 3 if lighting >= 4 else 2
    light_col = (1.0, 0.94, 0.76) if lighting >= 4 else (0.82, 0.89, 1.0)
    for k in range(n_roof):
        xl = (-18.0 + (36.0 * k / float(max(1, n_roof - 1)))) if n_roof > 1 else 0.0
        static.add_box(xl, 20.2, 9.95, 1.55, 0.34, 0.22, light_col, top_color=(1.0, 1.0, 1.0))
    for sgn in (-1, 1):
        for yy in (-8.0, 0.0, 8.0):
            static.add_box(sgn * 29.8, yy, 9.92, 0.34, 1.45, 0.22, light_col, top_color=(1.0, 1.0, 1.0))
    if lighting >= 5:
        for k in range(-8, 9):
            static.add_box(k * 2.55, 21.92, 8.74, 1.65, 0.05, 0.08,
                           accent if k % 2 else _mix(v1, (1, 1, 1), 0.45))
    # LED boards (mesh texte séparé) + caissons
    for yb, normal in ((-11.72, (0, 1, 0)), (11.72, (0, -1, 0))):
        static.add_box(0, yb, 0.47, 41.0, 0.14, 0.84, (0.04, 0.06, 0.09), top_color=(0.08, 0.11, 0.15))
    for xb, normal in ((-22.22, (1, 0, 0)), (22.22, (-1, 0, 0))):
        static.add_box(xb, 0, 0.47, 0.14, 21.0, 0.84, (0.04, 0.06, 0.09), top_color=(0.08, 0.11, 0.15))
    led.add_quad((20.3, -11.60, 0.12), (-20.3, -11.60, 0.12), (-20.3, -11.60, 0.86), (20.3, -11.60, 0.86),
                 (1, 1, 1), (0, 1, 0), ((0, 0), (1, 0), (1, 1), (0, 1)))
    led.add_quad((-20.3, 11.60, 0.12), (20.3, 11.60, 0.12), (20.3, 11.60, 0.86), (-20.3, 11.60, 0.86),
                 (1, 1, 1), (0, -1, 0), ((0, 0), (1, 0), (1, 1), (0, 1)))
    led.add_quad((-22.10, -10.2, 0.12), (-22.10, 10.2, 0.12), (-22.10, 10.2, 0.86), (-22.10, -10.2, 0.86),
                 (1, 1, 1), (1, 0, 0), ((0, 0), (1, 0), (1, 1), (0, 1)))
    led.add_quad((22.10, 10.2, 0.12), (22.10, -10.2, 0.12), (22.10, -10.2, 0.86), (22.10, 10.2, 0.86),
                 (1, 1, 1), (-1, 0, 0), ((0, 0), (1, 0), (1, 1), (0, 1)))
    if video > 0:
        led.add_quad((-6.6, 21.72, 6.78), (6.6, 21.72, 6.78), (6.6, 21.72, 9.12), (-6.6, 21.72, 9.12),
                     (1, 1, 1), (0, -1, 0), ((0, 0), (1, 0), (1, 1), (0, 1)))
    # Buts + filets
    white = (0.93, 0.96, 1.0)
    net_col = (0.62, 0.70, 0.80)
    for sign in (-1, 1):
        for y in (-1.5, 1.5):
            static.add_box(sign * 20.0, y, 1.0, 0.13, 0.13, 2.0, white)
            static.add_box(sign * 21.0, y, 0.75, 0.08, 0.08, 1.5, _mix(white, (0.6, 0.65, 0.7), 0.2))
        static.add_box(sign * 20.0, 0, 2.0, 0.13, 3.13, 0.13, white)
        static.add_box(sign * 21.0, 0, 1.5, 0.08, 3.13, 0.08, _mix(white, (0.6, 0.65, 0.7), 0.2))
        for i in range(-5, 6):
            yy = i * 0.28
            net.add_box(sign * 21.0, yy, 1.0, 0.018, 0.018, 2.0, net_col)
        for zz in (0.35, 0.70, 1.05, 1.40, 1.75, 2.0):
            net.add_box(sign * 21.0, 0, zz, 0.018, 3.0, 0.018, net_col)
            for y in (-1.5, 1.5):
                net.add_box(sign * 20.5, y, zz, 1.0, 0.018, 0.018, net_col)
        for y in (-1.5, 1.5):
            for k in range(1, 4):
                net.add_box(sign * (20.0 + k * 0.25), y, 1.0, 0.016, 0.016, 2.0, net_col)
    # Bancs de touche : remplaçants et coach
    for xbench, team_col, bib in ((-7.5, home, (1.0, 0.82, 0.40)), (7.5, away, (0.56, 0.85, 1.0))):
        static.add_box(xbench, -12.9, 0.36, 6.5, 0.75, 0.55, (0.05, 0.10, 0.16),
                       top_color=_mix(team_col, (0.08, 0.14, 0.22), 0.35))
        static.add_box(xbench, -12.9, 0.72, 6.5, 0.85, 0.10, _mix(team_col, (0.04, 0.08, 0.12), 0.38))
        for k in range(4):
            sx = xbench - 2.1 + k * 1.25
            shirt = bib if k % 2 == 0 else _mix(team_col, (1, 1, 1), 0.26)
            crowd.add_box(sx, -12.68, 0.98, 0.34, 0.24, 0.44, shirt, top_color=_mix(shirt, (1, 1, 1), 0.14))
            crowd.add_low_sphere(sx, -12.68, 1.34, 0.10, (0.84, 0.61, 0.38), seg=6, rings=3)
            crowd.add_low_sphere(sx, -12.67, 1.39, 0.095, (0.17, 0.11, 0.08), seg=6, rings=2, scale=(1, 1, 0.72))
        static.add_box(xbench, -13.29, 0.24, 6.6, 0.07, 0.36, _mix(team_col, (0.04, 0.08, 0.12), 0.42))
        for px in (xbench - 3.28, xbench + 3.28):
            static.add_box(px, -12.55, 0.86, 0.07, 0.07, 1.62, (0.14, 0.24, 0.35),
                           top_color=(0.35, 0.50, 0.64))
        crowd.add_box(xbench + 3.30, -12.42, 1.05, 0.36, 0.26, 0.62, _mix(team_col, (0.03, 0.05, 0.09), 0.32))
        crowd.add_low_sphere(xbench + 3.30, -12.42, 1.50, 0.10, (0.84, 0.61, 0.38), seg=6, rings=3)
        crowd.add_low_sphere(xbench + 3.31, -12.41, 1.55, 0.095, (0.17, 0.11, 0.08), seg=6, rings=2, scale=(1, 1, 0.72))
    _build_crowd(crowd, arena)


def _lighten_np(c, ratio):
    return _mix(c, (1, 1, 1), ratio)


def _build_beam_mesh(arena):
    """Faisceaux volumétriques stylisés (quads additifs) depuis les projecteurs."""
    parts = []
    col = np.array([1.0, 0.93, 0.78] if arena.lighting >= 4 else [0.78, 0.88, 1.0], dtype="f4")
    intensity = 0.030 + 0.004 * max(1, min(8, arena.lighting))
    fixtures = []
    n = 4 if arena.lighting >= 7 else 3 if arena.lighting >= 4 else 2
    for k in range(n):
        xl = (-18.0 + (36.0 * k / float(max(1, n - 1)))) if n > 1 else 0.0
        fixtures.append((xl, 20.2, 9.85, xl * 0.72, 3.2, 0.0))
    for sgn in (-1, 1):
        for yy in (-8.0, 0.0, 8.0):
            fixtures.append((sgn * 29.8, yy, 9.80, sgn * 15.0, yy * 0.75, 0.0))
    for (x0, y0, z0, tx, ty, tz) in fixtures:
        for ang in (0.0, math.pi / 2.0):
            dx, dy = math.cos(ang), math.sin(ang)
            w0 = 0.12; w1 = 2.6
            p0 = (x0 - dx * w0, y0 - dy * w0, z0)
            p1 = (x0 + dx * w0, y0 + dy * w0, z0)
            p2 = (tx + dx * w1, ty + dy * w1, tz)
            p3 = (tx - dx * w1, ty - dy * w1, tz)
            arr = np.zeros((6, 10), dtype="f4")
            pts = (p0, p1, p2, p0, p2, p3)
            for i, pt in enumerate(pts):
                arr[i, 0:3] = pt; arr[i, 3:6] = (0, 0, 1); arr[i, 6:10] = (col[0], col[1], col[2], intensity)
            parts.append(arr)
    return np.vstack(parts).astype("f4") if parts else np.zeros((0, 10), dtype="f4")


def build_arena_meshes(arena):
    static = MeshBuilder(); crowd = MeshBuilder(); net = MeshBuilder(); led = MeshBuilder()
    _build_static_mesh(arena, static, crowd, net, led)
    static_arr = static.build(); crowd_arr = crowd.build()
    if len(crowd_arr):
        crowd_arr[:, 9] = 2.0  # marqueur shader : public animable (balancement/sauts)
    net_arr = net.build(); led_arr = led.build(); beams_arr = _build_beam_mesh(arena)
    return {
        "floor": _floor_mesh(),
        "static": static_arr,
        "crowd": crowd_arr,
        "net": net_arr,
        "led": led_arr,
        "beams": beams_arr,
        "counts": {"static": static_arr.shape[0] // 3, "crowd": crowd_arr.shape[0] // 3,
                   "net": net_arr.shape[0] // 3, "led": led_arr.shape[0] // 3,
                   "beams": beams_arr.shape[0] // 3},
    }


# --------------------------------------------------------------------------- textures
def _qimage_to_rgba(arr_img):
    w, h = arr_img.width(), arr_img.height()
    ptr = arr_img.constBits()
    data = np.frombuffer(ptr, dtype=np.uint8).reshape((h, arr_img.bytesPerLine()))
    rgba = data[:, :w * 4].reshape((h, w, 4)).copy()
    return rgba[::-1]  # OpenGL : origine en bas


def make_floor_textures(arena, width=2048, height=1024):
    w, h = int(width), int(height)
    img = QImage(w, h, QImage.Format_RGBA8888)
    img.fill(QColor(14, 86, 62))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    rng = np.random.default_rng(2027)
    # Planches / bandes de PVC sportif
    strips = 20
    for i in range(strips):
        x0 = int(i * w / strips); x1 = int((i + 1) * w / strips)
        base = QColor(14, 86, 62) if i % 2 == 0 else QColor(18, 95, 69)
        p.fillRect(x0, 0, max(1, x1 - x0), h, base)
    for j in range(1, 8):
        yy = int(j * h / 8)
        p.setPen(QPen(QColor(10, 62, 45, 120), 1))
        p.drawLine(0, yy, w, yy)
    # veinage / grain subtil
    for _ in range(900):
        xx = int(rng.integers(0, w)); yy = int(rng.integers(0, h))
        ln = int(rng.integers(8, 46)); xx2 = min(w, xx + ln)
        shade = int(rng.integers(-6, 7))
        col = QColor(max(0, min(255, 18 + shade)), max(0, min(255, 90 + shade * 2)), max(0, min(255, 66 + shade)), 70)
        p.setPen(QPen(col, 1)); p.drawLine(xx, yy, xx2, yy)
    # Zones de 6m légèrement teintées
    home = _qcolor(arena.h_color); away = _qcolor(arena.a_color)
    for x0m, c in ((0.0, away), (34.0, home)):
        col = QColor(c); col.setAlpha(22)
        p.fillRect(int(x0m * w / 40.0), int(5.0 * h / 20.0), int(6.0 * w / 40.0), int(10.0 * h / 20.0), col)
    # Lignes réglementaires (marges 0.35 m)
    line_col = QColor(232, 240, 232, 232)
    pen_main = QPen(line_col, max(3, int(round(w / 40.0 * 0.11))))
    p.setPen(pen_main); p.setBrush(Qt.NoBrush)
    mx = int(0.35 * w / 40.0); my = int(0.35 * h / 20.0)
    p.drawRect(mx, my, w - 2 * mx, h - 2 * my)
    p.drawLine(int(w / 2), my, int(w / 2), h - my)
    cx, cy = w / 2.0, h / 2.0
    r_circle = 3.0 * w / 40.0
    p.drawEllipse(QPointF(cx, cy), r_circle, r_circle)
    p.setBrush(line_col); p.setPen(Qt.NoPen)
    p.drawEllipse(QPointF(cx, cy), max(3.0, w / 40.0 * 0.14), max(3.0, w / 40.0 * 0.14))
    # zones de 6m et marques de penaltys
    p.setPen(pen_main); p.setBrush(Qt.NoBrush)
    scale_x = w / 40.0; scale_y = h / 20.0
    for sign in (-1, 1):
        xg = (sign * 20.0 + 20.0) * scale_x
        x6 = (sign * 14.0 + 20.0) * scale_x
        y5a = (-5.0 + 10.0) * scale_y; y5b = (5.0 + 10.0) * scale_y
        p.drawLine(int(xg), int(y5a), int(x6), int(y5a))
        p.drawLine(int(xg), int(y5b), int(x6), int(y5b))
        p.drawLine(int(x6), int(y5a), int(x6), int(y5b))
        # points de penalty 6m et 10m
        for dist in (6.0, 10.0):
            px = (sign * (20.0 - dist) + 20.0) * scale_x
            p.drawEllipse(QPointF(px, cy), max(3.0, 0.11 * scale_x), max(3.0, 0.11 * scale_x))
        # marque du point de corner
        p.drawEllipse(QPointF((sign * 20.0 + 20.0) * scale_x, (sign * 10.0 + 10.0) * scale_y), 3.0, 3.0)
    # arcs de corner corrects (rayon 0.25m)
    p.setPen(pen_main)
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx_m = sx * 20.0; cy_m = sy * 10.0
            px = (cx_m + 20.0) * scale_x; py = (cy_m + 10.0) * scale_y
            rpx = 0.25 * scale_x
            # quart de cercle tourné vers l'intérieur
            start = {(-1, -1): 0, (1, -1): 90, (1, 1): 180, (-1, 1): 270}[(sx, sy)]
            p.drawArc(QRectF(px - rpx, py - rpx, 2 * rpx, 2 * rpx), start * 16, 90 * 16)
    # Écusson central aux couleurs du club hôte
    p.setPen(Qt.NoPen)
    c1 = _qcolor(arena.v1); c2 = _qcolor(arena.v2)
    rr = 1.35 * scale_x
    p.setBrush(c1); p.drawEllipse(QPointF(cx, cy), rr, rr)
    ring_pen = QPen(QColor(255, 255, 255, 105), max(3, int(rr * 0.10)))
    p.setPen(ring_pen); p.setBrush(Qt.NoBrush)
    p.drawEllipse(QPointF(cx, cy), rr * 0.86, rr * 0.86)
    p.setPen(Qt.NoPen); p.setBrush(c2)
    p.drawEllipse(QPointF(cx, cy), rr * 0.66, rr * 0.66)
    p.setPen(QColor(255, 240, 200, 210))
    fnt = QFont("Segoe UI", max(18, int(rr * 0.42)), QFont.Black)
    p.setFont(fnt)
    club = (arena.club or arena.h_name or "FM").strip()
    initials = "".join(part[0] for part in club.split()[:2]).upper() or "FM"
    p.drawText(QRectF(cx - rr, cy - rr * 0.55, 2 * rr, rr * 1.1), Qt.AlignCenter, initials)
    p.end()
    rgba = _qimage_to_rgba(img)
    # grain / micro-variation
    rgb = rgba[..., :3].astype(np.int16)
    noise = rng.integers(-3, 4, size=(h, w, 1), dtype=np.int16)
    rgb = np.clip(rgb + noise, 0, 255).astype(np.uint8)
    rgba[..., :3] = rgb
    # roughness map : reflets doux et joints légèrement plus rugueux
    rough = np.full((h, w), 0.30, dtype="f4")
    yy = np.linspace(0, 1, h, dtype="f4")[:, None]
    xx = np.linspace(0, 1, w, dtype="f4")[None, :]
    rough += 0.025 * np.sin(xx * 2 * np.pi * 20.0) ** 2
    rough += 0.014 * np.sin(yy * 2 * np.pi * 8.0 + 0.5) ** 2
    rough += rng.normal(0.0, 0.007, size=(h, w)).astype("f4")
    rough = np.clip(rough, 0.22, 0.75)
    rough_u8 = (rough * 255.0).astype(np.uint8)
    # normal map : dérivée douce de la hauteur des joints / grain
    height_map = (0.55 + 0.035 * np.sin(xx * 2 * np.pi * 20.0)
                  + 0.015 * np.sin(yy * 2 * np.pi * 8.0) + rng.normal(0, 0.0025, (h, w))).astype("f4")
    dx = np.gradient(height_map, axis=1)
    dy = np.gradient(height_map, axis=0)
    strength = 10.0
    nx = -dx * strength; ny = -dy * strength; nz = np.ones_like(nx)
    ln = np.sqrt(nx * nx + ny * ny + nz * nz)
    nrm = np.stack(((nx / ln * 0.5 + 0.5) * 255, (ny / ln * 0.5 + 0.5) * 255, (nz / ln * 0.5 + 0.5) * 255), axis=-1)
    normal_rgba = np.concatenate((np.clip(nrm, 0, 255).astype(np.uint8), np.full((h, w, 1), 255, dtype=np.uint8)), axis=-1)
    return rgba.tobytes(), normal_rgba.tobytes(), rough_u8[::-1].tobytes(), (w, h)


def make_led_texture(arena, width=1024, height=64):
    w, h = int(width), int(height)
    img = QImage(w, h, QImage.Format_RGBA8888)
    img.fill(QColor(6, 12, 22))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    grad = QLinearGradient(0, 0, w, 0)
    grad.setColorAt(0.0, QColor(10, 20, 36)); grad.setColorAt(0.5, QColor(14, 28, 48)); grad.setColorAt(1.0, QColor(10, 20, 36))
    p.fillRect(0, 0, w, h, grad)
    names = list(arena.sponsors) if arena.sponsors else [arena.club or arena.h_name or "FUTSAL MANAGER 2027"]
    palette = [(255, 209, 102), (102, 200, 255), (255, 140, 120), (143, 224, 176), (200, 182, 255), (246, 242, 230)]
    base_px = int(h * 0.46)
    slots = max(6, len(names) * 2)
    seg_w = w / float(slots)
    for i in range(slots):
        name = str(names[i % len(names)]).upper()[:18]
        rgb = palette[(i + hash(name)) % len(palette)]
        col = QColor(*rgb)
        x0 = int(i * seg_w + 10); x1 = int((i + 1) * seg_w - 10)
        p.setPen(QPen(QColor(col.red(), col.green(), col.blue(), 120), 1))
        p.setBrush(QColor(col.red(), col.green(), col.blue(), 24))
        p.drawRoundedRect(QRectF(x0, 5, max(1, x1 - x0), h - 10), 6, 6)
        # police ajustée pour tenir dans chaque cellule (pas de texte tronqué/chevauché)
        px = base_px
        fnt = QFont("Segoe UI", px, QFont.Black)
        while px > 10:
            fm = QFontMetrics(fnt)
            if fm.horizontalAdvance(name) <= max(8, x1 - x0 - 8):
                break
            px -= 2
            fnt = QFont("Segoe UI", px, QFont.Black)
        p.setFont(fnt)
        p.setPen(col)
        p.drawText(QRectF(x0, 0, max(1, x1 - x0), h), Qt.AlignCenter, name)
    p.end()
    return _qimage_to_rgba(img).tobytes(), (w, h)


def make_number_texture(width=640, height=64):
    """Atlas 0-9 (10 cellules) pour les numéros de maillot dans le shader."""
    w, h = int(width), int(height)
    img = QImage(w, h, QImage.Format_RGBA8888)
    img.fill(QColor(0, 0, 0, 0))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setFont(QFont("Segoe UI", int(h * 0.68), QFont.Black))
    p.setPen(QColor(255, 255, 255))
    cell = w / 10.0
    for d in range(10):
        p.drawText(QRectF(d * cell, 0, cell, h), Qt.AlignCenter, str(d))
    p.end()
    return _qimage_to_rgba(img).tobytes(), (w, h)


def make_ball_texture(width=1024, height=512):
    w, h = int(width), int(height)
    img = QImage(w, h, QImage.Format_RGBA8888)
    img.fill(QColor(246, 249, 252))
    p = QPainter(img); p.setRenderHint(QPainter.Antialiasing, True)
    rng = random.Random(77)
    p.setPen(QPen(QColor(22, 30, 43), 5)); p.setBrush(QColor(24, 34, 48))
    # motifs sombres répartis façon ballon de futsal
    for row in range(3):
        for col in range(6):
            cx = (col + 0.5 + (0.5 if row % 2 else 0)) * w / 6.0
            cy = (row + 0.5) * h / 3.0
            r = min(w / 6.0, h / 3.0) * 0.27
            pts = []
            for k in range(5):
                a = -math.pi / 2 + 2 * math.pi * k / 5 + rng.uniform(-0.12, 0.12)
                pts.append(QPointF(cx + math.cos(a) * r * 1.15, cy + math.sin(a) * r * 0.92))
            p.setBrush(QColor(24, 34, 48)); p.drawPolygon(QPolygonF(pts))
    p.setPen(QPen(QColor(210, 50, 60), 4)); p.setBrush(Qt.NoBrush)
    p.drawLine(0, h / 2, w, h / 2)
    p.end()
    return _qimage_to_rgba(img).tobytes(), (w, h)
