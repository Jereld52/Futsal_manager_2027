# -*- coding: utf-8 -*-
"""Qualité de la vue 3D : anti-aliasing par super-échantillonnage, normales
lissées, joueurs modélisés selon le poste/le niveau, ambiance de salle vivante."""
import math
import os
import struct
import sys
import time

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import match_pitch2d as m2
import match_pitch3d as m3
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QColor

q = QApplication.instance() or QApplication([])


def floats(builder):
    data = builder.data()
    return struct.unpack("<%df" % (len(data) // 4), data)


# ---------------------------------------------------------------- 1) normales lissées
b = m3._MeshBuilder()
b.add_sphere(0, 0, 0, 1.0, QColor("#f8fbff"), segments=10, rings=6,
             panel_color=QColor("#1a2433"))
vals = floats(b)
assert b.vertex_count() == b.triangles * 3 and len(vals) == b.vertex_count() * 10
normals = set()
for i in range(0, len(vals), 10):
    nx, ny, nz = vals[i + 3], vals[i + 4], vals[i + 5]
    assert abs(math.sqrt(nx * nx + ny * ny + nz * nz) - 1.0) < 0.02
    normals.add((round(nx, 2), round(ny, 2), round(nz, 2)))
assert len(normals) >= 30, len(normals)   # sphère lisse, pas des facettes plates
b2 = m3._MeshBuilder()
b2.add_limb((0, 0, 0), (0, 0, 1), 0.2, 0.15, QColor("#2f6fed"), segments=8)
vals2 = floats(b2)
nts = {(round(vals2[i + 3], 2), round(vals2[i + 4], 2)) for i in range(0, len(vals2), 10)}
assert len(nts) >= 5, nts
print("1) normales lissées : sphère/ballon et membres sans facettes (", len(normals), "normales )")

# ---------------------------------------------------------------- 2) joueur modélisé par poste / niveau
def model_state():
    def people(prefix):
        out = [{"id": 100 + (0 if prefix == "h" else 50), "first_name": "G", "last_name": "K",
                "position": "Gardien", "shirt_number": 1, "condition": 88, "age": 26,
                "speed": 68, "passing": 66, "dribble": 64, "positioning": 68,
                "technique": 65, "finishing": 58, "defense": 67, "stamina": 78}]
        for i in range(4):
            out.append({"id": 101 + i + (0 if prefix == "h" else 50), "first_name": "J",
                        "last_name": f"{prefix}{i}",
                        "position": ["Défenseur", "Ailier", "Pivot", "Universel"][i],
                        "shirt_number": 2 + i, "condition": 88, "age": 25,
                        "speed": 68, "passing": 66, "dribble": 64, "positioning": 68,
                        "technique": 65, "finishing": 58, "defense": 67, "stamina": 78})
        return out
    return {"elapsed_seconds": 300, "hg": 0, "ag": 0, "finished": False, "half_time_break": False,
            "players_on": {"h": 5, "a": 5}, "possession_side": "h", "passes": {"h": 1, "a": 0},
            "lineup": people("h"), "opponent_lineup": people("a"),
            "conditions": {}, "opponent_conditions": {}}

wc = m2.Pitch2DWidget(); wc.reset_teams("H", "A", "#2f6fed", "#f0a34e")
wc.set_atmosphere(2500, 3000, ["KimoRent", "AeroFly"], "Arena Horizon",
                  arena_colors=("#2f6fed", "#14171f"), arena_level=6,
                  arena_lighting=6, arena_vip=1, arena_video=3,
                  arena_club="Horizon Futsal", arena_division=2)
wc.note_state(model_state())

def player_mesh(role, attrs, index=2):
    mb = m3._MeshBuilder(); sb = m3._MeshBuilder()
    ent = {"pos": [0.5, 0.5], "vx": 2.0, "vy": 0.4, "gk": False, "role": role,
           "energy": 0.9, "attrs": dict(attrs), "number": 7, "name": "Test"}
    res = m3._add_player(mb, sb, wc, "h", ent, index, 1.23,
                         (QColor("#2f6fed"), QColor("#ffffff"), QColor("#dbe6f5")),
                         QColor("#d79b62"))
    assert res is not None
    return mb, sb

low_attrs = {"speed": 45, "finishing": 45, "dribble": 45, "passing": 50, "technique": 50}
star_attrs = {"speed": 88, "finishing": 90, "dribble": 88, "passing": 80, "technique": 85}
pivot_b, pivot_sh = player_mesh("Pivot", low_attrs)
ailier_b, _ = player_mesh("Ailier", low_attrs)
assert pivot_b.vertex_count() > 900, pivot_b.vertex_count()
pz = max(floats(pivot_b)[i + 2] for i in range(0, len(floats(pivot_b)), 10))
az = max(floats(ailier_b)[i + 2] for i in range(0, len(floats(ailier_b)), 10))
assert pz > az + 0.05, (pz, az)
assert pivot_sh.vertex_count() >= 60   # double ombre portée
star_b, _ = player_mesh("Ailier", star_attrs)

def count_color(builder, r, g, b, tol=0.06):
    vv = floats(builder); n = 0
    for i in range(0, len(vv), 10):
        if abs(vv[i + 6] - r) < tol and abs(vv[i + 7] - g) < tol and abs(vv[i + 8] - b) < tol:
            n += 1
    return n

# crampons dorés pour les joueurs de haut niveau, crampons sombres sinon
assert count_color(star_b, 1.0, 0.82, 0.40) > 20
assert count_color(pivot_b, 1.0, 0.82, 0.40) == 0
# brassard du capitaine (index 1) doré même avec attributs modestes
cap_b, _ = player_mesh("Défenseur", low_attrs, index=1)
assert count_color(cap_b, 1.0, 0.82, 0.40) > 10
print("2) joueurs : pivot plus grand, crampons de star, brassard capitaine, double ombre (",
      pivot_b.vertex_count(), "sommets/joueur )")

# ---------------------------------------------------------------- 3) scène dynamique dense + ambiance
cache = {}
t0 = time.perf_counter()
for _ in range(3):
    dyn, trans = m3._build_dynamic_mesh(wc, time.monotonic(), cache)
dt = (time.perf_counter() - t0) / 3.0
assert dyn.vertex_count() > 12000, dyn.vertex_count()
assert trans.vertex_count() > 600, trans.vertex_count()
assert dt < 0.05, round(dt, 4)
print("3) scène dynamique :", dyn.vertex_count(), "sommets joueurs,", trans.vertex_count(),
      "transparents, %.1f ms/frame" % (dt * 1000))

# ---------------------------------------------------------------- 4) anti-aliasing par super-échantillonnage
view = m3.Pitch3DView(wc)
assert hasattr(view, "_ss_fbo") and hasattr(view, "_ss_size") and hasattr(view, "_blitter")
assert view.format().samples() >= 4
# le pipeline de rendu passe bien par un FBO de super-échantillonnage puis un blit
import inspect
src = inspect.getsource(m3.Pitch3DView.paintGL)
assert "QOpenGLFramebufferObject" in src and "_ss_fbo" in src and "self._blitter" in src and ".blit(" in src
assert "ss = 2.0 if pixels <= 1_200_000" in src
view.close(); view.deleteLater(); q.processEvents()
print("4) anti-aliasing : super-échantillonnage 2x (FBO + blit lissé) et format 4x demandé")
print("RESULT: ALL OK")
assert os.path.getsize(r"C:\FM2027V2\data\error.log") == 0
