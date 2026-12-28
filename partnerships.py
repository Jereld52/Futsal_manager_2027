# -*- coding: utf-8 -*-
"""Partenariats entre clubs : prêts facilités et aide financière directe.

Un club partenaire (3 maximum) peut recevoir les jeunes du manager en prêt
avec un accord prioritaire, prêter ses propres jeunes plus facilement, et
recevoir une aide financière (25k / 50k / 100k €) qui renforce la relation et
la réputation du club mécène. Toutes les fonctions travaillent sur une
connexion sqlite existante (pas de commit ici) pour rester testables.
"""
from __future__ import annotations

from datetime import date

MAX_PARTNERS = 3
PARTNER_KINDS = {
    "sportif": {
        "label": "Sportif",
        "short": "SPORTIF",
        "desc": "Prêts facilités dans les deux sens : tes jeunes partent en priorité chez ce club et il prête plus volontiers ses joueurs.",
    },
    "financier": {
        "label": "Financier",
        "short": "FINANCIER",
        "desc": "Mécénat : aide financière directe (25k/50k/100k €) pour soutenir le club partenaire, avec un bonus de réputation.",
    },
    "complet": {
        "label": "Complet",
        "short": "COMPLET",
        "desc": "Partenariat complet : prêts facilités dans les deux sens ET aide financière possible.",
    },
}
AID_AMOUNTS = (25000, 50000, 100000)
AID_COOLDOWN_DAYS = 7
AID_RELATION_GAIN = 6
AID_REPUTATION_GAIN = 1
AID_REPUTATION_BONUS = 2  # partenariats financier / complet
LOAN_RELATION_GAIN = 4

# AIDE ANNUELLE FIXE : intégrée au partenariat, versée automatiquement à
# chaque fin de saison par le plus grand club au profit du plus petit.
# Montant de base selon la division du grand club, majoré de 15 % par division
# d'écart, et pondéré par le type de partenariat.
ANNUAL_AID_BASE = {1: 90000, 2: 60000, 3: 40000, 4: 28000}
ANNUAL_AID_KIND_FACTOR = {"sportif": 0.75, "financier": 1.25, "complet": 1.0}
ANNUAL_AID_RELATION_GAIN = 4
ANNUAL_AID_REPUTATION = {"sportif": 1, "financier": 2, "complet": 2}
RECOMMENDED_CLUBS_LIMIT = 10

_SCHEMA = """CREATE TABLE IF NOT EXISTS club_partnership(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    partner_club_id INTEGER NOT NULL UNIQUE,
    kind TEXT NOT NULL DEFAULT 'sportif',
    relation INTEGER NOT NULL DEFAULT 55,
    total_aid INTEGER NOT NULL DEFAULT 0,
    loans_sent INTEGER NOT NULL DEFAULT 0,
    loans_received INTEGER NOT NULL DEFAULT 0,
    started_date TEXT NOT NULL DEFAULT '',
    last_aid_date TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT '',
    annual_aid INTEGER NOT NULL DEFAULT 0,
    aid_direction TEXT NOT NULL DEFAULT '',
    last_aid_season INTEGER NOT NULL DEFAULT 0
)"""

_EXTRA_COLUMNS = (
    ("annual_aid", "INTEGER NOT NULL DEFAULT 0"),
    ("aid_direction", "TEXT NOT NULL DEFAULT ''"),
    ("last_aid_season", "INTEGER NOT NULL DEFAULT 0"),
)


def annual_aid_preview(manager_division, manager_reputation, partner_division, partner_reputation, kind="sportif"):
    """(montant annuel fixe, sens) d'un partenariat.

    sens = "in"  : le club partenaire (le plus grand) verse l'aide au club du
                   manager (le plus petit) chaque fin de saison ;
    sens = "out" : le club du manager (le plus grand) verse l'aide au club
                   partenaire (le plus petit) chaque fin de saison ;
    sens = ""    : pas d'aide automatique (clubs de même niveau, ou grand club
                   en division 5-6 sans marge).
    """
    try:
        md = max(1, min(6, int(manager_division or 3)))
        pd = max(1, min(6, int(partner_division or 3)))
        mr = int(manager_reputation or 0)
        pr = int(partner_reputation or 0)
    except Exception:
        return 0, ""
    if md == pd and mr == pr:
        return 0, ""
    manager_big = (md < pd) or (md == pd and mr > pr)
    if md == pd and abs(mr - pr) < 15:
        return 0, ""  # même division, réputation proche : pas de mécénat automatique
    big_div = min(md, pd)
    base = ANNUAL_AID_BASE.get(big_div)
    if not base:
        return 0, ""
    gap = abs(md - pd)
    factor = float(ANNUAL_AID_KIND_FACTOR.get(str(kind or "sportif").lower(), 1.0))
    amount = int(round(base * factor * (1.0 + 0.15 * max(0, gap - 1)) / 1000.0)) * 1000
    if amount <= 0:
        return 0, ""
    return amount, ("out" if manager_big else "in")


def _get(row, key, default=None):
    if row is None:
        return default
    try:
        value = row[key]
    except Exception:
        try:
            value = row.get(key, default)
        except Exception:
            value = default
    return default if value is None else value


def ensure_schema(conn):
    try:
        conn.execute(_SCHEMA)
    except Exception:
        pass
    try:
        cols = {str(r[1]) for r in conn.execute("PRAGMA table_info(club_partnership)").fetchall()}
        for name, decl in _EXTRA_COLUMNS:
            if name not in cols:
                conn.execute(f"ALTER TABLE club_partnership ADD COLUMN {name} {decl}")
    except Exception:
        pass


def _parse_day(value):
    try:
        return date.fromisoformat(str(value or "")[:10])
    except Exception:
        return None


def partnership_rows(conn):
    """Partenariats actifs enrichis des infos du club partenaire."""
    ensure_schema(conn)
    try:
        return conn.execute(
            """SELECT cp.*, c.name club_name, c.division club_division,
                      c.reputation club_reputation, c.budget club_budget,
                      (SELECT COUNT(*) FROM player p
                        WHERE p.club_id=c.id AND COALESCE(p.is_free_agent,0)=0
                          AND COALESCE(p.retired,0)=0) squad_count,
                      (SELECT COUNT(*) FROM player p
                        WHERE p.club_id=c.id AND COALESCE(p.is_free_agent,0)=0
                          AND COALESCE(p.retired,0)=0 AND p.age<=24
                          AND COALESCE(p.loan_from_club,0)=0
                          AND COALESCE(p.contract_years,0)>1) loanable_count
               FROM club_partnership cp JOIN club c ON c.id=cp.partner_club_id
               ORDER BY cp.relation DESC, c.division ASC, c.name ASC""").fetchall()
    except Exception:
        return []


def get_partnership(conn, partner_club_id):
    ensure_schema(conn)
    try:
        return conn.execute(
            "SELECT * FROM club_partnership WHERE partner_club_id=?",
            (int(partner_club_id),)).fetchone()
    except Exception:
        return None


def available_clubs(conn):
    """Clubs IA pouvant encore signer un partenariat (hors partenaires)."""
    ensure_schema(conn)
    try:
        return conn.execute(
            """SELECT c.id, c.name, c.division, c.reputation, c.budget,
                      (SELECT COUNT(*) FROM player p
                        WHERE p.club_id=c.id AND COALESCE(p.is_free_agent,0)=0
                          AND COALESCE(p.retired,0)=0) squad_count
               FROM club c
               WHERE c.id<>1
                 AND c.id NOT IN (SELECT partner_club_id FROM club_partnership)
               ORDER BY c.division ASC, c.reputation DESC, c.name ASC""").fetchall()
    except Exception:
        return []


def recommended_clubs(conn, limit=RECOMMENDED_CLUBS_LIMIT):
    """Courte liste de clubs à proposer au manager, selon son niveau.

    - Petit club (L4-L6) : d'abord les grands clubs (L1-L3) susceptibles de
      l'aider (aide annuelle fixe), puis des clubs de son niveau ;
    - Gros club (L1-L2) : d'abord des petits clubs (L4-L6) à parrainer, puis
      des clubs de son niveau ;
    - Club intermédiaire (L3) : les grands clubs qui peuvent aider puis les
      petits clubs à parrainer.
    Au plus `limit` clubs : la liste reste courte et lisible dans le dialogue.
    """
    ensure_schema(conn)
    try:
        me = conn.execute("SELECT division, reputation FROM club WHERE id=1").fetchone()
    except Exception:
        me = None
    md = max(1, min(6, int((me["division"] if me else 3) or 3)))
    try:
        cands = list(available_clubs(conn))
    except Exception:
        cands = []
    def div(c):
        try: return max(1, min(6, int(c["division"] or md)))
        except Exception: return md
    def rep(c):
        try: return int(c["reputation"] or 0)
        except Exception: return 0
    if md >= 4:
        ordered = (sorted([c for c in cands if div(c) < md], key=lambda c: (div(c), -rep(c)))
                   + sorted([c for c in cands if div(c) == md], key=lambda c: -rep(c))
                   + sorted([c for c in cands if div(c) > md], key=lambda c: -div(c)))
    elif md <= 2:
        ordered = (sorted([c for c in cands if div(c) > md], key=lambda c: (-div(c), rep(c)))
                   + sorted([c for c in cands if div(c) == md], key=lambda c: -rep(c))
                   + sorted([c for c in cands if div(c) < md], key=lambda c: (div(c), -rep(c))))
    else:
        ordered = (sorted([c for c in cands if div(c) < md], key=lambda c: (div(c), -rep(c)))
                   + sorted([c for c in cands if div(c) > md], key=lambda c: (-div(c), rep(c)))
                   + sorted([c for c in cands if div(c) == md], key=lambda c: -rep(c)))
    seen = set(); out = []
    for c in ordered:
        try: cid = int(c["id"])
        except Exception: continue
        if cid in seen:
            continue
        seen.add(cid); out.append(c)
        if len(out) >= max(1, int(limit)):
            break
    return out


def create_partnership(conn, partner_club_id, kind="sportif", today=""):
    """Crée un partenariat (retourne (ok, message))."""
    ensure_schema(conn)
    kind = str(kind or "sportif").strip().lower()
    if kind not in PARTNER_KINDS:
        return False, "Type de partenariat inconnu."
    try:
        pid = int(partner_club_id)
    except Exception:
        return False, "Choisis un club valide."
    if pid == 1:
        return False, "Impossible de créer un partenariat avec son propre club."
    club = conn.execute("SELECT id,name,division,reputation FROM club WHERE id=?", (pid,)).fetchone()
    if not club:
        return False, "Ce club n'existe pas."
    if get_partnership(conn, pid):
        return False, f"{club['name']} est déjà partenaire du club."
    count = int(conn.execute("SELECT COUNT(*) n FROM club_partnership").fetchone()["n"] or 0)
    if count >= MAX_PARTNERS:
        return False, f"{MAX_PARTNERS} partenariats maximum : mets fin à un partenariat avant d'en créer un autre."
    me = conn.execute("SELECT division,reputation FROM club WHERE id=1").fetchone()
    annual_aid, aid_direction = annual_aid_preview(
        int(_get(me, "division", 3) or 3), int(_get(me, "reputation", 20) or 20),
        int(_get(club, "division", 3) or 3), int(_get(club, "reputation", 20) or 20), kind)
    conn.execute(
        """INSERT INTO club_partnership(partner_club_id,kind,relation,total_aid,
                                        loans_sent,loans_received,started_date,last_aid_date,created_at,
                                        annual_aid,aid_direction,last_aid_season)
           VALUES(?,?,?,0,0,0,?,'',?,?,?,0)""",
        (pid, kind, 55, str(today or ""), str(today or ""), int(annual_aid), str(aid_direction or "")))
    msg = (f"Partenariat {PARTNER_KINDS[kind]['label'].lower()} signé avec {club['name']} "
           f"(Ligue {int(_get(club, 'division', 0) or 0) or '—'}).")
    if annual_aid > 0:
        if aid_direction == "in":
            msg += f" Aide annuelle fixe : {annual_aid:,} €/an versés par le partenaire.".replace(",", " ")
        else:
            msg += f" Aide annuelle fixe : {annual_aid:,} €/an versés au club partenaire.".replace(",", " ")
    return True, msg


def process_partnership_annual_aid(conn, season, today=""):
    """Verse, à chaque fin de saison, l'aide annuelle fixe des partenariats.

    Le plus grand club (division/réputation supérieure) verse le montant fixe
    au plus petit, automatiquement et une seule fois par saison (colonne
    last_aid_season). Retourne la liste des versements effectués.
    """
    ensure_schema(conn)
    results = []
    try:
        from app import add_news, career_timestamp
    except Exception:
        add_news = None
        career_timestamp = None
    try:
        stamp = career_timestamp(conn) if career_timestamp else str(today or "")
    except Exception:
        stamp = str(today or "")
    rows = partnership_rows(conn)
    me = conn.execute("SELECT division,reputation FROM club WHERE id=1").fetchone()
    md = int(_get(me, "division", 3) or 3); mr = int(_get(me, "reputation", 20) or 20)
    for row in rows:
        pid = int(row["partner_club_id"])
        kind = str(_get(row, "kind", "sportif") or "sportif")
        aid = int(_get(row, "annual_aid", 0) or 0)
        direction = str(_get(row, "aid_direction", "") or "")
        if aid <= 0 or direction not in ("in", "out"):
            # Migration douce (vieux partenariats) : calcule et enregistre.
            aid, direction = annual_aid_preview(md, mr, int(row["club_division"] or 3),
                                                int(row["club_reputation"] or 20), kind)
            if aid > 0 and direction in ("in", "out"):
                conn.execute("UPDATE club_partnership SET annual_aid=?, aid_direction=? WHERE id=?",
                             (int(aid), direction, int(row["id"])))
            else:
                continue
        if int(_get(row, "last_aid_season", 0) or 0) == int(season):
            continue
        name = str(row["club_name"] or pid)
        try:
            if direction == "in":
                pbud = int(conn.execute("SELECT budget FROM club WHERE id=?", (pid,)).fetchone()["budget"] or 0)
                if pbud < aid:
                    continue
                conn.execute("UPDATE club SET budget=budget-? WHERE id=?", (aid, pid))
                conn.execute("UPDATE club SET budget=budget+? WHERE id=1", (aid,))
                conn.execute("UPDATE club_partnership SET total_aid=total_aid+?, relation=MIN(100,relation+?), last_aid_season=? WHERE id=?",
                             (aid, ANNUAL_AID_RELATION_GAIN, int(season), int(row["id"])))
                try:
                    conn.execute("INSERT INTO finance_tx(club_id,label,amount,created_at,category) VALUES(1,?,?,?,?)",
                                 (f"Partenariat — aide annuelle de {name}", aid, stamp, "Partenariat"))
                except Exception:
                    pass
                if add_news:
                    try:
                        add_news(conn, "Partenariat", f"{name} verse son aide annuelle de {aid:,} € au club (partenariat {kind}).".replace(",", " "))
                    except Exception:
                        pass
                results.append({"partner_id": pid, "amount": aid, "direction": "in"})
            else:
                mbud = int(conn.execute("SELECT budget FROM club WHERE id=1").fetchone()["budget"] or 0)
                if mbud < aid:
                    if add_news:
                        try:
                            add_news(conn, "Partenariat", f"Aide annuelle à {name} non versée : trésorerie insuffisante.")
                        except Exception:
                            pass
                    continue
                rep_gain = int(ANNUAL_AID_REPUTATION.get(kind, 1))
                conn.execute("UPDATE club SET budget=budget-? WHERE id=1", (aid,))
                conn.execute("UPDATE club SET budget=budget+? WHERE id=?", (aid, pid))
                conn.execute("UPDATE club SET reputation=MIN(100,reputation+?) WHERE id=1", (rep_gain,))
                conn.execute("UPDATE club_partnership SET total_aid=total_aid+?, relation=MIN(100,relation+?), last_aid_season=? WHERE id=?",
                             (aid, ANNUAL_AID_RELATION_GAIN, int(season), int(row["id"])))
                try:
                    conn.execute("INSERT INTO finance_tx(club_id,label,amount,created_at,category) VALUES(1,?,?,?,?)",
                                 (f"Partenariat — aide annuelle à {name}", -aid, stamp, "Partenariat"))
                except Exception:
                    pass
                if add_news:
                    try:
                        add_news(conn, "Partenariat", f"Aide annuelle de {aid:,} € versée à {name} (mécénat, réputation +{rep_gain}).".replace(",", " "))
                    except Exception:
                        pass
                results.append({"partner_id": pid, "amount": aid, "direction": "out"})
        except Exception:
            continue
    return results


def end_partnership(conn, partner_club_id):
    ensure_schema(conn)
    row = get_partnership(conn, partner_club_id)
    if not row:
        return False, "Aucun partenariat actif avec ce club."
    name = ""
    try:
        club = conn.execute("SELECT name FROM club WHERE id=?", (int(partner_club_id),)).fetchone()
        name = str(club["name"]) if club else str(partner_club_id)
    except Exception:
        name = str(partner_club_id)
    conn.execute("DELETE FROM club_partnership WHERE id=?", (int(row["id"]),))
    return True, f"Partenariat terminé avec {name}."


def loan_priority_partner_ids(conn):
    """Clubs partenaires dont les prêts sont facilités (sportif / complet)."""
    ensure_schema(conn)
    try:
        rows = conn.execute("SELECT partner_club_id,kind FROM club_partnership").fetchall()
        return {int(r["partner_club_id"]) for r in rows
                if str(r["kind"] or "") in ("sportif", "complet")}
    except Exception:
        return set()


def is_loan_priority(conn, partner_club_id):
    try:
        return int(partner_club_id) in loan_priority_partner_ids(conn)
    except Exception:
        return False


def record_loan_sent(conn, partner_club_id):
    """Un jeune du manager part en prêt chez le partenaire."""
    ensure_schema(conn)
    row = get_partnership(conn, partner_club_id)
    if not row:
        return
    try:
        conn.execute(
            "UPDATE club_partnership SET loans_sent=loans_sent+1, relation=MIN(100,relation+?) WHERE id=?",
            (LOAN_RELATION_GAIN, int(row["id"])))
    except Exception:
        pass


def record_loan_received(conn, partner_club_id):
    """Un joueur du partenaire arrive en prêt chez le manager."""
    ensure_schema(conn)
    row = get_partnership(conn, partner_club_id)
    if not row:
        return
    try:
        conn.execute(
            "UPDATE club_partnership SET loans_received=loans_received+1, relation=MIN(100,relation+?) WHERE id=?",
            (LOAN_RELATION_GAIN, int(row["id"])))
    except Exception:
        pass


def send_financial_aid(conn, partner_club_id, amount, today=""):
    """Verse une aide financière au club partenaire. Retourne (ok, message)."""
    ensure_schema(conn)
    row = get_partnership(conn, partner_club_id)
    club = conn.execute("SELECT id,name,budget,reputation FROM club WHERE id=?",
                        (int(partner_club_id),)).fetchone() if partner_club_id else None
    if not row or not club:
        return False, "Aucun partenariat actif avec ce club."
    try:
        amount = int(amount)
    except Exception:
        return False, "Montant d'aide invalide."
    if amount <= 0:
        return False, "Montant d'aide invalide."
    host = conn.execute("SELECT budget,reputation FROM club WHERE id=1").fetchone()
    budget = int(_get(host, "budget", 0) or 0)
    if budget < amount:
        return False, (f"Budget insuffisant : il manque {amount - budget:,} € pour verser cette aide.".replace(",", " "))
    last = _parse_day(row["last_aid_date"] if "last_aid_date" in row.keys() else "")
    cur = _parse_day(today)
    if last and cur:
        elapsed = (cur - last).days
        if 0 <= elapsed < AID_COOLDOWN_DAYS:
            return False, (f"Une aide vient d'être versée à {club['name']} : "
                           f"reviens dans {AID_COOLDOWN_DAYS - elapsed} jour(s).")
    kind = str(_get(row, "kind", "sportif") or "sportif")
    rep_gain = AID_REPUTATION_BONUS if kind in ("financier", "complet") else AID_REPUTATION_GAIN
    conn.execute("UPDATE club SET budget=budget-? WHERE id=1", (amount,))
    conn.execute("UPDATE club SET budget=budget+? WHERE id=?", (amount, int(partner_club_id)))
    conn.execute("UPDATE club SET reputation=MIN(100,reputation+?) WHERE id=1", (rep_gain,))
    conn.execute(
        "UPDATE club_partnership SET total_aid=total_aid+?, relation=MIN(100,relation+?), last_aid_date=? WHERE id=?",
        (amount, AID_RELATION_GAIN, str(today or ""), int(row["id"])))
    label = f"Partenariat — aide à {club['name']}"
    try:
        from app import career_timestamp
        stamp = career_timestamp(conn)
    except Exception:
        stamp = str(today or "")
    try:
        conn.execute(
            "INSERT INTO finance_tx(club_id,label,amount,created_at,category) VALUES(1,?,?,?,?)",
            (label, -amount, stamp, "Partenariat"))
    except Exception:
        try:
            conn.execute(
                "INSERT INTO finance_tx(club_id,label,amount,created_at) VALUES(1,?,?,?)",
                (label, -amount, stamp))
        except Exception:
            pass
    return True, (f"Partenariat : aide de {amount:,} € versée à {club['name']} • réputation +{rep_gain} "
                  f"• relation +{AID_RELATION_GAIN}.").replace(",", " ")


def loan_targets(conn, limit=40):
    """Jeunes prêtables des clubs partenaires (pour un prêt entrant)."""
    ensure_schema(conn)
    rows = partnership_rows(conn)
    if not rows:
        return []
    ids = [int(r["partner_club_id"]) for r in rows]
    marks = ",".join("?" for _ in ids)
    try:
        return conn.execute(
            f"""SELECT p.*, c.name partner_name, c.division partner_division
                FROM player p JOIN club c ON c.id=p.club_id
                WHERE p.club_id IN ({marks})
                  AND COALESCE(p.is_free_agent,0)=0 AND COALESCE(p.retired,0)=0
                  AND COALESCE(p.loan_from_club,0)=0
                  AND COALESCE(p.contract_years,0)>1
                  AND p.age<=24
                ORDER BY c.division ASC, p.age ASC, p.last_name ASC
                LIMIT ?""", tuple(ids) + (int(limit),)).fetchall()
    except Exception:
        return []
