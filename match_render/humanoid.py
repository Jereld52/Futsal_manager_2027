# -*- coding: utf-8 -*-
"""Personnages humanoïdes squelettés (Phase 4).

- Maillage unique lisse par sections profilées (torse, tête, bras, mains,
  jambes, chaussettes, chaussures) avec normales lissées, matières par sommet
  et peau à 17 os (4 influences max).
- Export/chargement glTF 2.0 (GLB) via `gltf.py` : l'asset
  `assets/models/humanoid.glb` est généré par ce module et rechargé par le
  renderer ; le maillage procédural sert de repli.
- Animation procédurale squelettique (course, idle, passe, frappe, duel,
  réception, plongeon gardien, célébration, arbitre) calculée en matrices
  d'os prêtes pour le skinning GPU. Aucun accès au modèle de match.
"""
import math
import os

import numpy as np

from .gltf import CharacterMeshData, load_character_glb, write_character_glb

BONE_NAMES = (
    "hips", "spine", "chest", "neck", "head",
    "upperarm_l", "forearm_l", "hand_l",
    "upperarm_r", "forearm_r", "hand_r",
    "thigh_l", "shin_l", "foot_l",
    "thigh_r", "shin_r", "foot_r",
)
BONE_PARENT = (
    -1, 0, 1, 2, 3,
    2, 5, 6,
    2, 8, 9,
    0, 11, 12,
    0, 14, 15,
)
BONE_PIVOTS = (
    (0.0, 0.0, 0.86),     # hips (racine)
    (0.0, 0.0, 1.05),     # spine
    (0.0, 0.0, 1.24),     # chest
    (0.0, 0.0, 1.47),     # neck
    (0.0, 0.0, 1.56),     # head
    (0.0, 0.205, 1.41),   # upperarm_l
    (0.0, 0.296, 1.165),  # forearm_l
    (0.0, 0.334, 0.938),  # hand_l
    (0.0, -0.205, 1.41),
    (0.0, -0.296, 1.165),
    (0.0, -0.334, 0.938),
    (0.0, 0.105, 0.86),   # thigh_l
    (0.0, 0.112, 0.47),   # shin_l
    (0.0, 0.116, 0.085),  # foot_l
    (0.0, -0.105, 0.86),
    (0.0, -0.112, 0.47),
    (0.0, -0.116, 0.085),
)
BONE_COUNT = len(BONE_NAMES)
_BONE_INDEX = {name: i for i, name in enumerate(BONE_NAMES)}
_PIVOTS_NP = np.asarray(BONE_PIVOTS, dtype="f4")

L1_LEG = 0.86 - 0.47
L2_LEG = 0.47 - 0.085

# Racine du dépôt : match_render/../assets/models/humanoid.glb
_ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_GLB_PATH = os.path.join(_ROOT_DIR, "assets", "models", "humanoid.glb")


# =========================================================================== mesh
def _norm(v):
    v = np.asarray(v, dtype="f4")
    n = float(np.linalg.norm(v))
    if n < 1e-9:
        return np.array([1.0, 0.0, 0.0], dtype="f4")
    return v / n


def _w(*pairs):
    ids = [0, 0, 0, 0]
    ws = [0.0, 0.0, 0.0, 0.0]
    total = 0.0
    for k, (name, weight) in enumerate(pairs[:4]):
        ids[k] = _BONE_INDEX[name]
        ws[k] = float(weight)
        total += float(weight)
    if total <= 1e-8:
        total = 1.0
        ws[0] = 1.0
    ws = [w / total for w in ws]
    return ids, ws


def _mix_w(a, b, t):
    """Interpolation linéaire de deux jeux de poids (a->b selon t)."""
    ids_a, ws_a = a
    ids_b, ws_b = b
    acc = {}
    for i in range(4):
        if ws_a[i] > 1e-6:
            acc[ids_a[i]] = acc.get(ids_a[i], 0.0) + ws_a[i] * (1.0 - t)
        if ws_b[i] > 1e-6:
            acc[ids_b[i]] = acc.get(ids_b[i], 0.0) + ws_b[i] * t
    pairs = sorted(acc.items(), key=lambda kv: -kv[1])[:4]
    ids = [p[0] for p in pairs] + [0] * (4 - len(pairs))
    ws = [p[1] for p in pairs] + [0.0] * (4 - len(pairs))
    total = sum(ws) or 1.0
    return ids, [w / total for w in ws]


def build_procedural_mesh():
    """Construit le maillage humanoïde skinné (environ 2 000 sommets)."""
    verts_p = []
    verts_n = []
    verts_m = []
    verts_j = []
    verts_w = []
    tris = []

    def emit_tube(centers, radii, mat, ring_w, around=12, ref_axis=None,
                  cap_start=False, cap_end=False, arc=None):
        centers = [np.asarray(c, dtype="f4") for c in centers]
        radii = [(float(r[0]), float(r[1])) if not isinstance(r, (int, float)) else (float(r), float(r))
                 for r in radii]
        n_rings = len(centers)
        ref = np.asarray(ref_axis if ref_axis is not None else (1.0, 0.0, 0.0), dtype="f4")
        frames = []
        for i in range(n_rings):
            if i == 0:
                t = _norm(centers[1] - centers[0])
            elif i == n_rings - 1:
                t = _norm(centers[-1] - centers[-2])
            else:
                t = _norm(centers[i + 1] - centers[i - 1])
            u = ref - t * float(np.dot(ref, t))
            if float(np.linalg.norm(u)) < 0.25:
                alt = np.array([0.0, 1.0, 0.0], dtype="f4")
                u = alt - t * float(np.dot(alt, t))
            u = _norm(u)
            v = _norm(np.cross(t, u))
            frames.append((t, u, v))
        if arc is None:
            angs = [2.0 * math.pi * k / around for k in range(around)]
            closed = True
        else:
            angs = [arc[0] + (arc[1] - arc[0]) * k / (around - 1) for k in range(around)]
            closed = False
        n_ang = len(angs)
        base = len(verts_p)
        grid = []
        for i in range(n_rings):
            t, u, v = frames[i]
            c = centers[i]
            rx, ry = radii[i]
            row = []
            for k, a in enumerate(angs):
                ca, sa = math.cos(a), math.sin(a)
                row.append(c + u * (ca * rx) + v * (sa * ry))
            grid.append(row)
        # normales par différences finies (méridien x circonférence)
        for i in range(n_rings):
            t, u, v = frames[i]
            c = centers[i]
            i0 = max(0, i - 1); i1 = min(n_rings - 1, i + 1)
            for k in range(n_ang):
                p = grid[i][k]
                km = (k - 1) % n_ang if closed else max(0, k - 1)
                kp = (k + 1) % n_ang if closed else min(n_ang - 1, k + 1)
                a_tan = grid[i][kp] - grid[i][km]
                m_tan = grid[i1][k] - grid[i0][k]
                nrm = np.cross(m_tan, a_tan)
                if float(np.linalg.norm(nrm)) < 1e-8:
                    nrm = u * math.cos(angs[k]) + v * math.sin(angs[k])
                nrm = _norm(nrm)
                radial = p - c
                flip = 1.0 if float(np.dot(nrm, radial)) >= 0.0 else -1.0
                verts_p.append(p)
                verts_n.append(nrm * flip)
                verts_m.append(float(mat))
                ids, ws = ring_w[i]
                verts_j.append(ids)
                verts_w.append(ws)
        for i in range(n_rings - 1):
            for k in range(n_ang if closed else n_ang - 1):
                k2 = (k + 1) % n_ang
                a = base + i * n_ang + k
                b = base + i * n_ang + k2
                c = base + (i + 1) * n_ang + k2
                d = base + (i + 1) * n_ang + k
                tris.append((a, b, c))
                tris.append((a, c, d))
        if cap_start and closed:
            t = frames[0][0]
            ci = len(verts_p)
            verts_p.append(centers[0].copy()); verts_n.append(-t)
            verts_m.append(float(mat)); ids, ws = ring_w[0]
            verts_j.append(ids); verts_w.append(ws)
            for k in range(n_ang):
                k2 = (k + 1) % n_ang
                tris.append((ci, base + k2, base + k))
        if cap_end and closed:
            t = frames[-1][0]
            ci = len(verts_p)
            verts_p.append(centers[-1].copy()); verts_n.append(t)
            verts_m.append(float(mat)); ids, ws = ring_w[-1]
            verts_j.append(ids); verts_w.append(ws)
            last = base + (n_rings - 1) * n_ang
            for k in range(n_ang):
                k2 = (k + 1) % n_ang
                tris.append((ci, last + k, last + k2))

    W_HIPS = _w(("hips", 1.0))
    W_SPINE = _w(("spine", 1.0))
    W_CHEST = _w(("chest", 1.0))
    W_NECK = _w(("neck", 1.0))
    W_HEAD = _w(("head", 1.0))
    W_HIPS_SPINE = _w(("hips", 0.65), ("spine", 0.35))
    W_SPINE_CHEST = _w(("spine", 0.55), ("chest", 0.45))
    W_CHEST_NECK = _w(("chest", 0.6), ("neck", 0.4))
    W_HEAD_NECK = _w(("head", 0.7), ("neck", 0.3))

    # ---- torse : short, ceinture, maillot, col, cou (silhouette athlétique)
    emit_tube([(0, 0, 0.795), (0, 0, 0.845), (0, 0, 0.905), (0, 0, 0.945)],
              [(0.108, 0.158), (0.113, 0.165), (0.110, 0.156), (0.104, 0.149)],
              3, [W_HIPS, W_HIPS, _w(("hips", 0.75), ("spine", 0.25)), W_HIPS_SPINE],
              around=18, cap_start=True)
    emit_tube([(0, 0, 0.945), (0, 0, 0.972)],
              [(0.107, 0.151), (0.105, 0.149)], 6,
              [W_HIPS_SPINE, _w(("spine", 0.75), ("hips", 0.25))], around=18)
    emit_tube([(0, 0, 0.965), (0, 0, 1.02), (0, 0, 1.085), (0, 0, 1.155), (0, 0, 1.235),
               (0, 0, 1.315), (0, 0, 1.385), (0, 0, 1.435), (0, 0, 1.47), (0, 0, 1.488)],
              [(0.104, 0.149), (0.107, 0.155), (0.115, 0.168), (0.123, 0.184), (0.130, 0.200),
               (0.131, 0.208), (0.126, 0.206), (0.111, 0.184), (0.078, 0.116), (0.060, 0.074)],
              2, [_w(("spine", 0.75), ("hips", 0.25)), _w(("spine", 0.65), ("chest", 0.35)),
                  _w(("spine", 0.30), ("chest", 0.70)), W_CHEST, W_CHEST, W_CHEST, W_CHEST,
                  _w(("chest", 0.85), ("spine", 0.15)), _w(("chest", 0.65), ("neck", 0.35)),
                  _w(("neck", 0.75), ("chest", 0.25))],
              around=18)
    emit_tube([(0, 0, 1.468), (0, 0, 1.494)],
              [(0.064, 0.068), (0.058, 0.062)], 6,
              [_w(("chest", 0.55), ("neck", 0.45)), W_NECK], around=14)
    emit_tube([(0, 0, 1.462), (0, 0, 1.512), (0, 0, 1.570)],
              [(0.052, 0.056), (0.050, 0.054), (0.053, 0.057)], 0,
              [W_CHEST_NECK, _w(("neck", 0.7), ("head", 0.3)), W_HEAD], around=12)

    # ---- tête, visage (mâchoire, yeux, sourcils, bouche), oreilles, cheveux
    emit_tube([(0.004, 0, 1.530), (0.013, 0, 1.560), (0.013, 0, 1.598), (0.010, 0, 1.638),
               (0.008, 0, 1.680), (0.008, 0, 1.720), (0.006, 0, 1.755), (0.004, 0, 1.785),
               (0.002, 0, 1.803)],
              [(0.043, 0.048), (0.072, 0.066), (0.087, 0.080), (0.096, 0.088),
               (0.098, 0.090), (0.096, 0.088), (0.086, 0.079), (0.065, 0.060), (0.029, 0.027)],
              0, [W_HEAD] * 9, around=16, cap_start=True, cap_end=True)
    # nez
    emit_tube([(0.090, 0, 1.658), (0.116, 0, 1.641), (0.114, 0, 1.622)],
              [(0.018, 0.020), (0.016, 0.017), (0.009, 0.010)], 0,
              [W_HEAD] * 3, around=8, cap_end=True)
    # bouche (léger sourire) sur la surface du visage
    emit_tube([(0.099, -0.025, 1.600), (0.105, 0.0, 1.594), (0.099, 0.025, 1.600)],
              [(0.0045, 0.006), (0.0055, 0.007), (0.0045, 0.006)], 11,
              [W_HEAD] * 3, around=5, cap_start=True, cap_end=True)
    for sy in (-1.0, 1.0):
        # oreilles
        emit_tube([(0.0, sy * 0.082, 1.664), (0.0, sy * 0.099, 1.665)],
                  [(0.020, 0.027), (0.016, 0.023)], 0, [W_HEAD, W_HEAD],
                  around=8, cap_start=True, cap_end=True)
        # globe oculaire (blanc) + pupille sombre, affleurants sur le visage
        emit_tube([(0.093, sy * 0.033, 1.670), (0.109, sy * 0.033, 1.670)],
                  [(0.010, 0.012), (0.0065, 0.008)], 10, [W_HEAD, W_HEAD],
                  around=7, cap_end=True)
        emit_tube([(0.107, sy * 0.033, 1.669), (0.113, sy * 0.033, 1.669)],
                  [(0.0045, 0.0055), (0.0028, 0.003)], 9, [W_HEAD, W_HEAD],
                  around=5, cap_end=True)
        # sourcil
        emit_tube([(0.099, sy * 0.048, 1.697), (0.102, sy * 0.033, 1.703),
                   (0.099, sy * 0.018, 1.698)],
                  [(0.0045, 0.005), (0.0055, 0.0057), (0.004, 0.0045)], 1,
                  [W_HEAD] * 3, around=5, cap_start=True, cap_end=True)
    # calotte + arc arrière (ligne de cheveux laissant le visage dégagé)
    emit_tube([(0.0, 0, 1.718), (0.0, 0, 1.756), (0.0, 0, 1.790), (0.0, 0, 1.816)],
              [(0.101, 0.094), (0.091, 0.085), (0.071, 0.066), (0.031, 0.030)], 1,
              [W_HEAD] * 4, around=16, cap_end=True)
    emit_tube([(0.004, 0, 1.596), (0.004, 0, 1.652), (0.004, 0, 1.706)],
              [(0.093, 0.087), (0.100, 0.094), (0.103, 0.095)], 1,
              [W_HEAD] * 3, around=11, arc=(math.radians(78), math.radians(282)))

    # ---- bras
    for side in (1.0, -1.0):
        tag = "l" if side > 0 else "r"
        W_UP = _w(("upperarm_" + tag, 1.0))
        W_FORE = _w(("forearm_" + tag, 1.0))
        W_HAND = _w(("hand_" + tag, 1.0))
        sh = (0.0, side * 0.175, 1.432)
        em = (0.0, side * 0.296, 1.165)
        wr = (0.0, side * 0.334, 0.938)
        # manche ajustée : transition douce avec le torse, plus de bourrelet
        emit_tube([sh, (0.0, side * 0.208, 1.398), (0.0, side * 0.236, 1.342)],
                  [(0.049, 0.051), (0.056, 0.057), (0.055, 0.055)], 2,
                  [_w(("chest", 0.45), ("upperarm_" + tag, 0.55)),
                   _w(("chest", 0.20), ("upperarm_" + tag, 0.80)), W_UP], around=12)
        emit_tube([(0.0, side * 0.235, 1.347), (0.0, side * 0.241, 1.324)],
                  [(0.057, 0.057), (0.055, 0.055)], 6,
                  [W_UP, _w(("forearm_" + tag, 0.2), ("upperarm_" + tag, 0.8))], around=12)
        emit_tube([(0.0, side * 0.241, 1.324), (0.0, side * 0.268, 1.245), em],
                  [(0.052, 0.052), (0.049, 0.050), (0.044, 0.045)], 0,
                  [W_UP, W_UP, _w(("upperarm_" + tag, 0.8), ("forearm_" + tag, 0.2))], around=12)
        if side > 0:
            # brassard de capitaine (matière 8) sur le biceps gauche
            emit_tube([(0.0, 0.251, 1.312), (0.0, 0.260, 1.276)],
                      [(0.0565, 0.0565), (0.0545, 0.0545)], 8,
                      [W_UP, W_UP], around=12)
        emit_tube([em, (0.0, side * 0.310, 1.095), (0.0, side * 0.322, 1.015), wr],
                  [(0.044, 0.045), (0.047, 0.048), (0.040, 0.041), (0.030, 0.032)], 0,
                  [_w(("upperarm_" + tag, 0.45), ("forearm_" + tag, 0.55)), W_FORE, W_FORE,
                   _w(("forearm_" + tag, 0.65), ("hand_" + tag, 0.35))], around=12)
        emit_tube([wr, (0.0, side * 0.340, 0.895), (0.0, side * 0.344, 0.840),
                   (0.0, side * 0.347, 0.800)],
                  [(0.028, 0.036), (0.030, 0.041), (0.027, 0.043), (0.022, 0.034)], 7,
                  [_w(("hand_" + tag, 0.7), ("forearm_" + tag, 0.3)), W_HAND, W_HAND, W_HAND],
                  around=10, cap_end=True)
        emit_tube([(0.026, side * 0.329, 0.886), (0.052, side * 0.338, 0.858)],
                  [(0.014, 0.016), (0.010, 0.011)], 7, [W_HAND, W_HAND],
                  around=6, cap_end=True)
        # quatre doigts (main anatomique, gants de gardien inclus)
        for fox, flen in ((-0.028, 0.050), (-0.009, 0.060), (0.010, 0.056), (0.028, 0.046)):
            bx = fox
            by = side * 0.347
            bz = 0.800
            emit_tube([(bx, by, bz), (bx * 1.05, by + side * 0.004, bz - 0.018),
                       (bx * 1.12, by + side * 0.010, bz - flen)],
                      [(0.0095, 0.0105), (0.0090, 0.0100), (0.0068, 0.0072)], 7,
                      [W_HAND] * 3, around=6, cap_end=True)

    # ---- jambes, chaussettes, chaussures
    for side in (1.0, -1.0):
        tag = "l" if side > 0 else "r"
        W_THIGH = _w(("thigh_" + tag, 1.0))
        W_SHIN = _w(("shin_" + tag, 1.0))
        W_FOOT = _w(("foot_" + tag, 1.0))
        ys = side
        emit_tube([(0, ys * 0.100, 0.868), (0, ys * 0.104, 0.810), (0, ys * 0.107, 0.745),
                   (0, ys * 0.110, 0.675), (0, ys * 0.112, 0.632)],
                  [(0.080, 0.084), (0.087, 0.090), (0.083, 0.086), (0.077, 0.079), (0.073, 0.075)],
                  3, [_w(("hips", 0.35), ("thigh_" + tag, 0.65)),
                      _w(("hips", 0.12), ("thigh_" + tag, 0.88)), W_THIGH, W_THIGH, W_THIGH],
                  around=12)
        emit_tube([(0, ys * 0.112, 0.634), (0, ys * 0.112, 0.612)],
                  [(0.075, 0.077), (0.072, 0.074)], 6, [W_THIGH, W_THIGH], around=12)
        emit_tube([(0, ys * 0.111, 0.622), (0, ys * 0.111, 0.560), (0, ys * 0.112, 0.500),
                   (0, ys * 0.112, 0.468)],
                  [(0.066, 0.068), (0.061, 0.063), (0.055, 0.057), (0.053, 0.055)], 0,
                  [W_THIGH, _w(("thigh_" + tag, 0.88), ("shin_" + tag, 0.12)),
                   _w(("thigh_" + tag, 0.55), ("shin_" + tag, 0.45)),
                   _w(("thigh_" + tag, 0.35), ("shin_" + tag, 0.65))], around=12)
        emit_tube([(0, ys * 0.112, 0.488), (0, ys * 0.112, 0.452)],
                  [(0.057, 0.059), (0.055, 0.057)], 6,
                  [W_SHIN, W_SHIN], around=12)
        emit_tube([(0, ys * 0.112, 0.470), (0, ys * 0.112, 0.430), (0, ys * 0.113, 0.350),
                   (0, ys * 0.114, 0.220), (0, ys * 0.115, 0.120), (0, ys * 0.115, 0.085)],
                  [(0.054, 0.056), (0.057, 0.059), (0.052, 0.054), (0.041, 0.042),
                   (0.035, 0.036), (0.034, 0.035)], 4,
                  [_w(("shin_" + tag, 0.75), ("thigh_" + tag, 0.25)), W_SHIN, W_SHIN, W_SHIN,
                   _w(("shin_" + tag, 0.82), ("foot_" + tag, 0.18)),
                   _w(("shin_" + tag, 0.35), ("foot_" + tag, 0.65))], around=12)
        yf = side * 0.115
        emit_tube([(-0.060, yf, 0.056), (-0.025, yf, 0.055), (0.030, yf, 0.053),
                   (0.090, yf, 0.048), (0.138, yf, 0.042), (0.168, yf, 0.036)],
                  [(0.034, 0.033), (0.043, 0.041), (0.047, 0.039), (0.045, 0.032),
                   (0.036, 0.024), (0.017, 0.012)], 5,
                  [W_FOOT] * 6, around=10, ref_axis=(0.0, 1.0, 0.0),
                  cap_start=True, cap_end=True)
        emit_tube([(-0.064, yf, 0.015), (-0.02, yf, 0.015), (0.04, yf, 0.015),
                   (0.10, yf, 0.015), (0.145, yf, 0.015), (0.172, yf, 0.015)],
                  [(0.036, 0.010), (0.047, 0.011), (0.051, 0.011), (0.049, 0.010),
                   (0.040, 0.009), (0.019, 0.006)], 9, [W_FOOT] * 6, around=10,
                  ref_axis=(0.0, 1.0, 0.0), cap_start=True, cap_end=True)
        # languette / lacets clairs sur le dessus de la chaussure
        emit_tube([(0.008, yf, 0.092), (0.058, yf, 0.084), (0.112, yf, 0.072)],
                  [(0.019, 0.009), (0.024, 0.009), (0.016, 0.007)], 10,
                  [W_FOOT] * 3, around=6, ref_axis=(0.0, 1.0, 0.0),
                  cap_start=True, cap_end=True)

    positions = np.asarray(verts_p, dtype="f4")
    # re-normalisation des normales (moyenne éventuelle non nécessaire ici)
    normals = np.asarray(verts_n, dtype="f4")
    ln = np.linalg.norm(normals, axis=1, keepdims=True)
    ln[ln < 1e-8] = 1.0
    normals = (normals / ln).astype("f4")
    mats = np.asarray(verts_m, dtype="f4")
    joints = np.asarray(verts_j, dtype="f4")
    weights = np.asarray(verts_w, dtype="f4")
    indices = np.asarray(tris, dtype="u4").reshape(-1)
    return CharacterMeshData(positions=positions, normals=normals, mats=mats,
                             joints=joints, weights=weights, indices=indices,
                             bone_names=BONE_NAMES, source="procedural")


def export_humanoid_glb(path=None):
    """Génère (ou régénère) l'asset GLB par défaut à partir du maillage procédural."""
    path = path or DEFAULT_GLB_PATH
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    mesh = build_procedural_mesh()
    write_character_glb(path, mesh, BONE_NAMES, BONE_PARENT, BONE_PIVOTS)
    return path


_MESH_CACHE = {}


def get_character_mesh(prefer_gltf=True, glb_path=None):
    """Retourne le maillage de personnage (GLB si présent, sinon procédural)."""
    path = glb_path or DEFAULT_GLB_PATH
    key = ("gltf" if prefer_gltf else "proc", os.path.abspath(path))
    cached = _MESH_CACHE.get(key)
    if cached is not None:
        return cached
    mesh = None
    if prefer_gltf and os.path.isfile(path):
        try:
            mesh = load_character_glb(path, BONE_NAMES)
        except Exception:
            mesh = None
    if mesh is None:
        mesh = build_procedural_mesh()
    _MESH_CACHE[key] = mesh
    return mesh


# Ré-export pour le renderer et les tests
from .humanoid_anim import build_character_draws  # noqa: E402,F401
