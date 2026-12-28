# -*- coding: utf-8 -*-
"""Agents de joueurs : un agent stable par joueur, exigences variables et
relation à entretenir (persistée dans `meta`, clé `agent_relation_<id>`).

Module pur : aucune dépendance Qt ni accès global à la base. Les fonctions
prennent une connexion SQLite quand elles lisent/écrivent la relation.
"""
import hashlib

STYLES = {
    "exigeant": {
        "label": "Exigeant", "salary": 1.08, "fee": 1.05, "patience": "faible",
        "line": "Il défend chaque euro de son joueur et concède rarement.",
    },
    "ferme": {
        "label": "Ferme", "salary": 1.04, "fee": 1.03, "patience": "moyenne",
        "line": "Négociateur solide : il attend une offre cohérente.",
    },
    "negociateur": {
        "label": "Négociateur", "salary": 1.00, "fee": 1.00, "patience": "moyenne",
        "line": "Il cherche l'équilibre entre projet sportif et contrat.",
    },
    "arrangeant": {
        "label": "Arrangeant", "salary": 0.94, "fee": 0.97, "patience": "haute",
        "line": "Ouvert aux discussions si son joueur est bien accueilli.",
    },
    "opportuniste": {
        "label": "Opportuniste", "salary": 0.98, "fee": 1.02, "patience": "moyenne",
        "line": "Sensible au contexte : il peut pousser vers une autre piste.",
    },
}

_FIRST = ("Camille", "Sofia", "Karim", "Hugo", "Léa", "Marc", "Nadia", "Yanis",
          "Claire", "Samuel", "Inès", "Thomas", "Amandine", "Rachid", "Julie", "Étienne")
_LAST = ("Marchetti", "Bensaïd", "Dufour", "Lemaire", "Kovac", "Renaud", "Sissoko",
         "Vidal", "Perrin", "Laurent", "Moretti", "Nguyen", "Garnier", "Sylla")
_AGENCIES = ("Ligne 12 Management", "Atelier Sportif", "Cercle Mercato",
             "Next Step Agency", "Rive Gauche Sports", "Horizon Players")
_STYLE_KEYS = tuple(STYLES.keys())


def _get(row, key, default=None):
    try:
        if hasattr(row, "keys") and key in row.keys():
            value = row[key]
        else:
            value = row.get(key, default)
    except Exception:
        value = default
    return default if value is None else value


def _seed_for(player):
    raw = f"{_get(player, 'id', 0)}|{_get(player, 'first_name', '')}|{_get(player, 'last_name', '')}|{_get(player, 'club_id', 0)}"
    return int(hashlib.md5(raw.encode("utf-8")).hexdigest()[:8], 16)


def agent_for(player):
    """Profil d'agent déterministe pour un joueur (même joueur = même agent)."""
    seed = _seed_for(player)
    first = _FIRST[seed % len(_FIRST)]
    last = _LAST[(seed // 7) % len(_LAST)]
    style_key = _STYLE_KEYS[(seed // 11) % len(_STYLE_KEYS)]
    style = STYLES[style_key]
    agency = _AGENCIES[(seed // 17) % len(_AGENCIES)]
    return {
        "key": style_key,
        "name": f"{first} {last}",
        "agency": agency,
        "style": style_key,
        "style_label": style["label"],
        "style_line": style["line"],
        "patience": style["patience"],
        "base_salary_factor": float(style["salary"]),
        "base_fee_factor": float(style["fee"]),
    }


def relation_label(value):
    try:
        rel = int(value)
    except Exception:
        rel = 50
    if rel >= 75:
        return "Partenaire"
    if rel >= 60:
        return "Confiance"
    if rel >= 40:
        return "Neutre"
    if rel >= 25:
        return "Méfiante"
    return "Hostile"


def _key(player_id):
    return "agent_relation_%d" % int(player_id or 0)


def get_relation(conn, player_id):
    try:
        row = conn.execute("SELECT value FROM meta WHERE key=?", (_key(player_id),)).fetchone()
        return max(0, min(100, int(row["value"]))) if row else 50
    except Exception:
        return 50


def set_relation(conn, player_id, value):
    rel = max(0, min(100, int(value)))
    try:
        conn.execute("INSERT OR REPLACE INTO meta(key,value) VALUES(?,?)",
                     (_key(player_id), str(rel)))
    except Exception:
        pass
    return rel


def adjust_relation(conn, player_id, delta, commit=False):
    rel = set_relation(conn, player_id, get_relation(conn, player_id) + int(delta or 0))
    if commit:
        try:
            conn.commit()
        except Exception:
            pass
    return rel


def _relation_factor(relation, amplitude):
    try:
        rel = max(0, min(100, int(relation)))
    except Exception:
        rel = 50
    return 1.0 - ((rel - 50) / 100.0) * float(amplitude)


def salary_factor(player, relation=50):
    agent = agent_for(player)
    return max(0.88, min(1.14, agent["base_salary_factor"] * _relation_factor(relation, 0.08)))


def fee_factor(player, relation=50):
    agent = agent_for(player)
    return max(0.90, min(1.12, agent["base_fee_factor"] * _relation_factor(relation, 0.05)))


def salary_expectation(player, base_salary, relation=50):
    """Exigence salariale ajustée par le style de l'agent et la relation."""
    try:
        base = max(250.0, float(base_salary or 0))
    except Exception:
        base = 250.0
    return int(round(base * salary_factor(player, relation)))


def profile_line(player, relation=50):
    agent = agent_for(player)
    rel = max(0, min(100, int(relation or 0)))
    return (f"Agent : {agent['name']} • {agent['agency']} • style {agent['style_label'].lower()} "
            f"• confiance {rel}/100 ({relation_label(rel).lower()})")
