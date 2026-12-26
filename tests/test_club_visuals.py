# -*- coding: utf-8 -*-
"""Identité visuelle : blasons uniques, vue 3D sensible aux infrastructures."""
import hashlib
import os
import sys

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, r"C:\FM2027V2")
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QPixmap, QPainter, QColor
from PySide6.QtCore import Qt, QRectF

import app
import ui_components as ui

q = QApplication.instance() or QApplication([])


def crest_digest(initials, c1, c2, pattern="shield"):
    pix = QPixmap(128, 128)
    pix.fill(QColor("#101827"))
    p = QPainter(pix)
    ui.paint_crest(p, QRectF(10, 8, 108, 112), c1, c2, initials, pattern)
    p.end()
    return hashlib.md5(bytes(pix.toImage().constBits())).hexdigest()


# 1) Deux clubs aux couleurs/initiales différentes ont des blasons différents.
a = crest_digest("FC", "#2f6fed", "#14171f")
b = crest_digest("SP", "#c47220", "#2a160b")
c = crest_digest("AF", "#2f6fed", "#14171f")
assert a != b and a != c and b != c
# 2) Toutes les formes historiques restent rendues sans exception.
for pat in ("shield", "round", "diamond", "modern", "monogram"):
    assert crest_digest("TEST", "#1f8a4d", "#0f3d27", pat)
print("1) blasons : uniques par club, 5 formes rendues")

# 3) La vue 3D réagit au niveau des tribunes, à l'éclairage, la vidéo et la foule.
CLUB = {"name": "Arena FC", "arena_name": "Arena Horizon", "color1": "#2f6fed",
        "color2": "#14171f", "reputation": 55, "division": 2}
BASE = {"arena_level": 4, "medical_level": 3, "youth_level": 2, "marketing_level": 2,
        "lighting_level": 2, "parking_level": 2, "has_bar": 1, "has_vip": 0,
        "has_shop": 1, "has_fan_zone": 0, "video_level": 1, "volunteer_level": 1,
        "restaurant_level": 1}


def view_digest(facility, attendance=700):
    v = app.Arena3DView(); v.resize(1000, 430)
    v.set_arena_state(facility, CLUB, capacity=1000, attendance=attendance)
    pix = v.grab()
    assert not pix.isNull()
    return hashlib.md5(bytes(pix.toImage().constBits())).hexdigest()


base = view_digest(BASE)
for key, value in (("arena_level", 6), ("lighting_level", 4), ("video_level", 3),
                   ("has_vip", 1)):
    changed = dict(BASE); changed[key] = value
    assert view_digest(changed) != base, key
assert view_digest(BASE, attendance=300) != base
print("2) vue 3D : tribunes, éclairage, vidéo, loges et remplissage modifient le rendu")
print("RESULT: ALL OK")
