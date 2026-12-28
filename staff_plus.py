# -*- coding: utf-8 -*-
"""Chantier 7 — Staff & entraînement : semaines types, charge par joueur,
alertes blessure/fatigue, fiches de rôle et synthèse des délégations.

Module pur (sans Qt ni accès base) : les constantes et calculs sont partagés
entre le moteur, l'interface et les tests.
"""
import json

ACTIVITY_KEYS = ("Technique", "Finition", "Défense", "Physique",
                 "Tactique", "Récupération", "Repos", "")
INTENSITY_KEYS = ("Faible", "Normale", "Élevée")
TEMPLATE_LIMIT = 8
TEMPLATE_NAME_MIN = 3
TEMPLATE_NAME_MAX = 32
TRAINING_LOAD_POINTS = {"Faible": 1, "Normale": 2, "Élevée": 3}
TRAINING_LOAD_FACTORS = {"Repos": 0.0, "Récupération": 0.3}
LOAD_MAX_RAW = 21.0

# Missions concrètes de chaque rôle (fiche de rôle lisible dans la page Staff).
STAFF_ROLE_MISSIONS = {
    "scout_staff_hired": (
        "Évalue les joueurs du marché et alimente les rapports de scouting.",
        "Révèle attributs et potentiel des cibles suivies.",
        "Mise à niveau immédiate au tarif officiel du scouting.",
    ),
    "physio_hired": (
        "Ouvre des protocoles de soin individuels chaque jour.",
        "Réduit les jours d'indisponibilité et fait remonter la forme.",
        "Chaque niveau augmente les jours soignés et la réussite du protocole.",
    ),
    "preparateur_physique_hired": (
        "Planifie automatiquement la semaine d'entraînement quand elle est vide.",
        "Accélère la progression à l'entraînement (+10 % par niveau).",
        "Réduit aussi le risque de blessure à l'effort.",
    ),
    "comptable_hired": (
        "Négocie la paie du staff et place la trésorerie disponible.",
        "Verse un placement mensuel tant que le budget reste positif.",
        "Rend le poste rentable dès le premier niveau.",
    ),
    "directeur_sportif_hired": (
        "Pilote plusieurs dossiers de shortlist chaque lundi.",
        "Fait progresser la connaissance des cibles les moins connues.",
        "Couvre davantage de cibles à chaque niveau.",
    ),
    "adjoint_hired": (
        "Encadre la récupération quotidienne de l'effectif.",
        "Peut prendre en charge causeries, interview et composition du cinq.",
        "Rédige le compte-rendu hebdomadaire des tâches déléguées.",
    ),
    "marketing_hired": (
        "Développe l'image du club et fait monter la réputation chaque lundi.",
        "Effet cumulé avec les résultats sportifs et les infrastructures.",
        "Gagne en impact à chaque niveau de formation.",
    ),
    "architecte_hired": (
        "Supervise les chantiers d'infrastructure du club.",
        "Allège les devis et raccourcit les délais de livraison.",
        "Ajoute une place de chantier simultanée par niveau.",
    ),
}

STAFF_FORMATION_NOTES = {
    "scout_staff_hired": "Mise à niveau immédiate : le nouveau niveau s'applique dès le paiement.",
    "preparateur_physique_hired": "Formation continue : paiement immédiat, effet renforcé à l'échéance.",
    "adjoint_hired": "Formation continue : un seul membre du staff se forme à la fois.",
}


def normalize_template_name(name):
    return " ".join(str(name or "").split()).strip()


def validate_template_name(name, existing=()):
    """Renvoie (nom_nettoyé, None) ou (None, message d'erreur)."""
    clean = normalize_template_name(name)
    if len(clean) < TEMPLATE_NAME_MIN:
        return None, f"Le nom du modèle doit contenir au moins {TEMPLATE_NAME_MIN} caractères."
    if len(clean) > TEMPLATE_NAME_MAX:
        return None, f"Le nom du modèle est limité à {TEMPLATE_NAME_MAX} caractères."
    lowered = {normalize_template_name(x).lower() for x in (existing or ())}
    if clean.lower() in lowered:
        return None, "Un modèle porte déjà ce nom."
    return clean, None


def clean_pattern(pattern):
    """Normalise une semaine de 7 jours en paires [activité, intensité]."""
    out = []
    for index in range(7):
        try:
            activity, intensity = pattern[index]
        except Exception:
            activity, intensity = "", "Normale"
        activity = str(activity or "")
        intensity = str(intensity or "Normale")
        if activity not in ACTIVITY_KEYS:
            activity = ""
        if intensity not in INTENSITY_KEYS:
            intensity = "Normale"
        if not activity:
            intensity = "Faible"
        elif activity in ("Repos", "Récupération"):
            intensity = "Faible"
        out.append([activity, intensity])
    return out


def template_load(pattern):
    """Charge brute et note /20 d'une semaine type."""
    raw = 0.0
    for activity, intensity in clean_pattern(pattern):
        raw += TRAINING_LOAD_POINTS.get(intensity, 2) * TRAINING_LOAD_FACTORS.get(activity, 1.0)
    note = max(0, min(20, int(round(raw / LOAD_MAX_RAW * 20))))
    return raw, note


def template_summary(pattern):
    clean = clean_pattern(pattern)
    sessions = sum(1 for activity, _intensity in clean if activity and activity != "Repos")
    _raw, load20 = template_load(clean)
    return {"sessions": sessions, "load20": load20}


def parse_templates(raw):
    """Lit la persistance meta (JSON ou liste) et renvoie une liste propre."""
    if raw in (None, ""):
        return []
    data = raw
    if isinstance(raw, str):
        try:
            data = json.loads(raw)
        except Exception:
            return []
    if not isinstance(data, list):
        return []
    out = []
    for item in data:
        if not isinstance(item, dict):
            continue
        name = normalize_template_name(item.get("name"))
        if not name:
            continue
        pattern = clean_pattern(item.get("pattern") or [])
        out.append({"name": name, "pattern": pattern,
                    "summary": template_summary(pattern)})
        if len(out) >= TEMPLATE_LIMIT:
            break
    return out


def dump_templates(templates):
    clean = []
    for item in templates or []:
        name = normalize_template_name(item.get("name"))
        if not name:
            continue
        clean.append({"name": name, "pattern": clean_pattern(item.get("pattern") or [])})
    return json.dumps(clean, ensure_ascii=False)


def upsert_template(templates, name, pattern):
    """Ajoute ou remplace un modèle par son nom (insensible à la casse)."""
    clean_name = normalize_template_name(name)
    clean_pattern_ = clean_pattern(pattern)
    out = [dict(item) for item in (templates or [])]
    for item in out:
        if normalize_template_name(item.get("name")).lower() == clean_name.lower():
            item["name"] = clean_name
            item["pattern"] = clean_pattern_
            return out, False
    if len(out) >= TEMPLATE_LIMIT:
        return out, None
    out.append({"name": clean_name, "pattern": clean_pattern_})
    return out, True


def delete_template(templates, name):
    target = normalize_template_name(name).lower()
    out = [dict(item) for item in (templates or [])
           if normalize_template_name(item.get("name")).lower() != target]
    return out, len(out) != len(templates or [])


def player_load_index(team_load, age, condition, injury_days=0):
    """Charge hebdomadaire estimée d'un joueur (0..20) selon âge et forme."""
    try:
        base = max(0.0, min(20.0, float(team_load or 0)))
    except Exception:
        base = 0.0
    try:
        age_i = int(age or 24)
    except Exception:
        age_i = 24
    try:
        cond = max(0.0, min(100.0, float(condition if condition is not None else 100)))
    except Exception:
        cond = 100.0
    try:
        inj = int(injury_days or 0)
    except Exception:
        inj = 0
    if inj > 0:
        return 0
    factor = 1.08 if age_i <= 18 else 1.10 if age_i >= 30 else 1.0
    if cond < 55:
        factor += 0.15
    elif cond < 75:
        factor += 0.05
    elif cond >= 95:
        factor -= 0.05
    return max(0, min(20, int(round(base * factor))))


def player_load_alert(load, age, condition, injury_days=0):
    """Statut lisible et conseil pour un joueur : (code, couleur, conseil)."""
    try:
        cond = max(0.0, min(100.0, float(condition if condition is not None else 100)))
    except Exception:
        cond = 100.0
    try:
        inj = int(injury_days or 0)
    except Exception:
        inj = 0
    try:
        age_i = int(age or 24)
    except Exception:
        age_i = 24
    load = int(load or 0)
    if inj > 0:
        return "BLESSÉ", "#e0a07a", "Blessure en cours : aucun travail avant le retour."
    if cond < 45:
        return "FATIGUE", "#e0838f", "Forme très basse : repos ou récupération conseillés."
    if load >= 17 and cond < 70:
        return "SURCHARGE", "#e0838f", "Charge élevée sur une forme moyenne : risque de blessure."
    if load >= 18:
        return "CHARGE HAUTE", "#d9b46a", "Charge très élevée cette semaine : surveille la récupération."
    if age_i >= 30 and load >= 15 and cond < 75:
        return "VIGILANCE", "#d9b46a", "Vétéran : allège sa charge ou ajoute une récupération."
    if age_i <= 18 and load >= 16:
        return "JEUNE", "#d9b46a", "Jeune joueur : évite les blocs intenses répétés."
    return "OK", "#8fc4a8", "Charge adaptée à sa forme et à son âge."


def team_player_loads(players, team_load):
    """Liste triée (alertes d'abord) des charges/alertes individuelles."""
    rows = []
    for player in players or []:
        if hasattr(player, "keys"):
            get = lambda key, default=None: player[key] if key in player.keys() else default
        else:
            get = lambda key, default=None: player.get(key, default)
        age = get("age", 24)
        condition = get("condition", 100)
        injury_days = get("injury_days", 0)
        load = player_load_index(team_load, age, condition, injury_days)
        status, color, advice = player_load_alert(load, age, condition, injury_days)
        rows.append({
            "id": int(get("id", 0) or 0),
            "name": f"{get('first_name', '')} {get('last_name', '')}".strip() or "Joueur",
            "age": int(age or 24),
            "condition": int(condition if condition is not None else 100),
            "injury_days": int(injury_days or 0),
            "load": load,
            "status": status,
            "color": color,
            "advice": advice,
            "alert": status != "OK",
        })
    order = {"BLESSÉ": 0, "FATIGUE": 1, "SURCHARGE": 2, "CHARGE HAUTE": 3,
             "VIGILANCE": 4, "JEUNE": 5, "OK": 6}
    rows.sort(key=lambda row: (order.get(row["status"], 9), -row["load"], row["name"]))
    return rows


def alerts_summary(loads):
    """Résumé texte des alertes pour les bandeaux et messages."""
    alerts = [row for row in (loads or []) if row.get("alert")]
    if not alerts:
        return {"count": 0, "names": [], "text": "Aucune alerte fatigue ou blessure cette semaine."}
    names = [f"{row['name']} ({row['status'].lower()})" for row in alerts[:4]]
    extra = len(alerts) - len(names)
    suffix = f" +{extra}" if extra > 0 else ""
    text = f"{len(alerts)} alerte(s) : {', '.join(names)}{suffix}."
    return {"count": len(alerts), "names": [row["name"] for row in alerts],
            "text": text, "first_advice": alerts[0]["advice"]}


def role_missions(meta_key):
    return tuple(STAFF_ROLE_MISSIONS.get(meta_key, ("Rôle du personnel du club.",)))
