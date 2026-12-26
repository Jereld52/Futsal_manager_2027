# -*- coding: utf-8 -*-
"""Match 3D : la salle rendue est celle du club hôte (notre arène à domicile,
celle de l'adversaire à l'extérieur) — couleurs, niveau, VIP, écran, enseigne."""
import copy
import hashlib
import os
import shutil
import sys
import tempfile
import time

os.environ["FM2027_NO_AUDIO"] = "1"
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, r"C:\FM2027V2")
import app
import match_pitch3d as m3
from match_pitch2d import Pitch2DWidget

TMP = tempfile.mkdtemp(prefix="fm_venue3d_")
try:
    os.makedirs(os.path.join(TMP, "saves"), exist_ok=True)
    DB = os.path.join(TMP, "saves", "p.db")
    app.SAVE_DIR = os.path.join(TMP, "saves"); app.DEFAULT_DB_PATH = DB; app.DB_PATH = DB
    app.DATA_DIR = TMP; app.BASE_DIR = TMP; app.OPTIONS_FILE = os.path.join(TMP, "game_options.json")
    app.active_save_path = lambda: DB
    app.set_active_save_path = lambda p: None
    app.init_db(fresh_universe=True, selected_division=2,
                identity={"name": "Horizon Futsal", "arena_name": "Arena Horizon",
                          "color1": "#2f6fed", "color2": "#14171f", "division": 2})

    from PySide6.QtGui import QColor
    from PySide6.QtWidgets import QApplication
    q = QApplication.instance() or QApplication([])
    q.setStyleSheet(app.style_for_theme("Nuit violette"))

    # ------------------------------------------------------------------ 1) scène 3D réactive au thème de la salle
    def digest(builder):
        return hashlib.md5(builder.data()).hexdigest()

    m = Pitch2DWidget()
    m.reset_teams("Horizon Futsal", "Ocean FC", "#2f6fed", "#f0a34e")
    base_atmo = dict(attendance=2200, capacity=3000, sponsors=["KimoRent", "AeroFly"],
                     arena_name="Arena Horizon", arena_colors=("#1f8a4d", "#0d2b1c"),
                     arena_level=1, arena_lighting=1, arena_vip=0, arena_video=0,
                     arena_club="Horizon Futsal", arena_division=2)
    m.set_atmosphere(**base_atmo)
    th = m3._arena_theme(m, QColor("#2f6fed"), QColor("#f0a34e"))
    assert th["v1"].name() == "#1f8a4d" and th["v2"].name() == "#0d2b1c", (th["v1"].name(), th["v2"].name())
    assert th["level"] == 1 and not th["vip"] and th["video"] == 0
    st0 = m3._build_static_mesh(m)
    d0 = digest(st0)

    m.set_atmosphere(**dict(base_atmo, arena_colors=("#c0392b", "#f4d35e")))
    th = m3._arena_theme(m, QColor("#2f6fed"), QColor("#f0a34e"))
    assert th["v1"].name() == "#c0392b" and th["v2"].name() == "#f4d35e"
    d_col = digest(m3._build_static_mesh(m))
    assert d_col != d0, "les couleurs de la salle doivent modifier le rendu 3D"

    m.set_atmosphere(**dict(base_atmo, arena_colors=("#c0392b", "#f4d35e"), arena_level=7))
    s_lvl = m3._build_static_mesh(m)
    d_lvl = digest(s_lvl)
    assert d_lvl != d_col, "le niveau de l'arène doit modifier la couronne/les gradins"
    assert s_lvl.vertex_count() > st0.vertex_count(), (s_lvl.vertex_count(), st0.vertex_count())

    m.set_atmosphere(**dict(base_atmo, arena_colors=("#c0392b", "#f4d35e"), arena_level=7, arena_lighting=8))
    d_light = digest(m3._build_static_mesh(m))
    assert d_light != d_lvl, "l'éclairage de la salle doit modifier le rendu 3D"

    m.set_atmosphere(**dict(base_atmo, arena_colors=("#c0392b", "#f4d35e"), arena_level=7, arena_lighting=8, arena_vip=1))
    d_vip = digest(m3._build_static_mesh(m))
    assert d_vip != d_light, "la loge VIP doit apparaître dans la salle 3D"

    m.set_atmosphere(**dict(base_atmo, arena_colors=("#c0392b", "#f4d35e"), arena_level=7,
                            arena_lighting=8, arena_vip=1, arena_video=3))
    d_vid = digest(m3._build_static_mesh(m))
    assert d_vid != d_vip, "l'écran vidéo doit modifier la salle 3D"
    print("1) scène 3D : couleurs, niveau, éclairage, loge VIP et écran vidéo modifient la salle")

    # ------------------------------------------------------------------ 2) API MatchPitchView.set_atmosphere
    mp = m3.MatchPitchView()
    mp.set_atmosphere(1500, 2500, ["KimoRent"], "Palais Rouge",
                      arena_colors=("#c0392b", "#f4d35e"), arena_level=4,
                      arena_lighting=3, arena_vip=1, arena_video=2,
                      arena_club="Olympique Rouge", arena_division=3)
    assert mp.model._arena_colors == ("#c0392b", "#f4d35e")
    assert mp.model._arena_level == 4 and mp.model._arena_lighting == 3
    assert mp.model._arena_vip == 1 and mp.model._arena_video == 2
    assert mp.model._arena_club == "Olympique Rouge" and mp.model._arena_division == 3
    mp.pitch3d.invalidate_scene()
    mp.close(); q.processEvents()
    print("2) MatchPitchView transmet l'identité complète de la salle au modèle 3D")

    # ------------------------------------------------------------------ 3) Direction sportive / lancement de match à l'extérieur
    c = app.db()
    away_fx = c.execute("""SELECT * FROM fixture WHERE away_club_id=1
                           ORDER BY fixture_date LIMIT 1""").fetchone()
    assert away_fx is not None
    opp_id = int(away_fx["home_club_id"])
    opp_club = c.execute("SELECT * FROM club WHERE id=?", (opp_id,)).fetchone()
    own_club = c.execute("SELECT * FROM club WHERE id=1").fetchone()
    assert opp_club is not None
    c.execute("UPDATE club SET name='Olympique Rouge', arena_name='Palais des Sports Rouges', color1='#c0392b', color2='#f4d35e', reputation=72, division=2 WHERE id=?", (opp_id,))
    c.execute("UPDATE facility SET arena_level=2, lighting_level=2, has_vip=0, video_level=0 WHERE id=1")
    cd = c.execute('SELECT career."current_date" cd FROM career WHERE id=1').fetchone()["cd"]
    c.execute("UPDATE fixture SET played=0, fixture_date=? WHERE id=?", (cd, int(away_fx["id"])))
    c.commit(); c.close()

    app.MainWindow.show_game_message = lambda self, *a, **k: True
    old_exec = app.QDialog.exec
    app.QDialog.exec = lambda dlg, *a, **k: 1 if "Avant-match" in dlg.windowTitle() else 0
    try:
        w = app.MainWindow(); w.setAttribute(app.Qt.WA_DontShowOnScreen, True)
        w.resize(1600, 1000); w.show(); q.processEvents()
        w.app_stack.setCurrentWidget(w.game_shell); w.stack.setCurrentIndex(3); q.processEvents()

        # identité de la salle pour le match à l'extérieur = celle du club hôte (adversaire)
        venue = w._match_venue_identity(away_fx, False)
        opp_club = app.db().execute("SELECT * FROM club WHERE id=?", (opp_id,)).fetchone()
        assert venue["venue_id"] == opp_id and venue["arena_club"] == "Olympique Rouge"
        assert venue["arena_name"] == "Palais des Sports Rouges", venue
        assert venue["arena_colors"] == ["#c0392b", "#f4d35e"], venue["arena_colors"]
        assert venue["arena_level"] >= 3, venue["arena_level"]  # profil estimé du club adverse
        assert venue["capacity"] == app.facility_capacity(venue["arena_level"], int(opp_club["reputation"]))
        atmo = w._match_atmosphere_data(away_fx, False, "Olympique Rouge", None, opp_club)
        assert atmo["arena_name"] == "Palais des Sports Rouges"
        assert atmo["arena_colors"] == ["#c0392b", "#f4d35e"]
        assert atmo["arena_level"] == venue["arena_level"]
        assert atmo["arena_club"] == "Olympique Rouge"

        assert w._launch_match_after_confirmation() is None
        q.processEvents()
        wm = w.match_pitch.model
        assert wm._arena_name == "Palais des Sports Rouges", wm._arena_name
        assert tuple(wm._arena_colors) == ("#c0392b", "#f4d35e"), wm._arena_colors
        assert wm._arena_level == atmo["arena_level"] == w.match_state["arena_level"]
        assert wm._arena_lighting == atmo["arena_lighting"]
        assert wm._arena_vip == atmo["arena_vip"] and wm._arena_video == atmo["arena_video"]
        assert wm._arena_club == "Olympique Rouge"
        # la salle utilise les couleurs de l'adversaire, pas les couleurs du joueur
        assert tuple(wm._arena_colors) != (str(own_club["color1"] or ""), str(own_club["color2"] or ""))
        # le thème 3D effectif correspond bien à la salle adverse
        theme = m3._arena_theme(wm, QColor(wm._colors.get("h", "#2f6fed")), QColor(wm._colors.get("a", "#f0a34e")))
        assert theme["v1"].name() == "#c0392b" and theme["v2"].name() == "#f4d35e"
        assert w.match_state["arena_name"] == "Palais des Sports Rouges"
        w.timer.stop(); w._live_clock_timer.stop(); wm._timer.stop()
        w.close(); q.processEvents()
    finally:
        app.QDialog.exec = old_exec
    print("3) match à l'extérieur : le rendu 3D prend la salle, les couleurs et le niveau de l'adversaire")

    # ------------------------------------------------------------------ 4) à domicile : notre salle et nos équipements
    c = app.db()
    home_fx = c.execute("SELECT * FROM fixture WHERE home_club_id=1 ORDER BY fixture_date LIMIT 1").fetchone()
    assert home_fx is not None
    c.execute("UPDATE facility SET arena_level=6, lighting_level=5, has_vip=1, video_level=2 WHERE id=1")
    c.commit(); c.close()
    own_club = app.db().execute("SELECT * FROM club WHERE id=1").fetchone()
    w2 = app.MainWindow(); w2.setAttribute(app.Qt.WA_DontShowOnScreen, True)
    try:
        venue_h = w2._match_venue_identity(home_fx, True)
        assert venue_h["venue_id"] == 1 and venue_h["arena_name"] == own_club["arena_name"]
        assert venue_h["arena_colors"] == [own_club["color1"], own_club["color2"]]
        assert venue_h["arena_level"] == 6 and venue_h["arena_lighting"] == 5
        assert venue_h["arena_vip"] == 1 and venue_h["arena_video"] == 2
        assert venue_h["arena_club"] == own_club["name"]
        print("4) match à domicile : notre arène (niveau 6, VIP, écran vidéo, nos couleurs)")
    finally:
        w2.close(); q.processEvents()
finally:
    shutil.rmtree(TMP, ignore_errors=True)

print("OK match 3D : salle du club hôte (domicile = notre arène, extérieur = salle adverse)")
print("RESULT: ALL OK")
