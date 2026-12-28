# -*- coding: utf-8 -*-
"""Chantier 8 — Économie & infrastructures.

Module pur (sans Qt ni accès base) : synthèse mensuelle, budget prévisionnel,
alertes financières, leviers d'exploitation (abonnements, boutique en ligne,
événement salle, billetterie dynamique) et plan de chantiers priorisé.
"""
import json
from datetime import date

ONLINE_SHOP_SETUP_COST = 30000
DIVISION_COST_SCALE = {1: 1.0, 2: 0.93, 3: 0.86, 4: 0.79, 5: 0.72, 6: 0.65}
FACILITY_PLAN_LIMIT = 8
MONTH_NAMES = ("janv.", "févr.", "mars", "avr.", "mai", "juin",
               "juil.", "août", "sept.", "oct.", "nov.", "déc.")


def _get(row, key, default=None):
    if row is None:
        return default
    try:
        if hasattr(row, "keys"):
            return row[key] if key in row.keys() else default
        return row.get(key, default)
    except Exception:
        return default


def _parse_date(value):
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value or "")[:10])
    except Exception:
        return None


def month_label(month_key):
    try:
        year, month = str(month_key).split("-")[:2]
        return f"{MONTH_NAMES[int(month) - 1]} {year}"
    except Exception:
        return str(month_key or "—")


def monthly_breakdown(rows, limit=6):
    """Recettes, dépenses et net par mois (du plus ancien au plus récent)."""
    months = {}
    for row in rows or []:
        created = str(_get(row, "created_at", "") or "")[:7]
        if len(created) != 7 or created[4] != "-":
            continue
        try:
            amount = int(_get(row, "amount", 0) or 0)
        except Exception:
            amount = 0
        entry = months.setdefault(created, {"month": created, "income": 0,
                                            "expense": 0, "net": 0, "categories": {}})
        if amount >= 0:
            entry["income"] += amount
        else:
            entry["expense"] += -amount
        entry["net"] = entry["income"] - entry["expense"]
        category = str(_get(row, "category", "") or "Autre")
        entry["categories"][category] = entry["categories"].get(category, 0) + amount
    keys = sorted(months)[-max(1, int(limit or 6)):]
    return [months[key] for key in keys]


def months_to_season_end(value):
    """Mois restants jusqu'à la clôture de saison (fin juin)."""
    day = _parse_date(value)
    if day is None:
        return 0
    if day.month <= 6:
        return max(0, 6 - day.month)
    return (12 - day.month) + 6


def budget_forecast(budget, monthly_net, months_left):
    start = int(budget or 0)
    net = int(round(monthly_net or 0))
    months = max(0, int(months_left or 0))
    end = start + net * months
    return {"start": start, "monthly_net": net, "months_left": months,
            "end_budget": end, "delta": end - start}


def finance_alerts(estimate, budget, months_left=0):
    """Alertes lisibles pour le tableau de bord financier."""
    est = estimate or {}
    budget = int(budget or 0)
    income = int(est.get("income", 0) or 0)
    expense = int(est.get("expense", 0) or 0)
    net = int(est.get("net", income - expense) or 0)
    payroll = int(est.get("payroll", 0) or 0) + int(est.get("staff", 0) or 0)
    alerts = []
    if budget < 0:
        alerts.append({"code": "negative", "level": "critical",
                       "label": "Trésorerie négative",
                       "detail": "Budget négatif : recrutement et chantiers bloqués."})
    if net < 0:
        try:
            runway = float(est.get("runway", 0.0) or 0.0)
        except Exception:
            runway = 0.0
        if budget >= 0 and runway < 3:
            alerts.append({"code": "runway", "level": "critical",
                           "label": "Trésorerie critique",
                           "detail": f"Moins de 3 mois de réserve ({runway:.1f} mois)."})
        else:
            alerts.append({"code": "deficit", "level": "warning",
                           "label": "Déficit mensuel",
                           "detail": f"Charges supérieures aux revenus de {abs(net)} €/mois."})
    if income > 0 and payroll > 0 and payroll / float(income) > 0.65:
        ratio = int(round(payroll * 100.0 / income))
        alerts.append({"code": "payroll", "level": "warning",
                       "label": "Masse salariale élevée",
                       "detail": f"Salaires joueurs + staff = {ratio} % des revenus estimés."})
    if net < 0 and months_left > 0 and budget > 0:
        projected = budget + net * int(months_left)
        if projected < 0 and not any(a["code"] in ("runway", "critical") for a in alerts):
            alerts.append({"code": "forecast", "level": "critical",
                           "label": "Budget prévisionnel négatif",
                           "detail": f"Projection fin de saison : {projected} €."})
    return alerts


def division_cost(amount, division):
    scale = DIVISION_COST_SCALE.get(max(1, min(6, int(division or 3))), 0.86)
    return max(5000, int(round(float(amount) * scale / 5000.0)) * 5000)


def online_shop_weekly(marketing_level, reputation):
    marketing = max(1, int(marketing_level or 1))
    rep = max(0, int(reputation or 20))
    return int((900 + marketing * 250 + rep * 15) // 50 * 50)


def suggested_season_ticket_price(capacity, reputation, marketing_level):
    cap = max(0, int(capacity or 0))
    rep = max(0, int(reputation or 20))
    marketing = max(1, int(marketing_level or 1))
    base = 55 + rep * 0.8 + marketing * 8 + cap / 150.0
    return int(max(40, min(260, round(base / 5.0) * 5)))


def season_ticket_offer(capacity, reputation, fan_confidence, marketing_level, price):
    """Offre d'abonnements : nombre d'abonnés et recette encaissée."""
    cap = max(0, int(capacity or 0))
    price = max(1, int(price or 0))
    if cap <= 0:
        return {"holders": 0, "revenue": 0, "price": price, "capacity": 0, "fill_pct": 0.0}
    rep = max(0.0, float(reputation if reputation is not None else 20))
    fan = max(0.0, min(100.0, float(fan_confidence if fan_confidence is not None else 55)))
    marketing = max(1, int(marketing_level or 1))
    suggested = suggested_season_ticket_price(cap, rep, marketing)
    appeal = 0.10 + rep * 0.0035 + (fan - 50) * 0.0012 + (marketing - 1) * 0.014
    price_factor = max(0.35, 1.0 - (price - suggested) / max(60.0, float(suggested) * 2.2))
    ratio = max(0.03, min(0.55, appeal * price_factor))
    holders = max(0, min(int(cap * 0.55), int(round(cap * ratio))))
    if holders < 10 and cap >= 200:
        holders = min(10, int(cap * 0.55))
    revenue = holders * price
    return {"holders": holders, "revenue": revenue, "price": price,
            "capacity": cap, "fill_pct": round(holders * 100.0 / max(1, cap), 1)}


def events_gala_offer(arena_level, marketing_level, reputation):
    """Gala / grand événement dans la salle : participants, brut, coût et net."""
    arena = max(1, int(arena_level or 1))
    marketing = max(1, int(marketing_level or 1))
    rep = max(0, int(reputation or 20))
    attendees = int(180 + arena * 55 + marketing * 20 + rep * 3)
    gross = int((14000 + arena * 3800 + marketing * 1200 + rep * 120) // 500 * 500)
    cost = int((3500 + arena * 600) // 500 * 500)
    return {"attendees": attendees, "gross": gross, "cost": cost, "net": gross - cost}


def dynamic_ticket_price(base_price, club_reputation, opponent_reputation, is_derby=False):
    """Tarif conseillé ajusté à l'attractivité de l'affiche."""
    base = int(base_price or 12)
    club_rep = int(club_reputation if club_reputation is not None else 20)
    opp_rep = int(opponent_reputation if opponent_reputation is not None else 20)
    price = base
    if is_derby:
        price += 3
    elif opp_rep >= club_rep + 10:
        price += 2
    elif opp_rep >= club_rep + 3:
        price += 1
    elif opp_rep <= club_rep - 12:
        price -= 1
    return max(5, min(40, int(price)))


# ---------------------------------------------------------------- plan de chantiers
def clean_plan_item(item):
    if not isinstance(item, dict):
        return None
    key = str(item.get("key") or "").strip()
    if not key:
        return None
    try:
        target = max(1, min(8, int(item.get("target_level") or 1)))
    except Exception:
        target = 1
    label = str(item.get("label") or key)
    return {"key": key, "label": label, "target_level": target}


def parse_facility_plan(raw):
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
    seen = set()
    for item in data:
        clean = clean_plan_item(item)
        if clean is None or clean["key"] in seen:
            continue
        seen.add(clean["key"])
        out.append(clean)
        if len(out) >= FACILITY_PLAN_LIMIT:
            break
    return out


def dump_facility_plan(items):
    clean = []
    for item in items or []:
        entry = clean_plan_item(item)
        if entry is not None:
            clean.append(entry)
    return json.dumps(clean[:FACILITY_PLAN_LIMIT], ensure_ascii=False)


def facility_plan_add(items, key, label, target_level):
    """Ajoute ou remplace un chantier dans le plan (priorité = ordre de la liste)."""
    current = parse_facility_plan(items)
    if any(item["key"] == key for item in current):
        return current, False
    if len(current) >= FACILITY_PLAN_LIMIT:
        return current, None
    current.append({"key": key, "label": str(label or key), "target_level": int(target_level or 1)})
    return current, True


def facility_plan_move(items, index, delta):
    current = parse_facility_plan(items)
    try:
        idx = int(index)
    except Exception:
        return current
    new_idx = max(0, min(len(current) - 1, idx + int(delta)))
    if 0 <= idx < len(current) and new_idx != idx:
        current[idx], current[new_idx] = current[new_idx], current[idx]
    return current


def facility_plan_remove(items, index):
    current = parse_facility_plan(items)
    try:
        idx = int(index)
    except Exception:
        return current
    if 0 <= idx < len(current):
        current.pop(idx)
    return current
