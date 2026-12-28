# -*- coding: utf-8 -*-
"""Finition visuelle : maillots/écussons adoucis (supersampling, halo, ombre
diffuse, motifs sans clip brut), avatars arrondis et enseigne extérieure bien
placée sur son bandeau sombre sans chevaucher l'écusson ni le vitrage."""
import os
import shutil
import sys
import tempfile

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app
import ui_components as ui
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QImage, QPainter, QFontMetrics
from PySide6.QtWidgets import QApplication

q = QApplication.instance() or QApplication([])


def partial_alpha(img):
    n = 0
    for y in range(0, img.height(), 2):
        for x in range(0, img.width(), 2):
            a = img.pixelColor(x, y).alpha()
            if 12 < a < 244:
                n += 1
    return n


# ---------------------------------------------------------------- 1) maillots adoucis
pm = ui.kit_pixmap("#2f6fed", "#14171f", "vertical", 66)
assert pm.width() == 66 and pm.height() == 66, pm.size()
assert ui.kit_pixmap("#2f6fed", "#14171f", "vertical", 66) is pm   # cache
kit_img = pm.toImage().convertToFormat(QImage.Format_ARGB32)
assert kit_img.pixelColor(0, 0).alpha() == 0, "coin du maillot non transparent"
assert kit_img.pixelColor(33, 40).alpha() > 220, "centre du maillot transparent"
soft = partial_alpha(kit_img)
assert soft > 120, soft   # halo + ombre diffuse + liseré anti-aliasé
# petit format (tuiles tactiques) et motifs variés
for pat in ("vertical", "horizontal", "diagonal", "checker", "gradient", "solid"):
    p2 = ui.kit_pixmap("#c47220", "#0f3d27", pat, 28)
    assert p2.width() == 28 and not p2.toImage().isNull()
    assert p2.toImage().convertToFormat(QImage.Format_ARGB32).pixelColor(0, 0).alpha() == 0
print("1) maillots : supersampling, halo/ombre douce,", soft, "pixels en dégradé alpha, motifs nets")

# ---------------------------------------------------------------- 2) écussons adoucis (paint_crest + draw_badge)
img = QImage(96, 96, QImage.Format_ARGB32_Premultiplied); img.fill(Qt.transparent)
p = QPainter(img)
ui.paint_crest(p, QRectF(6, 5, 84, 86), "#2f6fed", "#14171f", "HF", "shield")
p.end()
assert img.pixelColor(0, 0).alpha() == 0
assert img.pixelColor(48, 48).alpha() > 220
assert partial_alpha(img) > 120, partial_alpha(img)

TMP = tempfile.mkdtemp(prefix="fm_smooth_")
try:
    os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
    DB = os.path.join(TMP, "saves", "p.db")
    app.SAVE_DIR = os.path.join(TMP, "saves"); app.DEFAULT_DB_PATH = DB; app.DB_PATH = DB
    app.DATA_DIR = TMP; app.BASE_DIR = TMP; app.OPTIONS_FILE = os.path.join(TMP, "o.json")
    app.active_save_path = lambda: DB
    app.set_active_save_path = lambda p: None
    app.init_db(fresh_universe=True, selected_division=2,
                identity={"name": "Horizon Futsal", "arena_name": "Arena Horizon",
                          "color1": "#2f6fed", "color2": "#14171f", "division": 2})
    q.setStyleSheet(app.style_for_theme("Nuit violette"))
    w = app.MainWindow(); w.setAttribute(Qt.WA_DontShowOnScreen, True)
    w.resize(1360, 900); w.show(); q.processEvents()
    try:
        badge = w.draw_badge("HF", 96, "#2f6fed", "#14171f")
        assert badge.width() == 96 and badge.height() == 96
        assert w.draw_badge("HF", 96, "#2f6fed", "#14171f") is badge
        bimg = badge.toImage().convertToFormat(QImage.Format_ARGB32)
        assert bimg.pixelColor(0, 0).alpha() == 0
        assert bimg.pixelColor(48, 50).alpha() > 210
        assert partial_alpha(bimg) > 120
        small = w.draw_badge("FC", 32, "#c47220", "#14171f")
        assert small.width() == 32 and small.toImage().pixelColor(0, 0).alpha() == 0
        # ------------------------------------------------------------ 3) avatar joueur arrondi/fondu
        conn = app.db()
        pl = conn.execute("SELECT * FROM player WHERE club_id=1 ORDER BY id LIMIT 1").fetchone()
        conn.close()
        av = w.draw_player_avatar(pl, 64)
        assert av.width() == 64 and av.height() == 64
        assert w.draw_player_avatar(pl, 64) is av
        aimg = av.toImage().convertToFormat(QImage.Format_ARGB32)
        assert aimg.pixelColor(0, 0).alpha() == 0, "coin d'avatar opaque"
        assert aimg.pixelColor(32, 36).alpha() > 210
        assert aimg.pixelColor(32, 61).alpha() > 120, "bas de l'avatar vide"
        assert partial_alpha(aimg) > 30
        print("2) écussons & avatars : supersampling, halo doux, coins arrondis,", partial_alpha(aimg), "pixels adoucis")
    finally:
        w.close(); q.processEvents()
finally:
    shutil.rmtree(TMP, ignore_errors=True)

# ---------------------------------------------------------------- 4) enseigne vue extérieure bien placée
for lvl in (1, 4, 6, 8):
    R = 296.0 + lvl * 6.0
    base_y = 452.0; ry_bot = 42.0
    top_y = base_y - (110.0 + lvl * 7.0)
    for name in ("ARENA HORIZON", "PALAIS DES SPORTS HORIZON"):
        geo = app.campus_sign_layout(name, R, top_y, base_y, ry_bot, 30.0, 600.0)
        tr = geo["text_rect"]; fm = QFontMetrics(geo["font"])
        assert geo["font"].pixelSize() >= 9, (lvl, name, geo["font"].pixelSize())
        assert tr.top() >= geo["band_top"] + 1.5, (lvl, name, tr.top(), geo["band_top"])
        assert tr.bottom() <= geo["band_bottom"] - 1.5, (lvl, name, tr.bottom(), geo["band_bottom"])
        assert fm.height() <= geo["band_height"] - 3.0, (lvl, name, fm.height(), geo["band_height"])
        assert fm.horizontalAdvance(geo["text"]) <= tr.width() + 2, (lvl, name, geo["text"], tr.width())
        cc = geo["crest_center"]; cr = geo["crest_radius"]
        assert cc.y() - cr >= geo["band_bottom"] + 1.0, (lvl, name, cc.y() - cr, geo["band_bottom"])
        assert cc.y() + cr <= geo["glass_top"] - 1.0, (lvl, name, cc.y() + cr, geo["glass_top"])

# preuve de rendu : deux noms différents produisent deux images, sans exception
class _Club(dict):
    pass
CLUB = {"name": "Horizon Futsal", "arena_name": "Arena Horizon", "color1": "#2f6fed",
        "color2": "#14171f", "reputation": 68, "division": 2}
FAC = {"arena_level": 6, "medical_level": 5, "youth_level": 5, "marketing_level": 6,
       "lighting_level": 5, "parking_level": 4, "has_bar": 1, "has_vip": 1, "has_shop": 1,
       "has_fan_zone": 1, "video_level": 3, "volunteer_level": 3, "restaurant_level": 3}
v = app.FacilityCampusView(); v.resize(1200, 650)
v.set_arena_state(FAC, CLUB, None, capacity=3200, attendance=2500)
img1 = v.grab().toImage()
CLUB2 = dict(CLUB, arena_name="PALAIS DES SPORTS HORIZON")
v.set_arena_state(FAC, CLUB2, None, capacity=3200, attendance=2500)
img2 = v.grab().toImage()
assert not img1.isNull() and not img2.isNull() and img1 != img2
v.close(); v.deleteLater(); q.processEvents()
print("3) vue extérieure : enseigne centrée dans le bandeau, marges garanties, écusson dégagé (niveaux 1 à 8)")
print("RESULT: ALL OK")
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
