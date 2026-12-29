# -*- coding: utf-8 -*-
"""Animation squelettique vectorisée des personnages (Phase 4).

Chaque personnage est décrit par 17 triplets d'angles locaux (rx, ry, rz) et
des paramètres de racine ; le calcul des matrices d'os est fait en batch numpy
pour tous les personnages de l'image (une seule série d'opérations), puis
converti en matrices colonne-majeur prêtes pour le skinning GPU.
"""
import math

import numpy as np

from .humanoid import BONE_COUNT, BONE_PARENT, BONE_PIVOTS

_PIVOTS = np.asarray(BONE_PIVOTS, dtype="f4")
_L1 = 0.86 - 0.47
_L2 = 0.47 - 0.085
_PARENT = np.asarray(BONE_PARENT, dtype="i4")


def _leg_drop(f, b):
    d = (_L1 + _L2) - (_L1 * math.cos(f) + _L2 * math.cos(f - b))
    return max(0.0, min(0.32, d))


def _rot_batch(rx, ry, rz):
    """Matrices R = Rx(rx) @ Ry(ry) @ Rz(rz) pour des tableaux (...,)."""
    cx, sx = np.cos(rx), np.sin(rx)
    cy, sy = np.cos(ry), np.sin(ry)
    cz, sz = np.cos(rz), np.sin(rz)
    out = np.empty(rx.shape + (3, 3), dtype="f4")
    # Rx @ Ry @ Rz (calcul direct)
    out[..., 0, 0] = cy * cz
    out[..., 0, 1] = -cy * sz
    out[..., 0, 2] = sy
    out[..., 1, 0] = sx * sy * cz + cx * sz
    out[..., 1, 1] = -sx * sy * sz + cx * cz
    out[..., 1, 2] = -sx * cy
    out[..., 2, 0] = -cx * sy * cz + sx * sz
    out[..., 2, 1] = cx * sy * sz + sx * cz
    out[..., 2, 2] = cx * cy
    return out


def _solve_batch(angles, roots):
    """angles : (C, 17, 3) ; roots : (C, 9) = x, y, facing, drop, bob, lat_x, lat_y, tilt_x, scale.
    Retourne (C, 17, 4, 4) en convention ligne-majeur (translation en colonne 3)."""
    C = angles.shape[0]
    R = _rot_batch(angles[:, :, 0], angles[:, :, 1], angles[:, :, 2])  # (C,17,3,3)
    RW = np.empty((C, BONE_COUNT, 3, 3), dtype="f4")
    tW = np.empty((C, BONE_COUNT, 3), dtype="f4")
    for b in range(BONE_COUNT):
        Rb = R[:, b]
        p = _PIVOTS[b]
        tl = p[None, :] - np.einsum("cij,j->ci", Rb, p)
        parent = int(_PARENT[b])
        if parent < 0:
            RW[:, b] = Rb
            tW[:, b] = tl
        else:
            Rp = RW[:, parent]
            RW[:, b] = Rp @ Rb
            tW[:, b] = np.einsum("cij,cj->ci", Rp, tl) + tW[:, parent]
    x = roots[:, 0]; y = roots[:, 1]; facing = roots[:, 2]
    drop = roots[:, 3]; bob = roots[:, 4]
    lat_x = roots[:, 5]; lat_y = roots[:, 6]
    tilt_x = roots[:, 7]; scale = roots[:, 8]
    cf, sf = np.cos(facing), np.sin(facing)
    Rf = np.zeros((C, 3, 3), dtype="f4")
    Rf[:, 0, 0] = cf; Rf[:, 0, 1] = -sf
    Rf[:, 1, 0] = sf; Rf[:, 1, 1] = cf
    Rf[:, 2, 2] = 1.0
    ct, st = np.cos(tilt_x), np.sin(tilt_x)
    Rx = np.zeros((C, 3, 3), dtype="f4")
    Rx[:, 0, 0] = 1.0
    Rx[:, 1, 1] = ct; Rx[:, 1, 2] = -st
    Rx[:, 2, 1] = st; Rx[:, 2, 2] = ct
    hz = float(_PIVOTS[0, 2])
    hip = np.array([0.0, 0.0, hz], dtype="f4")
    # Rbase = Rf @ Rx ; Rfinal = Rbase @ (scale * RW)
    Rbase = Rf @ Rx
    Rw = np.einsum("cij,cbjk->cbik", Rbase, RW) * scale[:, None, None, None]
    # translation : (x,y,0) + Rf @ (lat, drop+bob) + Rf @ (hip - Rx@hip) + Rbase @ (scale * tW)
    local_t = np.stack((lat_x, lat_y, bob - drop), axis=1)  # (C,3)
    hip_off = hip[None, :] - np.einsum("cij,j->ci", Rx, hip)  # (C,3)
    t0 = np.stack((x, y, np.zeros(C, dtype="f4")), axis=1)
    t0 = t0 + np.einsum("cij,cj->ci", Rf, local_t) + np.einsum("cij,cj->ci", Rf, hip_off)
    # translation finale (C,17,3)
    t_final = np.einsum("cij,cbj->cbi", Rbase, tW) * scale[:, None, None] + t0[:, None, :]
    out = np.zeros((C, BONE_COUNT, 4, 4), dtype="f4")
    out[:, :, :3, :3] = Rw
    out[:, :, :3, 3] = t_final
    out[:, :, 3, 3] = 1.0
    return out.astype("f4")


def _player_pose(p, now):
    ix = int(p.index)
    side_off = 0.0 if p.side == "h" else 0.9
    action = str(p.action or "idle")
    phase = max(0.0, min(1.0, float(p.action_phase or 0.0)))
    diving = action == "dive"
    dueling = action in ("duel", "duel_opp")
    receiving = action == "receive"
    kicking = action in ("pass", "shot")
    celebrating = bool(p.celebrating)
    gk = bool(p.gk)
    stance = str(p.stance or "")
    gk_ready = gk and stance in ("gk_ready", "gk_move") and not diving
    speed = max(0.0, float(p.speed or 0.0))
    run_int = max(0.0, min(1.0, float(p.run_intensity or 0.0)))
    if p.run_phase is not None:
        cycle = float(p.run_phase) + ix * 0.62 + side_off
        speed_level = max(run_int, min(1.0, speed / 7.2))
    else:
        cycle = now * (7.3 + min(4.2, speed * 1.25)) + ix * 1.7 + (0.0 if p.side == "h" else 1.4)
        speed_level = min(1.0, speed / 3.1)
    moving = (speed > 0.22 or run_int > 0.07) and not diving
    energy = max(0.45, min(1.0, float(p.energy or 1.0)))
    run_amt = speed_level * (0.72 + 0.28 * energy) if moving else 0.0
    sin_c = math.sin(cycle)
    stride = sin_c * run_amt
    idle = math.sin(now * 2.05 + ix * 1.9 + (0.0 if p.side == "h" else 1.2))
    turn_lean = max(-0.36, min(0.36, float(p.turn_lean or 0.0)))
    dive_dir = float(p.dive_dir or 0.0)
    if abs(dive_dir) < 1e-3:
        dive_dir = -1.0 if p.x > 0.0 else 1.0

    fL = fR = 0.06
    bL = bR = 0.12
    abd_leg_L = abd_leg_R = 0.0
    arm_fwd_L = arm_fwd_R = 0.04 + 0.02 * idle
    elbow_L = elbow_R = 0.18
    abduct_L = abduct_R = 0.11 + 0.015 * math.sin(now * 1.1 + ix)
    torso_lean = 0.03
    hips_lean = 0.02
    hip_twist = 0.0
    chest_twist = 0.0
    head_nod = 0.0
    side_sway = 0.02 * math.sin(now * 0.82 + ix * 1.3)
    bob = abs(idle) * 0.006 + 0.002 * math.sin(now * 1.3 + ix)
    drop = 0.0
    root_tilt_x = 0.0
    lat_x = 0.0
    lat_y = 0.0
    toe_point = 0.0

    if moving:
        hip_amp = 0.80 * run_amt
        knee_amp = 1.18 * run_amt
        arm_amp = 0.72 * run_amt
        fL = stride * hip_amp
        fR = -stride * hip_amp
        bL = 0.10 + knee_amp * (0.82 * max(0.0, -sin_c) + 0.20 * max(0.0, sin_c))
        bR = 0.10 + knee_amp * (0.82 * max(0.0, sin_c) + 0.20 * max(0.0, -sin_c))
        arm_fwd_L = -stride * arm_amp + 0.06
        arm_fwd_R = stride * arm_amp + 0.06
        elbow_L = 0.30 + 0.86 * run_amt + 0.24 * run_amt * max(0.0, -sin_c)
        elbow_R = 0.30 + 0.86 * run_amt + 0.24 * run_amt * max(0.0, sin_c)
        abduct_L = abduct_R = 0.10 + 0.05 * run_amt
        torso_lean = 0.10 + 0.10 * run_amt
        hips_lean = 0.03 + 0.04 * run_amt
        hip_twist = sin_c * 0.10 * run_amt
        chest_twist = -sin_c * 0.16 * run_amt
        head_nod = -0.06 * run_amt
        bob = abs(sin_c) * 0.026 * speed_level * (0.75 + 0.25 * energy) + 0.004
        side_sway *= 0.4
        toe_point = 0.12 * run_amt
    else:
        drop = _leg_drop(0.06, 0.12)

    if receiving:
        fL, bL = 0.30, 0.52
        fR, bR = 0.05, 0.22
        abduct_L = abduct_R = 0.36
        arm_fwd_L = arm_fwd_R = 0.28
        elbow_L = elbow_R = 0.48
        torso_lean = 0.17
        head_nod = -0.05
        drop = _leg_drop(0.18, 0.37)
        bob *= 0.5
    elif dueling:
        fL = fR = 0.36
        bL = bR = 0.74
        abd_leg_L = abd_leg_R = 0.20
        abduct_L = abduct_R = 0.64
        arm_fwd_L = arm_fwd_R = 0.30
        elbow_L = elbow_R = 0.58
        torso_lean = 0.30 if action == "duel" else 0.22
        head_nod = -0.08
        drop = _leg_drop(0.36, 0.74)
        bob *= 0.4
    elif gk_ready:
        fL = fR = 0.48
        bL = bR = 0.90
        abd_leg_L = abd_leg_R = 0.18
        abduct_L = abduct_R = 0.96
        arm_fwd_L = arm_fwd_R = 0.32
        elbow_L = elbow_R = 0.44
        torso_lean = 0.22
        head_nod = -0.06
        drop = _leg_drop(0.48, 0.90)
        if stance == "gk_move" and moving:
            fL += stride * 0.25
            fR -= stride * 0.25
            bob = abs(sin_c) * 0.018
        else:
            bob = 0.004 + 0.010 * (0.5 + 0.5 * math.sin(now * 3.4 + ix))
    elif kicking:
        power = 1.0 if action == "shot" else 0.78
        st = min(1.0, phase * 1.15)
        swing = math.sin(phase * math.pi)
        fR = (-0.34 + 1.12 * st) * power
        bR = max(0.10, 0.98 - 1.08 * st) * (0.7 + 0.3 * power)
        fL, bL = 0.16, 0.32
        abd_leg_L = 0.04
        torso_lean = 0.12 - 0.12 * swing
        abduct_L = 0.52 + 0.18 * swing
        arm_fwd_L = -0.35 * swing
        elbow_L = 0.50
        abduct_R = 0.34
        arm_fwd_R = -0.50 * swing
        elbow_R = 0.45
        head_nod = 0.03
        drop = _leg_drop(fL, bL) * 0.85
        bob = 0.0
    elif diving:
        ease = min(1.0, phase * 1.7)
        angle = 0.22 + 1.02 * ease
        root_tilt_x = -dive_dir * angle
        drop = 0.56 * ease
        lat_y = dive_dir * 0.36 * ease
        bob = 0.0
        fL = fR = 0.08
        bL = bR = 0.24
        abd_leg_L = abd_leg_R = 0.05
        abduct_L = abduct_R = 2.50 + 0.10 * ease
        arm_fwd_L = arm_fwd_R = 0.0
        elbow_L = elbow_R = 0.10
        torso_lean = 0.0
        hips_lean = 0.0
        head_nod = -0.10
        toe_point = 0.55
        side_sway = 0.0

    if celebrating and not diving:
        amp = 2.30 + 0.16 * math.sin(now * 9.0 + ix)
        abduct_L = amp + 0.08 * math.sin(now * 9.0 + ix)
        abduct_R = amp + 0.08 * math.sin(now * 9.0 + ix + 1.2)
        arm_fwd_L = arm_fwd_R = 0.05
        elbow_L = 0.24 + 0.12 * math.sin(now * 9.0 + ix * 1.4)
        elbow_R = 0.24 + 0.12 * math.sin(now * 9.0 + ix * 1.4 + 1.0)
        torso_lean = -0.05
        head_nod = -0.12
        bob += 0.05 + 0.048 * abs(math.sin(now * 9.0 + ix * 1.3))
        if not moving:
            fL = fR = 0.12
            bL = bR = 0.26
            drop = _leg_drop(0.12, 0.26) * 0.4

    lean_side = side_sway + turn_lean * 0.22
    ang = np.zeros((BONE_COUNT, 3), dtype="f4")
    if diving:
        ang[0] = (0.0, 0.0, 0.0)
    else:
        ang[0] = (lean_side, hips_lean, hip_twist)
    ang[1] = (lean_side * 0.4, torso_lean * 0.45, chest_twist * 0.4)
    ang[2] = (0.0, torso_lean * 0.55 + 0.012 * math.sin(now * 1.7 + ix), chest_twist)
    ang[3] = (0.0, -torso_lean * 0.35 + head_nod * 0.4, 0.0)
    ang[4] = (0.0, -torso_lean * 0.45 + head_nod * 0.6, 0.0)
    ang[5] = (abduct_L, -arm_fwd_L, 0.0)
    ang[6] = (0.0, -elbow_L, 0.0)
    ang[7] = (0.0, -0.06, 0.0)
    ang[8] = (-abduct_R, -arm_fwd_R, 0.0)
    ang[9] = (0.0, -elbow_R, 0.0)
    ang[10] = (0.0, -0.06, 0.0)
    ang[11] = (abd_leg_L, -fL, 0.0)
    ang[12] = (0.0, bL, 0.0)
    ang[13] = (0.0, max(-0.6, min(0.75, fL - bL + toe_point)), 0.0)
    ang[14] = (-abd_leg_R, -fR, 0.0)
    ang[15] = (0.0, bR, 0.0)
    ang[16] = (0.0, max(-0.6, min(0.75, fR - bR + toe_point)), 0.0)

    role = str(p.role or "")
    height = 1.0
    if role == "Pivot":
        height = 1.04
    elif role == "Ailier":
        height = 0.975
    elif role in ("Gardien", "Goalkeeper"):
        height = 1.03
    elif role == "Défenseur":
        height = 1.018
    root = (float(p.x), float(p.y), float(p.facing), drop, bob, lat_x, lat_y,
            root_tilt_x, height)
    colors = {
        "primary": p.primary, "shorts": p.shorts, "trim": p.trim, "socks": p.socks,
        "skin": p.skin, "hair": p.hair, "shoe": p.shoe,
        "glove": (1.0, 0.94, 0.82) if gk else p.skin,
        "sole": (0.028, 0.032, 0.042),
        "band": (1.0, 0.80, 0.36) if p.captain else p.skin,
    }
    return ang, root, colors


def _referee_pose(ref, now):
    cycle = float(ref.phase if ref.phase is not None else now * 6.8)
    sin_c = math.sin(cycle)
    run_amt = 0.42
    stride = sin_c * run_amt
    fL = stride * 0.85; fR = -stride * 0.85
    bL = 0.12 + 0.95 * (0.8 * max(0.0, -sin_c) + 0.2 * max(0.0, sin_c)) * 0.45
    bR = 0.12 + 0.95 * (0.8 * max(0.0, sin_c) + 0.2 * max(0.0, -sin_c)) * 0.45
    armL = -stride * 0.75 + 0.05; armR = stride * 0.75 + 0.05
    ang = np.zeros((BONE_COUNT, 3), dtype="f4")
    ang[0] = (0.0, 0.05, sin_c * 0.05)
    ang[1] = (0.0, 0.05, -sin_c * 0.05)
    ang[2] = (0.0, 0.05, -sin_c * 0.06)
    ang[3] = (0.0, -0.03, 0.0)
    ang[4] = (0.0, -0.04, 0.0)
    ang[5] = (0.10, -armL, 0.0)
    ang[6] = (0.0, -0.30, 0.0)
    ang[7] = (0.0, -0.05, 0.0)
    ang[8] = (-0.10, -armR, 0.0)
    ang[9] = (0.0, -0.30, 0.0)
    ang[10] = (0.0, -0.05, 0.0)
    ang[11] = (0.0, -fL, 0.0); ang[12] = (0.0, bL, 0.0)
    ang[13] = (0.0, max(-0.5, min(0.5, fL - bL + 0.05)), 0.0)
    ang[14] = (0.0, -fR, 0.0); ang[15] = (0.0, bR, 0.0)
    ang[16] = (0.0, max(-0.5, min(0.5, fR - bR + 0.05)), 0.0)
    bob = abs(sin_c) * 0.012
    root = (float(ref.x), float(ref.y), float(ref.facing), 0.0, bob, 0.0, 0.0, 0.0, 0.975)
    colors = {
        "primary": (0.075, 0.090, 0.120), "shorts": (0.042, 0.052, 0.072),
        "trim": (0.95, 0.78, 0.32), "socks": (0.070, 0.082, 0.105),
        "skin": (0.84, 0.61, 0.38), "hair": (0.11, 0.085, 0.065),
        "shoe": (0.020, 0.025, 0.035), "glove": (0.84, 0.61, 0.38),
        "sole": (0.025, 0.028, 0.038), "band": (0.84, 0.61, 0.38),
    }
    return ang, root, colors


def build_character_draws(frame, now):
    """Liste des personnages à dessiner : matrices d'os (17,4,4) + couleurs."""
    entries = []
    for p in frame.players:
        if p.shown:
            ang, root, colors = _player_pose(p, now)
            entries.append(("player", ang, root, colors))
    for ref in frame.referees:
        ang, root, colors = _referee_pose(ref, now)
        entries.append(("referee", ang, root, colors))
    if not entries:
        return []
    C = len(entries)
    angles = np.stack([e[1] for e in entries], axis=0)
    roots = np.asarray([e[2] for e in entries], dtype="f4")
    mats = _solve_batch(angles, roots)
    draws = []
    for i, (kind, _ang, _root, colors) in enumerate(entries):
        draws.append({"kind": kind, "bones": mats[i], "colors": colors,
                      "bone_bytes": np.ascontiguousarray(
                          mats[i].transpose(0, 2, 1), dtype="f4").tobytes()})
    return draws


def solve_pose_matrices(angles, roots):
    """Expose le solveur batch pour les tests."""
    return _solve_batch(np.asarray(angles, dtype="f4"), np.asarray(roots, dtype="f4"))
