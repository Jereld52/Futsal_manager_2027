# -*- coding: utf-8 -*-
"""Parcours des jeunes : plans de progression, tuteurs et narration des promotions.

Module pur (sans Qt ni accès base) : les plans modulent les poids d'attributs
du développement hebdomadaire, les tuteurs ajoutent un petit bonus de
progression et les promotions reçoivent un libellé narratif selon l'aléa de
la génération.
"""

YOUTH_PLANS = {
    "equilibre": {
        "label": "Équilibré",
        "short": "Progression générale",
        "description": "Développe l'ensemble du profil sans forcer un attribut.",
        "weights": {},
        "growth": 0.0,
        "focus_attrs": (),
    },
    "technique": {
        "label": "Technique & passe",
        "short": "Technique, passe, dribble",
        "description": "Priorité au toucher de balle, à la passe et au dribble.",
        "weights": {"technique": 2.0, "passing": 1.8, "dribble": 1.5},
        "growth": 0.03,
        "focus_attrs": ("technique", "passing", "dribble"),
    },
    "physique": {
        "label": "Physique & endurance",
        "short": "Endurance, vitesse, défense",
        "description": "Priorité à l'endurance, à la vitesse et au travail défensif.",
        "weights": {"stamina": 2.0, "speed": 1.8, "defense": 1.4},
        "growth": 0.03,
        "focus_attrs": ("stamina", "speed", "defense"),
    },
    "mental": {
        "label": "Mental & placement",
        "short": "Placement, finition, intelligence",
        "description": "Priorité au placement, à la lecture du jeu et à la finition.",
        "weights": {"positioning": 2.0, "finishing": 1.5, "passing": 1.3},
        "growth": 0.025,
        "focus_attrs": ("positioning", "finishing", "passing"),
    },
}

TUTOR_MIN_AGE = 24
TUTOR_GROWTH_BONUS = 0.04


def normalize_plan(key):
    key = str(key or "equilibre").strip().lower()
    return key if key in YOUTH_PLANS else "equilibre"


def plan_info(key):
    return YOUTH_PLANS[normalize_plan(key)]


def apply_plan_to_weights(attr_plan, plan_key):
    """Renforce les poids des attributs ciblés par le plan choisi."""
    key = normalize_plan(plan_key)
    weights = YOUTH_PLANS[key]["weights"]
    if not weights:
        return tuple(attr_plan)
    out = [(attr, float(w) * float(weights.get(attr, 1.0))) for attr, w in attr_plan]
    present = {attr for attr, _w in out}
    for attr, mult in weights.items():
        if attr not in present:
            out.append((attr, 0.18 * float(mult)))
    return tuple(out)


def plan_growth_bonus(plan_key):
    return float(YOUTH_PLANS[normalize_plan(plan_key)]["growth"])


def tutor_growth_bonus(valid=True):
    return TUTOR_GROWTH_BONUS if valid else 0.0


def promotion_mood(class_shift):
    try:
        shift = float(class_shift or 0.0)
    except Exception:
        shift = 0.0
    if shift >= 0.35:
        return "Année faste"
    if shift <= -0.35:
        return "Année creuse"
    return "Génération équilibrée"


def promotion_status(players, at_club, max_level, max_potential):
    """Statut narratif d'une promotion à partir de son état actuel."""
    if not players:
        return "Promotion dispersée", "neutral"
    if max_potential and max_level >= max(15.0, float(max_potential) - 1.0):
        return "Pépite confirmée", "success"
    if max_level >= 12.0 or any(int(p.get("age") or 0) >= 20 for p in players if p):
        return "Réussite", "success"
    if at_club:
        return "En formation", "progress"
    return "Départ / échec", "neutral"
