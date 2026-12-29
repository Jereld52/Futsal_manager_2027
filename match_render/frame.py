# -*- coding: utf-8 -*-
"""Adaptateur en lecture seule : snapshot immuable pour le moteur de rendu.

Seul ce module connaît le modèle visuel `Pitch2DWidget`. Le renderer moderne
ne reçoit que `MatchFrame` et n'accède jamais au modèle de match.
"""
import math
import time
from dataclasses import dataclass, field

from PySide6.QtGui import QColor

_SKIN_TONES = ("#f2c48d", "#d79b62", "#a86b3d", "#7a4a2a", "#f6d7bd", "#c98c58")
_HAIR_TONES = ("#1b1a1f", "#2c1f17", "#4a2c18", "#6a4a2a", "#c9a15a", "#8c8c92")
_SPONSOR_PALETTE = ("#ffd166", "#66c8ff", "#ff8c78", "#8fe0b0", "#c8b6ff",
                    "#f6f2e6", "#ffb36b", "#7fe0e6", "#f28fb8", "#a8e86a")
_PALETTE_CACHE = {}


def _rgb(value, fallback=(0.2, 0.4, 0.9)):
    try:
        c = value if isinstance(value, QColor) else QColor(str(value))
        if c.isValid():
            return (c.redF(), c.greenF(), c.blueF())
    except Exception:
        pass
    return fallback


def _mix_rgb(a, b, ratio):
    r = max(0.0, min(1.0, float(ratio)))
    return (a[0] * r + b[0] * (1.0 - r),
            a[1] * r + b[1] * (1.0 - r),
            a[2] * r + b[2] * (1.0 - r))


def _lighten(rgb, ratio):
    return _mix_rgb(rgb, (1.0, 1.0, 1.0), ratio)


def _darken(rgb, ratio):
    return _mix_rgb(rgb, (0.0, 0.0, 0.0), ratio)


def _luma(rgb):
    return 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]


def _team_palette(model, side):
    raw_colors = getattr(model, "_colors", {}) or {}
    primary = _rgb(raw_colors.get(side), (0.18, 0.44, 0.93) if side == "h" else (0.94, 0.64, 0.31))
    kits = getattr(model, "_kits", {}) or {}
    pix = kits.get(side)
    secondary = None
    if pix is not None:
        key = (side, id(pix), round(primary[0], 3), round(primary[1], 3), round(primary[2], 3))
        secondary = _PALETTE_CACHE.get(("sec", key))
        if secondary is None:
            try:
                img = pix.toImage().scaled(24, 24, 1, 1)
                buckets = {}
                pr, pg, pb = int(primary[0] * 255), int(primary[1] * 255), int(primary[2] * 255)
                for gy in range(0, 24, 2):
                    for gx in range(0, 24, 2):
                        c = img.pixelColor(gx, gy)
                        if c.alpha() < 120:
                            continue
                        dist = abs(c.red() - pr) + abs(c.green() - pg) + abs(c.blue() - pb)
                        if dist < 90:
                            continue
                        k = (c.red() // 24, c.green() // 24, c.blue() // 24)
                        acc = buckets.setdefault(k, [0, 0, 0, 0])
                        acc[0] += 1; acc[1] += c.red(); acc[2] += c.green(); acc[3] += c.blue()
                if buckets:
                    best = max(buckets.values(), key=lambda e: e[0])
                    n = max(1, best[0])
                    secondary = (best[1] / n / 255.0, best[2] / n / 255.0, best[3] / n / 255.0)
            except Exception:
                secondary = None
            if len(_PALETTE_CACHE) < 256:
                _PALETTE_CACHE[("sec", key)] = secondary
    if secondary is None:
        secondary = (0.09, 0.13, 0.21) if _luma(primary) > 0.58 else _lighten(primary, 0.30)
    shorts = secondary
    trim = _lighten(primary, 0.62)
    return primary, secondary, trim, shorts


def _skin_color(index, side):
    seed = index * 7 + (3 if side == "a" else 0)
    return _rgb(_SKIN_TONES[seed % len(_SKIN_TONES)])


def _hair_color(index, side):
    return _rgb(_HAIR_TONES[(index * 5 + (2 if side == "a" else 0)) % len(_HAIR_TONES)])


def _sponsor_color(name, index=0):
    text = str(name or "Sponsor")
    seed = sum((i + 1) * ord(ch) for i, ch in enumerate(text)) + index * 17
    return _rgb(_SPONSOR_PALETTE[seed % len(_SPONSOR_PALETTE)], (1.0, 0.82, 0.4))


_PATTERN_CODES = {"": 1, "vertical": 1, "horizontal": 2, "diagonal": 3,
                  "checker": 4, "gradient": 5, "plain": 0}


def _pattern_code(model, side):
    try:
        pats = getattr(model, "_kit_patterns", None) or {}
        raw = str(pats.get(side, "") or "").strip().lower()
        return int(_PATTERN_CODES.get(raw, 1))
    except Exception:
        return 1


def _arena_fill(model):
    try:
        attendance = getattr(model, "_attendance", None)
        capacity = getattr(model, "_capacity", None)
        if attendance is not None and capacity and float(capacity) > 0:
            return max(0.06, min(1.0, float(attendance) / float(capacity)))
    except Exception:
        pass
    return 0.72


@dataclass(frozen=True, slots=True)
class PlayerFrame:
    side: str
    index: int
    ent_id: int
    number: int
    name: str
    role: str
    gk: bool
    shown: bool
    x: float
    y: float
    vx: float
    vy: float
    speed: float
    facing: float
    run_phase: float | None
    run_intensity: float
    turn_lean: float
    energy: float
    primary: tuple
    secondary: tuple
    trim: tuple
    shorts: tuple
    socks: tuple
    skin: tuple
    hair: tuple
    shoe: tuple
    action: str
    action_phase: float
    dive_dir: float
    celebrating: bool
    captain: bool
    stance: str
    pattern: int = 1


@dataclass(frozen=True, slots=True)
class RefereeFrame:
    x: float
    y: float
    facing: float
    phase: float


@dataclass(frozen=True, slots=True)
class BallFrame:
    x: float
    y: float
    z: float
    vx: float
    vy: float
    trail: tuple
    speed: float


@dataclass(frozen=True, slots=True)
class ArenaFrame:
    h_name: str
    a_name: str
    h_color: tuple
    a_color: tuple
    v1: tuple
    v2: tuple
    level: int
    lighting: int
    vip: bool
    video: int
    attendance: int
    capacity: int
    fill: float
    sponsors: tuple
    club: str
    division: int
    arena_name: str


@dataclass(frozen=True, slots=True)
class MatchFrame:
    now: float
    phase: str
    clock: str
    score_home: int
    score_away: int
    second_half: bool
    colors: tuple
    arena: ArenaFrame
    players: tuple
    referees: tuple
    ball: BallFrame
    possession: str | None
    action_actor_id: int
    pass_fx: dict | None
    duel: dict | None
    receive_fx: dict | None
    goal_flash: dict | None
    celebrate: dict | None
    team_pulse: dict | None
    ball_visible: bool
    extra: dict = field(default_factory=dict)


def _norm_to_world(ux, uy):
    return (float(ux) - 0.5) * 40.0, (float(uy) - 0.5) * 20.0


def _action_state(model, side, ent, index, now):
    action = "idle"
    phase = 0.0
    dive_dir = 0.0
    celebrating = False
    try:
        strike = getattr(model, "_strike_anim", None)
        if strike and strike[1] is ent and now < float(strike[2] or 0.0):
            kind = str(strike[3]) if len(strike) > 3 else "shot"
            dur = 0.34 if kind == "pass" else 0.42
            action = "pass" if kind == "pass" else "shot"
            phase = max(0.0, min(1.0, 1.0 - (float(strike[2]) - now) / dur))
        duel = getattr(model, "_duel", None)
        if duel and now < float(duel.get("until", 0.0) or 0.0):
            if duel.get("ent") is ent:
                action = "duel"
                phase = max(0.0, min(1.0, 1.0 - (float(duel.get("until", now)) - now) / max(0.1, float(duel.get("duration", 0.55) or 0.55))))
            elif duel.get("opp") is ent:
                action = "duel_opp"
                phase = 0.4
        rfx = getattr(model, "_receive_fx", None)
        if rfx and rfx.get("ent") is ent:
            at = float(rfx.get("at", 0.0) or 0.0)
            if at - 0.10 <= now <= float(rfx.get("until", 0.0) or 0.0) + 0.16:
                action = "receive"
                phase = max(0.0, min(1.0, 1.0 - abs(now - at) / 0.35))
        control_at = float(ent.get("control_at", 0.0) or 0.0)
        if control_at and 0.0 <= now - control_at < 0.42 and action in ("idle", "run"):
            action = "receive"
            phase = max(0.0, min(1.0, 1.0 - (now - control_at) / 0.42))
        dive = getattr(model, "_dive", None)
        if dive and dive.get("ent") is ent and now < float(dive.get("until", 0.0) or 0.0):
            action = "dive"
            try:
                dy = (float(dive.get("y", 0.5)) - 0.5) * 20.0
                ey = (float(ent["pos"][1]) - 0.5) * 20.0
                dive_dir = 1.0 if dy >= ey else -1.0
            except Exception:
                dive_dir = 1.0
            total = max(0.2, 1.05 * float(getattr(model, "_pace_k", 1.0) or 1.0))
            phase = max(0.0, min(1.0, 1.0 - (float(dive.get("until", now)) - now) / total))
        cel = getattr(model, "_celebrate", None)
        if cel and cel.get("side") == side and float(cel.get("until", 0.0) or 0.0) > now:
            celebrating = True
            if action in ("idle", "run"):
                action = "celebrate"
                phase = min(1.0, max(0.0, (now - (float(cel.get("until", now)) - 3.0)) / 3.0))
    except Exception:
        pass
    return action, phase, dive_dir, celebrating


def _stance_for(ent, action, gk, speed):
    if action in ("duel", "duel_opp", "receive"):
        return action
    if gk:
        return "gk_ready" if speed < 2.2 else "gk_move"
    if speed > 5.0:
        return "sprint"
    if speed > 1.6:
        return "run"
    if speed > 0.35:
        return "walk"
    return "idle"


def build_match_frame(model, now=None):
    """Construit un MatchFrame immuable à partir du modèle visuel (lecture seule)."""
    now = time.monotonic() if now is None else float(now)
    colors_raw = getattr(model, "_colors", {}) or {}
    h_col = _rgb(colors_raw.get("h"), (0.18, 0.44, 0.93))
    a_col = _rgb(colors_raw.get("a"), (0.94, 0.64, 0.31))
    try:
        names = tuple(str(x) for x in (getattr(model, "_names", ("DOMICILE", "EXTÉRIEUR")) or ("DOMICILE", "EXTÉRIEUR")))
    except Exception:
        names = ("DOMICILE", "EXTÉRIEUR")
    h_name = names[0] if len(names) > 0 else "DOMICILE"
    a_name = names[1] if len(names) > 1 else "EXTÉRIEUR"
    # Arena theme
    arena_colors = getattr(model, "_arena_colors", None)
    if arena_colors:
        v1 = _rgb(arena_colors[0], _mix_rgb(h_col, (0.12, 0.14, 0.18), 0.36))
        v2 = _rgb(arena_colors[1], _mix_rgb(h_col, (0.03, 0.05, 0.08), 0.74))
    else:
        v1 = _mix_rgb(h_col, (0.10, 0.14, 0.18), 0.42)
        v2 = _mix_rgb(a_col, (0.03, 0.05, 0.08), 0.76)
    level = max(1, min(8, int(getattr(model, "_arena_level", 1) or 1)))
    lighting = max(1, min(8, int(getattr(model, "_arena_lighting", 1) or 1)))
    vip = bool(getattr(model, "_arena_vip", 0))
    video = max(0, min(3, int(getattr(model, "_arena_video", 0) or 0)))
    attendance = int(getattr(model, "_attendance", 0) or 0)
    capacity = int(getattr(model, "_capacity", 0) or 0)
    sponsors = tuple(str(x) for x in (getattr(model, "_sponsors", ()) or ()))
    arena = ArenaFrame(
        h_name=h_name, a_name=a_name, h_color=h_col, a_color=a_col,
        v1=v1, v2=v2, level=level, lighting=lighting, vip=vip, video=video,
        attendance=attendance, capacity=capacity, fill=_arena_fill(model),
        sponsors=sponsors, club=str(getattr(model, "_arena_club", "") or ""),
        division=int(getattr(model, "_arena_division", 0) or 0),
        arena_name=str(getattr(model, "_arena_name", "") or ""),
    )
    # Ball
    try:
        sample_ball = getattr(model, "sample_ball", None)
        if sample_ball is not None:
            bux, buy, bz_n, bvx, bvy = sample_ball(now)
        else:
            b = getattr(model, "_ball", {}) or {}
            bux, buy = float(b.get("pos", [0.5, 0.5])[0]), float(b.get("pos", [0.5, 0.5])[1])
            bz_n = float(b.get("z", 0.0) or 0.0)
            bvx = float(b.get("vx", 0.0) or 0.0); bvy = float(b.get("vy", 0.0) or 0.0)
    except Exception:
        bux, buy, bz_n, bvx, bvy = 0.5, 0.5, 0.0, 0.0, 0.0
    bx, by = _norm_to_world(bux, buy)
    bz = 0.115 + max(0.0, min(0.8, float(bz_n))) * 1.95
    bvx_w, bvy_w = float(bvx) * 40.0, float(bvy) * 20.0
    trail = []
    try:
        for item in list(getattr(model, "_ball_trail", []) or [])[-10:]:
            if len(item) >= 2:
                tx, ty = _norm_to_world(item[0], item[1])
                trail.append((tx, ty))
    except Exception:
        trail = []
    ball = BallFrame(x=bx, y=by, z=bz, vx=bvx_w, vy=bvy_w, trail=tuple(trail),
                     speed=math.hypot(bvx_w, bvy_w))
    # Players
    players = []
    palettes = {s: _team_palette(model, s) for s in ("h", "a")}
    teams = getattr(model, "_teams", {}) or {}
    sent_off = getattr(model, "_sent_off_slot", {}) or {}
    possession = getattr(model, "_possession", None)
    for side in ("h", "a"):
        primary, secondary, trim, shorts = palettes[side]
        side_pattern = _pattern_code(model, side)
        team = teams.get(side) or []
        for idx, ent in enumerate(team):
            shown = bool(ent.get("shown", True))
            if sent_off.get(side) is not None and idx == int(sent_off.get(side)):
                shown = False
            sample = getattr(model, "sample_entity", None)
            try:
                if sample is not None:
                    ux, uy, pvx, pvy = sample(ent, now)
                else:
                    ux, uy = float(ent["pos"][0]), float(ent["pos"][1])
                    pvx = float(ent.get("vx", 0.0) or 0.0); pvy = float(ent.get("vy", 0.0) or 0.0)
            except Exception:
                continue
            x, y = _norm_to_world(ux, uy)
            vx_w, vy_w = float(pvx) * 40.0, float(pvy) * 20.0
            speed = math.hypot(vx_w, vy_w)
            face = ent.get("face_angle")
            if face is not None:
                try:
                    facing = float(face)
                except Exception:
                    facing = math.atan2(vy_w, vx_w) if speed > 0.2 else 0.0
            elif speed > 0.25:
                facing = math.atan2(vy_w, vx_w)
            else:
                dx, dy = bx - x, by - y
                try:
                    attacks_right = bool(model._side_attacks_right(side))
                except Exception:
                    attacks_right = side == "h"
                facing = math.atan2(dy, dx) if (abs(dx) + abs(dy)) > 0.6 else (0.0 if attacks_right else math.pi)
            gk = bool(ent.get("gk"))
            role = str(ent.get("role") or ent.get("position") or "")
            attrs = ent.get("attrs") or {}
            try:
                star = (float(attrs.get("speed", ent.get("speed", 55)) or 55)
                        + float(attrs.get("finishing", ent.get("finishing", 55)) or 55)
                        + float(attrs.get("dribble", ent.get("dribble", 55)) or 55)) / 300.0
            except Exception:
                star = 0.55
            if gk:
                kit_primary = (1.0, 0.83, 0.43)
                kit_shorts = (0.10, 0.14, 0.20)
                kit_trim = (1.0, 0.95, 0.82)
                socks = (1.0, 0.94, 0.76)
                shoe = (0.95, 0.97, 1.0)
            else:
                kit_primary = primary
                kit_shorts = shorts
                kit_trim = trim
                socks = _lighten(primary, 0.42)
                shoe = (1.0, 0.82, 0.40) if star > 0.76 else ((1.0, 0.42, 0.42) if star > 0.69 else (0.04, 0.07, 0.11))
            action, action_phase, dive_dir, celebrating = _action_state(model, side, ent, idx, now)
            try:
                run_phase = ent.get("run_phase")
                run_phase = float(run_phase) if run_phase is not None else None
            except Exception:
                run_phase = None
            try:
                run_intensity = float(ent.get("run_intensity", 0.0) or 0.0)
            except Exception:
                run_intensity = 0.0
            try:
                turn_lean = float(ent.get("turn_lean", 0.0) or 0.0)
            except Exception:
                turn_lean = 0.0
            try:
                energy = max(0.45, min(1.0, float(ent.get("energy", 1.0) or 1.0)))
            except Exception:
                energy = 1.0
            players.append(PlayerFrame(
                side=side, index=idx, ent_id=id(ent),
                number=int(ent.get("number") or 0),
                name=f"{ent.get('name', '')} {ent.get('last_name', '')}".strip() or str(ent.get("name") or ""),
                role=role, gk=gk, shown=shown,
                x=x, y=y, vx=vx_w, vy=vy_w, speed=speed, facing=facing,
                run_phase=run_phase, run_intensity=run_intensity,
                turn_lean=turn_lean, energy=energy,
                primary=kit_primary, secondary=kit_shorts, trim=kit_trim,
                shorts=kit_shorts, socks=socks,
                skin=_skin_color(idx, side), hair=_hair_color(idx, side), shoe=shoe,
                action=action, action_phase=action_phase, dive_dir=dive_dir,
                celebrating=celebrating, captain=bool(not gk and idx == 1),
                stance=_stance_for(ent, action, gk, speed),
                pattern=0 if gk else side_pattern,
            ))
    # Referees (positions read-only, follow ball)
    x1 = max(-15.0, min(15.0, bx * 0.55))
    x2 = max(-13.0, min(13.0, bx * 0.38 + 4.2))
    refs = (
        RefereeFrame(x=x1, y=10.85, facing=-math.pi / 2 if bx > 0 else math.pi / 2, phase=now * 6.8),
        RefereeFrame(x=x2, y=-10.85, facing=math.pi / 2 if bx > 0 else -math.pi / 2, phase=now * 6.8 + 2.1),
    )
    # Effects snapshot (converted to world coordinates)
    pass_fx = None
    try:
        pfx = getattr(model, "_pass_fx", None)
        if pfx and now < float(pfx.get("until", 0.0) or 0.0):
            frm = pfx.get("from") or (0.5, 0.5)
            to = pfx.get("to") or (0.5, 0.5)
            x0, y0 = _norm_to_world(frm[0], frm[1])
            x1p, y1p = _norm_to_world(to[0], to[1])
            pass_fx = {"side": str(pfx.get("side") or "h"), "x0": x0, "y0": y0,
                       "x1": x1p, "y1": y1p, "started": float(pfx.get("started", now - 0.3) or now - 0.3),
                       "until": float(pfx.get("until", now) or now)}
    except Exception:
        pass_fx = None
    duel = None
    try:
        d = getattr(model, "_duel", None)
        if d and now < float(d.get("until", 0.0) or 0.0) and d.get("ent") is not None:
            sample = getattr(model, "sample_entity", None)
            ent = d["ent"]
            if sample is not None:
                ux, uy = sample(ent, now)[:2]
            else:
                ux, uy = ent["pos"][0], ent["pos"][1]
            dx, dy = _norm_to_world(ux, uy)
            duel = {"x": dx, "y": dy, "started": float(d.get("started", now) or now),
                    "until": float(d.get("until", now + 0.5) or now + 0.5),
                    "duration": float(d.get("duration", 0.55) or 0.55)}
    except Exception:
        duel = None
    receive_fx = None
    try:
        rfx = getattr(model, "_receive_fx", None)
        if rfx and rfx.get("ent") is not None and now < float(rfx.get("until", 0.0) or 0.0) + 0.16:
            sample = getattr(model, "sample_entity", None)
            ent = rfx["ent"]
            if sample is not None:
                ux, uy = sample(ent, now)[:2]
            else:
                ux, uy = ent["pos"][0], ent["pos"][1]
            rx, ry = _norm_to_world(ux, uy)
            receive_fx = {"x": rx, "y": ry, "at": float(rfx.get("at", now) or now),
                          "until": float(rfx.get("until", now) or now), "side": str(rfx.get("side") or "h")}
    except Exception:
        receive_fx = None
    goal_flash = None
    try:
        gf = getattr(model, "_goal_flash", None)
        if gf and now < float(gf[1]):
            goal_flash = {"side": str(gf[0]), "until": float(gf[1]), "now": now}
    except Exception:
        goal_flash = None
    celebrate = None
    try:
        cel = getattr(model, "_celebrate", None)
        if cel and now < float(cel.get("until", 0.0) or 0.0):
            celebrate = {"side": str(cel.get("side") or "h"), "until": float(cel.get("until"))}
    except Exception:
        celebrate = None
    team_pulse = None
    try:
        tp = getattr(model, "_team_pulse", None)
        if tp and now < float(tp[2]):
            team_pulse = {"side": str(tp[0]), "label": str(tp[1]), "until": float(tp[2])}
    except Exception:
        team_pulse = None
    actor_id = 0
    try:
        aa = getattr(model, "_action_actor", None)
        if aa and now < float(getattr(model, "_action_until", 0.0) or 0.0) and aa[1] is not None:
            actor_id = id(aa[1])
    except Exception:
        actor_id = 0
    score = getattr(model, "_score", (0, 0)) or (0, 0)
    try:
        score_home, score_away = int(score[0]), int(score[1])
    except Exception:
        score_home, score_away = 0, 0
    return MatchFrame(
        now=now, phase=str(getattr(model, "_phase", "prematch") or "prematch"),
        clock=str(getattr(model, "_clock", "00:00") or "00:00"),
        score_home=score_home, score_away=score_away,
        second_half=bool(getattr(model, "_second_half", False)),
        colors=(h_col, a_col), arena=arena,
        players=tuple(players), referees=refs, ball=ball,
        possession=str(possession) if possession in ("h", "a") else None,
        action_actor_id=actor_id, pass_fx=pass_fx, duel=duel, receive_fx=receive_fx,
        goal_flash=goal_flash, celebrate=celebrate, team_pulse=team_pulse,
        ball_visible=True,
    )
