# -*- coding: utf-8 -*-
"""Personnages 3D de la Phase 3 : figures athlétiques lisses instanciées.

Architecture prévue pour remplacer ces primitives par des modèles glTF
squelettés en Phase 4 : seule cette couche produit les instances joueurs.
"""
import array
import math


class InstanceWriter:
    """Accumulateur d'instances (cylindres et sphères) en 23 floats/instance."""

    STRIDE = 23

    def __init__(self, capacity):
        self.capacity = int(capacity)
        self._buf = array.array("f")
        self.count = 0

    def reset(self):
        del self._buf[:]
        self.count = 0

    def add_cylinder(self, p0, p1, radius, color, rough=0.55, metal=0.0, emissive=0.0, tag=0.0):
        dx = p1[0] - p0[0]; dy = p1[1] - p0[1]; dz = p1[2] - p0[2]
        length = math.sqrt(dx * dx + dy * dy + dz * dz)
        if length < 1e-5:
            return
        zx = dx / length; zy = dy / length; zz = dz / length
        if abs(zz) < 0.985:
            xx = -zy; xy = zx; xz = 0.0
        else:
            xx = zz; xy = 0.0; xz = -zx
        ln = math.sqrt(xx * xx + xy * xy + xz * xz)
        if ln < 1e-9:
            xx, xy, xz = 1.0, 0.0, 0.0
        else:
            xx /= ln; xy /= ln; xz /= ln
        # y = z ^ x
        yx = zy * xz - zz * xy
        yy = zz * xx - zx * xz
        yz = zx * xy - zy * xx
        buf = self._buf
        buf.extend((xx, xy, xz, p0[0], yx, yy, yz, p0[1], zx, zy, zz, p0[2],
                    radius, radius, length, color[0], color[1], color[2], 1.0,
                    rough, metal, emissive, tag))
        self.count += 1

    def add_sphere(self, center, radii, color, rough=0.55, metal=0.0, emissive=0.0, rotation=None, tag=0.0):
        if isinstance(radii, (int, float)):
            rx = ry = rz = float(radii)
        else:
            rx, ry, rz = float(radii[0]), float(radii[1]), float(radii[2])
        if rotation is None:
            xx, xy, xz = 1.0, 0.0, 0.0
            yx, yy, yz = 0.0, 1.0, 0.0
            zx, zy, zz = 0.0, 0.0, 1.0
        else:
            (xx, xy, xz), (yx, yy, yz), (zx, zy, zz) = rotation
        buf = self._buf
        buf.extend((xx, xy, xz, center[0], yx, yy, yz, center[1], zx, zy, zz, center[2],
                    rx, ry, rz, color[0], color[1], color[2], 1.0,
                    rough, metal, emissive, tag))
        self.count += 1

    def bytes(self):
        return self._buf.tobytes()


def _lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def append_player(cap, sph, p, now):
    fx = math.cos(p.facing); fy = math.sin(p.facing)
    rx, ry = -fy, fx
    base_x, base_y = p.x, p.y
    role = str(p.role or "")
    height = 1.0; build = 1.0
    if role == "Pivot":
        height, build = 1.045, 1.085
    elif role == "Ailier":
        height, build = 0.975, 0.925
    elif role in ("Gardien", "Goalkeeper"):
        height, build = 1.035, 1.055
    elif role == "Défenseur":
        height, build = 1.020, 1.040
    action = str(p.action or "idle")
    phase = max(0.0, min(1.0, float(p.action_phase or 0.0)))
    diving = action == "dive"
    dive_dir = float(p.dive_dir or 1.0)
    if diving:
        dive_angle = math.radians(12.0 + 58.0 * min(1.0, phase * 2.4))
        dc = math.cos(dive_angle); ds = math.sin(dive_angle) * dive_dir
    else:
        dc, ds = 1.0, 0.0
    dueling = action in ("duel", "duel_opp")
    receiving = action == "receive"
    kicking = action in ("pass", "shot")
    celebrating = bool(p.celebrating)
    gk = bool(p.gk)
    gk_ready = gk and p.stance in ("gk_ready", "gk_move") and not diving
    crouch = 0.0
    if dueling:
        crouch = 0.20 if action == "duel" else 0.15
    elif receiving:
        crouch = 0.12 + 0.04 * math.sin(phase * math.pi)
    elif gk_ready:
        crouch = 0.10
    speed = max(0.0, float(p.speed or 0.0))
    run_int = max(0.0, min(1.0, float(p.run_intensity or 0.0)))
    side_off = 0.0 if p.side == "h" else 0.9
    if p.run_phase is not None:
        cycle = float(p.run_phase) + p.index * 0.62 + side_off
        speed_level = max(run_int, min(1.0, speed / 7.2))
    else:
        cycle = now * (7.3 + min(4.2, speed * 1.25)) + p.index * 1.7 + (0.0 if p.side == "h" else 1.4)
        speed_level = min(1.0, speed / 3.1)
    moving = (speed > 0.22 or run_int > 0.07) and not diving
    energy = float(p.energy or 1.0)
    run_amt = speed_level * (0.70 + 0.30 * energy) if moving else 0.0
    sin_cycle = math.sin(cycle)
    stride = sin_cycle * run_amt
    bob = abs(sin_cycle) * 0.028 * speed_level * (0.75 + 0.25 * energy) if moving else 0.0
    idle = math.sin(now * 2.05 + p.index * 1.9 + (0.0 if p.side == "h" else 1.2))
    if not moving and not diving:
        bob += abs(idle) * 0.007 + 0.003 * math.sin(now * 1.25 + p.index)
    if celebrating:
        bob += 0.06 + 0.05 * abs(math.sin(now * 9.0 + p.index * 1.3))
    lean_base = (0.12 + 0.05 * run_amt) if moving else 0.02
    if crouch:
        lean_base += 0.05
    if kicking:
        lean_base -= 0.05 * math.sin(phase * math.pi)
    turn_lean = max(-0.36, min(0.36, float(p.turn_lean or 0.0)))
    pivot_z = 0.68
    crouch_f = 1.0 - crouch * 0.42 if crouch else 1.0

    def point(radial=0.0, forward=0.0, z=0.0):
        rad = radial * build
        fwd = forward * build
        zz = z * height
        if zz > 0.55:
            fwd += lean_base * (zz - 0.55)
        sway = math.sin(cycle + 0.65) * 0.020 * run_amt + turn_lean * zz * 0.12
        rad += sway * build
        if crouch:
            zz *= crouch_f
        if diving:
            dz = zz - pivot_z
            rad2 = rad * dc + dz * ds
            zz = pivot_z + (-rad * ds + dz * dc)
            rad = rad2
            if zz < 0.05:
                zz = 0.05
        return (base_x + rx * rad + fx * fwd, base_y + ry * rad + fy * fwd, zz + bob)

    skin = p.skin; hair = p.hair; primary = p.primary; shorts = p.shorts; trim = p.trim; socks = p.socks; shoe = p.shoe
    rot_body = ((rx, ry, 0.0), (fx, fy, 0.0), (0.0, 0.0, 1.0))

    pelvis = point(0.0, 0.0, 0.84)
    chest = point(0.0, 0.015, 1.14)
    upper = point(0.0, 0.025, 1.34)
    neck_base = point(0.0, 0.018, 1.50)
    head_c = point(0.0, 0.032, 1.655)
    sph.add_sphere(pelvis, (0.205 * build, 0.145 * build, 0.17 * height), shorts, rough=0.72, rotation=rot_body)
    sph.add_sphere(chest, (0.205 * build, 0.132 * build, 0.29 * height), primary, rough=0.62, rotation=rot_body)
    sph.add_sphere(upper, (0.228 * build, 0.145 * build, 0.21 * height), primary, rough=0.62, rotation=rot_body)
    cap.add_cylinder(point(0.0, 0.012, 0.955), point(0.0, 0.014, 1.025), 0.206 * build, trim, rough=0.64, tag=1.0)
    cap.add_cylinder(neck_base, point(0.0, 0.026, 1.565), 0.062 * build, trim if not gk else (1, 0.94, 0.82), rough=0.65)
    cap.add_cylinder(neck_base, point(0.0, 0.03, 1.575), 0.054 * build, skin, rough=0.6)
    sph.add_sphere(head_c, (0.108 * build, 0.118 * build, 0.132 * height), skin, rough=0.60, rotation=rot_body)
    nose = (head_c[0] + fx * 0.105 * build, head_c[1] + fy * 0.105 * build, head_c[2] - 0.005)
    sph.add_sphere(nose, (0.022, 0.030, 0.024), skin, rough=0.60)
    for sign in (-1.0, 1.0):
        ear = (head_c[0] + rx * sign * 0.108 * build, head_c[1] + ry * sign * 0.108 * build, head_c[2])
        sph.add_sphere(ear, (0.022, 0.030, 0.036), skin, rough=0.62)
    hair_c = (head_c[0] - fx * 0.020 + 0.0, head_c[1] - fy * 0.020 + 0.0, head_c[2] + 0.040 * height)
    sph.add_sphere(hair_c, (0.112 * build, 0.118 * build, 0.100 * height), hair, rough=0.78, rotation=rot_body)

    # --- jambes
    for sign in (-1.0, 1.0):
        hip = point(sign * 0.105, 0.0, 0.835)
        sw = stride * sign
        lift = max(0.0, sw) * 0.10 * max(run_amt, 0.26 if not moving else 0.0)
        knee_rad = sign * 0.118; knee_f = sw * 0.16; knee_z = 0.45 + lift * 0.55
        ankle_rad = sign * 0.124; ankle_f = sw * 0.34; ankle_z = 0.085 + lift
        if kicking and sign > 0:
            s = math.sin(phase * math.pi)
            if action == "pass":
                knee_f = 0.14 + 0.05 * s; knee_z = 0.41
                ankle_f = 0.16 + 0.16 * s; ankle_z = 0.11 + 0.03 * s
            else:
                knee_f = 0.16 + 0.16 * s; knee_z = 0.42 + 0.04 * s
                ankle_f = 0.18 + 0.46 * s; ankle_z = 0.11 + 0.22 * s
        elif dueling:
            if sign > 0:
                knee_f = 0.12; knee_z = 0.42; ankle_f = 0.22 if action == "duel" else 0.15; ankle_z = 0.075
            else:
                knee_f = -0.03; knee_z = 0.40; ankle_f = -0.06; ankle_z = 0.07
            knee_rad = sign * 0.155; ankle_rad = sign * 0.16
        elif receiving and sign > 0:
            knee_f = 0.10; knee_z = 0.42; ankle_f = 0.15; ankle_z = 0.095
        elif gk_ready:
            knee_rad = sign * 0.16; ankle_rad = sign * 0.175
            knee_f = 0.03; ankle_f = -0.015; knee_z = 0.44; ankle_z = 0.085
        elif diving:
            knee_f = 0.02; ankle_f = -0.015; knee_rad = sign * 0.11; ankle_rad = sign * 0.112
            knee_z = 0.44; ankle_z = 0.085
        knee = point(knee_rad, knee_f, knee_z)
        ankle = point(ankle_rad, ankle_f, ankle_z)
        mid_thigh = _lerp(hip, knee, 0.52)
        cap.add_cylinder(hip, mid_thigh, 0.094 * build, shorts, rough=0.72)
        cap.add_cylinder(mid_thigh, knee, 0.072 * build, skin, rough=0.60)
        sph.add_sphere(knee, (0.068 * build, 0.070 * build, 0.072 * build), skin, rough=0.60)
        cap.add_cylinder(knee, ankle, 0.055 * build, socks, rough=0.70)
        cap.add_cylinder(_lerp(knee, ankle, 0.18), _lerp(knee, ankle, 0.30), 0.058 * build,
                         trim if not gk else (1, 1, 1), rough=0.70)
        shoe_c = point(ankle_rad, ankle_f + 0.065, ankle_z - 0.022)
        sph.add_sphere(shoe_c, (0.064 * build, 0.125 * build, 0.052 * build), shoe, rough=0.45, metal=0.05, rotation=rot_body)

    # --- bras
    for sign in (-1.0, 1.0):
        shoulder = point(sign * 0.245, 0.022, 1.425)
        asw = -stride * sign
        if not moving:
            asw += idle * sign * 0.08
        hand = None
        if celebrating:
            hand = point(sign * 0.38, 0.06, 1.86 + 0.08 * abs(math.sin(now * 9.0 + p.index)))
        elif diving:
            hand = point(sign * 0.43, 0.04, 1.58)
        elif dueling:
            hand = point(sign * 0.42, 0.15, 0.92)
        elif gk_ready:
            hand = point(sign * 0.44, 0.10, 0.91 + 0.04 * idle * sign)
        elif receiving:
            hand = point(sign * 0.35, 0.16, 0.96)
        elif kicking:
            hand = point(sign * 0.36, -0.10 * sign if sign > 0 else 0.10, 0.93)
        if hand is None:
            hand = point(sign * 0.325, asw * 0.22, 0.88 + max(0.0, asw) * 0.10)
        elbow = ((shoulder[0] + hand[0]) * 0.5 + rx * sign * 0.035 * build - fx * 0.015,
                 (shoulder[1] + hand[1]) * 0.5 + ry * sign * 0.035 * build - fy * 0.015,
                 (shoulder[2] + hand[2]) * 0.5 - 0.035)
        sleeve_end = _lerp(shoulder, elbow, 0.80 if gk else 0.50)
        cap.add_cylinder(shoulder, sleeve_end, 0.076 * build, primary, rough=0.62)
        cap.add_cylinder(sleeve_end, elbow, 0.055 * build, skin if not gk else primary, rough=0.60)
        cap.add_cylinder(elbow, hand, 0.047 * build, skin, rough=0.60)
        sph.add_sphere(hand, (0.067 if gk else 0.048) * build, (1.0, 0.94, 0.82) if gk else skin, rough=0.55)
        if p.captain and sign > 0:
            cap.add_cylinder(_lerp(sleeve_end, elbow, 0.10), _lerp(sleeve_end, elbow, 0.36),
                             0.060 * build, (1.0, 0.82, 0.40), rough=0.45, metal=0.15)


def append_referee(cap, sph, ref, now):
    fx = math.cos(ref.facing); fy = math.sin(ref.facing)
    rx, ry = -fy, fx
    bx, by = ref.x, ref.y
    cycle = float(ref.phase or now * 6.8)
    stride = math.sin(cycle) * 0.35
    bob = abs(math.sin(cycle)) * 0.018
    skin = (0.84, 0.61, 0.38); jersey = (0.075, 0.09, 0.12); trim = (1.0, 0.82, 0.40)
    shorts = (0.045, 0.055, 0.075); socks = (0.09, 0.10, 0.13); shoe = (0.02, 0.025, 0.035)
    rot = ((rx, ry, 0.0), (fx, fy, 0.0), (0.0, 0.0, 1.0))

    def P(rad=0.0, fwd=0.0, z=0.0):
        return (bx + rx * rad * 0.96 + fx * fwd, by + ry * rad * 0.96 + fy * fwd, z * 0.97 + bob)

    sph.add_sphere(P(0, 0, 0.85), (0.19, 0.13, 0.16), shorts, rough=0.72, rotation=rot)
    sph.add_sphere(P(0, 0.015, 1.20), (0.20, 0.13, 0.33), jersey, rough=0.62, rotation=rot)
    cap.add_cylinder(P(0, 0.015, 1.00), P(0, 0.015, 1.07), 0.203, trim, rough=0.6)
    neck = P(0, 0.02, 1.52); head = P(0, 0.03, 1.67)
    cap.add_cylinder(neck, P(0, 0.025, 1.57), 0.056, skin)
    sph.add_sphere(head, (0.105, 0.115, 0.13), skin, rough=0.6, rotation=rot)
    sph.add_sphere(P(0, 0.015, 1.72), (0.107, 0.11, 0.08), (0.12, 0.09, 0.07), rough=0.76, rotation=rot)
    for sign in (-1.0, 1.0):
        hip = P(sign * 0.10, 0.0, 0.84)
        knee = P(sign * 0.115, stride * sign * 0.16, 0.45)
        ankle = P(sign * 0.12, stride * sign * 0.34, 0.085)
        cap.add_cylinder(hip, knee, 0.085, shorts)
        cap.add_cylinder(knee, ankle, 0.056, socks)
        shoe_c = (ankle[0] + fx * 0.06, ankle[1] + fy * 0.06, ankle[2])
        sph.add_sphere(shoe_c, (0.06, 0.12, 0.05), shoe, rotation=rot)
        shoulder = P(sign * 0.235, 0.02, 1.43)
        hand = P(sign * 0.32, -stride * sign * 0.22, 0.90 + max(0.0, -stride * sign) * 0.08)
        elbow = ((shoulder[0] + hand[0]) * 0.5 + rx * sign * 0.03,
                 (shoulder[1] + hand[1]) * 0.5 + ry * sign * 0.03,
                 (shoulder[2] + hand[2]) * 0.5 - 0.03)
        cap.add_cylinder(shoulder, elbow, 0.068, jersey)
        cap.add_cylinder(elbow, hand, 0.045, skin)
        sph.add_sphere(hand, 0.048, skin)


def build_frame_instances(frame, now, cap, sph):
    for p in frame.players:
        if p.shown:
            append_player(cap, sph, p, now)
    for ref in frame.referees:
        append_referee(cap, sph, ref, now)
