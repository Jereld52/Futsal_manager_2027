# -*- coding: utf-8 -*-
"""Petites mathématiques 3D (numpy) pour le moteur de rendu moderne."""
import math
import numpy as np


def normalize(v):
    arr = np.asarray(v, dtype="f4")
    n = float(np.linalg.norm(arr))
    if n < 1e-9:
        return np.array([0.0, 0.0, 1.0], dtype="f4")
    return arr / n


def identity():
    return np.eye(4, dtype="f4")


def translation(x, y, z):
    m = np.eye(4, dtype="f4")
    m[0, 3] = float(x); m[1, 3] = float(y); m[2, 3] = float(z)
    return m


def scaling(x, y, z):
    m = np.eye(4, dtype="f4")
    m[0, 0] = float(x); m[1, 1] = float(y); m[2, 2] = float(z)
    return m


def rotation_x(a):
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4, dtype="f4")
    m[1, 1] = c; m[1, 2] = -s; m[2, 1] = s; m[2, 2] = c
    return m


def rotation_y(a):
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4, dtype="f4")
    m[0, 0] = c; m[0, 2] = s; m[2, 0] = -s; m[2, 2] = c
    return m


def rotation_z(a):
    c, s = math.cos(a), math.sin(a)
    m = np.eye(4, dtype="f4")
    m[0, 0] = c; m[0, 1] = -s; m[1, 0] = s; m[1, 1] = c
    return m


def look_at(eye, target, up=(0.0, 0.0, 1.0)):
    eye = np.asarray(eye, dtype="f4")
    target = np.asarray(target, dtype="f4")
    up = np.asarray(up, dtype="f4")
    f = normalize(target - eye)
    s = normalize(np.cross(f, up))
    if float(np.linalg.norm(s)) < 1e-6:
        s = np.array([1.0, 0.0, 0.0], dtype="f4")
    u = np.cross(s, f)
    m = np.eye(4, dtype="f4")
    m[0, 0:3] = s
    m[1, 0:3] = u
    m[2, 0:3] = -f
    m[0, 3] = -float(np.dot(s, eye))
    m[1, 3] = -float(np.dot(u, eye))
    m[2, 3] = float(np.dot(f, eye))
    return m


def perspective(fovy_deg, aspect, near, far):
    f = 1.0 / math.tan(math.radians(max(5.0, float(fovy_deg))) / 2.0)
    aspect = max(1e-4, float(aspect))
    n, fa = float(near), float(far)
    m = np.zeros((4, 4), dtype="f4")
    m[0, 0] = f / aspect
    m[1, 1] = f
    m[2, 2] = (fa + n) / (n - fa)
    m[2, 3] = (2.0 * fa * n) / (n - fa)
    m[3, 2] = -1.0
    return m


def ortho(left, right, bottom, top, near, far):
    l, r, b, t, n, f = map(float, (left, right, bottom, top, near, far))
    m = np.eye(4, dtype="f4")
    m[0, 0] = 2.0 / (r - l)
    m[1, 1] = 2.0 / (t - b)
    m[2, 2] = -2.0 / (f - n)
    m[0, 3] = -(r + l) / (r - l)
    m[1, 3] = -(t + b) / (t - b)
    m[2, 3] = -(f + n) / (f - n)
    return m


def mat4_to_bytes(m):
    """Colonne-majeur pour les uniforms OpenGL (ModernGL)."""
    return np.asarray(m, dtype="f4").T.tobytes()


def orient_z_to(p0, p1):
    """Matrice de rotation 3x3 alignant +Z sur p0->p1 (retourne R, longueur)."""
    p0 = np.asarray(p0, dtype="f4")
    p1 = np.asarray(p1, dtype="f4")
    d = p1 - p0
    length = float(np.linalg.norm(d))
    if length < 1e-6:
        return np.eye(3, dtype="f4"), 0.0
    z = d / length
    ref = np.array([0.0, 0.0, 1.0], dtype="f4")
    if abs(float(np.dot(z, ref))) > 0.995:
        ref = np.array([0.0, 1.0, 0.0], dtype="f4")
    x = normalize(np.cross(ref, z))
    y = np.cross(z, x)
    return np.column_stack((x, y, z)).astype("f4"), length


def make_model_matrix(p0, p1):
    """Matrice modèle (rotation+translation) pour un cylindre local Z 0..1."""
    R, length = orient_z_to(p0, p1)
    m = np.eye(4, dtype="f4")
    m[0:3, 0:3] = R
    m[0:3, 3] = np.asarray(p0, dtype="f4")
    return m, length


def rotation_axis(axis, angle):
    """Matrice de rotation 4x4 autour d'un axe unitaire (Rodrigues)."""
    ax = np.asarray(axis, dtype="f4")
    n = float(np.linalg.norm(ax))
    if n < 1e-9:
        return np.eye(4, dtype="f4")
    x, y, z = ax / n
    c, s = math.cos(angle), math.sin(angle)
    t = 1.0 - c
    m = np.eye(4, dtype="f4")
    m[0, 0] = t * x * x + c; m[0, 1] = t * x * y - s * z; m[0, 2] = t * x * z + s * y
    m[1, 0] = t * x * y + s * z; m[1, 1] = t * y * y + c; m[1, 2] = t * y * z - s * x
    m[2, 0] = t * x * z - s * y; m[2, 1] = t * y * z + s * x; m[2, 2] = t * z * z + c
    return m


def billboard_basis(fwd):
    pass
