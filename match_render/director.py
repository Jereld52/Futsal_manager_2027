# -*- coding: utf-8 -*-
"""Réalisateur TV automatique (Phase 5).

Choisit la caméra de retransmission à chaque image à partir du `MatchFrame`
immuable : but/célébration, tir/plongeon, duel/passe/contrôle, zone de but,
plan d'ensemble périodique de la salle et caméra TV par défaut. Coupes avec
durées minimales de plan (hystérésis) pour éviter les sauts frénétiques.
Aucun état de match n'est lu ailleurs que dans le frame, rien n'est modifié.
"""

SHOTS = ("tv", "panoramique", "ballon", "but", "celebration")

SHOT_PRIORITY = {"tv": 0, "panoramique": 1, "ballon": 2, "but": 3, "celebration": 4}

MIN_DURATION = {
    "tv": 2.6,
    "panoramique": 2.6,
    "ballon": 1.7,
    "but": 1.7,
    "celebration": 1.4,
}

MAX_HISTORY = 64
BEAUTY_SHOT_PERIOD = 21.0
BEAUTY_SHOT_LENGTH = 2.8
SHOT_MEMORY = 1.25
HOLD_SWITCH_MIN = 0.55
CLOSE_SHOT_PERIOD = 15.0


class TVDirector:
    """Réalisateur automatique : observe le frame et rend le plan courant."""

    def __init__(self):
        self.reset()

    def reset(self, now=None):
        t0 = float(now) if now is not None else -1e9
        self._shot = "tv"
        self._reason = "direct"
        self._shot_started = t0
        self._last_pano = t0 if now is not None else -1e9
        self._last_shot_at = -1e9
        self._last_close = -1e9
        self._goal_seen = False
        self.cuts = 0
        self.history = []

    def current_shot(self):
        return self._shot

    def current_reason(self):
        return self._reason

    def in_shot(self, now):
        return max(0.0, float(now) - float(self._shot_started))

    def _choose(self, frame, now):
        """Retourne (plan cible, raison, prioritaire)."""
        flash = getattr(frame, "goal_flash", None)
        if flash and now < float(flash.get("until", 0.0) or 0.0):
            celebrate = getattr(frame, "celebrate", None)
            celebrating = bool(celebrate and now < float(celebrate.get("until", 0.0) or 0.0))
            # premier temps : derrière le but ; ensuite : célébration rapprochée
            if self._shot == "but" and (float(flash["until"]) - now) < 1.05:
                return "celebration", "but", True
            if self._shot == "celebration":
                return "celebration", "but", True
            return "but", "but", True
        celebrate = getattr(frame, "celebrate", None)
        if celebrate and now < float(celebrate.get("until", 0.0) or 0.0):
            return "celebration", "celebration", True

        ball = frame.ball
        bx = float(ball.x)
        bvx = abs(float(ball.vx or 0.0))
        shot_now = False
        duel_now = False
        try:
            for p in frame.players:
                if not p.shown:
                    continue
                if p.action in ("shot", "dive") and float(p.action_phase or 0.0) < 0.9:
                    shot_now = True
                elif p.action in ("duel", "duel_opp"):
                    duel_now = True
        except Exception:
            pass
        if shot_now:
            self._last_shot_at = now
        near_goal = abs(bx) > 14.5
        if shot_now or (now - self._last_shot_at) < SHOT_MEMORY:
            if near_goal or bvx > 8.0:
                return "but", "tir", False
            return "ballon", "tir", False
        if near_goal:
            return "but", "zone de but", False
        if duel_now:
            return "ballon", "duel", False
        if getattr(frame, "pass_fx", None) or getattr(frame, "receive_fx", None):
            return "ballon", "action", False
        # plan rapproché de temps en temps quand le jeu est dans l'entrejeu
        if (getattr(frame, "possession", None) in ("h", "a") and abs(bx) < 11.0
                and (now - self._last_close) > CLOSE_SHOT_PERIOD
                and (now - self._shot_started) > 4.0):
            return "ballon", "close", False
        # plan d'ensemble périodique de la salle
        if self._shot == "panoramique" and (now - self._shot_started) < BEAUTY_SHOT_LENGTH:
            return "panoramique", "panoramique", False
        if (now - self._last_pano) > BEAUTY_SHOT_PERIOD and (now - self._shot_started) > 3.0:
            return "panoramique", "panoramique", False
        return "tv", "direct", False

    def observe(self, frame, now):
        """Met à jour le plan courant et retourne son nom."""
        now = float(now)
        if self._shot_started < -1e8:
            self._shot_started = now
            self._last_pano = now
        target, reason, force = self._choose(frame, now)
        if target == self._shot:
            return self._shot
        held = now - self._shot_started
        can_cut = force
        if not can_cut:
            # coupe autorisée après la durée minimale, ou plus tôt vers un plan
            # nettement plus prioritaire (tir/zone de but) une fois le plan tenu
            if held >= MIN_DURATION.get(self._shot, 1.5):
                can_cut = True
            elif (SHOT_PRIORITY.get(target, 0) > SHOT_PRIORITY.get(self._shot, 0)
                  and held >= HOLD_SWITCH_MIN):
                can_cut = True
            elif target == "tv" and held >= MIN_DURATION.get(self._shot, 1.5):
                can_cut = True
        if not can_cut:
            return self._shot
        self._shot = target
        self._reason = reason
        self._shot_started = now
        if target == "panoramique":
            self._last_pano = now
        elif target == "ballon" and reason == "close":
            self._last_close = now
        self.cuts += 1
        self.history.append((now, target, reason))
        if len(self.history) > MAX_HISTORY:
            del self.history[:-MAX_HISTORY]
        return self._shot

    def snapshot(self, now=None):
        now = float(now) if now is not None else self._shot_started
        return {
            "shot": self._shot,
            "reason": self._reason,
            "cuts": int(self.cuts),
            "in_shot": round(max(0.0, now - self._shot_started), 3),
            "history": list(self.history),
        }
