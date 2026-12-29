# -*- coding: utf-8 -*-
"""Replay 3D en ralenti (Phase 5) à partir des clips visuels du modèle 2D.

Le clip (`Pitch2DWidget.capture_replay`) contient des images du tampon visuel :
(t_rel, balle_x, balle_y, balle_z, positions des joueurs). On reconstruit un
`MatchFrame` synthétique en conservant les maillots/identités du frame de base,
avec interpolation temporelle, orientation/course déduites des vitesses et
`extra["replay"] = True`. Lecture seule stricte : aucun état de match modifié.
"""
import dataclasses
import math

from .frame import BallFrame

DEFAULT_REPLAY_SPEED = 0.5  # ralenti x0,5


def _sample(clip, rel):
    frames = clip.get("frames") or []
    if not frames:
        return None
    if len(frames) == 1:
        return frames[0], frames[0], 0.0
    rel = max(0.0, min(float(frames[-1][0]), float(rel)))
    prev = frames[0]
    for i in range(1, len(frames)):
        cur = frames[i]
        if float(cur[0]) >= rel:
            span = max(1e-6, float(cur[0]) - float(prev[0]))
            return prev, cur, max(0.0, min(1.0, (rel - float(prev[0])) / span))
        prev = cur
    return frames[-1], frames[-1], 0.0


def replay_duration(clip):
    """Durée réelle du replay (secondes) selon l'échelle de ralenti du clip."""
    try:
        span = max(0.25, float(clip.get("span") or 1.0))
        speed = max(0.1, float(clip.get("speed") or DEFAULT_REPLAY_SPEED))
        return span / speed
    except Exception:
        return 1.0


def build_replay_frame(base_frame, clip, rel, now=None):
    """Construit un MatchFrame de replay à l'instant rel (0..span)."""
    res = _sample(clip, rel)
    if res is None:
        return base_frame
    a, b, t = res
    dt = max(1e-4, float(b[0]) - float(a[0])) if a is not b else 1e-4
    bx = float(a[1]) + (float(b[1]) - float(a[1])) * t
    by = float(a[2]) + (float(b[2]) - float(a[2])) * t
    bz = float(a[3]) + (float(b[3]) - float(a[3])) * t
    wx = (bx - 0.5) * 40.0
    wy = (by - 0.5) * 20.0
    wz = 0.115 + max(0.0, min(0.8, bz)) * 1.95
    bvx = ((float(b[1]) - float(a[1])) / dt) * 40.0 if a is not b else 0.0
    bvy = ((float(b[2]) - float(a[2])) / dt) * 20.0 if a is not b else 0.0
    trail = []
    for k in range(1, 9):
        sub = _sample(clip, float(rel) - k * 0.05)
        if sub is None:
            break
        sa, sb, st = sub
        tx = (float(sa[1]) + (float(sb[1]) - float(sa[1])) * st - 0.5) * 40.0
        ty = (float(sa[2]) + (float(sb[2]) - float(sa[2])) * st - 0.5) * 20.0
        trail.append((tx, ty))
    trail.reverse()
    ball = BallFrame(x=wx, y=wy, z=wz, vx=bvx, vy=bvy, trail=tuple(trail),
                     speed=math.hypot(bvx, bvy))
    poses_a = a[4] if len(a) > 4 else ()
    poses_b = b[4] if len(b) > 4 else poses_a
    players = []
    n_avail = min(len(poses_a), len(poses_b))
    span_rel = max(0.25, float(clip.get("span") or 1.0))
    prog = max(0.0, min(1.0, float(rel) / span_rel))
    kind = str(clip.get("kind") or "")
    is_goal = kind == "goal"
    for i, p in enumerate(base_frame.players):
        if i >= n_avail:
            players.append(dataclasses.replace(p, shown=False))
            continue
        ax, ay, ashow = (float(poses_a[i][0]), float(poses_a[i][1]), bool(poses_a[i][2]))
        bx2, by2, bshow = (float(poses_b[i][0]), float(poses_b[i][1]), bool(poses_b[i][2]))
        ux = ax + (bx2 - ax) * t
        uy = ay + (by2 - ay) * t
        vx = ((bx2 - ax) / dt) * 40.0 if a is not b else 0.0
        vy = ((by2 - ay) / dt) * 20.0 if a is not b else 0.0
        speed = math.hypot(vx, vy)
        wx_p = (ux - 0.5) * 40.0
        wy_p = (uy - 0.5) * 20.0
        facing = math.atan2(vy, vx) if speed > 0.25 else float(p.facing)
        run_int = max(0.0, min(1.0, speed / 6.5))
        phase_cycle = float(rel) * (5.2 + min(4.2, speed * 1.15)) + i * 0.7
        stance = "run" if speed > 1.6 else ("walk" if speed > 0.35 else "idle")
        # reconstitution des actions clés du ralenti à partir du mouvement :
        # frappe/passe au moment où le ballon accélère près d'un joueur,
        # plongeon du gardien, célébration en fin de but.
        action = "idle"
        action_phase = 0.0
        dive_dir = 0.0
        celebrating = False
        dist_ball = math.hypot(wx - wx_p, wy - wy_p)
        if kind == "goal" and prog > 0.78 and not p.gk and dist_ball < 9.0:
            celebrating = True
            action = "celebrate"
            action_phase = min(1.0, (prog - 0.78) / 0.22)
        elif p.gk and is_goal and 0.58 <= prog <= 0.80 and dist_ball < 5.5:
            action = "dive"
            action_phase = max(0.0, min(1.0, (prog - 0.58) / 0.22))
            dive_dir = 1.0 if wy < p.y else -1.0
        elif speed > 2.2 and dist_ball < 1.5:
            if is_goal and 0.55 <= prog <= 0.78:
                action = "shot"
                action_phase = max(0.1, min(0.95, (prog - 0.50) / 0.28))
            else:
                action = "pass"
                action_phase = max(0.1, min(0.9, 0.25 + 0.6 * abs(math.sin(rel * 3.1 + i))))
        elif dist_ball < 1.2 and speed > 0.8:
            action = "receive"
            action_phase = 0.5
            stance = "receive"
        players.append(dataclasses.replace(
            p, shown=bool(ashow or bshow),
            x=wx_p, y=wy_p, vx=vx, vy=vy, speed=speed,
            facing=facing, run_phase=phase_cycle, run_intensity=run_int,
            turn_lean=0.0, action=action, action_phase=action_phase, dive_dir=dive_dir,
            celebrating=celebrating, stance=stance,
        ))
    refs = []
    for rf in base_frame.referees:
        rx = max(-15.0, min(15.0, wx * 0.55))
        refs.append(dataclasses.replace(rf, x=rx, phase=float(rel) * 6.8 + (rf.phase or 0.0)))
    return dataclasses.replace(
        base_frame,
        now=float(now) if now is not None else float(base_frame.now),
        players=tuple(players), referees=tuple(refs), ball=ball,
        possession=None, action_actor_id=0, pass_fx=None, duel=None, receive_fx=None,
        goal_flash=None, celebrate=None, team_pulse=None,
        extra={"replay": True, "replay_kind": clip.get("kind"),
               "replay_label": clip.get("label"), "replay_rel": float(rel),
               "replay_span": float(clip.get("span") or 0.0)},
    )
