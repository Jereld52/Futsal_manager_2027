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


def _solve_batch(angles, roots, ground=None):
    """angles : (C, 17, 3) ; roots : (C, 9) = x, y, facing, drop, bob, lat_x, lat_y, tilt_x, scale.
    ground : masque booléen (C,) — cale automatiquement le pied le plus bas au sol.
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
    # recalage au sol (IK analytique de contact) : le pied le plus bas touche z≈0
    if ground is not None:
        refs = np.array([[0.0, 0.14, 0.006], [0.17, 0.13, 0.006], [-0.06, 0.12, 0.006],
                         [0.0, -0.14, 0.006], [0.17, -0.13, 0.006], [-0.06, -0.12, 0.006]], dtype="f4")
        for i in range(C):
            if not ground[i]:
                continue
            minz = 1e9
            for b in (13, 16):
                M = out[i, b]
                z = (M[2, 0] * refs[:, 0] + M[2, 1] * refs[:, 1]
                     + M[2, 2] * refs[:, 2] + M[2, 3])
                v = float(z.min())
                if v < minz:
                    minz = v
            dz = 0.004 - minz
            if dz > 0.25:
                dz = 0.25
            elif dz < -0.20:
                dz = -0.20
            out[i, :, 2, 3] += dz
    return out.astype("f4")


# --- mélange d'animations (crossfade) + lissage d'orientation + inertie -------
_BLEND_CACHE = {}


def reset_pose_cache():
    """Vide le cache de mélange (changement de match / tests)."""
    _BLEND_CACHE.clear()


def _smoothstep(t):
    t = max(0.0, min(1.0, float(t)))
    return t * t * (3.0 - 2.0 * t)


def _blend_state(key, ang, root, now, kind, sig, vx, vy, facing):
    prev = _BLEND_CACHE.get(key)
    if prev is None or (now - prev["time"]) > 0.6 or now < prev["time"]:
        if len(_BLEND_CACHE) > 96:
            _BLEND_CACHE.clear()
        _BLEND_CACHE[key] = {
            "angles": ang.copy(), "root": np.asarray(root, dtype="f4").copy(),
            "time": now, "blend": None, "sig": sig, "vx": vx, "vy": vy,
            "facing": facing, "acc_f": 0.0, "acc_s": 0.0,
        }
        return ang, root
    if now <= prev["time"] + 1e-6:
        return ang.copy(), np.asarray(root, dtype="f4").copy()
    dt = max(0.001, min(0.08, now - prev["time"]))
    tgt = ang
    delta = float(np.abs(tgt - prev["angles"]).max())
    if sig != prev["sig"] or delta > 0.62:
        if any(k in sig for k in ("pass", "shot", "duel", "receive")):
            dur = 0.15
        elif ("dive" in sig or "celebrate" in sig or "frustrated" in sig):
            dur = 0.24
        else:
            dur = 0.18
        prev["blend"] = {"from_ang": prev["angles"].copy(),
                         "from_root": prev["root"].copy(),
                         "start": prev["time"], "dur": dur}
        prev["sig"] = sig
    tgt_root = np.asarray(root, dtype="f4")
    blended_ang = tgt.copy()
    blended_root = tgt_root.copy()
    bl = prev.get("blend")
    if bl is not None:
        a = _smoothstep((now - bl["start"]) / max(0.05, bl["dur"]))
        if a >= 1.0:
            prev["blend"] = None
        else:
            blended_ang = bl["from_ang"] + (tgt - bl["from_ang"]) * a
            fr = bl["from_root"]
            br = fr + (tgt_root - fr) * a
            br[0] = tgt_root[0]; br[1] = tgt_root[1]
            df = (tgt_root[2] - fr[2] + math.pi) % (2.0 * math.pi) - math.pi
            br[2] = fr[2] + df * a
            blended_root = br
    # orientation lissée (évite les virages instantanés)
    prev_f = float(prev.get("facing", facing))
    df = (facing - prev_f + math.pi) % (2.0 * math.pi) - math.pi
    smoothed_f = prev_f + df * min(1.0, dt * 16.0)
    blended_root[2] = smoothed_f
    # inertie : inclinaison du buste selon l'accélération (départ/arrêt/changement)
    ax = (vx - prev.get("vx", vx)) / dt
    ay = (vy - prev.get("vy", vy)) / dt
    if abs(ax) < 40.0 and abs(ay) < 40.0:
        prev["acc_f"] = prev.get("acc_f", 0.0) * 0.82 + ax * 0.18
        prev["acc_s"] = prev.get("acc_s", 0.0) * 0.82 + ay * 0.18
    af, asd = prev.get("acc_f", 0.0), prev.get("acc_s", 0.0)
    cf, sf = math.cos(smoothed_f), math.sin(smoothed_f)
    acc_fwd = af * cf + asd * sf
    acc_lat = -af * sf + asd * cf
    if abs(acc_fwd) > 0.6 or abs(acc_lat) > 0.6:
        lean_f = max(-0.10, min(0.12, acc_fwd * 0.010))
        lean_s = max(-0.09, min(0.09, acc_lat * 0.009))
        blended_ang[0, 1] += lean_f * 0.5
        blended_ang[1, 1] += lean_f * 0.5
        blended_ang[2, 1] += lean_f * 0.4
        blended_ang[0, 0] += lean_s
        blended_ang[1, 0] += lean_s * 0.6
    prev["angles"] = blended_ang.copy()
    prev["root"] = blended_root.copy()
    prev["time"] = now
    prev["vx"] = vx; prev["vy"] = vy; prev["facing"] = smoothed_f
    return blended_ang, blended_root


def _player_pose(p, now, frame=None):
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
    # regards et réactions contextuelles (frame fourni par build_character_draws)
    look_yaw = 0.0
    look_pitch = 0.0
    reacting = False
    frustrated = False
    is_carrier = False
    if frame is not None:
        try:
            ball = frame.ball
            fx_dir = math.cos(p.facing); fy_dir = math.sin(p.facing)
            dxw = float(ball.x) - float(p.x); dyw = float(ball.y) - float(p.y)
            ldx = dxw * fx_dir + dyw * fy_dir
            ldy = -dxw * fy_dir + dyw * fx_dir
            ldz = float(getattr(ball, "z", 0.115) or 0.115) - 1.62
            look_yaw = max(-0.85, min(0.85, math.atan2(ldy, max(0.35, ldx))))
            look_pitch = max(-0.45, min(0.45, math.atan2(ldz, max(0.8, math.hypot(ldx, ldy)))))
            flash = getattr(frame, "goal_flash", None)
            if flash and now < float(flash.get("until", 0.0) or 0.0):
                if p.side != flash.get("side") and not celebrating and not diving:
                    frustrated = True
            bspd = math.hypot(float(getattr(ball, "vx", 0.0) or 0.0),
                              float(getattr(ball, "vy", 0.0) or 0.0))
            if bspd > 8.5 and not gk and not diving and not kicking and not celebrating:
                if math.hypot(dxw, dyw) < 7.0:
                    reacting = True
            try:
                poss_ = getattr(frame, "possession", None)
                if poss_ == p.side and not gk and math.hypot(dxw, dyw) < 1.35:
                    is_carrier = True
            except Exception:
                pass
        except Exception:
            pass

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
        # style de déplacement d'après la vitesse réelle relative au corps
        vf = 0.0; vx_l = 0.0
        if frame is not None:
            try:
                fwx = math.cos(p.facing); fwy = math.sin(p.facing)
                vxw = float(getattr(p, "vx", 0.0) or 0.0)
                vyw = float(getattr(p, "vy", 0.0) or 0.0)
                sp_v = math.hypot(vxw, vyw)
                if sp_v > 0.35 and speed > 0.25:
                    vf = (vxw * fwx + vyw * fwy) / sp_v
                    vx_l = (-vxw * fwy + vyw * fwx) / sp_v
            except Exception:
                vf = 0.0; vx_l = 0.0
        move_style = "run"
        if frame is not None and speed > 0.5:
            if vf < -0.45:
                move_style = "back"
            elif abs(vx_l) > 0.72 and abs(vf) < 0.55:
                move_style = "lateral"
        variation = 1.0 + 0.07 * ((ix % 3) - 1)
        hip_amp = 0.80 * run_amt * variation
        knee_amp = 1.18 * run_amt * (0.94 + 0.06 * ((ix + 1) % 3))
        arm_amp = 0.72 * run_amt * variation
        if move_style == "back":
            fL = -stride * 0.42 * run_amt
            fR = stride * 0.42 * run_amt
            bL = 0.22 + 0.46 * run_amt + 0.18 * run_amt * max(0.0, -sin_c)
            bR = 0.22 + 0.46 * run_amt + 0.18 * run_amt * max(0.0, sin_c)
            arm_fwd_L = -stride * 0.35 * run_amt + 0.10
            arm_fwd_R = stride * 0.35 * run_amt + 0.10
            elbow_L = elbow_R = 0.42 + 0.30 * run_amt
            abduct_L = abduct_R = 0.22 + 0.08 * run_amt
            torso_lean = -0.04 + 0.02 * run_amt
            hips_lean = -0.03
            bob = abs(sin_c) * 0.018 * run_amt + 0.006
            side_sway *= 0.4
            toe_point = 0.05
        elif move_style == "lateral":
            side_sign = 1.0 if vx_l >= 0.0 else -1.0
            sway = sin_c * side_sign
            abd_leg_L = 0.16 + 0.14 * max(0.0, sway) * run_amt
            abd_leg_R = 0.16 + 0.14 * max(0.0, sway) * run_amt
            fL = fR = 0.06 + 0.10 * run_amt
            bL = 0.28 + 0.30 * run_amt * (0.55 + 0.45 * max(0.0, sway))
            bR = 0.28 + 0.30 * run_amt * (0.55 + 0.45 * max(0.0, sway))
            arm_fwd_L = arm_fwd_R = 0.10
            abduct_L = abduct_R = 0.30 + 0.08 * run_amt
            elbow_L = elbow_R = 0.40
            torso_lean = 0.06
            hips_lean = 0.02
            side_sway += side_sign * 0.10 * run_amt
            bob = abs(sin_c) * 0.020 * run_amt + 0.005
            toe_point = 0.04
        else:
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
        kick_f = (-0.34 + 1.12 * st) * power
        kick_b = max(0.10, 0.98 - 1.08 * st) * (0.7 + 0.3 * power)
        plant_f, plant_b = 0.16, 0.32
        right_kick = ((ix + (0 if p.side == "h" else 1)) % 2 == 0)
        if right_kick:
            fR, bR = kick_f, kick_b
            fL, bL = plant_f, plant_b
            abd_leg_L = 0.04; abd_leg_R = 0.0
            abduct_L = 0.52 + 0.18 * swing; arm_fwd_L = -0.35 * swing; elbow_L = 0.50
            abduct_R = 0.34; arm_fwd_R = -0.50 * swing; elbow_R = 0.45
        else:
            fL, bL = kick_f, kick_b
            fR, bR = plant_f, plant_b
            abd_leg_R = 0.04; abd_leg_L = 0.0
            abduct_R = 0.52 + 0.18 * swing; arm_fwd_R = -0.35 * swing; elbow_R = 0.50
            abduct_L = 0.34; arm_fwd_L = -0.50 * swing; elbow_L = 0.45
        torso_lean = 0.12 - 0.12 * swing
        head_nod = 0.03
        drop = _leg_drop(plant_f, plant_b) * 0.85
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
        variant = (ix + (0 if p.side == "h" else 2)) % 3
        if variant == 0:
            amp = 2.30 + 0.16 * math.sin(now * 9.0 + ix)
            abduct_L = amp + 0.08 * math.sin(now * 9.0 + ix)
            abduct_R = amp + 0.08 * math.sin(now * 9.0 + ix + 1.2)
            arm_fwd_L = arm_fwd_R = 0.05
            elbow_L = 0.24 + 0.12 * math.sin(now * 9.0 + ix * 1.4)
            elbow_R = 0.24 + 0.12 * math.sin(now * 9.0 + ix * 1.4 + 1.0)
        elif variant == 1:
            # bras droit levé qui pompe, bras gauche ouvert vers les partenaires
            abduct_R = 2.48 + 0.16 * math.sin(now * 10.0 + ix)
            arm_fwd_R = 0.05
            elbow_R = 0.28 + 0.30 * abs(math.sin(now * 5.0 + ix * 0.7))
            abduct_L = 1.05 + 0.18 * math.sin(now * 8.0 + ix * 1.1)
            arm_fwd_L = 0.12
            elbow_L = 0.55 + 0.18 * math.sin(now * 8.0 + ix)
        else:
            # bras ouverts vers la foule, buste bombé
            abduct_L = 2.05 + 0.14 * math.sin(now * 8.0 + ix)
            abduct_R = 2.05 + 0.14 * math.sin(now * 8.0 + ix + 1.3)
            arm_fwd_L = arm_fwd_R = 0.18
            elbow_L = 0.20 + 0.10 * math.sin(now * 8.0 + ix)
            elbow_R = 0.20 + 0.10 * math.sin(now * 8.0 + ix + 0.9)
        torso_lean = -0.05
        head_nod = -0.12
        bob += 0.05 + 0.048 * abs(math.sin(now * 9.0 + ix * 1.3))
        if not moving:
            fL = fR = 0.12
            bL = bR = 0.26
            drop = _leg_drop(0.12, 0.26) * 0.4

    if frustrated and not diving:
        torso_lean += 0.16
        head_nod += 0.22
        abduct_L = min(abduct_L, 0.38); abduct_R = min(abduct_R, 0.38)
        elbow_L = max(elbow_L, 0.72); elbow_R = max(elbow_R, 0.72)
        if not moving:
            fL = fR = 0.10; bL = bR = 0.18
            drop = _leg_drop(0.10, 0.18)
    elif reacting and not moving and not celebrating and not gk_ready:
        abduct_L = max(abduct_L, 0.26); abduct_R = max(abduct_R, 0.26)
        elbow_L = max(elbow_L, 0.42); elbow_R = max(elbow_R, 0.42)
        if drop < 0.01 and not diving:
            fL = fR = 0.08; bL = bR = 0.16
            drop = _leg_drop(0.08, 0.16)
    elif (frame is not None and not moving and not diving and not gk and not kicking
          and not dueling and not receiving and not celebrating and not frustrated):
        try:
            distp = math.hypot(float(frame.ball.x) - float(p.x), float(frame.ball.y) - float(p.y))
            poss = getattr(frame, "possession", None)
            if distp < 3.0 or (poss and poss != p.side and distp < 5.0):
                fL = max(fL, 0.10); fR = max(fR, 0.10)
                bL = max(bL, 0.22); bR = max(bR, 0.22)
                abduct_L = max(abduct_L, 0.22); abduct_R = max(abduct_R, 0.22)
                elbow_L = max(elbow_L, 0.34); elbow_R = max(elbow_R, 0.34)
                drop = max(drop, _leg_drop(0.10, 0.22))
                torso_lean = max(torso_lean, 0.06)
        except Exception:
            pass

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
    if frame is not None:
        ang[3, 2] += look_yaw * 0.35
        ang[4, 2] += look_yaw * 0.45
        ang[3, 1] += look_pitch * 0.35
        ang[4, 1] += look_pitch * 0.45
        if frustrated:
            ang[3, 1] += 0.22
            ang[4, 1] += 0.18
        if is_carrier and not kicking and not diving and not celebrating and not dueling:
            # protection du ballon : buste légèrement tourné vers le ballon
            ang[1, 2] += look_yaw * 0.12
            ang[2, 2] += look_yaw * 0.18
            ang[2, 1] += 0.04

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
        "secondary": tuple(p.secondary) if p.secondary else p.primary,
        "pattern": float(getattr(p, "pattern", 1) or 0),
    }
    return ang, root, colors


def _morph_for(p):
    """Variation morphologique déterministe par joueur (épaules, torse, membres)."""
    try:
        seed = ((int(getattr(p, "index", 0)) + 1) * 37
                + (11 if getattr(p, "side", "h") == "a" else 0)
                + len(str(getattr(p, "name", "") or "")) * 3) % 7
    except Exception:
        seed = 0
    # variations discrètes : athlètes fins à solides, jamais « gonflés »
    shoulder = 0.965 + 0.015 * seed
    chest = 0.965 + 0.011 * ((seed * 3 + 1) % 5)
    limb = 0.955 + 0.015 * ((seed * 5 + 2) % 6)
    role = str(getattr(p, "role", "") or "")
    if role == "Pivot":
        shoulder *= 1.022; chest *= 1.010; limb *= 1.018
    elif role == "Ailier":
        shoulder *= 0.975; limb *= 0.980
    elif role in ("Gardien", "Goalkeeper"):
        shoulder *= 1.010; chest *= 1.010; limb *= 1.012
    return (round(shoulder, 3), round(chest, 3), round(limb, 3))


def _referee_pose(ref, now, frame=None):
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
    if frame is not None:
        try:
            ball = frame.ball
            fx_dir = math.cos(ref.facing); fy_dir = math.sin(ref.facing)
            dxw = float(ball.x) - float(ref.x); dyw = float(ball.y) - float(ref.y)
            ldx = dxw * fx_dir + dyw * fy_dir
            ldy = -dxw * fy_dir + dyw * fx_dir
            ldz = float(getattr(ball, "z", 0.115) or 0.115) - 1.62
            yaw = max(-0.8, min(0.8, math.atan2(ldy, max(0.35, ldx))))
            pit = max(-0.4, min(0.4, math.atan2(ldz, max(0.8, math.hypot(ldx, ldy)))))
            ang[3, 2] += yaw * 0.35; ang[4, 2] += yaw * 0.45
            ang[3, 1] += pit * 0.35; ang[4, 1] += pit * 0.45
            # bras droit légèrement tendu vers l'action
            ang[8] = (-0.26 - 0.12 * abs(yaw), -armR + 0.32 * yaw, 0.0)
        except Exception:
            pass
    bob = abs(sin_c) * 0.012
    root = (float(ref.x), float(ref.y), float(ref.facing), 0.0, bob, 0.0, 0.0, 0.0, 0.975)
    colors = {
        "primary": (0.075, 0.090, 0.120), "shorts": (0.042, 0.052, 0.072),
        "trim": (0.95, 0.78, 0.32), "socks": (0.070, 0.082, 0.105),
        "skin": (0.84, 0.61, 0.38), "hair": (0.11, 0.085, 0.065),
        "shoe": (0.020, 0.025, 0.035), "glove": (0.84, 0.61, 0.38),
        "sole": (0.025, 0.028, 0.038), "band": (0.84, 0.61, 0.38),
        "secondary": (0.95, 0.78, 0.32), "pattern": 0.0,
    }
    return ang, root, colors


def build_character_draws(frame, now):
    """Liste des personnages à dessiner : matrices d'os (17,4,4) + couleurs.

    Applique les crossfades entre actions, le lissage d'orientation, l'inertie
    du buste et le recalage des pieds au sol (hors plongeon)."""
    entries = []
    for p in frame.players:
        if p.shown:
            ang, root, colors = _player_pose(p, now, frame)
            sig = "%s|%s|%s|%s" % (str(p.action or "idle"),
                                   "cel" if p.celebrating else "",
                                   "gk" if (p.gk and p.stance in ("gk_ready", "gk_move")) else "",
                                   "div" if p.action == "dive" else "")
            key = ("p", p.side, int(p.index))
            try:
                vx = float(p.vx or 0.0); vy = float(p.vy or 0.0)
            except Exception:
                vx = vy = 0.0
            try:
                facing = float(p.facing or 0.0)
            except Exception:
                facing = 0.0
            ang_b, root_b = _blend_state(key, ang, root, now, "player", sig, vx, vy, facing)
            entries.append(("player", ang_b, root_b, colors, _morph_for(p),
                            float(p.number or 0), p.action != "dive"))
    for ri, ref in enumerate(frame.referees):
        ang, root, colors = _referee_pose(ref, now, frame)
        try:
            facing = float(ref.facing or 0.0)
        except Exception:
            facing = 0.0
        ang_b, root_b = _blend_state(("r", ri), ang, root, now, "referee", "ref",
                                     0.0, 0.0, facing)
        entries.append(("referee", ang_b, root_b, colors, (0.98, 0.98, 0.95), 0.0, True))
    if not entries:
        return []
    C = len(entries)
    angles = np.stack([e[1] for e in entries], axis=0)
    roots = np.asarray([e[2] for e in entries], dtype="f4")
    ground = np.asarray([bool(e[6]) for e in entries], dtype=bool)
    mats = _solve_batch(angles, roots, ground)
    draws = []
    for i, (kind, _ang, _root, colors, morph, number, _g) in enumerate(entries):
        draws.append({"kind": kind, "bones": mats[i], "colors": colors,
                      "morph": morph, "number": float(number),
                      "bone_bytes": np.ascontiguousarray(
                          mats[i].transpose(0, 2, 1), dtype="f4").tobytes()})
    return draws


def build_sideline_draws(frame, now):
    """Remplaçants et entraîneurs animés devant les bancs (toujours côté terrain)."""
    try:
        ar = frame.arena
    except Exception:
        return []
    excite = 0.0
    try:
        flash = getattr(frame, "goal_flash", None)
        if flash and now < float(flash.get("until", 0.0) or 0.0):
            excite = 1.0
        elif frame.celebrate and now < float(frame.celebrate.get("until", 0.0) or 0.0):
            excite = 1.0
        elif any(p.action in ("shot", "dive") for p in frame.players):
            excite = 0.7
        elif frame.duel:
            excite = 0.45
    except Exception:
        pass
    try:
        ball_x = float(frame.ball.x); ball_y = float(frame.ball.y)
    except Exception:
        ball_x, ball_y = 0.0, 0.0
    entries = []
    skin_tones = ((0.84, 0.61, 0.38), (0.68, 0.45, 0.27), (0.93, 0.75, 0.55),
                  (0.52, 0.33, 0.19), (0.78, 0.56, 0.36))
    hair_tones = ((0.10, 0.08, 0.06), (0.24, 0.16, 0.09), (0.55, 0.42, 0.24),
                  (0.08, 0.08, 0.10), (0.35, 0.22, 0.12))
    for team_idx, (cx, col, sec) in enumerate(((-7.5, ar.h_color, ar.a_color),
                                               (7.5, ar.a_color, ar.h_color))):
        setup = []
        for k in range(3):
            setup.append((cx - 2.0 + k * 1.35, -12.12, False, k))
        setup.append((cx + 2.55, -12.10, True, 9))
        for (x, y, is_coach, idx) in setup:
            seed = team_idx * 13 + idx * 7
            ph = now * (1.1 + 0.15 * (seed % 5)) + seed * 0.7
            bob = 0.010 + 0.030 * excite * abs(math.sin(now * 7.0 + seed)) + 0.006 * abs(math.sin(ph))
            ang = np.zeros((BONE_COUNT, 3), dtype="f4")
            lean = 0.04 + 0.10 * excite
            ang[0] = (0.0, 0.03, 0.03 * math.sin(now * 0.5 + seed))
            ang[1] = (0.0, 0.04 + 0.03 * excite, 0.0)
            ang[2] = (0.0, lean * 0.5, 0.05 * math.sin(now * 0.4 + seed * 1.3))
            ang[3] = (0.0, -0.03, 0.0); ang[4] = (0.0, -0.04, 0.0)
            if is_coach and excite < 0.3:
                ang[5] = (0.28, -0.35, 0.0); ang[6] = (0.0, -1.15, 0.0)
                ang[8] = (-0.28, 0.35, 0.0); ang[9] = (0.0, -1.15, 0.0)
            elif excite > 0.5:
                wave = math.sin(now * 8.0 + seed)
                ang[5] = (1.25 + 0.35 * wave, -0.25, 0.0)
                ang[6] = (0.0, -0.55 - 0.2 * wave, 0.0)
                ang[8] = (-1.10 + 0.25 * wave, -0.20, 0.0)
                ang[9] = (0.0, -0.50 + 0.15 * wave, 0.0)
            else:
                ang[5] = (0.12, 0.05 + 0.03 * math.sin(ph), 0.0)
                ang[6] = (0.0, -0.25, 0.0)
                ang[8] = (-0.12, 0.05 + 0.03 * math.sin(ph + 1.0), 0.0)
                ang[9] = (0.0, -0.25, 0.0)
            ang[11] = (0.0, 0.04, 0.0); ang[12] = (0.0, 0.10, 0.0); ang[13] = (0.0, -0.07, 0.0)
            ang[14] = (0.0, 0.04, 0.0); ang[15] = (0.0, 0.10, 0.0); ang[16] = (0.0, -0.07, 0.0)
            facing = math.pi / 2.0
            try:
                dxw = ball_x - x; dyw = ball_y - y
                ldx = dxw * math.cos(facing) + dyw * math.sin(facing)
                ldy = -dxw * math.sin(facing) + dyw * math.cos(facing)
                yaw = max(-0.9, min(0.9, math.atan2(ldy, max(0.4, ldx))))
                ang[3, 2] += yaw * 0.35; ang[4, 2] += yaw * 0.45
                ang[3, 1] += 0.10; ang[4, 1] += 0.10
            except Exception:
                pass
            scale = 0.97 + 0.02 * ((seed + 1) % 3) + (0.02 if is_coach else 0.0)
            root = (x, y, facing, 0.0, bob, 0.0, 0.0, 0.0, scale)
            skin = skin_tones[seed % len(skin_tones)]
            hair = hair_tones[(seed * 3 + 1) % len(hair_tones)]
            if is_coach:
                colors = {
                    "primary": (0.085, 0.095, 0.125), "secondary": (0.16, 0.18, 0.22),
                    "shorts": (0.07, 0.085, 0.11), "trim": tuple(col), "socks": (0.06, 0.07, 0.09),
                    "skin": skin, "hair": hair, "shoe": (0.03, 0.03, 0.04),
                    "glove": skin, "sole": (0.02, 0.02, 0.03), "band": skin, "pattern": 0.0,
                }
            else:
                colors = {
                    "primary": tuple(col), "secondary": tuple(sec), "shorts": (0.10, 0.13, 0.19),
                    "trim": (0.93, 0.95, 0.98), "socks": tuple(col), "skin": skin, "hair": hair,
                    "shoe": (0.05, 0.08, 0.12), "glove": skin, "sole": (0.03, 0.03, 0.04),
                    "band": skin, "pattern": 1.0,
                }
            entries.append((ang, root, colors, 12 + int(idx) if not is_coach else 0,
                            (0.98 + 0.01 * (seed % 3), 0.98, 0.96 + 0.02 * (seed % 2))))
    if not entries:
        return []
    angles = np.stack([e[0] for e in entries], axis=0)
    roots = np.asarray([e[1] for e in entries], dtype="f4")
    mats = _solve_batch(angles, roots, np.ones(len(entries), dtype=bool))
    draws = []
    for i, (ang, root, colors, number, morph) in enumerate(entries):
        draws.append({"kind": "staff", "bones": mats[i], "colors": colors,
                      "morph": morph, "number": float(number),
                      "bone_bytes": np.ascontiguousarray(
                          mats[i].transpose(0, 2, 1), dtype="f4").tobytes()})
    return draws


def solve_pose_matrices(angles, roots):
    """Expose le solveur batch pour les tests."""
    return _solve_batch(np.asarray(angles, dtype="f4"), np.asarray(roots, dtype="f4"))
