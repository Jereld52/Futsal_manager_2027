# -*- coding: utf-8 -*-
"""Clause de revente (pourcentage à vie au club formateur).

Chaque joueur sorti d'un centre de formation (club du manager ou club IA) fait
bénéficier son club formateur d'un pourcentage de CHAQUE revente ultérieure,
même quand le joueur a déjà changé de club : c'est un droit attaché au joueur,
pas au contrat en cours.

Règles :
- le club formateur est le premier club enregistré dans player_history avec
  kind='formation' (promotion du centre, détection signée, pépite, ou jeune
  issu du centre d'un club IA) ;
- 10 % du montant de la revente, versés par le club vendeur au club formateur ;
- aucune clause si le club formateur est lui-même le vendeur (première vente)
  ou l'acheteur (retour au club formateur) ;
- pas de clause sur les montants dérisoires (< 5 000 €) ni sur les départs
  libres / fins de contrat (aucune indemnité).
"""
SELL_ON_PCT = 0.10
SELL_ON_MIN_FEE = 5000

_TRAINING_PATTERNS = (
    "Formation — %",
    "Formation - %",
    "Centre de formation %",
    "Pépite — %",
)


def training_club_id(conn, player_id):
    """Club formateur du joueur (0 si aucun club formateur identifié)."""
    try:
        pid = int(player_id or 0)
    except Exception:
        return 0
    if pid <= 0:
        return 0
    marks = " OR ".join("detail LIKE ?" for _ in _TRAINING_PATTERNS)
    try:
        rows = conn.execute(
            f"""SELECT club_id FROM player_history
                WHERE player_id=? AND kind='formation' AND COALESCE(club_id,0)>0
                  AND ({marks})
                ORDER BY id""",
            (pid, *_TRAINING_PATTERNS),
        ).fetchall()
    except Exception:
        return 0
    for row in rows:
        try:
            cid = int(row["club_id"] if not isinstance(row, (tuple, list)) else row[0])
        except Exception:
            cid = 0
        if cid > 0:
            return cid
    return 0


def sell_on_due(conn, player_id, fee, seller_id, buyer_id):
    """Montant dû au club formateur pour cette revente (0 si aucun)."""
    try:
        fee = int(fee or 0)
        seller = int(seller_id or 0)
        buyer = int(buyer_id or 0)
    except Exception:
        return 0
    if fee < SELL_ON_MIN_FEE or seller <= 0 or buyer <= 0:
        return 0
    tid = training_club_id(conn, player_id)
    if not tid or tid in (seller, buyer):
        return 0
    return int(round(fee * SELL_ON_PCT))


def apply_sell_on(host, conn, player_id, fee, seller_id, buyer_id, when=None, timestamp=None):
    """Verse la clause de revente au club formateur (sans commit : au caller).

    Retourne {"club_id": id formateur, "amount": montant} ou None.
    """
    amount = sell_on_due(conn, player_id, fee, seller_id, buyer_id)
    if amount <= 0:
        return None
    tid = training_club_id(conn, player_id)
    seller = int(seller_id or 0)
    buyer = int(buyer_id or 0)
    try:
        conn.execute("UPDATE club SET budget=budget+? WHERE id=?", (amount, tid))
        conn.execute("UPDATE club SET budget=budget-? WHERE id=?", (amount, seller))
    except Exception:
        return None
    try:
        prow = conn.execute("SELECT first_name,last_name FROM player WHERE id=?", (int(player_id),)).fetchone()
        pname = f"{prow['first_name']} {prow['last_name']}" if prow else f"joueur #{int(player_id)}"
        srow = conn.execute("SELECT name FROM club WHERE id=?", (seller,)).fetchone()
        sname = srow["name"] if srow else "le club vendeur"
        brow = conn.execute("SELECT name FROM club WHERE id=?", (buyer,)).fetchone()
        bname = brow["name"] if brow else "le club acheteur"
        stamp = timestamp or (when or "")
        try:
            from app import career_timestamp
            ts = career_timestamp(conn)
        except Exception:
            ts = stamp
        if tid == 1:
            try:
                conn.execute(
                    "INSERT INTO finance_tx(club_id,label,amount,created_at,category) VALUES(1,?,?,?,?)",
                    (f"Clause de revente — {pname}", amount, ts, "Transfert"),
                )
            except Exception:
                pass
            try:
                from app import add_news
                add_news(conn, "Mercato",
                         f"Clause de revente : {amount:,} € encaissés sur la vente de {pname} "
                         f"par {sname} à {bname} (club formateur).".replace(",", " "))
            except Exception:
                pass
        elif seller == 1:
            try:
                conn.execute(
                    "INSERT INTO finance_tx(club_id,label,amount,created_at,category) VALUES(1,?,?,?,?)",
                    (f"Clause de revente vers club formateur — {pname}", -amount, ts, "Transfert"),
                )
            except Exception:
                pass
            try:
                from app import add_news
                add_news(conn, "Mercato",
                         f"Vente de {pname} à {bname} : {amount:,} € reversés au club formateur "
                         f"(clause de revente).".replace(",", " "))
            except Exception:
                pass
    except Exception:
        pass
    return {"club_id": tid, "amount": amount}
