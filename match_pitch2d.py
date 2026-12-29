# -*- coding: utf-8 -*-
"""match_pitch2d.py — Terrain de futsal 2D sur le centre de match (niveau 1).

PRINCPE : mouchard, pas acteur. Ce module n'ecrit JAMAIS dans match_state ni
dans la base : il lit l'etat du moteur a chaque tick et dessine. Les
resultats (seed, stats, timeline) restent la propriete exclusive du moteur
app.py. La classe LiveMatchBanner remplace MatchActionBanner a la creation
du bandeau : elle retransmet chaque action (passe, tir, but, arret, faute,
corner, turnover, remplacement) au terrain via note_event().

Robustesse :
  - update/paint defensifs : une donnee inattendue est ignoree (jamais de
    KeyError remonte), une exception est avale localement (le moteur
    continue), log_error reste cote appelant (app._pitch_sync).
  - rendu en pure paintEvent (aucun QGraphicsScene item cree en boucle) :
    cout CPU negligeable, pas d'accumulation d'objets (fuite Qt).
  - timer de rendu demarre SEULEMENT quand une animation est en cours
    (entite non arrivee a sa cible / flash actif), arrete sinon.
"""
import math
import random
import sys
import time
from collections import deque
from PySide6.QtCore import QTimer, Qt, QPointF, QRectF, QEvent, Signal
from PySide6.QtGui import (QColor, QFont, QPainter, QPen, QBrush, QFontMetrics,
                           QPainterPath, QPolygonF, QPixmap)
from PySide6.QtWidgets import QWidget, QSizePolicy, QPushButton, QButtonGroup, QToolButton

from ui_components import MatchActionBanner
from game_utils import hidden_attributes_for


def display_team_colors(home_color, away_color):
    """Couleurs RÉELLES des deux clubs.

    On ne change PLUS la teinte du club adverse (retour : « les pions sont en
    vert, pas aux couleurs du club affronté »). Si les deux maillots sont
    vraiment trop proches, on se contente d'éclaircir/assombrir l'extérieur ;
    la forme (cercle / losange) et le maillot dessiné dessus suffisent."""
    h=QColor(home_color); a=QColor(away_color)
    if not h.isValid(): h=QColor("#35c98a")
    if not a.isValid(): a=QColor("#f0a34e")
    dist=abs(h.red()-a.red())+abs(h.green()-a.green())+abs(h.blue()-a.blue())
    if dist<55:
        a=a.darker(155) if a.lightness()>110 else a.lighter(160)
    return h,a


# ------------------------------------------------------------------ repertoires
# Slots normalises (x,y) pour l'equipe "h" qui joue vers x=1. l'equipe "a"
# joue vers x=0 (miroir). 2-2 classique futsal.
SLOTS_H = [(0.055, 0.50),                 # gardien
           (0.27, 0.24), (0.27, 0.76),    # deux defenseurs (ecart elargi)
           (0.52, 0.30), (0.52, 0.70)]    # deux attaquants (couloirs larges)

# Formes de base supplémentaires : le 2D lit le système choisi, pas seulement
# un 2-2 générique. Les slots sont exprimés pour l'équipe qui attaque à droite.
FORMATION_SLOTS = {
    "2-2": SLOTS_H,
    "3-1": [(0.055, 0.50), (0.24, 0.18), (0.24, 0.50), (0.24, 0.82), (0.54, 0.50)],
    "4-0": [(0.055, 0.50), (0.28, 0.14), (0.28, 0.38), (0.28, 0.62), (0.28, 0.86)],
    "1-2-1": [(0.055, 0.50), (0.24, 0.50), (0.47, 0.26), (0.47, 0.74), (0.72, 0.50)],
    "1-1-2": [(0.055, 0.50), (0.24, 0.50), (0.47, 0.50), (0.70, 0.33), (0.70, 0.67)],
}
MARKER_MS = 1600      # duree d'affichage du dernier libelle d'action
FLASH_MS = 2200       # duree du flash "BUT"
FPS_MS = 16           # ~60 fps : mouvement beaucoup plus fluide
STEPS = ("1RE", "2E")
MAX_STEP = 0.0150      # vitesse de course max par frame (compat tests / 30 fps)
PLAYER_SPEED = 0.21    # unités de terrain par seconde (≈ 8,4 m/s plafond, 6 m/s en course)
BALL_STEP = 0.038     # (heritage) vitesse max du ballon
BALL_KICK_STEP = 0.060  # vitesse d'une frappe (compat tests)
BALL_DRIBBLE_STEP = 0.020  # vitesse de conduite de balle (compat tests)
BALL_KICK_SPEED = 0.90  # unités de terrain par seconde (frappe ≈ 36 m/s max)
BALL_DRIBBLE_SPEED = 0.36  # unités de terrain par seconde (conduite)
PLAYER_ACCEL = 0.26   # compat tests
BALL_ACCEL = 0.34     # compat tests
PLAYER_ACCEL_RATE = 9.0   # lissage par seconde
BALL_ACCEL_RATE = 13.0    # lissage par seconde
WANDER_A = 0.039      # amplitude du balancement naturel des joueurs
MAX_FRAME_DT = 0.033  # jamais plus d'une frame de 30 fps dans le pas physique
GOAL_FLASH_MIN_S = 2.2   # célébration lisible même en accéléré (8x)
GOAL_REVEAL_DELAY_S = 0.60  # le popup BUT s'affiche après l'entrée du ballon
# Géométrie réelle de la cage (identique 2D/3D) : poteaux à ±1,50 m sur 20 m.
GOAL_MOUTH_HALF_Y = 0.075
GOAL_BALL_MARGIN_Y = 0.012
GOAL_SAFE_MIN = 0.5 - GOAL_MOUTH_HALF_Y + GOAL_BALL_MARGIN_Y   # 0.437
GOAL_SAFE_MAX = 0.5 + GOAL_MOUTH_HALF_Y - GOAL_BALL_MARGIN_Y   # 0.563

# Replays / temps forts : tampon circulaire borné (aucune accumulation mémoire)
# et ralenti de lecture. Le replay ne touche jamais au match_state.
REPLAY_MAX_SECONDS = 2.8
REPLAY_MAX_FRAMES = 180
REPLAY_SPEED = 0.5  # ralenti x0,5 (buts et temps forts)
REPLAY_LABELS = {
    "goal": "BUT",
    "shot": "OCCASION",
    "save": "ARRÊT",
    "yellow_card": "CARTON JAUNE",
    "red": "CARTON ROUGE",
    "ten_metre": "COUP FRANC 10 M",
    "highlight": "TEMPS FORT",
}

ACTION_TEXT = {
    "kickoff": "COUP D'ENVOI",
    "build": "CONSTRUCTION",
    "pass": "PASSE",
    "shot": "TIR",
    "target": "TIR CADRÉ",
    "save": "ARRÊT",
    "goal": "BUT",
    "foul": "FAUTE",
    "corner": "CORNER",
    "turnover": "RÉCUPÉRATION",
    "interception": "INTERCEPTION",
    "substitution": "REMPLACEMENT",
    "yellow_card": "CARTON JAUNE",
    "red": "CARTON ROUGE",
    "ten_metre": "10 M",
    "timeout": "TEMPS MORT",
    "instruction": "CONSIGNE",
    "halftime": "MI-TEMPS",
    "fulltime": "FIN DU MATCH",
}


def _clamp01(v):
    return 0.0 if v < 0.0 else (1.0 if v > 1.0 else float(v))


def _mirror(slot):
    return (1.0 - slot[0], 1.0 - slot[1])


class Pitch2DWidget(QWidget):
    """Terrain 40x20 m (ratio 2:1 impose, contrairement au viewport) centre.

    Les positions restent normalisees (0..1)*2D : le rendu met a l'echelle a
    chaque paintEvent — le terrain ne s'etire jamais, il se recentre (lecon
    ClubIdentityPreview : ratio fixe + recentrage).
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Pitch2D")
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setMinimumSize(420, 250)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._state = None
        self._phase = "prematch"                 # prematch | live | halft | fullt
        self._second_half = False                # changement de cotes a la mi-temps
        self._teams = self._empty_teams()
        self._ball = {"pos": [0.5, 0.5], "target": [0.5, 0.5], "vx": 0.0, "vy": 0.0, "z": 0.0, "zt": 0.0}
        self._ball_trail = []
        self._possession = None                   # "h"/"a"/None
        self._carriers = {"h": 1, "a": 1}         # index rotatif du porteur
        self._last_event = None                   # (label, side, until_mono)
        self._last_event_detail = ""              # court detail (buteur, passeur…)
        self._goal_flash = None                   # (side, until_mono)
        self._goal_info = None                    # (buteur, side, until)
        self._goal_reveal_at = 0.0                # popup BUT après le ballon au fond
        self._last_pass = None
        self._pass_fx = None                      # trajectoire de passe (rendu 3D)
        self._receive_fx = None                   # contrôle du receveur (rendu 3D)
        self._carry_burst_until = 0.0
        self._ball_lock_until = 0.0               # cible evenement prioritaire
        self._celebrate = None                    # {"side","until"} celebration but
        self._pulse_until = 0.0
        self._players_on = {"h": 5, "a": 5}
        self._sent_off_slot = {"h": None, "a": None}
        self._clock = "00:00"
        self._score = (0, 0)
        self._is_home = True
        # consignes tactiques du match (photo app : pressing/mentalite/preset)
        self._tactics = {"h": {}, "a": {}}
        # TRANSITION BURST (retour « fluide et conforme aux tactiques ») :
        # a chaque changement de possession, les attaquants de l'equipe qui
        # recupere accelerent 1,7 s ; preset "contre" = sprint encore plus net.
        self._burst = None                        # (side, until_mono)
        self._names = ("DOMICILE", "EXTÉRIEUR")
        self._colors = {"h": QColor("#72dfbd"), "a": QColor("#ffbd73")}
        self._kits = {"h": None, "a": None}   # maillots dessinés sur les pions
        self._kit_patterns = {"h": "", "a": ""}
        self._kit_scaled = {}
        self._seen = dict(hg=0, ag=0, passes_h=0, passes_a=0, shots_h=0,
                          shots_a=0, target_h=0, target_a=0, corners_h=0,
                          corners_a=0, fouls_h=0, fouls_a=0, red_h=0, red_a=0)
        self._timer = QTimer(self)
        self._timer.setInterval(FPS_MS)
        try:
            self._timer.setTimerType(Qt.PreciseTimer)
        except Exception:
            pass
        self._timer.timeout.connect(self._step)
        self._frozen = False
        # Interpolation temporelle pour le rendu 3D : instantané des positions
        # avant/après chaque pas de simulation (lecture seule côté rendu).
        self._rx_prev_pos = {}
        self._rx_prev_ball = None
        self._rx_t0 = 0.0
        self._rx_t1 = 0.0
        # Cadence du moteur (ms par tick) : les verrous d'action sont raccourcis
        # quand la simulation accelere, pour que le ballon suive toujours l'action.
        self._pace_k = 1.0
        # Cache du terrain : les lignes, buts et zones ne changent pas a chaque frame.
        self._court_cache = None
        self._court_cache_key = None
        self._has_been_visible = False
        self._last_step_mono = 0.0
        # Suivi d'action : le ballon reste collé au receveur / au tireur désigné
        # par le texte, même entre deux ticks du moteur.
        self._follow_ent = None
        self._follow_side = None
        self._follow_until = 0.0
        self._carrier_hold = {"h": None, "a": None}
        self._visual_next = 0.0
        self._visual_rng = random.Random(2027)
        self._build_phase = "build_mid"
        self._build_phase_side = None
        self._set_piece_until = 0.0
        self._action_actor = None
        self._action_until = 0.0
        self._action_kind = ""
        # Physique d'action : frappe, plongeon du gardien, duel de récupération,
        # remise en jeu au rond central après un but.
        self._last_shot = None
        self._strike_anim = None
        self._save_play = None
        self._dive = None
        self._duel = None
        self._kickoff_side = None
        self._kickoff_hold_until = 0.0
        self._kickoff_targets = None
        self._goal_concede_side = None
        self._goal_return_at = 0.0
        self._goal_target = None
        self._goal_score_key = None
        self._goal_sync_pending = False
        self._goal_sync_key = None
        self._pass_bias_target = None
        self._pass_landing = None
        self._restart_badge_until = 0.0
        # Ambiance de la salle : affluence attendue, capacité, partenaires.
        self._attendance = None
        self._capacity = None
        self._sponsors = []
        self._arena_name = ""
        # Identité de la salle (notre arène à domicile, celle de l'adversaire à l'extérieur).
        self._arena_colors = None
        self._arena_level = 1
        self._arena_lighting = 1
        self._arena_vip = 0
        self._arena_video = 0
        self._arena_club = ""
        self._arena_division = 0
        self._paused = False
        # Mode « modèle » : le terrain peut être caché (vue 3D) tout en continuant
        # à faire vivre la simulation 60 fps pour le renderer 3D.
        self._force_animate = False
        # Replay / temps forts : historique visuel récent (lecture seule).
        self._replay_history = deque(maxlen=REPLAY_MAX_FRAMES)
        self._last_replay_clip = None
        self._replay_seq = 0
        # Retour terrain d'une consigne / cri : halo d'équipe bref.
        self._team_pulse = None                   # (side, label, until_mono)

    # ------------------------------------------------------------ construction
    @staticmethod
    def _empty_teams():
        def mk():
            return [{"slot": None, "number": 0, "name": "",
                     "pos": [0.5, 0.5], "target": [0.5, 0.5], "vx": 0.0, "vy": 0.0,
                     "gk": False, "shown": True, "alpha": 1.0} for _ in range(5)]
        return {"h": mk(), "a": mk()}

    def set_team_kits(self, home_pix=None, away_pix=None, home_pattern=None, away_pattern=None):
        """Maillots (QPixmap) dessinés à la place des pions : couleurs ET motif
        du club, comme sur les vignettes. Les motifs (vertical/horizontal/
        diagonal/checker/gradient) sont aussi transmis à la 3D."""
        self._kits = {"h": home_pix, "a": away_pix}
        self._kit_scaled = {}
        self._kit_patterns = {"h": str(home_pattern or ""), "a": str(away_pattern or "")}

    def set_atmosphere(self, attendance=None, capacity=None, sponsors=None,
                       arena_name="", arena_colors=None, arena_level=None,
                       arena_lighting=None, arena_vip=None, arena_video=None,
                       arena_club="", arena_division=None):
        """Renseigne l'ambiance et l'identité de la salle : affluence attendue
        (pilote la densité du public en 3D), capacité, nom, couleurs du club
        hôte, niveau de l'arène, éclairage, loge VIP, écran vidéo."""
        def _as_int(value, default, low=None, high=None):
            try:
                out = int(value)
            except (TypeError, ValueError):
                return default
            if low is not None and out < low: out = low
            if high is not None and out > high: out = high
            return out
        try:
            self._attendance = int(attendance) if attendance not in (None, "") else None
            self._capacity = int(capacity) if capacity not in (None, "") else None
            self._sponsors = [str(s).strip() for s in (sponsors or []) if str(s).strip()]
            self._arena_name = str(arena_name or "").strip()
            if arena_colors:
                try:
                    cols = list(arena_colors)
                    c1 = str(cols[0]) if cols and cols[0] else ""
                    c2 = str(cols[1]) if len(cols) > 1 and cols[1] else c1
                    self._arena_colors = (c1, c2) if c1 else None
                except Exception:
                    self._arena_colors = None
            else:
                self._arena_colors = None
            self._arena_level = _as_int(arena_level, 1, 1, 8)
            self._arena_lighting = _as_int(arena_lighting, 1, 1, 8)
            self._arena_vip = 1 if arena_vip else 0
            self._arena_video = _as_int(arena_video, 0, 0, 3)
            self._arena_club = str(arena_club or "").strip()
            self._arena_division = _as_int(arena_division, 0, 0, 6)
        except Exception:
            self._attendance = None
            self._capacity = None
            self._sponsors = []
            self._arena_name = ""
            self._arena_colors = None
            self._arena_level = 1
            self._arena_lighting = 1
            self._arena_vip = 0
            self._arena_video = 0
            self._arena_club = ""
            self._arena_division = 0
        self.update()

    def set_paused(self, paused):
        """Affiche un repère de pause sur le terrain (jeu en pause)."""
        self._paused = bool(paused)
        self.update()

    def _atmosphere_fill(self):
        try:
            if self._attendance is not None and self._capacity and int(self._capacity) > 0:
                return max(0.03, min(1.0, float(self._attendance) / float(self._capacity)))
        except Exception:
            pass
        return 0.78

    def set_pace(self, interval_ms):
        """Adapte la durée des animations à la vitesse de simulation (1x..5x)."""
        try:
            k = float(interval_ms) / 600.0
        except (TypeError, ValueError):
            k = 1.0
        self._pace_k = max(0.35, min(1.5, k))

    def _scaled_kit(self, side, px):
        src=self._kits.get(side)
        if src is None or src.isNull(): return None
        key=(side,int(px))
        hit=self._kit_scaled.get(key)
        if hit is None:
            hit=src.scaled(int(px),int(px),Qt.KeepAspectRatio,Qt.SmoothTransformation)
            if len(self._kit_scaled)>120: self._kit_scaled={}
            self._kit_scaled[key]=hit
        return hit

    def freeze_animation(self):
        """Fige le terrain (fin de match, rapport) : plus aucune animation en fond."""
        try:
            self._frozen = True
            self._force_animate = False
            self._paused = False
            self._timer.stop()
            self.update()
        except Exception:
            pass

    def pause_for_match_end(self):
        """Alias façade : fige le terrain après le coup de sifflet final."""
        self.freeze_animation()

    def reset_teams(self, home_name, away_name, home_color, away_color):
        # nouvelle rencontre : on repart des consignes neutres en attente de la photo
        self._frozen = False
        self._timer.stop()
        self._tactics = {"h": {}, "a": {}}
        try:
            self._teams = self._empty_teams()
            self._names = (str(home_name or "DOMICILE"), str(away_name or "EXTÉRIEUR"))
            hc,ac = display_team_colors(home_color, away_color)
            self._colors = {"h": hc, "a": ac}
            self._seen = dict(hg=0, ag=0, passes_h=0, passes_a=0, shots_h=0,
                              shots_a=0, target_h=0, target_a=0, corners_h=0,
                              corners_a=0, fouls_h=0, fouls_a=0, red_h=0, red_a=0)
            self._phase = "prematch"
            self._second_half = False
            self._ball = {"pos": [0.5, 0.5], "target": [0.5, 0.5], "vx": 0.0, "vy": 0.0, "z": 0.0, "zt": 0.0}
            self._ball_trail = []
            self._possession = None
            self._last_event = None; self._goal_flash = None
            self._goal_reveal_at = 0.0; self._last_pass = None; self._carry_burst_until = 0.0
            # FENETRE CLEAN : purge aussi la popup but / la celebration —
            # re-ouvrir le centre de match ne doit rien ressusciter.
            self._goal_info = None; self._celebrate = None
            self._last_event_detail = ""
            self._pass_fx = None
            self._receive_fx = None
            self._players_on = {"h": 5, "a": 5}
            self._sent_off_slot = {"h": None, "a": None}
            self._last_step_mono = 0.0
            self._follow_ent = None; self._follow_side = None; self._follow_until = 0.0
            self._carrier_hold = {"h": None, "a": None}
            self._visual_next = 0.0
            self._visual_rng = random.Random(2027)
            self._build_phase = "build_mid"; self._build_phase_side = None
            self._set_piece_until = 0.0
            self._action_actor = None; self._action_until = 0.0; self._action_kind = ""
            self._last_shot = None; self._strike_anim = None
            self._save_play = None; self._dive = None; self._duel = None
            self._kickoff_side = None; self._kickoff_hold_until = 0.0
            self._kickoff_targets = None
            self._goal_concede_side = None; self._goal_return_at = 0.0
            self._goal_target = None; self._goal_score_key = None
            self._goal_sync_pending = False; self._goal_sync_key = None
            self._pass_bias_target = None; self._pass_landing = None
            self._restart_badge_until = 0.0
            self._attendance = None; self._capacity = None
            self._sponsors = []; self._arena_name = ""; self._paused = False
            self._arena_colors = None; self._arena_level = 1
            self._arena_lighting = 1; self._arena_vip = 0
            self._arena_video = 0; self._arena_club = ""; self._arena_division = 0
            self._replay_history.clear()
            self._last_replay_clip = None
            self._replay_seq = 0
            self._team_pulse = None
            self.reset_interpolation()
        except Exception:
            pass

    # ------------------------------------------------------------------ hooks
    def note_state(self, state, animate=True):
        """Appelé à chaque tick moteur (20 s simulées) : lit l'état, déduit
        les cibles de placement. AUCUNE ECRIТURE dans state."""
        try:
            if not state:
                return
            if state.get("finished"):
                self._frozen = True
                self._force_animate = False
                try: self._timer.stop()
                except Exception: pass
            self.reset_interpolation()
            elapsed = int(state.get("elapsed_seconds", 0) or 0)
            self._clock = f"{elapsed // 60:02d}:{elapsed % 60:02d}"
            hg, ag = int(state.get("hg", 0) or 0), int(state.get("ag", 0) or 0)
            # CHANGEMENT DE COTES : des que la seconde periode commence
            # (>= 1200 s), chaque equipe defend l'autre moitie du terrain.
            self._second_half = elapsed >= 1200
            prev_phase = self._phase
            if state.get("finished"):
                self._phase = "fullt"
            elif state.get("half_time_break"):
                self._phase = "halft"
            else:
                self._phase = "live"
            resumed_from_half = (prev_phase == "halft" and self._phase == "live")
            # un score qui bouge => but : le ballon file au fond des filets
            # COULEURS EXTÉRIEUR (retour « buteur/couleur inversés à l'extérieur ») :
            # l'état moteur raconte le match en cotes RÉELLES (h = domicile),
            # les slots 2D sont en cotes COACH (h = club du joueur). Tout ce
            # qui sort du state est remappé avant usage, sinon à l'extérieur
            # les buts/celebrations/porteurs adverses apparaissent sur les
            # pions du club du joueur.
            is_home = bool(state.get("is_home", True))
            self._is_home = is_home
            def _co(st):
                if st not in ("h", "a"): return None
                return st if is_home else ("a" if st == "h" else "h")
            side = None
            if hg > self._seen["hg"]:
                side = _co("h")
            elif ag > self._seen["ag"]:
                side = _co("a")
            self._seen["hg"], self._seen["ag"] = hg, ag
            self._score = (hg, ag)
            if side:
                self._score_goal(side, elapsed)
            _pon = state.get("players_on", {}) or {}
            self._players_on = {"h": int(_pon.get("h" if is_home else "a", 5) or 5),
                                "a": int(_pon.get("a" if is_home else "h", 5) or 5)}
            # PHOTO TACTIQUE : le terrain aligne le bloc sur les consignes du jour.
            tac2 = state.get("tactics_2d")
            if isinstance(tac2, dict):
                try:
                    self._tactics = {"h": dict(tac2.get("h") or {}), "a": dict(tac2.get("a") or {})}
                except Exception:
                    pass
            self._integrate_lineups(state)
            self._record_replay_frame(time.monotonic())
            # possession : l'aim du porteur respecte la PRIORITE des evenements
            # (tirs/buts/arrêts "verrouillent" la cible du ballon quelques secondes)
            now = time.monotonic()
            # ALIGNEMENT MOTEUR -> VISUEL (cohérence stricte) : le dernier
            # receveur moteur est préféré pour le prochain contrôle du ballon.
            # On ne téléporte JAMAIS le ballon vers lui : s'il est loin, le
            # prochain échange visuel le cible naturellement (bias de passe).
            try:
                for _eng_side, _lt in (state.get("last_touch") or {}).items():
                    _cside = _co(_eng_side)
                    if _cside not in ("h", "a") or not isinstance(_lt, dict):
                        continue
                    _lname = str(_lt.get("name") or "").strip()
                    if not _lname:
                        continue
                    _target = self._entity_by_name(_cside, _lname)
                    if _target is not None and _target.get("shown") and not _target.get("gk"):
                        self._carrier_hold[_cside] = _target
                        self._pass_bias_target = (_cside, _target, now + 4.0)
                        _bx, _by = self._ball["pos"]
                        _d = math.hypot(_target["pos"][0] - _bx, _target["pos"][1] - _by)
                        if (now >= self._ball_lock_until and self._possession == _cside
                                and self._phase == "live" and _d <= 0.18):
                            self._follow_ent = _target
                            self._follow_side = _cside
                            self._follow_until = max(self._follow_until, now + 0.35)
                            self._aim_carrier(_cside, advance=True, target_ent=_target)
                            try:
                                _tx, _ty = self._ball["target"]
                                _d2 = math.hypot(_tx - _bx, _ty - _by)
                                if _d2 > 0.012:
                                    self._kick_ball(self._ball["target"],
                                                    max(BALL_DRIBBLE_SPEED,
                                                        min(BALL_KICK_SPEED * 0.85, _d2 * 2.6)))
                            except Exception:
                                pass
            except Exception:
                pass
            poss = _co(state.get("possession_side"))
            if poss in ("h", "a") and now >= self._ball_lock_until:
                passes = state.get("passes", None) or {}
                # compteurs de passes LUS en cotes moteurs, stockés en cotes coach
                ph, pa = int(passes.get("h" if is_home else "a", 0) or 0), int(passes.get("a" if is_home else "h", 0) or 0)
                side_changed = (poss != self._possession)
                if side_changed or ph != self._seen["passes_h"] or pa != self._seen["passes_a"]:
                    self._carriers[poss] = int(passes.get("h" if is_home else "a", 0) or 0) if poss == "h" else int(passes.get("a" if is_home else "h", 0) or 0)
                    self._seen["passes_h"], self._seen["passes_a"] = ph, pa
                self._possession = poss
                if side_changed:
                    self._pass_bias_target = None
                    self._reaim_all()
                self._aim_carrier(poss)
            # EXCLUSION (retour « affecte les 2 equipes ») : le moteur retire
            # DEJA l'expulse de son lineup ; _integrate_lineups masque ensuite
            # le slot libere (None en fin d'ordre). L'ancien calcul
            # _sent_off_slot *re-masquait* un second slot (index d'avant le
            # pop, decorre de l'ordre gardien-d'abord) : une equipe se
            # retrouvait deux pions en moins. On ne masque plus ici.
            self._sent_off_slot = {"h": None, "a": None}
            if resumed_from_half and self._phase == "live":
                # Reprise de la 2e période : remise en jeu au rond central.
                side = self._possession if self._possession in ("h", "a") else (self._kickoff_side or "h")
                if side not in ("h", "a"):
                    side = "h"
                self._start_kickoff(side, hold=1.35)
            self._wake()
        except Exception:
            pass

    def note_event(self, side, kind, detail=""):
        """Relais LiveMatchBanner : anime le ballon et les joueurs selon l'action.

        Priorite des verrous : but (2,2 s) > tir/arret (1,4/1,0 s) > corner (0,9 s)
        > reprise (0,6 s) > passe (0,45 s). Chaque action pose une animation
        dediee (frappe, plongeon du gardien, duel de recuperation, remise au
        rond central) sans jamais toucher au match_state."""
        try:
            if side not in ("h", "a"):
                side = "h"
            if kind not in ("halftime", "fulltime"):
                self._phase = "live"
            if kind != "save":
                self._save_play = None
                self._dive = None
            if kind != "turnover":
                self._duel = None
            label = ACTION_TEXT.get(kind, "ACTION")
            now = time.monotonic()
            if kind not in ("pass", "build"):
                self._pass_landing = None
            self._last_event = (label, side, now + MARKER_MS / 1000.0, now)
            self._last_event_detail = str(detail or "")
            # TRANSITION BURST : le changement de possession lance un sprint
            # court de la nouvelle equipe attaquante (jubile "contre").
            if side != self._possession and self._possession is not None:
                self._burst = (side, now + 1.7)
            attacking = self._side_attacks_right(side)
            if kind == "goal":
                gy = self._score_goal(side, None, event=True)
                goal_until = self._goal_flash[1]
                self._goal_info = (str(detail or "BUT"), side, goal_until)
                scorer = self._entity_by_name(side, detail) if detail else None
                if scorer is not None and (scorer.get("gk") or not scorer.get("shown")):
                    scorer = None
                attack_dir = 1.0 if attacking else -1.0
                shot = self._last_shot
                shot_live = bool(
                    shot and shot.get("side") == side
                    and (now - float(shot.get("at", -9.0))) <= 2.5
                    and self._progress_of(side, float(self._ball["pos"][0])) >= 0.58
                    and now < self._ball_lock_until)
                if not shot_live:
                    # FINITION CADRÉE : le buteur est dans le dernier tiers,
                    # ballon au pied, puis frappe dans la cage (jamais depuis
                    # l'autre moitié ni depuis un ballon sorti du terrain).
                    if scorer is not None:
                        seed = (self._carriers.get(side, 1) * 13 + (5 if side == "a" else 0)) % 9
                        prog = 0.80 + 0.025 * (seed % 4)
                        sy = float(scorer["pos"][1])
                        if not (0.24 <= sy <= 0.78):
                            sy = 0.34 + 0.08 * (seed % 5)
                        sy = max(0.24, min(0.78, sy))
                        sx = self._x_for_progress(side, prog)
                        scorer["pos"] = [sx, sy]
                        scorer["vx"], scorer["vy"] = 0.0, 0.0
                        self._ball["pos"] = [_clamp01(sx + attack_dir * 0.032),
                                             _clamp01(sy + 0.012)]
                        self._ball["vx"], self._ball["vy"] = 0.0, 0.0
                        self._ball_trail = []
                        self._carrier_hold[side] = scorer
                    else:
                        self._ball["pos"] = [self._x_for_progress(side, 0.82), gy]
                        self._ball["vx"], self._ball["vy"] = 0.0, 0.0
                        self._ball_trail = []
                if self._goal_target is not None:
                    gy = float(self._goal_target[1])
                self._ball["zt"] = 0.04
                self._ball["target"] = (1.006 if attacking else -0.006, gy)
                self._kick_ball(self._ball["target"], BALL_KICK_SPEED * 1.60)
                self._ball_lock_until = goal_until
                self._last_shot = None
                self._pass_bias_target = None
                self._reaim_all()
                self._start_celebration(side, goal_until)
                if scorer is not None:
                    self._strike_anim = (side, scorer, now + 0.45, "shot")
                self._action_actor = (side, scorer) if scorer is not None else None
                self._action_until = now + 0.9 * self._pace_k if scorer is not None else 0.0
                self._action_kind = "goal"
                self._follow_ent = None; self._follow_side = None; self._follow_until = 0.0
                self._save_play = None; self._dive = None; self._duel = None
            elif kind == "kickoff":
                self._goal_flash = None; self._goal_info = None
                self._goal_reveal_at = 0.0; self._goal_target = None
                self._goal_score_key = None
                self._goal_sync_pending = False; self._goal_sync_key = None
                self._goal_return_at = 0.0; self._goal_concede_side = None
                self._last_shot = None; self._pass_bias_target = None
                self._start_kickoff(side, hold=1.35)
            elif kind == "shot":
                shooter = self._entity_by_name(side, detail) if detail else None
                if shooter is not None and (shooter.get("gk") or not shooter.get("shown")):
                    shooter = None
                if shooter is None:
                    shooter = self._carrier_entity(side)
                    if shooter is not None and shooter.get("gk"):
                        shooter = None
                if shooter is not None:
                    self._stage_shot(side, shooter)
                else:
                    bx0 = float(self._ball["pos"][0])
                    if self._progress_of(side, bx0) < 0.62:
                        by0 = max(0.20, min(0.80, float(self._ball["pos"][1])))
                        self._ball["pos"] = [self._x_for_progress(side, 0.82), by0]
                        self._ball["vx"], self._ball["vy"] = 0.0, 0.0
                        self._ball_trail = []
                if shooter is not None:
                    self._action_actor = (side, shooter)
                    self._action_until = now + 1.4 * self._pace_k
                    self._strike_anim = (side, shooter, now + 0.40, "shot")
                    self._carrier_hold[side] = shooter
                self._action_kind = "shot"
                self._follow_ent = None; self._follow_side = None; self._follow_until = 0.0
                seed = (self._carriers.get(side, 1) * 37 + (17 if side == "a" else 0)) % 100
                s_attrs = (shooter or {}).get("attrs") or {}
                fin = max(0.0, min(100.0, float(s_attrs.get("finishing", 55.0) or 55.0)))
                comp = float((shooter or {}).get("composure", 50.0) or 50.0)
                # CADRAGE : la balle vise la cage (entre les poteaux, ±1,5 m)
                span = GOAL_SAFE_MAX - 0.5
                aim = ((0.30 + 0.58 * (seed / 100.0))
                       * (0.78 + 0.30 * (fin / 100.0))
                       * (0.90 + 0.20 * (comp / 100.0)))
                aim = max(0.22, min(0.94, aim))
                target_y = 0.5 + span * aim * (1.0 if seed >= 50 else -1.0)
                target_y = max(GOAL_SAFE_MIN, min(GOAL_SAFE_MAX, target_y))
                self._last_shot = {"side": side, "y": target_y, "at": now, "shooter": shooter}
                self._ball["zt"] = 0.20 + 0.08 * (1.0 - min(1.0, fin / 100.0))
                self._ball["target"] = (1.0 if attacking else 0.0, target_y)
                shot_speed = min(BALL_KICK_SPEED, BALL_KICK_SPEED * (0.80 + 0.0020 * fin))
                self._kick_ball(self._ball["target"], shot_speed)
                self._ball_lock_until = now + 1.4 * self._pace_k
                self._wake()
            elif kind == "save":
                keeper_ent = self._keeper_entity(side)
                keeper = self._keeper_x(side)
                save_y = 0.5
                shot = self._last_shot
                if shot and shot.get("side") != side and (now - float(shot.get("at", -9.0))) < 4.0:
                    save_y = float(shot.get("y", 0.5))
                else:
                    try:
                        bx, by = self._ball["pos"]
                        save_y = _clamp01(0.5 + (by - 0.5) * 0.9)
                    except Exception:
                        save_y = 0.5
                save_y = max(0.40, min(0.60, save_y))
                if keeper_ent is not None:
                    self._action_actor = (side, keeper_ent)
                    self._action_until = now + 1.05 * self._pace_k
                self._action_kind = "save"
                self._follow_ent = None; self._follow_side = None; self._follow_until = 0.0
                self._strike_anim = None
                self._dive = ({"side": side, "ent": keeper_ent, "y": save_y,
                               "until": now + 1.05 * self._pace_k}
                              if keeper_ent is not None else None)
                self._ball["zt"] = 0.16
                self._ball["target"] = (keeper, save_y)
                self._kick_ball(self._ball["target"], BALL_KICK_SPEED * 0.82)
                self._ball_lock_until = now + 1.05 * self._pace_k
                self._save_play = {"side": side, "ent": keeper_ent, "y": save_y,
                                   "deflect_at": now + 0.34 * self._pace_k,
                                   "deflected": False}
                self._set_piece_until = now + 0.9 * self._pace_k
                self._wake()
            elif kind == "shot_miss":
                attacking_miss = self._side_attacks_right(side)
                wide = GOAL_MOUTH_HALF_Y + 0.052
                y = (0.5 - wide) if (self._carriers.get(side, 1) % 2) else (0.5 + wide)
                y = max(0.12, min(0.88, y))
                self._action_kind = "shot"
                self._follow_ent = None; self._follow_side = None; self._follow_until = 0.0
                shooter = self._entity_by_name(side, detail) if detail else None
                if shooter is not None and (shooter.get("gk") or not shooter.get("shown")):
                    shooter = None
                if shooter is not None:
                    self._stage_shot(side, shooter)
                    self._action_actor = (side, shooter)
                    self._action_until = now + 1.1 * self._pace_k
                    self._strike_anim = (side, shooter, now + 0.38, "shot")
                    self._carrier_hold[side] = shooter
                self._last_shot = None
                self._ball["zt"] = 0.16
                self._ball["target"] = (1.02 if attacking_miss else -0.02, y)
                self._kick_ball(self._ball["target"], BALL_KICK_SPEED * 0.82)
                self._ball_lock_until = now + 1.05 * self._pace_k
                self._set_piece_until = now + 1.0 * self._pace_k
                self._wake()
            elif kind == "corner":
                self._follow_ent = None; self._follow_side = None; self._follow_until = 0.0
                attacking_corner = self._side_attacks_right(side)
                y = 0.09 if self._carriers.get(side, 1) % 2 else 0.91
                corner_x = 0.95 if attacking_corner else 0.05
                self._last_shot = None
                self._pass_bias_target = None
                self._reaim_all()
                self._ball["zt"] = 0.28
                self._ball["target"] = (1.0 if attacking_corner else 0.0, y)
                self._kick_ball(self._ball["target"], BALL_KICK_SPEED * 0.55)
                self._ball_lock_until = now + 0.9 * self._pace_k
                self._set_piece_until = now + 1.2 * self._pace_k
                taker = None
                try:
                    cands = [e for e in (self._teams.get(side) or [])
                             if e.get("shown") and not e.get("gk")]
                    if cands:
                        taker = min(cands, key=lambda e: (e["pos"][0]-corner_x)**2 + (e["pos"][1]-y)**2)
                        taker["target"] = [max(0.06, min(0.94, corner_x + (-0.04 if attacking_corner else 0.04))),
                                           max(0.10, min(0.90, y + (0.06 if y < 0.5 else -0.06)))]
                        self._action_actor = (side, taker)
                        self._action_until = now + 1.2 * self._pace_k
                        self._action_kind = "corner"
                except Exception:
                    taker = None
                self._wake()
            elif kind == "turnover":
                # L'équipe qui récupère est celle du côté de l'évènement.
                self._possession = side
                self._carriers[side] = self._carriers.get(side, 1) + 1
                self._last_shot = None
                self._pass_bias_target = None
                self._reaim_all()
                attack_dir = 1.0 if attacking else -1.0
                self._ball["zt"] = 0.02
                side_team = [e for e in (self._teams.get(side) or [])
                             if e.get("shown") and not e.get("gk")]
                recoverer = self._entity_by_name(side, detail) if detail else None
                if recoverer is not None and (not recoverer.get("shown") or recoverer.get("gk")):
                    recoverer = None
                if recoverer is None and side_team:
                    bx0, by0 = self._ball["pos"]
                    recoverer = min(side_team, key=lambda e: (e["pos"][0]-bx0)**2 + (e["pos"][1]-by0)**2)
                self._follow_ent = recoverer
                self._follow_side = side
                self._follow_until = now + 0.62 * self._pace_k
                opp_side = "a" if side == "h" else "h"
                opp_ent = None
                try:
                    bx0, by0 = self._ball["pos"]
                    opp_cands = [e for e in (self._teams.get(opp_side) or [])
                                 if e.get("shown") and not e.get("gk")]
                    if opp_cands:
                        opp_ent = min(opp_cands, key=lambda e: math.hypot(
                            e["pos"][0] - bx0, e["pos"][1] - by0))
                except Exception:
                    opp_ent = None
                if recoverer is not None:
                    self._carrier_hold[side] = recoverer
                    self._action_actor = (side, recoverer)
                    self._action_until = now + 0.85 * self._pace_k
                    self._action_kind = "turnover"
                    _duel_dur = 0.72 * self._pace_k
                    self._duel = {"side": side, "ent": recoverer, "opp": opp_ent,
                                  "started": now, "duration": _duel_dur,
                                  "until": now + _duel_dur}
                    self._ball["target"] = [_clamp01(recoverer["pos"][0] + attack_dir * 0.02),
                                            _clamp01(recoverer["pos"][1])]
                    _d = math.hypot(self._ball["target"][0]-self._ball["pos"][0],
                                    self._ball["target"][1]-self._ball["pos"][1])
                    _spd = max(BALL_DRIBBLE_SPEED * 1.25,
                               min(BALL_KICK_SPEED * 0.85, _d * 2.2))
                    self._kick_ball(self._ball["target"], _spd)
                else:
                    self._aim_carrier(side)
                    self._kick_ball(self._ball["target"], BALL_DRIBBLE_SPEED)
                self._ball_lock_until = now + 0.55 * self._pace_k
                self._wake()
            elif kind in ("pass", "build"):
                self._possession = side
                self._last_shot = None
                receiver = None
                passer = None
                detail_txt = str(detail or "")
                if kind == "pass" and "→" in detail_txt:
                    left, right = detail_txt.split("→", 1)
                    passer = self._entity_by_name(side, left.strip())
                    receiver = self._entity_by_name(side, right.strip())
                elif detail_txt:
                    receiver = self._entity_by_name(side, detail_txt)
                if passer is not None and (not passer.get("shown") or passer.get("gk")):
                    passer = None
                if receiver is not None and (not receiver.get("shown") or receiver.get("gk")):
                    receiver = None
                if passer is not None:
                    # si le ballon est déjà dans les pieds du passeur, on
                    # l'ajuste ; sinon on ne le téléporte pas à travers le terrain
                    bx0, by0 = self._ball["pos"]
                    if math.hypot(passer["pos"][0] - bx0, passer["pos"][1] - by0) <= 0.16:
                        dir_s = 1.0 if self._side_attacks_right(side) else -1.0
                        self._ball["pos"] = [_clamp01(passer["pos"][0] + dir_s * 0.028),
                                             _clamp01(passer["pos"][1] + 0.012)]
                        self._ball["vx"], self._ball["vy"] = 0.0, 0.0
                self._follow_ent = receiver
                self._follow_side = side
                self._follow_until = now + (1.0 if kind == "pass" else 0.65) * self._pace_k
                if receiver is not None:
                    self._carrier_hold[side] = receiver
                    self._action_actor = (side, receiver)
                    self._action_until = now + 1.0 * self._pace_k
                    self._action_kind = "pass"
                elif passer is not None:
                    self._carrier_hold[side] = passer
                if passer is not None:
                    self._strike_anim = (side, passer, now + 0.34, "pass")
                self._aim_carrier(side, advance=(kind == "pass"), target_ent=receiver)
                try:
                    self._pass_landing = [float(self._ball["target"][0]),
                                          float(self._ball["target"][1])]
                except Exception:
                    self._pass_landing = None
                self._ball["zt"] = 0.07 if kind == "pass" else 0.0
                try:
                    _tx, _ty = self._ball["target"]
                    _bx, _by = self._ball["pos"]
                    _d = math.hypot(_tx - _bx, _ty - _by)
                except Exception:
                    _d = 0.45
                _spd = max(BALL_DRIBBLE_SPEED * 1.25,
                           min(BALL_KICK_SPEED * 0.92, _d * 2.35))
                self._kick_ball(self._ball["target"], _spd)
                if kind == "pass" or passer is not None or receiver is not None:
                    try:
                        src = (passer["pos"] if passer is not None else self._ball["pos"])
                        tgt = self._ball["target"]
                        self._pass_fx = {"side": side,
                                         "from": (float(src[0]), float(src[1])),
                                         "to": (float(tgt[0]), float(tgt[1])),
                                         "started": now,
                                         "until": now + max(0.35, min(1.1, _d / max(0.25, _spd) + 0.25)) * self._pace_k}
                        if receiver is not None:
                            _flight = max(0.10, min(1.05, _d / max(0.25, _spd)))
                            self._receive_fx = {"side": side, "ent": receiver,
                                                "at": now + _flight * 0.95,
                                                "until": now + _flight * 0.95 + 0.55,
                                                "fired": False}
                    except Exception:
                        pass
                self._ball_lock_until = now + (0.55 if kind == "pass" else 0.35) * self._pace_k
                self._wake()
            elif kind == "foul":
                culprit = self._entity_by_name(side, detail) if detail else None
                if culprit is not None:
                    self._action_actor = (side, culprit)
                    self._action_until = now + 0.9 * self._pace_k
                    self._action_kind = "foul"
                self._ball_lock_until = now + 0.8 * self._pace_k
                self._set_piece_until = now + 0.9 * self._pace_k
                self._wake()
            elif kind == "substitution":
                # Feedback terrain immédiat : le joueur qui entre est entouré
                # et suivi quelques instants, sans modifier le déroulement.
                text = str(detail or "").strip()
                incoming = None
                if "⇢" in text:
                    incoming = self._entity_by_name(side, text.split("⇢", 1)[1].strip())
                if incoming is None and text:
                    incoming = self._entity_by_name(side, text)
                if incoming is not None:
                    incoming["entered_at"] = now
                    self._action_actor = (side, incoming)
                    self._action_until = now + 2.2
                    self._action_kind = "substitution"
                    self._follow_ent = incoming
                    self._follow_side = side
                    self._follow_until = max(float(getattr(self, "_follow_until", 0.0) or 0.0),
                                             now + 0.85)
                    self._team_pulse = (side, "Remplacement", now + 1.15)
                elif detail:
                    actor = self._entity_by_name(side, detail)
                    if actor is not None:
                        self._action_actor = (side, actor)
                        self._action_until = now + 1.4
                        self._action_kind = "substitution"
                self._ball_lock_until = now + 0.8 * self._pace_k
                self._set_piece_until = now + 0.9 * self._pace_k
                self._wake()
            elif kind in ("instruction", "shout"):
                self.flash_tactic_feedback(side, detail)
                self._last_event = (label, side, now + 1.25, now)
                self._last_event_detail = str(detail or "")
                self._wake()
            else:  # carton, 10 m, temps mort…
                if detail:
                    actor = self._entity_by_name(side, detail)
                    if actor is not None:
                        self._action_actor = (side, actor)
                        self._action_until = now + 1.0 * self._pace_k
                        self._action_kind = str(kind or "")
                if kind in ("yellow_card", "red", "timeout", "ten_metre"):
                    self._ball_lock_until = now + 0.8 * self._pace_k
                self._set_piece_until = now + 0.9 * self._pace_k
                self._wake()
        except Exception:
            pass

    def _keeper_x(self, side):
        ent = self._keeper_entity(side)
        if ent is not None:
            return _clamp01(ent["pos"][0])
        return 0.055 if self._side_attacks_right(side) else 0.945

    def _keeper_entity(self, side):
        for ent in self._teams.get(side) or []:
            if ent.get("gk") and ent.get("shown"):
                return ent
        return None

    def _start_celebration(self, side, until):
        """Le cinq qui marque file celebrer au coin de la zone adverse."""
        try:
            attacking_right = self._side_attacks_right(side)
            corner_x = 0.94 if attacking_right else 0.06
            team = self._teams.get(side) or []
            spread = 0.14
            for i, ent in enumerate(team):
                if not ent.get("shown") or ent.get("gk"):
                    continue
                ent["target"] = [corner_x - 0.02 * (i - 1), _clamp01(0.18 + spread * (i - 1))]
            self._celebrate = {"side": side, "until": until}
            self._wake()
        except Exception:
            pass

    def _kickoff_target_list(self, side):
        """Positions de coup d'envoi : chaque équipe dans son camp, un joueur
        de l'équipe qui engage au rond central."""
        try:
            slots = self._formation_slots(side)
            attack_right = self._side_attacks_right(side)
            placed = []
            for i, (sx, sy) in enumerate(slots):
                if i == 0:
                    px = sx if attack_right else 1.0 - sx
                    py = 0.5
                else:
                    depth = 0.11 + max(0.0, sx - 0.055) * 0.62
                    px = depth if attack_right else 1.0 - depth
                    py = 0.5 + (sy - 0.5) * 0.56
                placed.append([_clamp01(px), _clamp01(py)])
            if len(placed) > 1:
                best = min(range(1, len(placed)),
                           key=lambda k: abs(placed[k][0] - 0.5) + abs(placed[k][1] - 0.5))
                placed[best] = [0.486 if attack_right else 0.514, 0.5]
                for j in range(1, len(placed)):
                    if j != best:
                        placed[j][1] = _clamp01(placed[j][1] + (0.13 if placed[j][1] >= 0.5 else -0.13))
            return placed
        except Exception:
            return [[0.5, 0.5] for _ in range(5)]

    def _start_kickoff(self, side, hold=1.35):
        """Remise en jeu au rond central pour `side` (coup d'envoi, reprise,
        ou équipe qui encaisse un but)."""
        try:
            if side not in ("h", "a"):
                side = "h"
            now = time.monotonic()
            hold = max(0.35, float(hold))
            self._kickoff_side = side
            self._kickoff_hold_until = now + hold
            self._kickoff_targets = {"h": self._kickoff_target_list("h"),
                                     "a": self._kickoff_target_list("a")}
            self._ball = {"pos": [0.5, 0.5], "target": [0.5, 0.5],
                          "vx": 0.0, "vy": 0.0, "z": 0.0, "zt": 0.0}
            self._ball_trail = []
            self._possession = side
            self._ball_lock_until = self._kickoff_hold_until + 0.05
            self._follow_ent = None; self._follow_side = None; self._follow_until = 0.0
            self._celebrate = None
            self._save_play = None; self._dive = None
            self._strike_anim = None; self._duel = None
            self._action_actor = None; self._action_until = 0.0; self._action_kind = ""
            self._last_event = None; self._last_event_detail = ""
            self._pass_fx = None
            self._receive_fx = None
            self._set_piece_until = 0.0
            self._burst = None
            self._carrier_hold = {"h": None, "a": None}
            self._last_shot = None
            self._goal_target = None
            self._goal_score_key = None
            self._goal_sync_pending = False; self._goal_sync_key = None
            self._pass_bias_target = None
            for s in ("h", "a"):
                tlist = self._kickoff_targets.get(s) or []
                for i, ent in enumerate(self._teams.get(s) or []):
                    if ent.get("shown") and i < len(tlist):
                        ent["target"] = [tlist[i][0], tlist[i][1]]
            team = [e for e in (self._teams.get(side) or [])
                    if e.get("shown") and not e.get("gk")]
            if team:
                taker = min(team, key=lambda e: (e["pos"][0]-0.5)**2 + (e["pos"][1]-0.5)**2)
                self._carrier_hold[side] = taker
            self._visual_next = now + hold + 0.25
            self._wake()
        except Exception:
            pass

    def _finish_goal_restart(self):
        """Après la célébration d'un but : l'équipe qui a encaissé engage au
        rond central et le temps (côté moteur) reste bloqué le temps de la remise."""
        now = time.monotonic()
        side = self._goal_concede_side
        if side not in ("h", "a"):
            if self._goal_flash and self._goal_flash[0] in ("h", "a"):
                side = "a" if self._goal_flash[0] == "h" else "h"
            else:
                side = self._possession if self._possession in ("h", "a") else "a"
        self._goal_flash = None
        self._goal_info = None
        self._goal_reveal_at = 0.0
        self._last_shot = None
        self._goal_target = None
        self._goal_score_key = None
        self._goal_sync_pending = False; self._goal_sync_key = None
        self._pass_bias_target = None
        self._goal_concede_side = None
        self._goal_return_at = 0.0
        self._start_kickoff(side, hold=4.6)
        self._restart_badge_until = now + 4.6
        self._wake()

    def release_kickoff(self, hold=0.9):
        """Appelé par le moteur à la reprise après un but : laisse la remise
        en jeu se dérouler ~`hold` secondes après la reprise du chrono."""
        try:
            now = time.monotonic()
            if self._goal_return_at:
                self._goal_return_at = 0.0
                self._finish_goal_restart()
            if self._kickoff_side and now < self._kickoff_hold_until:
                new_until = now + max(0.2, float(hold))
                self._kickoff_hold_until = new_until
                self._ball_lock_until = new_until + 0.05
                self._restart_badge_until = min(self._restart_badge_until or new_until, new_until)
                self._visual_next = max(self._visual_next, new_until + 0.3)
                self._wake()
        except Exception:
            pass

    def _deflect_save(self, now):
        """Le gardien repousse le tir : le ballon file vers le centre du terrain
        et un coéquipier vient le récupérer."""
        try:
            info = self._save_play
            if not info or info.get("deflected"):
                return
            info["deflected"] = True
            side = info.get("side")
            if side not in ("h", "a"):
                return
            keeper = info.get("ent")
            if keeper is not None and keeper.get("shown"):
                kx, ky = keeper["pos"][0], keeper["pos"][1]
            else:
                kx = self._keeper_x(side)
                ky = float(info.get("y", 0.5))
            out_dir = 1.0 if self._side_attacks_right(side) else -1.0
            ry = ky + (0.20 if ky <= 0.5 else -0.20)
            ry = _clamp01(min(0.86, max(0.14, ry)))
            rx = max(0.06, min(0.94, kx + out_dir * 0.26))
            self._ball["zt"] = 0.14
            self._ball["target"] = (rx, ry)
            self._kick_ball(self._ball["target"], BALL_KICK_SPEED * 0.72)
            self._last_shot = None
            self._possession = side
            self._reaim_all()
            self._ball_lock_until = max(self._ball_lock_until, now + 0.75 * self._pace_k)
            team = [e for e in (self._teams.get(side) or [])
                    if e.get("shown") and not e.get("gk")]
            mate = None
            if team:
                mate = min(team, key=lambda e: (e["pos"][0]-rx)**2 + (e["pos"][1]-ry)**2)
                mate["target"] = [_clamp01(rx + out_dir * 0.04), ry]
            self._carrier_hold[side] = mate
            self._follow_ent = None; self._follow_side = None; self._follow_until = 0.0
            if mate is not None:
                self._action_actor = (side, mate)
                self._action_until = now + 0.8 * self._pace_k
                self._action_kind = "pass"
            self._wake()
        except Exception:
            pass

    # ---------------------------------------------------------------intérieur
    def _side_attacks_right(self, side):
        # "h" (club du joueur) attaque a droite en 1RE mi-temps, a GAUCHE en
        # 2E (changement de cotes). Toutes les animations (buts, corners,
        # celebrations) suivent automatiquement ce pivot.
        attacks_right_h = (side == "h")
        return attacks_right_h if not self._second_half else (side == "a")

    def _x_for_progress(self, side, progress):
        return float(progress) if self._side_attacks_right(side) else 1.0 - float(progress)

    def _progress_of(self, side, x):
        x = float(x)
        return x if self._side_attacks_right(side) else 1.0 - x

    def _goal_y_for(self, side):
        """Ordonnée de la cage (entre les poteaux, marge ballon comprise)."""
        now = time.monotonic()
        shot = self._last_shot
        if (shot and shot.get("side") == side
                and (now - float(shot.get("at", -9.0))) <= 2.5):
            try:
                sy = float(shot.get("y"))
                return max(GOAL_SAFE_MIN, min(GOAL_SAFE_MAX, sy))
            except Exception:
                pass
        span = GOAL_SAFE_MAX - 0.5
        seed = (int(self._score[0] + self._score[1])
                + int(self._carriers.get(side, 1) or 1)) % 4
        offsets = (-0.72, 0.40, -0.30, 0.78)
        return max(GOAL_SAFE_MIN, min(GOAL_SAFE_MAX, 0.5 + offsets[seed] * span))

    def _reaim_all(self):
        """Réapplique les cibles tactiques de tous les joueurs (sans les
        déplacer) après un changement de possession ou une action."""
        try:
            now = time.monotonic()
            celebrating_side = (self._celebrate.get("side")
                                if self._celebrate and self._celebrate.get("until", 0.0) > now
                                else None)
            for s in ("h", "a"):
                if celebrating_side == s:
                    continue
                for i, ent in enumerate(self._teams.get(s) or []):
                    if ent.get("shown") and ent.get("slot"):
                        self._aim_slot(s, i, ent)
        except Exception:
            pass

    def _stage_shot(self, side, shooter):
        """Recadre la frappe dans le dernier tiers : le tireur et le ballon
        sont cohérents (balle au pied, jamais une frappe depuis l'autre moitié)."""
        try:
            attacking = self._side_attacks_right(side)
            attack_dir = 1.0 if attacking else -1.0
            bx0, by0 = float(self._ball["pos"][0]), float(self._ball["pos"][1])
            sx, sy = float(shooter["pos"][0]), float(shooter["pos"][1])
            prog = self._progress_of(side, sx)
            d_ball = math.hypot(sx - bx0, sy - by0)
            if prog < 0.62 or d_ball > 0.16 or self._progress_of(side, bx0) < 0.58:
                prog = max(0.80, min(0.88, max(prog, 0.82)))
                py = sy if 0.22 <= sy <= 0.78 else by0
                py = max(0.22, min(0.78, py))
                sx = self._x_for_progress(side, prog)
                shooter["pos"] = [sx, py]
                shooter["vx"], shooter["vy"] = 0.0, 0.0
                self._ball["pos"] = [_clamp01(sx + attack_dir * 0.028),
                                     _clamp01(py + 0.012)]
                self._ball["vx"], self._ball["vy"] = 0.0, 0.0
                self._ball_trail = []
            else:
                self._ball["pos"] = [_clamp01(sx + attack_dir * 0.030),
                                     _clamp01(sy + 0.012)]
                self._ball["vx"], self._ball["vy"] = 0.0, 0.0
        except Exception:
            pass

    def _follow_run_target(self, side, ent, now):
        """Course d'appel du receveur : il vient chercher la balle à son
        point de chute et s'y arrête (pas de sprint sans fin vers le but)."""
        try:
            landing = getattr(self, "_pass_landing", None)
            if landing is not None:
                lx, ly = float(landing[0]), float(landing[1])
            else:
                lx = float(self._ball["target"][0])
                ly = float(self._ball["target"][1])
            attack_dir = 1.0 if self._side_attacks_right(side) else -1.0
            gx = lx - attack_dir * 0.040
            gy = ly - 0.010
            return max(0.065, min(0.935, gx)), max(0.10, min(0.90, gy))
        except Exception:
            return float(ent["pos"][0]), float(ent["pos"][1])
    def _formation_slots(self, side):
        """Slots du système tactique choisi, avec repli sur le 2-2 historique."""
        try:
            tac = self._tactics.get(side) or {}
            raw = str(tac.get("formation") or "2-2").replace("—", "-").strip()
            key = raw.split(" ")[0].strip()
            if key.startswith("Gardien"):
                key = "4-0"
            return FORMATION_SLOTS.get(key, SLOTS_H)
        except Exception:
            return SLOTS_H

    def _read_build_phase(self, side):
        """Phase de construction lue sur le ballon, la tactique et le tempo."""
        if side not in ("h", "a"):
            return "defend"
        now = time.monotonic()
        if now < self._set_piece_until:
            return "set_piece"
        if self._burst and self._burst[0] == side and self._burst[1] > now:
            return "transition"
        try:
            bx, _by = self._ball["pos"]
            attacking_right = self._side_attacks_right(side)
            progress = bx if attacking_right else 1.0 - bx
            tac = self._tactics.get(side) or {}
            style = str(tac.get("preset") or tac.get("style") or "equilibre")
            if style == "contre" and progress > 0.52:
                return "transition"
            if progress < 0.30:
                return "build_low"
            if progress < 0.55:
                return "build_mid"
            if progress < 0.78:
                return "progress"
            return "final_third"
        except Exception:
            return "build_mid"

    def _score_goal(self, side, _elapsed, event=False):
        """Enregistre un but : cage cadrée (entre les poteaux), flash, popup
        retardé et célébration. Un but annoncé par note_event() est idempotent
        lorsque le tick moteur note_state() rattrape le score juste après."""
        now = time.monotonic()
        key = (int(self._score[0]), int(self._score[1]))
        if event:
            self._goal_sync_pending = True
            self._goal_sync_key = key
            fresh = True
        elif (self._goal_sync_pending and self._goal_flash and self._goal_flash[1] > now
              and self._goal_flash[0] == side and self._goal_target is not None
              and key != self._goal_sync_key):
            # rattrapage du tick moteur pour le but déjà animé : on ne touche
            # ni à la cible, ni au flash, ni au popup
            self._goal_sync_pending = False
            self._goal_sync_key = key
            fresh = False
        else:
            self._goal_sync_pending = False
            fresh = True
        if fresh:
            flash_s = max(GOAL_FLASH_MIN_S, FLASH_MS / 1000.0 * self._pace_k)
            self._goal_flash = (side, now + flash_s)
            self._goal_reveal_at = now + GOAL_REVEAL_DELAY_S
            attacks_right = self._side_attacks_right(side)
            gy = self._goal_y_for(side)
            self._goal_target = (1.006 if attacks_right else -0.006, gy)
            self._goal_score_key = key
            self._ball["target"] = self._goal_target
            self._ball["zt"] = 0.04
            self._ball_lock_until = max(self._ball_lock_until, self._goal_flash[1])
            self._kick_ball(self._goal_target, BALL_KICK_SPEED * 1.60)
            self._possession = "a" if side == "h" else "h"
            self._goal_concede_side = self._possession
            self._goal_return_at = self._goal_flash[1]
            self._pass_bias_target = None
            self._start_celebration(side, self._goal_flash[1])
        try:
            return float(self._goal_target[1]) if self._goal_target else 0.5
        except Exception:
            return 0.5

    def _lineup_slots(self, players):
        """5 slots stables : gardien d'abord, puis le reste dans l'ordre."""
        gk = [p for p in players if str(p.get("position", "")).strip() == "Gardien"]
        rest = [p for p in players if str(p.get("position", "")).strip() != "Gardien"]
        while len(gk) < 1 and rest:
            gk.append(rest.pop(0))
        while len(gk) > 1 and gk:
            rest.insert(0, gk.pop())
        ordered = (gk[:1] + rest)[:5]
        while len(ordered) < 5:
            ordered.append(None)
        return ordered

    def _integrate_lineups(self, state):
        for side, key in (("h", "lineup"), ("a", "opponent_lineup")):
            players = state.get(key) or []
            ordered = self._lineup_slots(players)
            conds = state.get("conditions" if key == "lineup" else "opponent_conditions", {}) or {}
            team = self._teams[side]
            slots = self._formation_slots(side)
            for i, player in enumerate(ordered):
                # Placement : 1RE = h a gauche / a a droite. En 2E les deux
                # equipes PIVOTENT (h a droite, a a gauche) : changement de
                # cotes fidele a la mi-temps (retour utilisateur).
                base = _mirror(slots[i]) if self._second_half else slots[i]
                slot = base if side == "h" else _mirror(base)
                ent = team[i]
                if player is None:
                    ent["shown"] = False
                    continue
                condition = float(conds.get(player.get("id"), player.get("condition", 75)) or 75)
                new_name = f"{player.get('first_name','')} {player.get('last_name','')}"
                player_changed = (not ent["slot"]) or (ent["name"] != new_name)
                ent["slot"] = slot
                ent["name"] = new_name
                ent["number"] = int(player.get("shirt_number") or 0)
                ent["gk"] = (i == 0)
                ent["role"] = str(player.get("position") or "Universel")
                ent["shown"] = True
                ent["alpha"] = 0.55 + 0.45 * max(0.0, min(1.0, condition / 100.0))
                # Attributs réels du joueur pour le moteur visuel : vitesse,
                # passe, dribble, placement, traits cachés, énergie de match.
                def _av(attr, default=50.0):
                    try: return float(player.get(attr, default) or default)
                    except Exception: return float(default)
                traits = hidden_attributes_for(player)
                stamina = _av("stamina", 70.0)
                cond01 = max(0.0, min(1.0, condition / 100.0))
                elapsed_s = max(0.0, float(state.get("elapsed_seconds", 0) or 0))
                fatigue_knock = min(0.30, (elapsed_s / 2400.0) * (0.16 + 0.22 * (1.0 - stamina / 100.0)))
                energy = max(0.52, min(1.0, (0.55 + 0.45 * cond01) * (1.0 - fatigue_knock)))
                ent["attrs"] = {
                    "speed": _av("speed"), "stamina": stamina,
                    "passing": _av("passing"), "technique": _av("technique"),
                    "dribble": _av("dribble"), "positioning": _av("positioning"),
                    "finishing": _av("finishing"), "defense": _av("defense"),
                    "condition": condition,
                }
                ent["traits"] = traits
                ent["energy"] = energy
                ent["work_rate"] = float(traits.get("work_rate", 50) or 50)
                ent["composure"] = float(traits.get("composure", 50) or 50)
                ent["aggression"] = float(traits.get("aggression", 50) or 50)
                instrs = state.get("individual_instructions") or {}
                ent["instruction"] = str(instrs.get(str(player.get("id"))) or instrs.get(player.get("id")) or "")
                ent["speed_factor"] = (0.72 + _av("speed") / 100.0 * 0.48) * (0.76 + 0.24 * energy)
                ent["accel_factor"] = (0.74 + _av("speed") / 100.0 * 0.46) * (0.80 + 0.20 * energy)
                if player_changed:
                    # nouveau joueur dans le slot : reprise nette depuis une
                    # position légèrement décalée (pas de glissade fantôme).
                    # Un simple changement de système tactique ne téléporte PAS
                    # le joueur : il court vers son nouveau slot.
                    jitter = 0.04
                    dx = 1.0 if player.get("id", i) % 2 else -1.0
                    ent["pos"] = [slot[0] + dx * jitter, slot[1]]
                    ent["vx"] = 0.0
                    ent["vy"] = 0.0
                    ent["face_angle"] = 0.0 if self._side_attacks_right(side) else math.pi
                    ent["turn_lean"] = 0.0
                    ent["run_phase"] = 0.0
                elif ent.get("face_angle") is None:
                    ent["face_angle"] = 0.0 if self._side_attacks_right(side) else math.pi
                    ent["turn_lean"] = 0.0
                    ent["run_phase"] = 0.0
                # pendant la celebration, la cible (coin du terrain) ne bouge pas
                celebrating = bool(self._celebrate and self._celebrate["side"] == side
                                   and time.monotonic() < self._celebrate["until"])
                if not celebrating:
                    self._aim_slot(side, i, ent)

    def _aim_slot(self, side, i, ent):
        try:
            if (self._kickoff_side and time.monotonic() < self._kickoff_hold_until
                    and self._kickoff_targets):
                tlist = self._kickoff_targets.get(side) or []
                if i < len(tlist):
                    ent["target"] = [tlist[i][0], tlist[i][1]]
                    return
        except Exception:
            pass
        slot = ent["slot"] or (SLOTS_H[i] if side == "h" else _mirror(SLOTS_H[i]))
        attack_right = self._side_attacks_right(side)
        attack_dir = 1.0 if attack_right else -1.0
        push = self._possession == side
        # TACTIQUE EN 2D : formation, largeur, axe, rythme, pressing, bloc et
        # mentalité pilotent réellement les déplacements, dans les deux sens
        # du terrain (1re et 2e mi-temps).
        tac = (self._tactics.get(side) or {}) if getattr(self,"_tactics",None) else {}
        preset = str(tac.get("preset","equilibre"))
        mentality = tac.get("mentality",0) or 0
        try: mentality = int(mentality)
        except (TypeError, ValueError): mentality = 0
        mentality = max(0, min(2, mentality))
        press = tac.get("pressing",1) if tac.get("pressing") is not None else 1
        try: press = int(press)
        except (TypeError, ValueError): press = 1
        press = max(0, min(2, press))
        preset_gain = {"possession":0.100,"powerplay":0.110,"equilibre":0.065,
                       "pressing":0.085,"contre":0.040}.get(preset,0.065)
        mentality_f = (0.66,1.0,1.28)[mentality]
        width = str(tac.get("width","Normale"))
        focus = str(tac.get("focus","Axe"))
        tempo = str(tac.get("tempo","Normal"))
        block = str(tac.get("block","Médian"))
        width_f = 1.22 if width=="Large" else (0.84 if width=="Étroite" else 1.0)
        focus_f = 1.16 if focus=="Ailes" else (0.86 if focus=="Axe" else 1.0)
        tempo_shift = 0.018 if tempo=="Rapide" else (-0.010 if tempo=="Patient" else 0.0)
        block_shift = 0.045 if block=="Haut" else (-0.045 if block=="Bas" else 0.0)
        if push:
            deep_gain = preset_gain + (0.040 if press==2 else -0.020 if press==0 else 0.0) + block_shift * 0.55
            shift_mag = deep_gain * mentality_f * (1.0 if i >= 3 else 0.55) + tempo_shift
        else:
            # bloc défensif : pressing haut + bloc haut montent, bloc bas recule
            defend_shift = (press - 1) * 0.030 + (mentality - 1) * 0.012 + block_shift
            shift_mag = defend_shift + tempo_shift * 0.55
        base_x = slot[0] + attack_dir * shift_mag
        sway = ((i % 2) * 0.055) * (1 if push else -1) * width_f * focus_f
        # Milieux/ailiers étirés en largeur, intérieurs resserrés en jeu axial.
        if i in (1,2) or abs(slot[1]-0.5) > 0.18:
            ty_center = 0.5 + (slot[1]-0.5) * width_f * focus_f
        else:
            ty_center = slot[1]
        ent["target"] = [max(0.06, min(0.94, base_x)), max(0.09, min(0.91, ty_center + sway))]

    def _aim_carrier(self, side, advance=False, target_ent=None):
        holder = target_ent if target_ent is not None else self._carrier_entity(side)
        if holder is None:
            self._ball["target"] = (0.5, 0.5)
            return
        attacking_right = self._side_attacks_right(side)
        lead = 0.045 if attacking_right else -0.045
        if advance:
            lead *= 1.5
        self._ball["target"] = (_clamp01(holder["pos"][0] + lead),
                                _clamp01(holder["pos"][1] + 0.02))

    def _nearest_opponent(self, side, ent, ahead_only_dir=None):
        """Adversaire le plus proche (optionnellement devant soi, dans le sens de l'attaque)."""
        try:
            opp_side = "a" if side == "h" else "h"
            ex, ey = float(ent["pos"][0]), float(ent["pos"][1])
            best = None; best_d = 99.0
            for other in (self._teams.get(opp_side) or []):
                if not other.get("shown"):
                    continue
                ox, oy = float(other["pos"][0]), float(other["pos"][1])
                dx = ox - ex
                if ahead_only_dir is not None and dx * ahead_only_dir <= 0.005:
                    continue
                d = dx * dx + (oy - ey) * (oy - ey)
                if d < best_d:
                    best_d = d; best = other
            return best
        except Exception:
            return None

    def _pass_scatter(self, passing, technique, pressure=1.0):
        """Écart latéral possible d'une passe selon passe/technique et pression."""
        try:
            err = max(0.0, (100.0 - float(passing)) * 0.00070 + (100.0 - float(technique)) * 0.00040)
            err *= 0.50 + min(0.90, max(0.0, 0.24 - float(pressure)) * 3.6)
            return max(0.0, min(0.09, err))
        except Exception:
            return 0.02

    def _live_target(self, side, i, ent, now, bx, by, has_poss):
        """Cible dynamique du joueur : bloc tactique + ballon + rôle + consignes
        + mouvement permanent (aucun joueur figé)."""
        base = ent.get("target") or ent["pos"]
        tx, ty = float(base[0]), float(base[1])
        if ent.get("gk"):
            return tx, ty
        attack_dir = 1.0 if self._side_attacks_right(side) else -1.0
        tac = self._tactics.get(side) or {}
        preset = str(tac.get("preset") or tac.get("style") or "equilibre")
        try: mentality = max(0, min(2, int(tac.get("mentality", 0) or 0)))
        except (TypeError, ValueError): mentality = 0
        try:
            _pp = tac.get("pressing", 1)
            press = max(0, min(2, int(_pp if _pp is not None else 1)))
        except (TypeError, ValueError): press = 1
        width = str(tac.get("width", "Normale"))
        focus = str(tac.get("focus", "Axe"))
        tempo = str(tac.get("tempo", "Normal"))
        block = str(tac.get("block", "Médian"))
        phase = self._build_phase
        tempo_f = 1.32 if tempo == "Rapide" else (0.82 if tempo == "Patient" else 1.0)
        ment_f = (0.80, 1.0, 1.22)[mentality]
        width_f = 1.18 if width == "Large" else (0.86 if width == "Étroite" else 1.0)
        focus_wide = (focus == "Ailes")
        focus_axe = (focus == "Axe")
        role = str(ent.get("role") or "")
        slot = ent.get("slot") or base
        side_y = 1.0 if float(slot[1]) >= 0.5 else -1.0
        is_def = role in ("Défenseur", "Gardien") or i == 1
        is_wing = (role == "Ailier") or abs(float(slot[1]) - 0.5) > 0.20
        is_pivot = (role == "Pivot")
        is_univ = (role == "Universel")
        # glissement mesuré du bloc vers le ballon (compacité sans chaos)
        tx += (bx - tx) * (0.055 if has_poss else 0.095) * (1.0 + 0.18 * (press - 1))
        ty += (by - ty) * (0.13 if has_poss else 0.22)
        # largeur / axe / appels selon le rôle
        if is_wing:
            if focus_wide or width == "Large":
                ty += side_y * (0.028 + 0.030 * width_f) * (0.85 + 0.25 * ment_f)
            elif focus_axe:
                ty -= side_y * 0.050
            if has_poss and phase in ("progress", "final_third", "transition"):
                tx += attack_dir * (0.040 + 0.032 * ment_f + (0.028 if tempo == "Rapide" else 0.0))
                if phase == "final_third":
                    ty += side_y * (-0.035 if focus_axe else 0.020) * math.sin(now * 0.85 + i * 1.4 + (0.0 if side == "h" else 1.1))
        elif is_pivot or is_univ:
            if has_poss:
                if phase == "final_third":
                    tx += attack_dir * (0.060 + 0.038 * ment_f)
                    ty += 0.042 * math.sin(now * 0.90 + i * 1.7)
                elif phase in ("progress", "transition"):
                    tx += attack_dir * (0.034 + 0.028 * ment_f)
                elif phase in ("build_low", "build_mid"):
                    tx -= attack_dir * 0.022
                    ty += (by - ty) * 0.15
            else:
                tx -= attack_dir * (0.022 + 0.018 * press)
                ty = ty * 0.66 + by * 0.34
        elif is_def:
            if has_poss:
                if phase in ("build_low", "build_mid"):
                    tx -= attack_dir * 0.028
                    ty += (by - ty) * 0.22
                else:
                    tx += attack_dir * (0.020 + 0.030 * (1.0 if focus_wide and tempo == "Rapide" else 0.0))
                    ty += (by - ty) * 0.16
            else:
                opp = self._nearest_opponent(side, ent)
                if opp is not None:
                    ox, oy = float(opp["pos"][0]), float(opp["pos"][1])
                    _eattrs = ent.get("attrs") or {}
                    defn = max(0.0, min(1.0, float(_eattrs.get("defense", 55.0) or 55.0) / 100.0))
                    posn = max(0.0, min(1.0, float(_eattrs.get("positioning", 55.0) or 55.0) / 100.0))
                    mark_x = ox - attack_dir * (0.036 + 0.016 * (1.0 - defn))
                    mark_y = oy * 0.72 + by * 0.28
                    # le défenseur garde sa ligne : marquage borné autour du slot
                    mark_prog = self._progress_of(side, mark_x)
                    slot_prog = self._progress_of(side, float(slot[0]))
                    mark_prog = max(slot_prog - 0.10, min(slot_prog + 0.14, mark_prog))
                    mark_x = self._x_for_progress(side, mark_prog)
                    w_mark = 0.34 + 0.12 * posn
                    tx = tx * (1.0 - w_mark) + mark_x * w_mark
                    ty = ty * (1.0 - w_mark) + mark_y * w_mark
                if block == "Bas":
                    tx -= attack_dir * 0.026
                elif block == "Haut":
                    tx += attack_dir * 0.034
        # consignes individuelles : infléchissent le placement offensif/défensif
        instr = str(ent.get("instruction") or "")
        if instr == "defend" and not has_poss:
            tx -= attack_dir * 0.018
        elif instr in ("dribble", "tempo", "power") and has_poss:
            tx += attack_dir * (0.022 if instr == "power" else 0.016)
        elif instr == "long_shot" and has_poss and phase == "final_third":
            tx += attack_dir * 0.024
        # mentalité : porter le bloc vers l'avant avec le ballon
        if has_poss:
            tx += attack_dir * ((0.020 if i >= 2 else 0.010) * (mentality - 1))
        if preset == "contre" and has_poss and phase in ("transition", "progress"):
            tx += attack_dir * 0.050
        elif preset == "possession" and has_poss and phase in ("build_low", "build_mid"):
            tx -= attack_dir * 0.018
        # présence mesurée : appels et ajustements LENTS (plus de dandinements
        # haute fréquence qui faisaient « n'importe quoi » aux joueurs)
        phase_id = i * 1.61803 + (0.0 if side == "h" else 2.399)
        energy = max(0.52, min(1.0, float(ent.get("energy", 1.0) or 1.0)))
        work = max(0.15, min(1.0, float(ent.get("work_rate", 55.0) or 55.0) / 100.0))
        amp = (0.009 + 0.006 * work + 0.004 * ment_f) * energy
        sp = 0.55 * tempo_f + 0.06 * i
        tx += amp * math.sin(now * sp + phase_id)
        ty += amp * 0.80 * math.cos(now * sp * 0.90 + phase_id * 1.3)
        return max(0.06, min(0.94, tx)), max(0.10, min(0.90, ty))

    def _carrier_target(self, side, ent, now, bx, by):
        """Conduite de balle : progression vers le but, couloir selon la consigne,
        crochet pour éviter le défenseur, vitesse liée à dribble/vitesse/énergie."""
        attack_dir = 1.0 if self._side_attacks_right(side) else -1.0
        tac = self._tactics.get(side) or {}
        tempo = str(tac.get("tempo", "Normal"))
        focus = str(tac.get("focus", "Axe"))
        attrs = ent.get("attrs") or {}
        dribble = float(attrs.get("dribble", 55.0) or 55.0)
        energy = max(0.52, min(1.0, float(ent.get("energy", 1.0) or 1.0)))
        px, py = float(ent["pos"][0]), float(ent["pos"][1])
        ahead = 0.080 + 0.032 * (dribble / 100.0) + 0.026 * energy
        if tempo == "Rapide":
            ahead *= 1.22
        elif tempo == "Patient":
            ahead *= 0.82
        instr = str(ent.get("instruction") or "")
        if instr == "dribble":
            ahead *= 1.10
        elif instr == "defend":
            ahead *= 0.86
        elif instr == "tempo":
            ahead *= 1.06
        elif instr == "power":
            ahead *= 1.04
        tx = px + attack_dir * ahead
        slot = ent.get("slot") or (0.5, py)
        base_y = float(slot[1])
        if focus == "Ailes":
            ty = py + (1.0 if base_y >= 0.5 else -1.0) * 0.045
        elif focus == "Axe":
            ty = py + (0.5 - py) * 0.30
        else:
            ty = py + (base_y - py) * 0.26
        opp = self._nearest_opponent(side, ent, ahead_only_dir=attack_dir)
        if opp is not None:
            ox, oy = float(opp["pos"][0]), float(opp["pos"][1])
            dx = ox - px
            dy = oy - py
            if 0.0 < dx * attack_dir < 0.17 and abs(dy) < 0.11:
                dodge = -1.0 if dy >= 0.0 else 1.0
                ty += dodge * 0.080 * (0.72 + 0.48 * (dribble / 100.0))
                tx -= attack_dir * 0.018
                if abs(dy) < 0.045 and dribble > 62.0:
                    tx += attack_dir * 0.028
        # ne pas courir dans le but : on freine avant la cage
        if self._progress_of(side, tx) > 0.85:
            tx = self._x_for_progress(side, 0.85)
        tx = max(0.075, min(0.925, tx))
        ty = max(0.10, min(0.90, ty))
        tx += 0.008 * math.sin(now * 1.9 + (0.0 if side == "h" else 1.3))
        ty += 0.010 * math.cos(now * 1.6 + (0.6 if side == "h" else 0.4))
        return max(0.075, min(0.925, tx)), max(0.10, min(0.90, ty))

    def _visual_circulate(self, side, now):
        """Circulation de balle purement visuelle, pilotée par la tactique,
        les attributs et la pression : passes dosées, démarquage, courses."""
        try:
            team=[e for e in (self._teams.get(side) or []) if e.get("shown") and not e.get("gk")]
            if len(team) < 2:
                return
            carrier = self._carrier_entity(side)
            cands = [e for e in team if e is not carrier]
            if not cands:
                return
            attack_dir = 1.0 if self._side_attacks_right(side) else -1.0
            phase = self._build_phase
            tac = self._tactics.get(side) or {}
            style = str(tac.get("preset") or tac.get("style") or "equilibre")
            tempo = str(tac.get("tempo") or "Normal")
            focus = str(tac.get("focus") or "Axe")
            width = str(tac.get("width") or "Normale")
            c_attrs = (carrier or {}).get("attrs") or {}
            passing = float(c_attrs.get("passing", 55.0) or 55.0)
            technique = float(c_attrs.get("technique", 55.0) or 55.0)
            cx, cy = (carrier or {"pos": [self._ball["pos"][0], self._ball["pos"][1]]})["pos"]
            bx, by = self._ball["pos"]
            opp_side = "a" if side == "h" else "h"
            pressure = 9.9
            for o in (self._teams.get(opp_side) or []):
                if not o.get("shown"):
                    continue
                pressure = min(pressure, math.hypot(o["pos"][0]-bx, o["pos"][1]-by))
            def score_candidate(e):
                a = e.get("attrs") or {}
                forward = (e["pos"][0] - cx) * attack_dir
                dist = math.hypot(e["pos"][0] - cx, e["pos"][1] - cy)
                val = 20.0 + float(a.get("passing", 50)) * 0.16 + float(a.get("positioning", 50)) * 0.20 + float(a.get("technique", 50)) * 0.14
                val += float(a.get("speed", 50)) * 0.08
                opp_d = 1.0
                for o in (self._teams.get(opp_side) or []):
                    if not o.get("shown"):
                        continue
                    opp_d = min(opp_d, math.hypot(o["pos"][0]-e["pos"][0], o["pos"][1]-e["pos"][1]))
                val += min(0.25, opp_d) * 46.0
                e_prog = self._progress_of(side, float(e["pos"][0]))
                ball_prog = self._progress_of(side, float(bx))
                zone_forward = e_prog - ball_prog
                # CYCLES DE JEU : construction -> progression -> dernier tiers
                # -> remise en retrait quand le ballon colle la ligne de but.
                if ball_prog < 0.35:
                    if 0.0 <= zone_forward <= 0.32:
                        val += 36.0 - abs(zone_forward - 0.14) * 60.0
                        if str(e.get("role")) == "Défenseur":
                            val -= 12.0
                    elif zone_forward > 0.40:
                        val -= 18.0
                    else:
                        val += max(-0.20, zone_forward) * 22.0
                elif ball_prog < 0.70:
                    if -0.06 <= zone_forward <= 0.32:
                        val += 30.0 - abs(zone_forward - 0.12) * 50.0
                    elif zone_forward > 0.45:
                        val -= 14.0
                    else:
                        val += zone_forward * 18.0
                elif ball_prog <= 0.84:
                    if -0.12 <= zone_forward <= 0.16:
                        val += 26.0 - abs(zone_forward - 0.03) * 40.0
                    elif zone_forward > 0.20:
                        val -= 20.0
                    else:
                        val += max(-0.25, zone_forward) * 16.0
                else:
                    if zone_forward < -0.04:
                        val += 55.0 + min(0.35, -zone_forward) * 40.0
                    elif abs(zone_forward) <= 0.04:
                        val += 14.0
                    else:
                        val -= 45.0 + zone_forward * 60.0
                if phase == "transition":
                    val += max(0.0, zone_forward) * 30.0
                elif phase == "final_third" and ball_prog <= 0.84:
                    val += float(a.get("finishing", 50)) * 0.10
                if style == "possession":
                    val += 10.0 - abs(dist - 0.18) * 18.0 + float(a.get("technique", 50)) * 0.08
                elif style == "pressing":
                    val += max(0.0, zone_forward) * 22.0 + float(a.get("speed", 50)) * 0.10
                elif style == "contre":
                    val += max(0.0, zone_forward) * 34.0 + float(a.get("speed", 50)) * 0.12
                if focus == "Ailes":
                    val += abs(e["pos"][1] - 0.5) * 18.0
                elif focus == "Axe":
                    val -= abs(e["pos"][1] - 0.5) * 14.0
                if width == "Large":
                    val += abs(e["pos"][1] - 0.5) * 7.0
                last = getattr(self, "_last_pass", None)
                if last and last.get("to") is e:
                    val *= 0.72
                reset_pass = (ball_prog > 0.84 and zone_forward < -0.04)
                if not reset_pass:
                    if dist > 0.40:
                        val *= max(0.42, 1.0 - (dist - 0.40) * 1.4)
                    elif dist > 0.28:
                        val *= max(0.66, 1.0 - (dist - 0.28) * 2.0)
                if dist < 0.05:
                    val *= 0.55
                val -= max(0.0, abs(float(e["pos"][1]) - 0.5) - 0.32) * 22.0
                bias = getattr(self, "_pass_bias_target", None)
                if bias and bias[0] == side and bias[1] is e and time.monotonic() < bias[2]:
                    val *= 1.55
                return max(1.0, val)
            weights = [score_candidate(e) for e in cands]
            receiver = self._visual_rng.choices(cands, weights=weights, k=1)[0]
            self._last_pass = {"from": carrier, "to": receiver}
            tempo_f = 1.18 if tempo == "Rapide" else (0.88 if tempo == "Patient" else 1.0)
            lead_len = (0.050 + 0.032 * (1.0 if phase in ("progress", "final_third", "transition") else 0.35)) * tempo_f
            _bp = self._progress_of(side, float(bx))
            _zf = self._progress_of(side, float(receiver["pos"][0])) - _bp
            if _bp > 0.84 and _zf < -0.04:
                lead_len *= 0.45  # passe de remise : on sert le partenaire à ses pieds
            lead = lead_len * attack_dir
            rvx = float(receiver.get("vx", 0.0) or 0.0)
            rvy = float(receiver.get("vy", 0.0) or 0.0)
            tx = _clamp01(receiver["pos"][0] + lead + rvx * 0.16)
            ty = _clamp01(receiver["pos"][1] + 0.02 + rvy * 0.16)
            r_attrs = receiver.get("attrs") or {}
            err = self._pass_scatter(passing, technique, pressure)
            if err > 0.002:
                dxp, dyp = tx - bx, ty - by
                dl = math.hypot(dxp, dyp) or 1.0
                side_off = self._visual_rng.uniform(-1.0, 1.0) * err
                tx = _clamp01(tx - dyp / dl * side_off)
                ty = _clamp01(ty + dxp / dl * side_off)
            target = [max(0.07, min(0.93, tx)), max(0.10, min(0.90, ty))]
            dist_ball = math.hypot(target[0] - bx, target[1] - by)
            flight = max(0.18, min(1.40, dist_ball / max(0.34, 0.46 + passing * 0.0022)))
            self._follow_ent = receiver; self._follow_side = side
            self._follow_until = now + flight + 0.22 * max(0.35, min(1.2, self._pace_k))
            self._carrier_hold[side] = receiver
            self._action_actor = (side, receiver)
            self._action_until = now + max(0.35, flight)
            self._action_kind = "pass"
            self._ball_lock_until = 0.0
            self._pass_landing = [target[0], target[1]]
            long_pass = dist_ball > 0.22
            self._ball["zt"] = (0.10 + 0.08 * min(1.0, dist_ball / 0.40)) if long_pass else 0.045
            self._ball["target"] = target
            spd = max(BALL_DRIBBLE_SPEED * 1.15, min(BALL_KICK_SPEED * 0.92,
                      dist_ball / max(0.16, flight)))
            spd *= 0.92 + passing * 0.0012
            spd *= 1.12 if tempo == "Rapide" else (0.90 if tempo == "Patient" else 1.0)
            self._kick_ball(target, spd)
            try:
                _spd_now = max(0.25, float(spd))
                self._pass_fx = {"side": side,
                                 "from": (float(cx), float(cy)),
                                 "to": (float(target[0]), float(target[1])),
                                 "started": now,
                                 "until": now + max(0.38, min(1.15, flight + 0.22))}
                self._receive_fx = {"side": side, "ent": receiver,
                                    "at": now + max(0.10, min(1.05, flight * 0.95)),
                                    "until": now + max(0.10, min(1.05, flight * 0.95)) + 0.55,
                                    "fired": False}
            except Exception:
                pass
            delay_scale = max(0.34, min(1.25, self._pace_k))
            if tempo == "Rapide" or style in ("pressing", "contre"):
                base_delay = (1.15, 2.10)
            elif tempo == "Patient" or style == "possession":
                base_delay = (1.55, 2.75)
            else:
                base_delay = (1.35, 2.40)
            if pressure < 0.10:
                base_delay = (base_delay[0] * 0.72, base_delay[1] * 0.72)
            delay = self._visual_rng.uniform(*base_delay) * delay_scale
            self._visual_next = now + flight * 0.35 + delay
        except Exception:
            pass

    def _kick_ball(self, target, speed):
        """Impulsion : le ballon part vraiment vers sa cible (passe, tir, but)."""
        try:
            bx, by = self._ball["pos"]
            dx = float(target[0]) - bx
            dy = float(target[1]) - by
            dist = math.hypot(dx, dy)
            if dist < 1e-6:
                return
            self._ball["vx"] = dx / dist * float(speed)
            self._ball["vy"] = dy / dist * float(speed)
        except Exception:
            pass

    # ------------------------------------------------------------------ rendu
    def reset_all(self):
        self.reset_teams(*self._names, self._colors["h"].name(), self._colors["a"].name())

    def set_force_animate(self, enabled):
        """Laisse la simulation tourner même si la vue 2D est masquée (vue 3D)."""
        self._force_animate = bool(enabled) and not getattr(self, "_frozen", False)
        if self._force_animate:
            self._has_been_visible = True
            if not self._timer.isActive():
                self._timer.start()
        elif (not self.isVisible() or getattr(self, "_frozen", False)) and getattr(self, "_has_been_visible", False):
            self._timer.stop()

    def showEvent(self, event):
        self._has_been_visible = True
        super().showEvent(event)

    def hideEvent(self, event):
        try:
            if not getattr(self, "_force_animate", False) or getattr(self, "_frozen", False):
                self._timer.stop()
        except Exception:
            pass
        super().hideEvent(event)

    # ------------------------------------------- interpolation (rendu 3D fluide)
    def reset_interpolation(self):
        """Oublie l'instantané précédent (nouvelle rencontre / nouvelle photo)."""
        self._rx_prev_pos = {}
        self._rx_prev_ball = None
        self._rx_t0 = 0.0
        self._rx_t1 = 0.0

    # ------------------------------------------- replays / temps forts (lecture seule)
    def _record_replay_frame(self, now):
        """Ajoute l'image visuelle courante au tampon de replay (borné)."""
        try:
            bp = self._ball.get("pos") or (0.5, 0.5)
            bz = float(self._ball.get("z", 0.0) or 0.0)
            poses = []
            for side in ("h", "a"):
                for ent in (self._teams.get(side) or []):
                    p = ent.get("pos") or (0.5, 0.5)
                    poses.append((float(p[0]), float(p[1]), bool(ent.get("shown", True))))
            frame = (float(now), float(bp[0]), float(bp[1]), bz, tuple(poses))
            hist = self._replay_history
            if hist and abs(float(now) - hist[-1][0]) < 0.004:
                hist[-1] = frame
            else:
                hist.append(frame)
            while len(hist) > 1 and float(now) - hist[0][0] > REPLAY_MAX_SECONDS * 1.12:
                hist.popleft()
        except Exception:
            pass

    def coach_score(self):
        """Score orienté coach : (buts du club du joueur, buts de l'adversaire).

        `_score` reste le score moteur brut (h = domicile réel) ; à l'extérieur
        les buts sont donc inversés pour être affichés avec les noms/couleurs
        des slots coach (h = club du joueur)."""
        try:
            raw = getattr(self, "_score", (0, 0)) or (0, 0)
            hg, ag = int(raw[0]), int(raw[1])
        except Exception:
            hg, ag = 0, 0
        return (hg, ag) if bool(getattr(self, "_is_home", True)) else (ag, hg)

    def replay_history_size(self):
        return len(getattr(self, "_replay_history", ()) or ())

    def clear_replay_history(self):
        try:
            self._replay_history.clear()
            self._last_replay_clip = None
        except Exception:
            pass

    def capture_replay(self, kind="highlight", detail="", window=REPLAY_MAX_SECONDS):
        """Fige un court extrait du tampon visuel pour un replay en ralenti.

        Retourne un dictionnaire autonome (aucune référence aux entités) ou
        None si l'historique est encore vide. Lecture seule stricte."""
        try:
            hist = list(self._replay_history)
            if len(hist) < 2:
                return None
            end = float(hist[-1][0])
            start = end - max(0.35, float(window or REPLAY_MAX_SECONDS))
            frames = [f for f in hist if f[0] >= start]
            if len(frames) < 2:
                frames = hist[-2:]
            base = float(frames[0][0])
            norm = tuple((float(f[0] - base), f[1], f[2], f[3], f[4]) for f in frames)
            span = max(0.25, float(norm[-1][0]))
            key = str(kind or "highlight")
            clip = {
                "id": int(getattr(self, "_replay_seq", 0) or 0) + 1,
                "kind": key,
                "label": REPLAY_LABELS.get(key, REPLAY_LABELS["highlight"]),
                "detail": str(detail or "").strip(),
                "frames": norm,
                "span": span,
                "speed": REPLAY_SPEED,
                "colors": (self._colors["h"].name(), self._colors["a"].name()),
                "names": tuple(self._names),
            }
            self._replay_seq = clip["id"]
            self._last_replay_clip = clip
            return clip
        except Exception:
            return None

    def last_replay_clip(self):
        return getattr(self, "_last_replay_clip", None)

    def flash_tactic_feedback(self, side, label="Consigne"):
        """Halo bref sur une équipe pour matérialiser une consigne sur le terrain."""
        try:
            if side not in ("h", "a"):
                side = "h"
            self._team_pulse = (side, str(label or ""), time.monotonic() + 1.25)
            self.update()
        except Exception:
            pass

    def _capture_rx_prev(self, now, dt):
        """Mémorise les positions avant le pas de simulation (lecture seule)."""
        prev = {}
        try:
            for side in ("h", "a"):
                for ent in self._teams.get(side) or []:
                    p = ent.get("pos") or (0.5, 0.5)
                    prev[id(ent)] = (float(p[0]), float(p[1]))
        except Exception:
            pass
        try:
            bp = self._ball.get("pos") or (0.5, 0.5)
            self._rx_prev_ball = (float(bp[0]), float(bp[1]),
                                  float(self._ball.get("z", 0.0) or 0.0))
        except Exception:
            self._rx_prev_ball = None
        # Chaîne continue : le dernier état connu devient le "précédent" du pas.
        self._rx_t0 = self._rx_t1 if self._rx_t1 > 0.0 else (now - dt)
        self._rx_prev_pos = prev

    def sample_entity(self, ent, now=None):
        """Position/vitesse d'un joueur à l'instant de rendu `now`.

        Interpole entre l'état précédent et l'état courant du modèle, puis
        extrapole brièvement à la vitesse courante : le rendu 3D reste soyeux
        même si l'horloge du modèle et celle de la vue ne tombent pas en phase.
        Lecture seule : ne modifie jamais l'entité ni l'état du match."""
        try:
            p = ent.get("pos") or (0.5, 0.5)
            ux, uy = float(p[0]), float(p[1])
            vx = float(ent.get("vx", 0.0) or 0.0)
            vy = float(ent.get("vy", 0.0) or 0.0)
        except Exception:
            return (0.5, 0.5, 0.0, 0.0)
        if now is None:
            return (ux, uy, vx, vy)
        t1 = getattr(self, "_rx_t1", 0.0)
        t0 = getattr(self, "_rx_t0", 0.0)
        prev = (getattr(self, "_rx_prev_pos", None) or {}).get(id(ent))
        if prev is None or t1 <= 0.0 or t0 <= 0.0:
            return (ux, uy, vx, vy)
        span = t1 - t0
        if span <= 0.0 or span > 0.12:
            return (ux, uy, vx, vy)
        dx = ux - prev[0]
        dy = uy - prev[1]
        if abs(dx) > 0.30 or abs(dy) > 0.30:   # téléportation : pas de glissement
            return (ux, uy, vx, vy)
        if now <= t1:
            a = max(0.0, min(1.0, (now - t0) / span))
            return (prev[0] + dx * a, prev[1] + dy * a, vx, vy)
        ext = min(0.030, now - t1)
        return (max(0.0, min(1.0, ux + vx * ext)),
                max(0.0, min(1.0, uy + vy * ext)), vx, vy)

    def sample_ball(self, now=None):
        """Position/hauteur du ballon à l'instant de rendu (lecture seule)."""
        try:
            p = self._ball.get("pos") or (0.5, 0.5)
            ux, uy = float(p[0]), float(p[1])
            z = float(self._ball.get("z", 0.0) or 0.0)
            vx = float(self._ball.get("vx", 0.0) or 0.0)
            vy = float(self._ball.get("vy", 0.0) or 0.0)
        except Exception:
            return (0.5, 0.5, 0.0, 0.0, 0.0)
        if now is None:
            return (ux, uy, z, vx, vy)
        t1 = getattr(self, "_rx_t1", 0.0)
        t0 = getattr(self, "_rx_t0", 0.0)
        prev = getattr(self, "_rx_prev_ball", None)
        if prev is None or t1 <= 0.0 or t0 <= 0.0:
            return (ux, uy, z, vx, vy)
        span = t1 - t0
        if span <= 0.0 or span > 0.12:
            return (ux, uy, z, vx, vy)
        dx = ux - prev[0]
        dy = uy - prev[1]
        if abs(dx) > 0.45 or abs(dy) > 0.45:   # ballon remis au centre : snap
            return (ux, uy, z, vx, vy)
        if now <= t1:
            a = max(0.0, min(1.0, (now - t0) / span))
            return (prev[0] + dx * a, prev[1] + dy * a, z, vx, vy)
        ext = min(0.030, now - t1)
        return (max(-0.02, min(1.02, ux + vx * ext)),
                max(0.012, min(0.988, uy + vy * ext)), z, vx, vy)

    def _wake(self):
        if getattr(self, "_frozen", False):
            self.update()
            return
        if not self.isVisible() and not getattr(self, "_force_animate", False):
            self.update()
            return
        if not self._timer.isActive():
            self._timer.start()
        if self.isVisible():
            self.repaint_soon()

    def repaint_soon(self):
        self.update()

    def _step(self):
        """Boucle d'animation (~60 fps) : mouvement continu et fluide.

        Chaque joueur combine : sa cible tactique lente (note_state/aim_slot),
        un balancement naturel perpetuel, l'attirance vers le ballon, le
        pressing du defenseur le plus proche, le repli defensif et les courses
        de soutien. Les vitesses sont plafonnees et les changements de direction
        lisses pour des courses naturelles. Le gardien plonge sur les tirs, le
        recuperateur sprinte sur le ballon, et apres un but toute l'equipe
        adverse revient au rond central pour la remise en jeu."""
        if getattr(self, "_frozen", False) or (
                not self.isVisible() and getattr(self, "_has_been_visible", False)
                and not getattr(self, "_force_animate", False)):
            self._timer.stop()
            return
        now = time.monotonic()
        if self._last_step_mono <= 0:
            dt = FPS_MS / 1000.0
        else:
            dt = now - self._last_step_mono
        dt = max(1.0 / 120.0, min(MAX_FRAME_DT, dt))
        self._last_step_mono = now
        speed_scale = max(0.85, min(1.65, 1.0 / max(0.35, self._pace_k)))
        try:
            self._capture_rx_prev(now, dt)
        except Exception:
            pass
        # --- fin de celebration de but : remise en jeu au rond central
        if getattr(self, "_pass_landing", None) is not None and not (
                self._follow_ent is not None and now < self._follow_until):
            self._pass_landing = None
        if getattr(self, "_goal_return_at", 0.0) and now >= self._goal_return_at:
            self._finish_goal_restart()
        # --- arret du gardien : le ballon est repousse apres une courte pause
        if (self._save_play and not self._save_play.get("deflected")
                and now >= self._save_play.get("deflect_at", 0.0)):
            self._deflect_save(now)
        kickoff_hold = bool(self._kickoff_side and now < self._kickoff_hold_until)
        if self._kickoff_side and not kickoff_hold:
            self._kickoff_side = None
            self._kickoff_targets = None
            self._kickoff_hold_until = 0.0
            self._restart_badge_until = 0.0
        ball = self._ball
        # --- ballon : conduite sur le porteur, ou trajectoire verrouillee (tir/but/passe)
        locked = (now < self._ball_lock_until) or kickoff_hold
        self._build_phase_side = self._possession
        self._build_phase = "kickoff" if kickoff_hold else self._read_build_phase(self._possession)
        if (self._phase == "live" and not locked and not kickoff_hold
                and self._possession in ("h", "a")
                and now >= self._visual_next and now >= self._follow_until):
            self._visual_circulate(self._possession, now)
        if kickoff_hold:
            ball["target"] = [0.5, 0.5]
            ball["vx"] = 0.0; ball["vy"] = 0.0
            ball["z"] = 0.0; ball["zt"] = 0.0
            self._ball_trail = []
        elif self._follow_ent is not None and now < self._follow_until:
            try:
                if self._follow_ent.get("shown"):
                    follow_side = self._follow_side or self._possession
                    attacking = self._side_attacks_right(follow_side)
                    ent = self._follow_ent
                    landing = getattr(self, "_pass_landing", None)
                    if landing is not None:
                        ball["target"] = [max(0.06, min(0.94, float(landing[0]))),
                                          max(0.10, min(0.90, float(landing[1])))]
                    else:
                        bx0, by0 = ball["pos"]
                        d_ball = math.hypot(ent["pos"][0] - bx0, ent["pos"][1] - by0)
                        lead_t = max(0.04, min(0.32, d_ball / max(0.6, BALL_KICK_SPEED)))
                        fvx = float(ent.get("vx", 0.0) or 0.0)
                        fvy = float(ent.get("vy", 0.0) or 0.0)
                        ball["target"] = [
                            max(0.06, min(0.94, ent["pos"][0] + fvx * lead_t * 0.75 + (0.045 if attacking else -0.045))),
                            max(0.10, min(0.90, ent["pos"][1] + fvy * lead_t * 0.75 + 0.025))]
            except Exception:
                self._follow_ent = None
        elif not locked and self._possession in ("h", "a"):
            holder = self._carrier_entity(self._possession)
            if holder:
                attacking = self._side_attacks_right(self._possession)
                hvx = float(holder.get("vx", 0.0) or 0.0)
                hvy = float(holder.get("vy", 0.0) or 0.0)
                rhythm = 0.014 * math.sin(now * 8.5 + (0.0 if self._possession == "h" else 1.7))
                attrs_h = holder.get("attrs") or {}
                drib_h = float(attrs_h.get("dribble", 55.0) or 55.0)
                tech_h = float(attrs_h.get("technique", 55.0) or 55.0)
                lead_base = 0.038 + 0.014 * (drib_h / 100.0)
                base_lead = lead_base if attacking else -lead_base
                rhythm_amp = 0.010 + 0.007 * (tech_h / 100.0)
                rhythm = rhythm_amp * math.sin(now * (7.5 + 2.0 * drib_h / 100.0) + (0.0 if self._possession == "h" else 1.7))
                ball["target"] = [
                    max(0.06, min(0.94, holder["pos"][0] + base_lead + (rhythm if attacking else -rhythm) + hvx * 0.13)),
                    max(0.09, min(0.91, holder["pos"][1] + 0.026 + hvy * 0.13 + 0.010 * math.cos(now * 7.0)))]
        bx, by = ball["pos"]
        # Hauteur du ballon : les frappes et les passes s'élèvent légèrement,
        # puis retombent dès que l'action est terminée.
        try:
            if not locked and now >= self._follow_until and float(ball.get("zt", 0.0) or 0.0) > 0.0:
                ball["zt"] = 0.0
            _z = float(ball.get("z", 0.0) or 0.0)
            _zt = float(ball.get("zt", 0.0) or 0.0)
            _z += (_zt - _z) * min(1.0, 10.0 * dt)
            ball["z"] = _z if abs(_z) > 0.002 else 0.0
        except Exception:
            ball["z"] = 0.0
        all_settled = True
        dx = ball["target"][0] - bx
        dy = ball["target"][1] - by
        dist = math.hypot(dx, dy)
        bvx = float(ball.get("vx", 0.0) or 0.0)
        bvy = float(ball.get("vy", 0.0) or 0.0)
        if dist > 0.001 and not kickoff_hold:
            # une passe en vol (receveur suivi) garde sa vitesse de passe :
            # sinon le ballon retombait ? la vitesse de conduite et n'arrivait jamais
            pass_flight = bool(self._follow_ent is not None and now < self._follow_until)
            max_speed = (BALL_KICK_SPEED if (locked or pass_flight) else BALL_DRIBBLE_SPEED) * speed_scale
            want = min(max_speed, dist * 8.0)
            tvx, tvy = dx / dist * want, dy / dist * want
        else:
            tvx = tvy = 0.0
        baccel = 1.0 - math.exp(-BALL_ACCEL_RATE * dt)
        bvx += (tvx - bvx) * baccel
        bvy += (tvy - bvy) * baccel
        if abs(bvx) < 1e-5:
            bvx = 0.0
        if abs(bvy) < 1e-5:
            bvy = 0.0
        if (bvx or bvy) and not kickoff_hold:
            bx = bx + bvx * dt
            by = max(0.012, min(0.988, by + bvy * dt))
            goal_live = bool(self._goal_flash and self._goal_flash[1] > now)
            if goal_live:
                bx = max(-0.02, min(1.02, bx))
            else:
                bx = max(0.006, min(0.994, bx))
            ball["pos"] = [bx, by]
            ball["vx"], ball["vy"] = bvx, bvy
            all_settled = False
            if math.hypot(bvx, bvy) > 0.30:
                self._ball_trail.append((bx, by, now))
                self._ball_trail = [t for t in self._ball_trail if now - t[2] < 0.55][-14:]
        elif kickoff_hold:
            try:
                bx += (0.5 - bx) * min(1.0, 12.0 * dt)
                by += (0.5 - by) * min(1.0, 12.0 * dt)
                ball["pos"] = [bx, by]
                ball["vx"], ball["vy"] = 0.0, 0.0
            except Exception:
                pass
        if dist > 0.002 and not kickoff_hold:
            all_settled = False
        # --- pressing : le defenseur adverse le plus proche du ballon presse
        presser_side = "a" if self._possession == "h" else ("h" if self._possession == "a" else None)
        pressers = []
        if presser_side and not locked and not kickoff_hold:
            _side_tac = (self._tactics.get(presser_side) or {}) if getattr(self,"_tactics",None) else {}
            try:
                _pr = _side_tac.get("pressing", 1)
                _press = int(_pr if _pr is not None else 1)
            except (TypeError, ValueError): _press = 1
            _press = max(0, min(2, _press))
            _pdir = 1.0 if self._side_attacks_right(presser_side) else -1.0
            _bprog = bx if _pdir > 0 else 1.0 - bx
            own_deep = max(0.0, 0.5 - _bprog)
            if _press >= 2:
                n_press = 2
            elif _press == 1:
                n_press = 1
            else:
                n_press = 2 if own_deep > 0.10 else 0
            if n_press:
                _cand=[]
                for i, ent in enumerate(self._teams[presser_side]):
                    if not ent.get("shown") or ent.get("gk") or i == self._sent_off_slot.get(presser_side):
                        continue
                    d = math.hypot(ent["pos"][0] - bx, ent["pos"][1] - by)
                    wr = float(ent.get("work_rate", 50.0) or 50.0) / 100.0
                    _cand.append((d - 0.014 * wr, ent))
                _cand.sort(key=lambda t: t[0])
                pressers = [ent for _, ent in _cand[:n_press]]
        celebrating = self._celebrate and self._celebrate["until"] > now
        duel_ent = None
        duel_opp = None
        if self._duel and now < self._duel.get("until", 0.0):
            duel_ent = self._duel.get("ent")
            duel_opp = self._duel.get("opp")
        # Contrôle du receveur : marque le moment où le ballon arrive dans ses pieds.
        try:
            _rf = getattr(self, "_receive_fx", None)
            if (_rf and not _rf.get("fired") and _rf.get("ent") is not None
                    and now >= float(_rf.get("at", 0.0))):
                _rf["fired"] = True
                _rf["ent"]["control_at"] = now
        except Exception:
            pass
        dive_info = self._dive
        carriers = {}
        for _s in ("h", "a"):
            if self._possession == _s and not locked and not kickoff_hold and duel_ent is None:
                carriers[_s] = self._carrier_entity(_s)
            else:
                carriers[_s] = None
        for side in ("h", "a"):
            is_celebrating = bool(celebrating and self._celebrate["side"] == side)
            has_poss = (self._possession == side) and not locked and not kickoff_hold
            burst = bool(self._burst and self._burst[0] == side and self._burst[1] > now)
            attack_dir = 1.0 if self._side_attacks_right(side) else -1.0
            ball_progress = bx if attack_dir > 0 else 1.0 - bx
            _side_tac = (self._tactics.get(side) or {}) if getattr(self,"_tactics",None) else {}
            try: _m=int(_side_tac.get("mentality",0) or 0)
            except (TypeError,ValueError): _m=0
            try:
                _pt=_side_tac.get("pressing",1)
                _p=int(_pt if _pt is not None else 1)
            except (TypeError,ValueError): _p=1
            tempo_side = str(_side_tac.get("tempo") or "Normal")
            campaign = _side_tac.get("preset") or _side_tac.get("style") or "equilibre"
            formation_side = str(_side_tac.get("formation") or "")
            flying_gk = (campaign == "powerplay" or formation_side.lower().startswith("gardien")) and has_poss and ball_progress > 0.56
            for i, ent in enumerate(self._teams[side]):
                if not ent.get("shown"):
                    continue
                base = ent.get("target") or ent["pos"]
                is_diving = bool(ent.get("gk") and dive_info and dive_info.get("ent") is ent
                                 and now < dive_info.get("until", 0.0))
                is_duel = bool(duel_ent is not None and duel_ent is ent)
                is_duel_opp = bool(duel_opp is not None and duel_opp is ent)
                if kickoff_hold:
                    gx, gy = base[0], base[1]
                elif is_duel:
                    gx = max(0.03, min(0.97, bx + attack_dir * 0.02))
                    gy = max(0.03, min(0.97, by + 0.01))
                elif is_duel_opp:
                    # Le défenseur vient contester le ballon dans le duel de récupération.
                    gx = max(0.03, min(0.97, bx - attack_dir * 0.015))
                    gy = max(0.03, min(0.97, by + 0.008))
                elif is_celebrating:
                    gx, gy = base[0], base[1]
                elif ent in pressers:
                    pdir = 1.0 if self._side_attacks_right(side) else -1.0
                    slot_y = float((ent.get("slot") or (0.0, by))[1])
                    side_off = 0.030 if slot_y >= by else -0.030
                    gx = max(0.03, min(0.97, bx - pdir * 0.03))
                    gy = max(0.03, min(0.97, by + side_off))
                elif (self._follow_ent is ent and now < self._follow_until
                      and self._follow_side == side and not ent.get("gk")):
                    gx, gy = self._follow_run_target(side, ent, now)
                else:
                    gx, gy = self._live_target(side, i, ent, now, bx, by, has_poss)
                    if has_poss and carriers.get(side) is ent and not ent.get("gk"):
                        gx, gy = self._carrier_target(side, ent, now, bx, by)
                # GARDIEN : il vit dans sa cage, glisse avec le ballon et plonge
                # sur sa ligne lors d'un arret.
                if ent.get("gk") and not kickoff_hold:
                    attacks_right_gk = self._side_attacks_right(side)
                    own_goal_x = 0.055 if attacks_right_gk else 0.945
                    forward_dir = 1.0 if own_goal_x < 0.5 else -1.0
                    _gattrs = ent.get("attrs") or {}
                    g_pos = max(0.0, min(1.0, float(_gattrs.get("positioning", 55.0) or 55.0) / 100.0))
                    g_def = max(0.0, min(1.0, float(_gattrs.get("defense", 55.0) or 55.0) / 100.0))
                    if is_diving:
                        save_line_y = _clamp01(float((dive_info or {}).get("y", 0.5)))
                        gx = _clamp01(own_goal_x + forward_dir * 0.012)
                        gy = save_line_y
                    elif flying_gk:
                        gx = _clamp01((0.44 if forward_dir > 0 else 0.56) + 0.030 * math.sin(now * 0.9 + (0.0 if side == "h" else 1.1)))
                        gy = _clamp01(0.5 + (by - 0.5) * 0.55 + 0.030 * math.cos(now * 1.2 + i))
                    else:
                        depth_out = min(0.14, max(0.0, ball_progress - 0.25) * (0.08 + 0.06 * g_pos))
                        gx = _clamp01(own_goal_x + forward_dir * (0.030 + depth_out) + 0.008 * math.sin(now * 1.5 + (0.3 if side == "h" else 0.9)))
                        gy = _clamp01(0.5 + (by - 0.5) * ((0.44 + 0.14 * g_pos) if has_poss else (0.54 + 0.14 * g_def)) + 0.012 * math.sin(now * 1.7 + (0.0 if side == "h" else 1.4)))
                # ACTEUR DE L'ACTION : le passeur/tireur/fautif cité par le
                # texte converge réellement vers le ballon (jamais le gardien,
                # qui reste sur sa ligne et plonge selon la trajectoire).
                if (not ent.get("gk") and self._action_actor and now < self._action_until
                        and self._action_actor[0] == side and self._action_actor[1] is ent
                        and not kickoff_hold):
                    _adx = bx - gx; _ady = by - gy
                    _adist = math.hypot(_adx, _ady)
                    _ablend = 0.34 if _adist <= 0.20 else 0.08
                    gx = max(0.03, min(0.97, gx + _adx * _ablend))
                    gy = max(0.03, min(0.97, gy + _ady * _ablend))
                pos = ent["pos"]
                # ÉCARTEMENT : deux pions ne se superposent pas.
                if not kickoff_hold:
                    try:
                        for _os in ("h", "a"):
                            for _other in self._teams[_os]:
                                if _other is ent or not _other.get("shown"):
                                    continue
                                _dx = pos[0] - _other["pos"][0]
                                _dy = pos[1] - _other["pos"][1]
                                _d = math.hypot(_dx, _dy)
                                if 0.001 < _d < 0.042:
                                    push = (0.042 - _d) / 0.042 * 0.030
                                    gx = _clamp01(gx + _dx / _d * push)
                                    gy = _clamp01(gy + _dy / _d * push)
                    except Exception:
                        pass
                ddx = gx - pos[0]; ddy = gy - pos[1]
                dist_run = math.hypot(ddx, ddy)
                vx = float(ent.get("vx", 0.0) or 0.0)
                vy = float(ent.get("vy", 0.0) or 0.0)
                mstep = PLAYER_SPEED * speed_scale * float(ent.get("speed_factor",1.0) or 1.0)
                sprint = 1.0
                if kickoff_hold and dist_run > 0.04:
                    sprint *= 1.9
                if burst and (ent in pressers or (has_poss and i >= 3)):
                    _tac = self._tactics.get(side) or {}
                    sprint *= (1.42 if _tac.get("preset") == "contre" else 1.32)
                if is_duel:
                    sprint *= 1.34
                elif is_duel_opp:
                    sprint *= 1.22
                if is_diving:
                    sprint *= 1.85
                elif ent in pressers and not is_diving:
                    sprint *= 1.10 + 0.16 * (float(ent.get("work_rate", 50.0) or 50.0) / 100.0)
                if has_poss and carriers.get(side) is ent and not ent.get("gk"):
                    _a = ent.get("attrs") or {}
                    _drib = float(_a.get("dribble", 55.0) or 55.0) / 100.0
                    _spd = float(_a.get("speed", 55.0) or 55.0) / 100.0
                    sprint *= 0.94 + 0.26 * _spd * (0.70 + 0.30 * _drib)
                    if tempo_side == "Rapide": sprint *= 1.12
                    elif tempo_side == "Patient": sprint *= 0.88
                    _instr = str(ent.get("instruction") or "")
                    if _instr in ("power", "tempo", "dribble"):
                        sprint *= 1.04
                    elif _instr == "defend":
                        sprint *= 0.97
                if (self._action_actor and now < self._action_until
                        and self._action_actor[0] == side and self._action_actor[1] is ent):
                    sprint *= 1.16
                if ent.get("gk") and flying_gk:
                    sprint *= 1.15
                mstep *= sprint
                if dist_run > 0.0015:
                    want = min(mstep, dist_run * 6.0)
                    tvx, tvy = ddx / dist_run * want, ddy / dist_run * want
                else:
                    tvx = tvy = 0.0
                accel_rate = PLAYER_ACCEL_RATE * float(ent.get("accel_factor",1.0) or 1.0)
                if is_duel or is_duel_opp or is_diving:
                    accel_rate *= 1.45
                paccel = 1.0 - math.exp(-accel_rate * dt)
                vx += (tvx - vx) * paccel
                vy += (tvy - vy) * paccel
                if abs(vx) < 1e-4:
                    vx = 0.0
                if abs(vy) < 1e-4:
                    vy = 0.0
                if vx or vy:
                    pos[0] = _clamp01(pos[0] + vx * dt)
                    pos[1] = _clamp01(pos[1] + vy * dt)
                    ent["vx"], ent["vy"] = vx, vy
                    all_settled = False
                elif dist_run > 0.002:
                    all_settled = False
                # Orientation corporelle et phase de course lissées (rendu 3D) :
                # le joueur pivote progressivement au lieu de tourner d'un coup,
                # et ses appuis suivent sa vitesse réelle.
                try:
                    _vwx = float(ent.get("vx", 0.0) or 0.0) * 40.0
                    _vwy = float(ent.get("vy", 0.0) or 0.0) * 20.0
                    _wspd = math.hypot(_vwx, _vwy)
                    if _wspd > 0.22:
                        _target_ang = math.atan2(_vwy, _vwx)
                    else:
                        _dbx = bx - pos[0]; _dby = by - pos[1]
                        if abs(_dbx) > 0.012 or abs(_dby) > 0.012:
                            _target_ang = math.atan2(_dby * 20.0, _dbx * 40.0)
                        else:
                            _target_ang = 0.0 if attack_dir > 0 else math.pi
                    _prev_ang = ent.get("face_angle")
                    if _prev_ang is None:
                        ent["face_angle"] = _target_ang
                        ent["turn_lean"] = 0.0
                    else:
                        _delta_ang = (_target_ang - float(_prev_ang) + math.pi) % (2.0 * math.pi) - math.pi
                        _turn_step = min(1.0, (8.2 if _wspd > 0.22 else 3.4) * dt)
                        ent["face_angle"] = float(_prev_ang) + _delta_ang * _turn_step
                        ent["turn_lean"] = max(-0.36, min(0.36,
                            _delta_ang * 0.55 * _turn_step + float(ent.get("turn_lean", 0.0) or 0.0) * 0.82))
                    if _wspd > 0.18:
                        ent["run_phase"] = float(ent.get("run_phase", 0.0) or 0.0) + (2.8 + 11.4 * min(1.0, _wspd / 7.6)) * dt
                    ent["run_intensity"] = min(1.0, _wspd / 7.6)
                except Exception:
                    pass
        if self._celebrate and self._celebrate["until"] <= now:
            self._celebrate = None
        if self._burst and not self._burst[1] > now:
            self._burst = None
        if self._dive and not self._dive.get("until", 0.0) > now:
            self._dive = None
        if self._duel and not self._duel.get("until", 0.0) > now:
            self._duel = None
        if self._pass_fx and float(self._pass_fx.get("until", 0.0) or 0.0) <= now:
            self._pass_fx = None
        if self._receive_fx and float(self._receive_fx.get("until", 0.0) or 0.0) <= now:
            self._receive_fx = None
        flash_active = (self._goal_flash and self._goal_flash[1] > now) or \
                       (self._last_event and self._last_event[2] > now)
        if self._team_pulse and self._team_pulse[2] <= now:
            self._team_pulse = None
        self._rx_t1 = now
        self._record_replay_frame(now)
        if all_settled and not flash_active and self._phase not in ("live", "halft"):
            self._timer.stop()
        self.update()

    def _carrier_entity(self, side):
        """Porteur = joueur de champ le plus proche du ballon (jeu continu).

        Hystérésis : on garde le porteur courant tant qu'un autre joueur n'est
        pas nettement plus proche, pour éviter que le ballon saute d'un pion à
        l'autre à chaque frame."""
        team = self._teams.get(side) or []
        shown = [e for e in team if e.get("shown") and not e.get("gk")]
        order = shown or [e for e in team if e.get("shown")]
        if not order:
            return None
        bx, by = self._ball["pos"]
        def dist(ent):
            return (ent["pos"][0] - bx) ** 2 + (ent["pos"][1] - by) ** 2
        nearest = min(order, key=dist)
        hold = (self._carrier_hold.get(side) if isinstance(getattr(self, "_carrier_hold", None), dict) else None)
        if (hold is not None and hold.get("shown") and hold in order
                and dist(hold) <= dist(nearest) + 0.0075):
            return hold
        self._carrier_hold[side] = nearest
        return nearest

    def _entity_by_name(self, side, text):
        """Retrouve le pion nommé dans un détail de passe (« X → Y »)."""
        text = str(text or "").strip()
        if not text:
            return None
        for ent in self._teams.get(side) or []:
            name = str(ent.get("name") or "").strip()
            if not name or not ent.get("shown"):
                continue
            compact_name = name.replace(" ", "").casefold()
            compact_text = text.replace(" ", "").casefold()
            if name in text or text in name or (compact_name and compact_name in compact_text):
                return ent
            last = name.split()[-1] if name.split() else ""
            if len(last) >= 3 and last.casefold() in text.casefold():
                return ent
        return None

    # ------------------------------------------------------------------ paint
    def paintEvent(self, event):
        try:
            painter = QPainter(self)
            painter.setRenderHint(QPainter.Antialiasing, True)
            w, h = float(self.width()), float(self.height())
            court = self._court_rect(w, h)
            painter.fillRect(QRectF(0, 0, w, h), QColor("#10131f"))
            self._paint_court(painter, court)
            self._paint_power_play(painter, court)
            self._paint_players(painter, court)
            self._paint_ball(painter, court)
            # Les actions, phases et infos de salle sont portées par l'interface
            # de la page : le terrain reste sobre (but, pause, mi-temps, fin).
            self._paint_overlays(painter, court)
            painter.end()
        except Exception as exc:
            # un visuel ne doit jamais casser le match : on trace et on renonce
            import traceback
            print("[pitch2d] paint:", exc, file=sys.stderr)
            print(traceback.format_exc(), file=sys.stderr)

    def _court_rect(self, w, h):
        ratio = 40.0 / 20.0
        usable_w = w - 28; usable_h = h - 26
        cw = usable_w; ch = cw / ratio
        if ch > usable_h:
            ch = usable_h; cw = ch * ratio
        x0 = (w - cw) / 2.0; y0 = (h - ch) / 2.0
        return QRectF(x0, y0, cw, ch)

    def _paint_court(self, painter, rect):
        key=(int(rect.x()),int(rect.y()),int(rect.width()),int(rect.height()),self.devicePixelRatioF())
        if self._court_cache is None or self._court_cache_key != key:
            pm=QPixmap(max(1,self.width()),max(1,self.height()))
            pm.fill(Qt.transparent)
            cp=QPainter(pm)
            cp.setRenderHint(QPainter.Antialiasing, True)
            self._draw_court(cp, rect)
            cp.end()
            self._court_cache=pm; self._court_cache_key=key
        painter.drawPixmap(0,0,self._court_cache)

    def _draw_court(self, painter, rect):
        court = QColor("#0f241b")
        painter.setPen(QPen(QColor("#3b5d4d"), max(1.0, rect.height() / 90.0)))
        painter.setBrush(QBrush(court))
        painter.drawRoundedRect(rect, rect.height() / 14.0, rect.height() / 14.0)
        line = QPen(QColor("#4e7a63"), max(1.0, rect.height() / 160.0))
        painter.setPen(line); painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QRectF(rect.center().x() - rect.width() / 8.0,
                                   rect.center().y() - rect.height() / 8.0,
                                   rect.width() / 4.0, rect.height() / 4.0))
        painter.drawLine(QPointF(rect.center().x(), rect.top()),
                         QPointF(rect.center().x(), rect.bottom()))
        zone_w = rect.width() * 0.10; zone_h = rect.height() * 0.55
        painter.drawRoundedRect(QRectF(rect.left(), rect.center().y() - zone_h / 2, zone_w, zone_h),
                                zone_w / 3.0, zone_w / 3.0)
        painter.drawRoundedRect(QRectF(rect.right() - zone_w, rect.center().y() - zone_h / 2, zone_w, zone_h),
                                zone_w / 3.0, zone_w / 3.0)
        goal_h = rect.height() * 0.15  # ±1,5 m : mêmes poteaux que la 3D
        painter.setBrush(QBrush(QColor("#dfe7f2")))
        painter.setPen(QPen(QColor("#c8d2e0"), 1.0))
        painter.drawRect(QRectF(rect.left() - rect.width() * 0.008, rect.center().y() - goal_h / 2,
                                rect.width() * 0.012, goal_h))
        painter.drawRect(QRectF(rect.right() - rect.width() * 0.004, rect.center().y() - goal_h / 2,
                                rect.width() * 0.012, goal_h))

    def _paint_power_play(self, painter, rect):
        for side in ("h", "a"):
            if self._players_on.get(side, 5) < 5 and self._phase == "live":
                # la moitie coloree est la moitie D'ATTAQUE de l'equipe en
                # inferiorite numerique (suit le changement de cotes de la 2E)
                on_right = self._side_attacks_right(side)
                x0 = rect.center().x() if on_right else rect.left()
                zone = QRectF(x0, rect.top(), rect.width() * 0.5, rect.height())
                painter.fillRect(zone, QColor(255, 179, 71, 26))

    def _dot_radius(self, rect):
        return max(6.0, rect.height() / 22.0)

    def _paint_players(self, painter, rect):
        radius = self._dot_radius(rect)
        font = QFont(self.font())
        font.setPixelSize(int(radius * 1.25))
        font.setBold(True)
        painter.setFont(font)
        now_paint = time.monotonic()
        team_pulse = getattr(self, "_team_pulse", None)
        pulse_side = team_pulse[0] if team_pulse and now_paint < team_pulse[2] else None
        for side in ("h", "a"):
            color = QColor(self._colors[side])
            for i, ent in enumerate(self._teams[side]):
                if not ent.get("shown"):
                    continue
                off_slot = self._sent_off_slot.get(side)
                if off_slot is not None and i == off_slot:
                    continue
                x = rect.left() + ent["pos"][0] * rect.width()
                y = rect.top() + ent["pos"][1] * rect.height()
                # Halo sur l'acteur cité par le texte (passeur, tireur, fautif).
                try:
                    if (self._action_actor and now_paint < self._action_until
                            and self._action_actor[1] is ent):
                        glow = QColor(self._colors[side]); glow.setAlpha(90)
                        painter.setBrush(Qt.NoBrush)
                        painter.setPen(QPen(glow, max(2.0, radius / 3.5)))
                        painter.drawEllipse(QPointF(x, y), radius * 1.75, radius * 1.75)
                        if getattr(self, "_action_kind", "") in ("substitution", "instruction", "shout"):
                            entered = float(ent.get("entered_at", 0.0) or 0.0)
                            if entered and now_paint - entered < 2.2:
                                t_in = max(0.0, min(1.0, (now_paint - entered) / 2.2))
                                ring = QColor("#9be8c4")
                                ring.setAlpha(int(190 * (1.0 - t_in)))
                                painter.setPen(QPen(ring, max(1.8, radius / 4.0)))
                                painter.drawEllipse(QPointF(x, y),
                                                    radius * (1.7 + 1.1 * t_in),
                                                    radius * (1.7 + 1.1 * t_in))
                except Exception:
                    pass
                # Consigne / cri : halo pulsé sur toute l'équipe concernée.
                try:
                    if pulse_side == side:
                        rem = max(0.0, team_pulse[2] - now_paint)
                        age = 1.25 - min(1.25, rem)
                        glow = QColor("#cdb8ff") if side == "h" else QColor("#ffd08a")
                        glow.setAlpha(int(115 * max(0.0, rem / 1.25)))
                        painter.setBrush(Qt.NoBrush)
                        painter.setPen(QPen(glow, max(1.5, radius / 5.0)))
                        rr = radius * (1.55 + 0.30 * math.sin(age * 8.0) ** 2)
                        painter.drawEllipse(QPointF(x, y), rr, rr)
                except Exception:
                    pass
                alpha = int(255 * (0.35 + 0.65 * ent.get("alpha", 1.0)))
                fill = QColor(color)
                fill.setAlpha(alpha)
                ring = QColor("#e8ecf6"); ring.setAlpha(150)
                kit = self._scaled_kit(side, radius * 3.1)
                if kit is not None:
                    # MAILLOT DU CLUB : couleurs + motif, comme les vignettes.
                    painter.setOpacity(alpha / 255.0)
                    painter.drawPixmap(QPointF(x - kit.width() / 2.0, y - kit.height() / 2.0), kit)
                    painter.setOpacity(1.0)
                    # anneau discret pour détacher le maillot du terrain
                    painter.setBrush(Qt.NoBrush)
                    rq=QColor("#ffffff"); rq.setAlpha(70 if not ent.get("gk") else 160)
                    painter.setPen(QPen(rq, max(1.0, radius / 10.0)))
                    painter.drawEllipse(QPointF(x, y), radius * 1.32, radius * 1.32)
                    if ent.get("gk"):
                        painter.setPen(QPen(QColor("#ffd36e"), max(1.6, radius / 7.0)))
                        painter.drawEllipse(QPointF(x, y), radius * 1.5, radius * 1.5)
                    if radius >= 8.0:
                        num=str(ent.get("number") or "•")
                        fnum=QFont(self.font()); fnum.setPixelSize(max(7, int(radius * 0.95))); fnum.setBold(True)
                        painter.setFont(fnum)
                        nrect=QRectF(x-radius*0.9, y-radius*0.55, radius*1.8, radius*1.1)
                        painter.setPen(QPen(QColor(0,0,0,190), max(1.0, radius*0.16)))
                        painter.setBrush(Qt.NoBrush)
                        tpath=QPainterPath(); fmn=painter.fontMetrics()
                        tw=fmn.horizontalAdvance(num)
                        tpath.addText(QPointF(x-tw/2.0, y+fmn.ascent()/2.0-fmn.descent()/2.0), fnum, num)
                        painter.drawPath(tpath)
                        painter.setPen(Qt.NoPen); painter.setBrush(QColor("#ffffff")); painter.drawPath(tpath)
                else:
                    painter.setPen(QPen(ring, max(1.0, radius / 9.0)))
                    painter.setBrush(QBrush(fill))
                    if ent.get("gk"):
                        painter.drawEllipse(QPointF(x, y), radius * 1.25, radius * 1.25)
                    elif side == "a":
                        # Forme géométrique différente : même deux couleurs
                        # proches restent immédiatement identifiables.
                        painter.drawPolygon(QPolygonF([
                            QPointF(x, y-radius), QPointF(x+radius, y),
                            QPointF(x, y+radius), QPointF(x-radius, y)]))
                    else:
                        painter.drawEllipse(QPointF(x, y), radius, radius)
                    if radius >= 9.0:
                        painter.setPen(QPen(QColor("#10131f")))
                        painter.drawText(QRectF(x - radius, y - radius, radius * 2, radius * 2),
                                         Qt.AlignCenter, str(ent.get("number") or "•"))

    def _paint_ball(self, painter, rect):
        now = time.monotonic()
        radius = max(3.0, rect.height() / 40.0)
        # Traînée : le ballon laisse une trace sur les frappes et les passes vives.
        for tx, ty, stamp in list(getattr(self, "_ball_trail", [])):
            age = now - stamp
            if age >= 0.45:
                continue
            life = 1.0 - age / 0.45
            px = rect.left() + tx * rect.width()
            py = rect.top() + ty * rect.height()
            trail_color = QColor("#dfe9f7")
            trail_color.setAlpha(int(80 * life))
            painter.setPen(Qt.NoPen)
            painter.setBrush(trail_color)
            tr = radius * (0.30 + 0.55 * life)
            painter.drawEllipse(QPointF(px, py), tr, tr)
        x = rect.left() + self._ball["pos"][0] * rect.width()
        y = rect.top() + self._ball["pos"][1] * rect.height()
        z = max(0.0, min(0.6, float(self._ball.get("z", 0.0) or 0.0)))
        draw_y = y - z * radius * 2.2
        ball_r = radius * (1.0 + z * 0.45)
        # Ombre portée : le ballon se détache du parquet, surtout en l'air.
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(0, 0, 0, int(95 - 35 * z)))
        painter.drawEllipse(QPointF(x + radius * (0.40 + z * 0.7), y + radius * (0.60 + z * 0.5)), radius, radius * 0.85)
        painter.setPen(QPen(QColor("#20232b"), max(1.0, radius * 0.22)))
        painter.setBrush(QBrush(QColor("#f8fbff")))
        painter.drawEllipse(QPointF(x, draw_y), ball_r, ball_r)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(255, 255, 255, 190))
        painter.drawEllipse(QPointF(x - ball_r * 0.30, draw_y - ball_r * 0.36), ball_r * 0.34, ball_r * 0.28)

    def _paint_action_chip(self, painter, rect):
        if not self._last_event:
            return
        try:
            if self._goal_flash and self._goal_flash[1] > time.monotonic():
                return
        except Exception:
            pass
        now = time.monotonic()
        label, side, until = self._last_event[:3]
        remaining = until - now
        if remaining <= 0:
            self._last_event = None
            self._last_event_detail = ""
            return
        started = self._last_event[3] if len(self._last_event) > 3 else (until - MARKER_MS / 1000.0)
        detail = (self._last_event_detail or "").strip()
        if len(detail) > 54:
            detail = detail[:52] + "…"
        color = QColor(self._colors[side])
        fade_in = min(1.0, max(0.0, (now - started) / 0.12))
        fade_out = min(1.0, max(0.0, remaining / 0.35))
        alpha = int(255 * fade_in * fade_out)
        label_px = max(10, int(rect.height() / 15.0))
        detail_px = max(8, int(rect.height() / 24.0))
        f_label = QFont(self.font()); f_label.setPixelSize(label_px); f_label.setBold(True)
        f_detail = QFont(self.font()); f_detail.setPixelSize(detail_px)
        pad = max(8, int(rect.height() / 48.0))
        fm_label = QFontMetrics(f_label)
        fm_detail = QFontMetrics(f_detail)
        text_w = max(fm_label.horizontalAdvance(label),
                     fm_detail.horizontalAdvance(detail) if detail else 0)
        box_w = min(rect.width() * 0.92, text_w + pad * 4 + 12)
        box_h = pad * 2 + label_px + (detail_px + 3 if detail else 0)
        box = QRectF(rect.center().x() - box_w / 2, rect.top() + 7, box_w, box_h)
        bg = QColor(9, 14, 24); bg.setAlpha(int(205 * alpha / 255))
        painter.setPen(Qt.NoPen); painter.setBrush(bg)
        painter.drawRoundedRect(box, box_h / 2.6, box_h / 2.6)
        border = QColor(color); border.setAlpha(int(200 * alpha / 255))
        painter.setPen(QPen(border, 1.4)); painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(box.adjusted(1, 1, -1, -1), box_h / 2.6, box_h / 2.6)
        dot = QColor(color); dot.setAlpha(int(235 * alpha / 255))
        painter.setPen(Qt.NoPen); painter.setBrush(dot)
        painter.drawEllipse(QPointF(box.left() + pad * 1.6, box.center().y()), 3.2, 3.2)
        painter.setFont(f_label)
        painter.setPen(QPen(QColor(255, 255, 255, int(240 * alpha / 255))))
        painter.drawText(QRectF(box.left() + pad * 3, box.top() + pad * 0.7,
                                box.width() - pad * 4, label_px + 2),
                         Qt.AlignHCenter | Qt.AlignVCenter, label)
        if detail:
            painter.setFont(f_detail)
            painter.setPen(QPen(QColor(color).lighter(135), int(230 * alpha / 255)))
            painter.drawText(QRectF(box.left() + pad * 2, box.top() + pad * 0.7 + label_px + 1,
                                    box.width() - pad * 3, detail_px + 4),
                             Qt.AlignHCenter | Qt.AlignVCenter, detail)

    def _paint_phase_badge(self, painter, rect):
        """Badge de phase de construction : le 2D montre ce que lit le moteur."""
        if self._phase != "live":
            return
        phase = self._build_phase or "build_mid"
        labels = {"build_low":"CONSTRUCTION BASSE", "build_mid":"CONSTRUCTION",
                  "progress":"PROGRESSION", "final_third":"DERNIER TIERS",
                  "transition":"TRANSITION", "set_piece":"PHASE ARRÊTÉE",
                  "kickoff":"COUP D'ENVOI", "defend":"BLOC DÉFENSIF"}
        label = labels.get(phase, "CONSTRUCTION")
        side = self._build_phase_side if self._build_phase_side in ("h","a") else "h"
        color = QColor(self._colors[side])
        painter.save()
        f = QFont(self.font()); f.setPixelSize(max(7, int(rect.height()*0.030))); f.setBold(True)
        painter.setFont(f)
        fm = painter.fontMetrics(); tw = fm.horizontalAdvance(label)
        box = QRectF(rect.left()+8, rect.top()+8, tw+18, fm.height()+8)
        painter.setPen(QPen(QColor(255,255,255,42),1.0))
        bg = QColor("#0b1420"); bg.setAlpha(190); painter.setBrush(QBrush(bg))
        painter.drawRoundedRect(box,5,5)
        painter.setPen(QPen(color)); painter.drawText(box.adjusted(9,0,-5,0), Qt.AlignVCenter|Qt.AlignLeft, label)
        painter.restore()

    def _paint_atmosphere_badge(self, painter, rect):
        """Bandeau discret : salle, affluence attendue et partenaires."""
        try:
            if not self._arena_name and not self._attendance:
                return
            painter.save()
            f = QFont(self.font()); f.setPixelSize(max(7, int(rect.height() * 0.026))); f.setBold(True)
            painter.setFont(f); fm = QFontMetrics(f)
            parts = []
            if self._arena_name:
                parts.append(self._arena_name.upper()[:26])
            if self._attendance and self._capacity:
                pct = int(round(self._attendance * 100.0 / max(1, self._capacity)))
                parts.append(f"AFFLUENCE {self._attendance:,} / {self._capacity:,} ({pct} %)".replace(",", " "))
            text = "  •  ".join(parts)
            tw = fm.horizontalAdvance(text)
            box = QRectF(rect.right() - tw - 22, rect.top() + 8, tw + 16, fm.height() + 8)
            painter.setPen(QPen(QColor(255, 255, 255, 40), 1.0))
            painter.setBrush(QColor(8, 14, 24, 190))
            painter.drawRoundedRect(box, 6, 6)
            painter.setPen(QColor("#dfe9f8")); painter.drawText(box, Qt.AlignCenter, text)
            if self._sponsors:
                st = "PARTENAIRES  •  " + "  •  ".join(str(s).upper() for s in self._sponsors[:3])
                f2 = QFont(self.font()); f2.setPixelSize(max(6, int(rect.height() * 0.022))); f2.setBold(True)
                painter.setFont(f2); fm2 = QFontMetrics(f2)
                box2 = QRectF(rect.right() - fm2.horizontalAdvance(st) - 18,
                              rect.bottom() - fm2.height() - 14,
                              fm2.horizontalAdvance(st) + 14, fm2.height() + 6)
                painter.setPen(Qt.NoPen); painter.setBrush(QColor(8, 14, 24, 170))
                painter.drawRoundedRect(box2, 5, 5)
                painter.setPen(QColor("#bfd5ee")); painter.drawText(box2, Qt.AlignCenter, st)
            painter.restore()
        except Exception:
            pass

    def _paint_overlays(self, painter, rect):
        now = time.monotonic()
        if (self._goal_flash and self._goal_flash[1] > now
                and now >= float(getattr(self, "_goal_reveal_at", 0.0) or 0.0)):
            side = self._goal_flash[0]
            until = self._goal_flash[1]
            prog = 1.0 - max(0.0, min(1.0, (until - now) * 1000.0 / FLASH_MS))
            color = QColor(self._colors[side])
            color.setAlpha(int(84 * (1.0 - prog) + 26))
            goal_h = rect.height() * 0.5
            if self._side_attacks_right(side):
                zone = QRectF(rect.right() - rect.width() * 0.18, rect.center().y() - goal_h / 2,
                              rect.width() * 0.18, goal_h)
            else:
                zone = QRectF(rect.left(), rect.center().y() - goal_h / 2,
                              rect.width() * 0.18, goal_h)
            painter.fillRect(zone, color)
            # ondes concentriques au point de but (impact visible franchement)
            mouth = QPointF(zone.center().x() - (0.0 if self._side_attacks_right(side) else zone.width()),
                            rect.center().y())
            painter.setBrush(Qt.NoBrush)
            pen = QPen(QColor(self._colors[side])); pen.setWidthF(max(2.0, rect.height() / 55.0))
            painter.setPen(pen)
            for k in range(3):
                r = rect.height() * (0.10 + 0.32 * prog + 0.10 * k)
                painter.drawEllipse(mouth, r, r)
            # POPUP BUT 2D : carte agrandie, club sur DEUX lignes si besoin,
            # buteur en dessous, encre clignotante blanc <> couleur du club.
            hm_colors = self._names or ("DOMICILE", "EXTÉRIEUR")
            club = str(hm_colors[0] if side == "h" else hm_colors[1])
            scorer, _side, _until = (self._goal_info or ("", side, until))
            who = str(scorer) if scorer and scorer != "BUT" else ""
            club_color = QColor(self._colors[side]).lighter(135)
            blink_on = (int(now * 3.0) % 2) == 0
            head_txt = "BUT !   " + club
            # Le nom du club reste sur UNE ligne : on réduit légèrement la
            # police au lieu de couper le nom en deux.
            head_px = int(max(15, rect.height() / 9.5))
            while head_px > 12:
                _f = QFont(self.font()); _f.setPixelSize(head_px); _f.setBold(True)
                if QFontMetrics(_f).horizontalAdvance(head_txt) <= rect.width() * 0.84:
                    break
                head_px -= 2
            head_font = QFont(self.font()); head_font.setPixelSize(head_px); head_font.setBold(True)
            hair_painter = QFontMetrics(head_font)
            text_w = rect.width() * 0.92
            head_rect = hair_painter.boundingRect(QRectF(0, 0, text_w, 1000).toRect(),
                                                  int(Qt.AlignHCenter | Qt.AlignTop | Qt.TextSingleLine), head_txt)
            sub_font = QFont(self.font()); sub_font.setPixelSize(int(max(13, rect.height() / 11.0))); sub_font.setBold(True)
            sub_metrics = QFontMetrics(sub_font)
            who_rect = sub_metrics.boundingRect(QRectF(0, 0, text_w * 0.95, 400).toRect(),
                                                int(Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap), who) if who else None
            pad = max(12, int(rect.height() * 0.035))
            box_w = min(rect.width() * 0.82, max(head_rect.width(), who_rect.width() if who_rect else 0) + pad * 2)
            box_h = head_rect.height() + (who_rect.height() + 4 if who_rect else 0) + pad * 2
            box = QRectF(rect.center().x() - box_w / 2,
                         rect.center().y() - box_h / 2 + rect.height() * 0.14, box_w, box_h)
            # Fond sombre translucide + liseré club : le texte reste lisible
            # sur n'importe quel maillot ou zone du terrain.
            alpha_bg = 215
            bg = QColor(9, 14, 24); bg.setAlpha(alpha_bg)
            painter.setPen(Qt.NoPen); painter.setBrush(bg)
            painter.drawRoundedRect(box, 10, 10)
            border = QColor(club_color); border.setAlpha(170 if blink_on else 90)
            painter.setPen(QPen(border, 2)); painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(box.adjusted(1, 1, -1, -1), 9, 9)
            # LIGNE 1 — club (peut occuper deux lignes, jamais tronqué en plein mot)
            painter.setFont(head_font)
            pen1 = QColor(club_color) if blink_on else QColor("#ffffff")
            pen1.setAlpha(238 if blink_on else 210)
            painter.setPen(QPen(pen1))
            painter.drawText(QRectF(box.left() + pad, box.top() + pad, box.width() - pad * 2, head_rect.height()),
                             Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, head_txt)
            # LIGNE 2 — buteur
            if who:
                painter.setFont(sub_font)
                pen2 = QColor("#ffffff") if blink_on else QColor(club_color)
                pen2.setAlpha(235 if blink_on else 205)
                painter.setPen(QPen(pen2))
                painter.drawText(QRectF(box.left() + pad, box.top() + pad + head_rect.height() + 4,
                                        box.width() - pad * 2, who_rect.height()),
                                 Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, who)
        if self._goal_flash and self._goal_flash[1] <= now:
            self._goal_flash = None; self._goal_info = None
        text = None
        if self._phase == "prematch":
            text = "AVANT-MATCH  •  coup d'envoi en attente"
        elif self._phase == "halft":
            text = "MI-TEMPS  •  chrono bloqué"
        elif self._phase == "fullt":
            text = "FIN DU MATCH"
        elif now < getattr(self, "_restart_badge_until", 0.0):
            text = "REMISE EN JEU  •  ROND CENTRAL"
        elif getattr(self, "_paused", False):
            text = "PAUSE  •  temps arrêté"
        if not text:
            return
        font = QFont(self.font())
        font.setPixelSize(max(9, int(rect.height() / 22.0)))
        font.setBold(True)
        painter.setFont(font)
        metrics = QFontMetrics(font)
        tw = metrics.horizontalAdvance(text)
        pad_x, pad_y = max(12, int(rect.height() / 34.0)), max(5, int(rect.height() / 90.0))
        box = QRectF(rect.center().x() - (tw + pad_x * 2) / 2.0,
                     rect.center().y() - (metrics.height() + pad_y * 2) / 2.0,
                     tw + pad_x * 2, metrics.height() + pad_y * 2)
        if text.startswith("REMISE EN JEU"):
            box.moveTop(rect.top() + rect.height() * 0.10)
        bg = QColor(9, 14, 24, 190)
        painter.setPen(Qt.NoPen); painter.setBrush(bg)
        painter.drawRoundedRect(box, box.height() / 2.4, box.height() / 2.4)
        border = QColor("#8fa2b8"); border.setAlpha(110)
        painter.setPen(QPen(border, 1.2)); painter.setBrush(Qt.NoBrush)
        painter.drawRoundedRect(box.adjusted(1, 1, -1, -1), box.height() / 2.4, box.height() / 2.4)
        painter.setPen(QPen(QColor("#c9d8ea")))
        painter.drawText(box, Qt.AlignHCenter | Qt.AlignVCenter, text)


class LiveMatchBanner(MatchActionBanner):
    """Bandeau du moteur + retransmission des actions au terrain."""

    def __init__(self, pitch=None, parent=None):
        super().__init__(parent)
        self._pitch = pitch
        # Côté MOTEUR du club du joueur ("h" quand nous sommes domicile) :
        # les événements arrivent en cotes moteurs ; ce remappage évite
        # l'inversion nom/couleur des buts à l'EXTÉRIEUR.
        self._engine_user_side = "h"

    def bind_pitch(self, pitch):
        self._pitch = pitch

    def set_colors(self, home_color, away_color):
        """Applique le même contraste que le terrain 2D au bandeau/popup."""
        hc,ac=display_team_colors(home_color, away_color)
        super().set_colors(hc.name(),ac.name())

    def _coach_side(self, side):
        """Côté moteur (h = domicile réel) -> slot coach (h = club du joueur)."""
        return "h" if str(side) == str(self._engine_user_side) else "a"

    def animate_action(self, side="h", kind="build", detail=""):
        super().animate_action(self._coach_side(side), kind, detail)
        if self._pitch is not None:
            try:
                self._pitch.note_event(self._coach_side(side), kind, detail)
            except Exception:
                pass


# ------------------------------------------------------------------ possession live
class PossessionBar(QWidget):
    """Barre de possession home/away (mouchard lecture-seule).

    Deux moities colorees selon le % de possession du club du joueur ; mise
    a jour a chaque minute depuis les stats du moteur (advance_minute)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(14)
        self._share_h = 50
        self._colors = ("#66ff88", "#ff6688")

    def set_values(self, share_home):
        try:
            self._share_h = max(0, min(100, int(share_home)))
            self.update()
        except Exception:
            pass

    def set_colors(self, home, away):
        self._colors = (str(home or "#66ff88"), str(away or "#ff6688"))
        self.update()

    def paintEvent(self, event):
        try:
            painter = QPainter(self)
            painter.setRenderHint(QPainter.Antialiasing, False)
            rect = self.rect()
            painter.fillRect(rect, QColor("#111a29"))
            split = int(rect.width() * self._share_h / 100.0)
            c1 = QColor(self._colors[0]); c1.setAlpha(205)
            c2 = QColor(self._colors[1]); c2.setAlpha(205)
            painter.fillRect(QRectF(rect.x(), rect.y(), split, rect.height()), c1)
            painter.fillRect(QRectF(rect.x() + split, rect.y(),
                                    rect.width() - split, rect.height()), c2)
            painter.setPen(QPen(QColor("#d3dfef")))
            f = QFont(self.font()); f.setPixelSize(9); f.setBold(True)
            painter.setFont(f)
            painter.drawText(rect, Qt.AlignCenter,
                             "%d%% — %d%%" % (self._share_h, 100 - self._share_h))
            painter.end()
        except Exception:
            pass


class MomentumBar(QWidget):
    """Barre de dynamique du match : penche vers l'équipe dominante."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(12)
        self.setMinimumWidth(110)
        self.setMaximumWidth(220)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._value = 0.0
        self._colors = ("#66ff88", "#ff6688")

    def set_values(self, value, home=None, away=None):
        try:
            self._value = max(-100.0, min(100.0, float(value or 0.0)))
            if home: self._colors = (str(home), str(self._colors[1]))
            if away: self._colors = (str(self._colors[0]), str(away))
        except Exception:
            pass
        self.update()

    def paintEvent(self, event):
        try:
            painter = QPainter(self)
            painter.setRenderHint(QPainter.Antialiasing, True)
            r = QRectF(self.rect()).adjusted(0.5, 2.5, -0.5, -2.5)
            if r.width() <= 2 or r.height() <= 1:
                painter.end(); return
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor("#121a2a"))
            painter.drawRoundedRect(r, r.height() / 2.0, r.height() / 2.0)
            mid = r.center().x()
            half = r.width() / 2.0 - 1.0
            frac = max(-1.0, min(1.0, self._value / 25.0))
            width = abs(frac) * half
            col = QColor(self._colors[0] if frac >= 0 else self._colors[1])
            col.setAlpha(235)
            painter.setBrush(col)
            if frac >= 0:
                bar = QRectF(mid, r.top(), width, r.height())
            else:
                bar = QRectF(mid - width, r.top(), width, r.height())
            painter.drawRoundedRect(bar, r.height() / 2.0, r.height() / 2.0)
            painter.setPen(QPen(QColor("#e8eefb"), 1.4))
            painter.drawLine(QPointF(mid, r.top()), QPointF(mid, r.bottom()))
            painter.end()
        except Exception:
            pass


class MatchStatBars(QWidget):
    """Comparaison live compacte : une barre partagée par statistique."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(58)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._rows = []
        self._colors = ("#66ff88", "#ff6688")

    def set_stats(self, rows, home=None, away=None):
        try:
            self._rows = [tuple(r) for r in (rows or [])][:4]
            if home: self._colors = (str(home), str(self._colors[1]))
            if away: self._colors = (str(self._colors[0]), str(away))
        except Exception:
            self._rows = []
        self.update()

    def paintEvent(self, event):
        try:
            if not self._rows:
                return
            painter = QPainter(self)
            painter.setRenderHint(QPainter.Antialiasing, True)
            w, h = float(self.width()), float(self.height())
            rows = self._rows
            row_h = h / max(1, len(rows))
            label_w = min(104.0, w * 0.34)
            value_w = 58.0
            bar_x = label_w + 6.0
            bar_w = max(20.0, w - bar_x - value_w - 6.0)
            f = QFont(self.font()); f.setPixelSize(9); f.setBold(True)
            fv = QFont(self.font()); fv.setPixelSize(9); fv.setBold(True)
            for i, (label, hv, av) in enumerate(rows):
                try:
                    hv = int(hv or 0); av = int(av or 0)
                except Exception:
                    hv = av = 0
                y = i * row_h
                painter.setFont(f)
                painter.setPen(QColor("#9db0c8"))
                painter.drawText(QRectF(0, y, label_w, row_h), Qt.AlignVCenter | Qt.AlignLeft,
                                 str(label).upper())
                br = QRectF(bar_x, y + row_h / 2.0 - 3.5, bar_w, 7.0)
                painter.setPen(Qt.NoPen); painter.setBrush(QColor("#1a2639"))
                painter.drawRoundedRect(br, 3.5, 3.5)
                total = hv + av
                if total > 0:
                    frac = max(0.04, min(0.96, hv / float(total)))
                    left = QRectF(br.left(), br.top(), br.width() * frac, br.height())
                    right = QRectF(br.left() + br.width() * frac, br.top(), br.width() * (1.0 - frac), br.height())
                    c1 = QColor(self._colors[0]); c1.setAlpha(225)
                    c2 = QColor(self._colors[1]); c2.setAlpha(225)
                    painter.setBrush(c1); painter.drawRoundedRect(left, 3.0, 3.0)
                    painter.setBrush(c2); painter.drawRoundedRect(right, 3.0, 3.0)
                painter.setFont(fv)
                painter.setPen(QColor("#e6eefb"))
                painter.drawText(QRectF(bar_x + bar_w + 2, y, value_w - 2, row_h),
                                 Qt.AlignVCenter | Qt.AlignRight,
                                 f"{hv} — {av}")
            painter.end()
        except Exception:
            pass


# ------------------------------------------------------------------ boutons immersifs
class MatchPlayButton(QPushButton):
    """Bouton play/pause du direct : grand, code couleur selon l'etat.

    Le moteur change le texte du bouton a divers endroits (lancement,
    pause, reprise 2e mi-temps, fin) : la couleur suit AUTOMATIQUEMENT le
    libelle via setText() surcharge — aucun appel moteur a modifier.
      ▶ (reprendre / 2e mi-temps)  -> vert lisible "on peut lancer"
      Ⅱ (pause)                    -> ambre "le direct file"
      autre (MATCH TERMINE…)       -> gris neutre
    """

    STYLES = {
        "play": "QPushButton{background:#123526;color:#7de0aa;border:1.5px solid #2f7a52;"
                "border-radius:9px;font-weight:900;font-size:11.5pt;padding:6px 16px;}"
                "QPushButton:hover{background:#1a4a33;border-color:#43b07a;}"
                "QPushButton:disabled{background:#131722;color:#5d6a80;border-color:#2a3148;}",
        "pause": "QPushButton{background:#3d2c0e;color:#f0c469;border:1.5px solid #8a6a2a;"
                 "border-radius:9px;font-weight:900;font-size:11.5pt;padding:6px 16px;}"
                 "QPushButton:hover{background:#553c12;border-color:#c59b41;}"
                 "QPushButton:disabled{background:#131722;color:#5d6a80;border-color:#2a3148;}",
        "neutral": "",
    }

    def __init__(self, text="", parent=None):
        super().__init__(text, parent)
        self._restyle(text)

    def setText(self, text):  # noqa: N802 - surcharge Qt volontaire
        super().setText(text)
        self._restyle(str(text))

    def _restyle(self, text):
        try:
            if "\u25b6" in text:          # ▶
                self.setStyleSheet(self.STYLES["play"])
            elif "\u2161" in text:        # Ⅱ
                self.setStyleSheet(self.STYLES["pause"])
            elif "PAUSE" in text:
                self.setStyleSheet(self.STYLES["pause"])
            elif ("REPRENDRE" in text) or ("LANCER" in text):
                self.setStyleSheet(self.STYLES["play"])
            else:
                self.setStyleSheet(self.STYLES["neutral"])
        except Exception:
            pass


class MatchReplayInset(QWidget):
    """Incrustation de replay en ralenti (but, occasion, carton).

    Rejoue un extrait visuel figé du terrain (positions des joueurs et du
    ballon) sans jamais lire ni modifier le moteur : le direct continue
    derrière l'incrustation, qui s'efface d'elle-même en fin de lecture.
    """

    finished = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("MatchReplayInset")
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setStyleSheet("background:transparent;")
        self.setFixedSize(316, 190)
        self._clip = None
        self._started = 0.0
        self._shown_at = 0.0
        self._progress = 0.0
        self._playing = False
        self._timer = QTimer(self)
        self._timer.setInterval(33)
        try:
            self._timer.setTimerType(Qt.PreciseTimer)
        except Exception:
            pass
        self._timer.timeout.connect(self._on_tick)
        if parent is not None:
            try:
                parent.installEventFilter(self)
            except Exception:
                pass
        self.hide()

    def eventFilter(self, obj, event):
        try:
            if obj is self.parentWidget() and event.type() in (QEvent.Resize, QEvent.Show, QEvent.Move):
                self._reposition()
        except Exception:
            pass
        return False

    def _reposition(self):
        try:
            parent = self.parentWidget()
            if parent is None:
                return
            pw = int(parent.width()); ph = int(parent.height())
            if pw < 20 or ph < 20:
                return
            target_w = max(228, min(316, int(pw * 0.34)))
            target_h = int(round(target_w * 0.60))
            if target_h > ph - 24:
                target_h = max(128, ph - 24)
                target_w = int(round(target_h / 0.60))
            self.setFixedSize(target_w, target_h)
            self.move(14, max(8, ph - target_h - 14))
        except Exception:
            pass

    def show_clip(self, clip):
        """Démarre la lecture en boucle unique d'un extrait capturé."""
        try:
            if not clip or not clip.get("frames"):
                return False
            self._clip = clip
            self._started = time.monotonic()
            self._shown_at = self._started
            self._progress = 0.0
            self._playing = True
            self._reposition()
            self.show()
            self.raise_()
            if not self._timer.isActive():
                self._timer.start()
            self.update()
            return True
        except Exception:
            return False

    def stop(self):
        try:
            self._timer.stop()
        except Exception:
            pass
        self._playing = False
        self._progress = 0.0
        self.hide()

    def is_playing(self):
        return bool(getattr(self, "_playing", False))

    def playback_progress(self, now=None):
        try:
            clip = getattr(self, "_clip", None)
            if not clip:
                return 0.0
            if not self._playing:
                return float(self._progress)
            now = time.monotonic() if now is None else float(now)
            elapsed = max(0.0, now - float(self._started))
            speed = float(clip.get("speed", REPLAY_SPEED) or REPLAY_SPEED)
            span = max(0.05, float(clip.get("span", 1.0) or 1.0))
            return max(0.0, min(1.0, elapsed * speed / span))
        except Exception:
            return 0.0

    def _on_tick(self):
        try:
            p = self.playback_progress()
            self._progress = p
            if p >= 1.0:
                self._playing = False
                self._progress = 1.0
                self._timer.stop()
                self.hide()
                try: self.finished.emit()
                except Exception: pass
                return
            self.update()
        except Exception:
            self.stop()

    @staticmethod
    def _sample_frames(frames, t_sim):
        """Interpole ballon et joueurs à l'instant simulé t_sim."""
        if not frames:
            return None
        if t_sim <= frames[0][0]:
            f = frames[0]
            return f[1], f[2], f[3], f[4]
        if t_sim >= frames[-1][0]:
            f = frames[-1]
            return f[1], f[2], f[3], f[4]
        lo = 0; hi = len(frames) - 1
        while lo + 1 < hi:
            mid = (lo + hi) // 2
            if frames[mid][0] <= t_sim:
                lo = mid
            else:
                hi = mid
        a = frames[lo]; b = frames[hi]
        span = max(1e-6, float(b[0]) - float(a[0]))
        k = max(0.0, min(1.0, (t_sim - float(a[0])) / span))
        bx = a[1] + (b[1] - a[1]) * k
        by = a[2] + (b[2] - a[2]) * k
        bz = a[3] + (b[3] - a[3]) * k
        pose_a = a[4]; pose_b = b[4]
        poses = []
        for pa, pb in zip(pose_a, pose_b):
            poses.append((pa[0] + (pb[0] - pa[0]) * k,
                          pa[1] + (pb[1] - pa[1]) * k,
                          bool(pa[2]) or bool(pb[2])))
        return bx, by, bz, tuple(poses)

    def paintEvent(self, event):
        p = None
        try:
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing, True)
            w, h = float(self.width()), float(self.height())
            clip = self._clip
            if clip is None or w < 40 or h < 30:
                return
            # apparition et disparition douces de l'incrustation (pas de popup brut au but)
            try:
                _now = time.monotonic()
                _fade_in = max(0.0, min(1.0, (_now - float(self._shown_at or 0.0)) / 0.22))
                _fade_out = 1.0
                if self._playing:
                    try:
                        _speed = max(0.05, float(clip.get("speed", REPLAY_SPEED) or REPLAY_SPEED))
                        _span = max(0.05, float(clip.get("span", 1.0) or 1.0))
                        _elapsed = max(0.0, _now - float(self._started))
                        _remain = max(0.0, (_span - _elapsed * _speed) / _speed)
                        _fade_out = max(0.0, min(1.0, _remain / 0.28))
                    except Exception:
                        _fade_out = 1.0
                p.setOpacity(min(_fade_in, _fade_out))
            except Exception:
                pass
            # panneau
            bg = QLinearGradient(0.0, 0.0, 0.0, h)
            bg.setColorAt(0.0, QColor(8, 15, 27, 232))
            bg.setColorAt(1.0, QColor(5, 10, 19, 238))
            p.setPen(QPen(QColor(88, 126, 176, 185), 1.2))
            p.setBrush(bg)
            p.drawRoundedRect(QRectF(0.5, 0.5, w - 1.0, h - 1.0), 10, 10)
            accent = QColor("#cdb8ff")
            p.setPen(QPen(accent, 2.0))
            p.drawLine(QPointF(12, 1.5), QPointF(min(w - 12, 78), 1.5))
            # en-tête
            pad = 9.0
            head_h = max(22.0, h * 0.145)
            fh = QFont(self.font()); fh.setPixelSize(max(8, int(h * 0.062))); fh.setBold(True)
            p.setFont(fh)
            rec_rect = QRectF(pad, 7.0, 58.0, head_h - 5.0)
            p.setPen(Qt.NoPen); p.setBrush(QColor(150, 36, 48, 225))
            p.drawRoundedRect(rec_rect, 5, 5)
            pulse = 0.55 + 0.45 * math.sin(time.monotonic() * 6.0)
            p.setBrush(QColor(255, 255, 255, int(190 + 55 * pulse)))
            p.drawEllipse(QPointF(rec_rect.left() + 9.0, rec_rect.center().y()), 2.6, 2.6)
            p.setPen(QColor("#fff4f4"))
            p.drawText(rec_rect.adjusted(15, 0, 0, 0), Qt.AlignVCenter | Qt.AlignLeft, "REPLAY")
            # libellé du temps fort + détail
            label = str(clip.get("label") or "TEMPS FORT").upper()
            detail = str(clip.get("detail") or "").strip()
            if len(detail) > 26:
                detail = detail[:24] + "…"
            title = label + ("  •  " + detail if detail else "")
            fmeta = QFont(self.font()); fmeta.setPixelSize(max(8, int(h * 0.058))); fmeta.setBold(True)
            p.setFont(fmeta)
            fm = QFontMetrics(fmeta)
            meta_x = rec_rect.right() + 8.0
            avail = max(20.0, w - meta_x - 76.0)
            p.setPen(QColor("#e6effc"))
            p.drawText(QRectF(meta_x, 5.0, avail, head_h - 3.0),
                       Qt.AlignVCenter | Qt.AlignLeft,
                       fm.elidedText(title, Qt.ElideRight, int(avail)))
            fslow = QFont(self.font()); fslow.setPixelSize(max(7, int(h * 0.050))); fslow.setBold(True)
            p.setFont(fslow)
            p.setPen(QColor("#c9b8ff"))
            p.drawText(QRectF(w - 74.0, 5.0, 66.0, head_h - 3.0),
                       Qt.AlignVCenter | Qt.AlignRight, "×0,55")
            # terrain miniature
            field = QRectF(pad, head_h + 3.0, w - pad * 2.0, h - head_h - 22.0)
            if field.width() < 20 or field.height() < 10:
                return
            p.setPen(QPen(QColor("#3d5f55"), 1.0))
            p.setBrush(QColor(13, 37, 28))
            p.drawRoundedRect(field, 4, 4)
            line = QPen(QColor(115, 166, 142, 130), 1.0)
            p.setPen(line); p.setBrush(Qt.NoBrush)
            p.drawLine(QPointF(field.center().x(), field.top()), QPointF(field.center().x(), field.bottom()))
            p.drawEllipse(field.center(), field.height() * 0.16, field.height() * 0.16)
            goal_h = field.height() * 0.15
            p.setBrush(QColor(225, 234, 245, 190))
            p.setPen(Qt.NoPen)
            p.drawRect(QRectF(field.left() - 2.5, field.center().y() - goal_h / 2.0, 3.0, goal_h))
            p.drawRect(QRectF(field.right() - 0.5, field.center().y() - goal_h / 2.0, 3.0, goal_h))
            # échantillon interpolé
            frames = clip.get("frames") or ()
            prog = self.playback_progress()
            t_sim = prog * float(clip.get("span", 0.0) or 0.0)
            sample = self._sample_frames(frames, t_sim)
            if sample is not None:
                bx, by, bz, poses = sample
                colors = clip.get("colors") or ("#2f6fed", "#f0a34e")
                # traînée du ballon (quelques images avant l'instant courant)
                p.setPen(Qt.NoPen)
                for back in (0.35, 0.24, 0.15, 0.08):
                    tt = max(0.0, t_sim - back)
                    s_prev = self._sample_frames(frames, tt)
                    if not s_prev:
                        continue
                    px = field.left() + s_prev[0] * field.width()
                    py = field.top() + s_prev[1] * field.height()
                    trail = QColor("#dfe9f7"); trail.setAlpha(int(30 + 70 * (1.0 - back / 0.35)))
                    p.setBrush(trail)
                    rr = max(1.0, field.height() * 0.022 * (1.0 - back * 0.8))
                    p.drawEllipse(QPointF(px, py), rr, rr)
                # joueurs : h = cercles, a = losanges (comme le terrain 2D)
                base_r = max(2.6, field.height() * 0.043)
                for idx, pose in enumerate(poses):
                    ex, ey, shown = pose
                    if not shown:
                        continue
                    side = "h" if idx < 5 else "a"
                    col = QColor(colors[0] if side == "h" else colors[1])
                    if not col.isValid():
                        col = QColor("#e8eef8")
                    px = field.left() + ex * field.width()
                    py = field.top() + ey * field.height()
                    p.setPen(QPen(QColor(240, 246, 255, 155), max(0.8, base_r * 0.18)))
                    p.setBrush(col)
                    if side == "h":
                        p.drawEllipse(QPointF(px, py), base_r, base_r)
                    else:
                        p.drawPolygon(QPolygonF([
                            QPointF(px, py - base_r), QPointF(px + base_r, py),
                            QPointF(px, py + base_r), QPointF(px - base_r, py)]))
                # ballon
                bpx = field.left() + float(bx) * field.width()
                bpy = field.top() + float(by) * field.height() - float(bz) * field.height() * 0.16
                br = max(2.0, field.height() * 0.032)
                p.setPen(Qt.NoPen); p.setBrush(QColor(0, 0, 0, 90))
                p.drawEllipse(QPointF(bpx + 1.2, bpy + 1.6), br, br * 0.8)
                p.setPen(QPen(QColor(25, 32, 45, 220), 0.9))
                p.setBrush(QColor("#fafcff"))
                p.drawEllipse(QPointF(bpx, bpy), br, br)
            # barre de progression
            bar = QRectF(pad, h - 11.0, w - pad * 2.0, 4.0)
            p.setPen(Qt.NoPen); p.setBrush(QColor(255, 255, 255, 34))
            p.drawRoundedRect(bar, 2, 2)
            p.setBrush(accent)
            p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * max(0.02, prog), bar.height()), 2, 2)
        except Exception:
            pass
        finally:
            try:
                if p is not None:
                    p.end()
            except Exception:
                pass



