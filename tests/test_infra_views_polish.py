# -*- coding: utf-8 -*-
"""Vues Infrastructure (INTÉRIEUR, EXTÉRIEUR, VUE 3D) : rendu riche, réactif
aux niveaux/équipements, proportions stables et tailles multiples."""
import hashlib
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
from PySide6.QtCore import QRectF
from PySide6.QtWidgets import QApplication

import app

q = QApplication.instance() or QApplication([])

CLUB = {"name": "Horizon Futsal", "arena_name": "Arena Horizon", "color1": "#2f6fed",
        "color2": "#14171f", "reputation": 68, "division": 2}
BASE = {"arena_level": 6, "medical_level": 5, "youth_level": 5, "marketing_level": 6,
        "lighting_level": 5, "parking_level": 4, "has_bar": 1, "has_vip": 1,
        "has_shop": 1, "has_fan_zone": 1, "video_level": 3, "volunteer_level": 3,
        "restaurant_level": 3, "ticket_price": 15}


def shot(view, width, height, facility, capacity=3200, attendance=2500):
    view.resize(width, height)
    view.set_arena_state(facility, CLUB, capacity=capacity, attendance=attendance)
    t0 = time.perf_counter()
    pix = view.grab()
    elapsed = (time.perf_counter() - t0) * 1000.0
    assert not pix.isNull(), "grab nul"
    img = pix.toImage()
    assert img.width() == width and img.height() == height
    # échantillonnage : l'image n'est pas un aplat vide et reste colorée
    colors = set()
    step_x = max(1, width // 40)
    step_y = max(1, height // 24)
    for y in range(2, height - 2, step_y):
        for x in range(2, width - 2, step_x):
            colors.add(img.pixel(x, y) & 0xFFFFFF)
    assert len(colors) >= 24, "rendu trop pauvre : %d couleurs" % len(colors)
    digest = hashlib.md5(bytes(img.constBits())).hexdigest()
    return digest, elapsed


# ------------------------------------------------------------------ 1) INTÉRIEUR
base, t_int = shot(app.FacilityArenaView(), 1200, 650, BASE)
for key, value, reason in (("lighting_level", 1, "éclairage"), ("has_vip", 0, "loge VIP"),
                           ("arena_level", 1, "niveau de tribunes")):
    changed = dict(BASE); changed[key] = value
    assert shot(app.FacilityArenaView(), 1200, 650, changed)[0] != base, reason
assert shot(app.FacilityArenaView(), 1200, 650, BASE, attendance=400)[0] != base, "remplissage"
for w, h in ((1900, 600), (700, 800)):
    assert shot(app.FacilityArenaView(), w, h, BASE)[1] < 4000.0

arena = app.FacilityArenaView()
for bounds in (QRectF(0, 0, 1000, 300), QRectF(0, 0, 300, 1000),
               QRectF(10, 20, 1200, 650), QRectF(0, 0, 500, 500)):
    g = arena.futsal_court_geometry(bounds)
    assert abs(g.width() / g.height() - 2.0) < 0.01, "ratio terrain non 2:1"
    assert bounds.adjusted(-0.5, -0.5, 0.5, 0.5).contains(g), "terrain hors cadre"
print("1) INTÉRIEUR : tribunes, parquet, loge VIP, éclairage et affichage réactifs (%.0f ms)" % t_int)

# ------------------------------------------------------------------ 2) EXTÉRIEUR
base, t_ext = shot(app.FacilityCampusView(), 1200, 650, BASE, capacity=6000, attendance=4200)
for key, value, reason in (("lighting_level", 1, "ambiance jour/nuit"),
                           ("arena_level", 8, "niveau de l'arène"),
                           ("has_fan_zone", 0, "fan zone"), ("has_vip", 0, "VIP"),
                           ("has_bar", 0, "bar"), ("has_shop", 0, "boutique")):
    changed = dict(BASE); changed[key] = value
    assert shot(app.FacilityCampusView(), 1200, 650, changed,
                capacity=6000, attendance=4200)[0] != base, reason
assert shot(app.FacilityCampusView(), 1200, 650, BASE,
            capacity=6000, attendance=350)[0] != base, "affluence / parking"
for w, h in ((1900, 600), (900, 700)):
    assert shot(app.FacilityCampusView(), w, h, BASE, capacity=6000, attendance=4200)[1] < 4000.0
print("2) EXTÉRIEUR : campus, arène, équipements et ambiance réactifs (%.0f ms)" % t_ext)

# ------------------------------------------------------------------ 3) VUE 3D
base, t_3d = shot(app.Arena3DView(), 1200, 560, BASE)
for key, value, reason in (("arena_level", 2, "tribunes"), ("lighting_level", 1, "projecteurs"),
                           ("video_level", 0, "écran vidéo"), ("has_vip", 0, "loges VIP")):
    changed = dict(BASE); changed[key] = value
    assert shot(app.Arena3DView(), 1200, 560, changed)[0] != base, reason
assert shot(app.Arena3DView(), 1200, 560, BASE, attendance=600)[0] != base, "foule / remplissage"
for w, h in ((1000, 430), (900, 650)):
    assert shot(app.Arena3DView(), w, h, BASE)[1] < 4000.0
print("3) VUE 3D : perspective, foule, LED, loge VIP et affichage réactifs (%.0f ms)" % t_3d)

print("OK vues Infrastructure : 3 vues riches, proportionnées et réactives")
print("RESULT: ALL OK")
