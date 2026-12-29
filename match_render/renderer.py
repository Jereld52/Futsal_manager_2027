# -*- coding: utf-8 -*-
"""Renderer 3D moderne (ModernGL) : scène de référence Phase 3.

Le renderer ne reçoit que des `MatchFrame` immuables ; il ne connaît ni Qt
(excepté via le FBO cible transmis par la vue) ni le modèle de simulation.
"""
import math
import time
import numpy as np
import moderngl

from .math3d import identity, translation, scaling, rotation_axis, mat4_to_bytes, normalize
from .camera import MatchCamera
from .assets import (MESH_FMT, FX_FMT, build_arena_meshes, make_floor_textures,
                     make_led_texture, make_ball_texture, make_number_texture)
from .characters import InstanceWriter, build_frame_instances
from .humanoid import build_character_draws, get_character_mesh
from .humanoid_anim import build_sideline_draws
from .ball_physics import BallPhysics
from . import shaders as SH

MAX_PIXELS = 4_000_000
FLASH_MS = 2200
_SOFT_DISC_TMPL = None


def _soft_disc_template(seg=14):
    """Gabarit d'occlusion de contact (disque doux en 3 anneaux) mis en cache."""
    global _SOFT_DISC_TMPL
    if _SOFT_DISC_TMPL is not None:
        return _SOFT_DISC_TMPL
    xs = []; ys = []; al = []

    def tri(p0, p1, p2, a):
        for (x, y) in (p0, p1, p2):
            xs.append(x); ys.append(y); al.append(a)

    def quad(p0, p1, p2, p3, a):
        tri(p0, p1, p2, a); tri(p0, p2, p3, a)

    for i in range(seg):
        a0 = 2.0 * math.pi * i / seg; a1 = 2.0 * math.pi * (i + 1) / seg
        c0, s0 = math.cos(a0), math.sin(a0); c1, s1 = math.cos(a1), math.sin(a1)
        tri((0.0, 0.0), (c0 * 0.42, s0 * 0.42), (c1 * 0.42, s1 * 0.42), 1.0)
        quad((c0 * 0.42, s0 * 0.42), (c1 * 0.42, s1 * 0.42),
             (c1 * 0.72, s1 * 0.72), (c0 * 0.72, s0 * 0.72), 0.55)
        quad((c0 * 0.72, s0 * 0.72), (c1 * 0.72, s1 * 0.72), (c1, s1), (c0, s0), 0.22)
    _SOFT_DISC_TMPL = (np.asarray(xs, dtype="f4"), np.asarray(ys, dtype="f4"),
                       np.asarray(al, dtype="f4"))
    return _SOFT_DISC_TMPL


def _u(prog, name, value):
    try:
        uniform = prog[name]
    except Exception:
        return
    try:
        if isinstance(value, np.ndarray) and value.shape == (4, 4):
            uniform.write(np.asarray(value, dtype="f4").T.tobytes())
        else:
            uniform.value = value
    except Exception:
        pass


def _u_mat(prog, name, m):
    try:
        prog[name].write(np.asarray(m, dtype="f4").T.tobytes())
    except Exception:
        pass


def _u_tex(prog, name, tex, unit):
    try:
        tex.use(location=unit)
        prog[name].value = int(unit)
    except Exception:
        pass


def _unit_sphere_posnorm(seg=20, rings=12):
    rows = []
    for r in range(rings + 1):
        lat = -math.pi / 2.0 + math.pi * r / rings
        cl, sl = math.cos(lat), math.sin(lat)
        row = []
        for s in range(seg + 1):
            lon = 2.0 * math.pi * s / seg
            nx, ny, nz = cl * math.cos(lon), cl * math.sin(lon), sl
            row.append((nx, ny, nz))
        rows.append(row)
    out = []
    for r in range(rings):
        for s in range(seg):
            n00 = rows[r][s]; n10 = rows[r][s + 1]; n11 = rows[r + 1][s + 1]; n01 = rows[r + 1][s]
            if r == 0:
                tris = ((n00, n11, n01),)
            elif r == rings - 1:
                tris = ((n00, n10, n11),)
            else:
                tris = ((n00, n10, n11), (n00, n11, n01))
            for tri in tris:
                for n in tri:
                    out.append((n[0], n[1], n[2], n[0], n[1], n[2]))
    return np.asarray(out, dtype="f4")


def _unit_sphere_ball_mesh(seg=28, rings=18):
    rows = []
    for r in range(rings + 1):
        lat = -math.pi / 2.0 + math.pi * r / rings
        cl, sl = math.cos(lat), math.sin(lat)
        row = []
        for s in range(seg + 1):
            lon = 2.0 * math.pi * s / seg
            nx, ny, nz = cl * math.cos(lon), cl * math.sin(lon), sl
            row.append((nx, ny, nz, lon / (2.0 * math.pi), lat / math.pi + 0.5))
        rows.append(row)
    out = []
    for r in range(rings):
        for s in range(seg):
            a = rows[r][s]; b = rows[r][s + 1]; c = rows[r + 1][s + 1]; d = rows[r + 1][s]
            if r == 0:
                tris = ((a, c, d),)
            elif r == rings - 1:
                tris = ((a, b, c),)
            else:
                tris = ((a, b, c), (a, c, d))
            for tri in tris:
                for v in tri:
                    out.append((v[0], v[1], v[2], v[0], v[1], v[2], 1.0, 1.0, 1.0, v[3], v[4]))
    return np.asarray(out, dtype="f4")


def _unit_cylinder_posnorm(seg=18):
    out = []

    def quad(p0, p1, p2, p3, n0, n1):
        for tri in ((p0, p1, p2), (p0, p2, p3)):
            for v, n in zip(tri, ((n0, n1, n1), (n0, n1, n0))):
                pass
    # sides
    for i in range(seg):
        a0 = 2 * math.pi * i / seg; a1 = 2 * math.pi * (i + 1) / seg
        c0, s0 = math.cos(a0), math.sin(a0); c1, s1 = math.cos(a1), math.sin(a1)
        n0 = (c0, s0, 0.0); n1 = (c1, s1, 0.0)
        p00 = (c0, s0, 0.0); p10 = (c1, s1, 0.0); p11 = (c1, s1, 1.0); p01 = (c0, s0, 1.0)
        for tri, norms in (((p00, p10, p11), (n0, n1, n1)), ((p00, p11, p01), (n0, n1, n0))):
            for p, n in zip(tri, norms):
                out.append((p[0], p[1], p[2], n[0], n[1], n[2]))
    # caps
    for z, nz in ((0.0, -1.0), (1.0, 1.0)):
        c = (0.0, 0.0, z); n = (0.0, 0.0, nz)
        for i in range(seg):
            a0 = 2 * math.pi * i / seg; a1 = 2 * math.pi * (i + 1) / seg
            p0 = (math.cos(a0), math.sin(a0), z); p1 = (math.cos(a1), math.sin(a1), z)
            for p in ((c, p1, p0) if z == 1.0 else (c, p0, p1)):
                out.append((p[0], p[1], p[2], n[0], n[1], n[2]))
    return np.asarray(out, dtype="f4")


class ModernRenderer:
    def __init__(self, ctx):
        self.ctx = ctx
        self.camera = MatchCamera()
        self.cap = InstanceWriter(1024)
        self.sph = InstanceWriter(640)
        self.prog_main = ctx.program(vertex_shader=SH.MAIN_VERT, fragment_shader=SH.MAIN_FRAG)
        self.prog_shadow_static = ctx.program(vertex_shader=SH.SHADOW_STATIC_VERT, fragment_shader=SH.SHADOW_STATIC_FRAG)
        self.prog_inst = ctx.program(vertex_shader=SH.INSTANCED_VERT, fragment_shader=SH.INSTANCED_FRAG)
        self.prog_shadow_inst = ctx.program(vertex_shader=SH.SHADOW_INSTANCED_VERT, fragment_shader=SH.SHADOW_INSTANCED_FRAG)
        self.prog_fx = ctx.program(vertex_shader=SH.FX_VERT, fragment_shader=SH.FX_FRAG)
        self.prog_post = ctx.program(vertex_shader=SH.POST_VERT, fragment_shader=SH.POST_FRAG)
        self._white = ctx.texture((1, 1), 4, bytes((255, 255, 255, 255)))
        self._white.build_mipmaps()
        # primitives instanciées
        self._cyl_mesh = _unit_cylinder_posnorm(18)
        self._sph_mesh = _unit_sphere_posnorm(20, 12)
        self._cyl_vbo = ctx.buffer(self._cyl_mesh.tobytes())
        self._sph_vbo = ctx.buffer(self._sph_mesh.tobytes())
        self._cap_buf = ctx.buffer(reserve=1024 * 23 * 4, dynamic=True)
        self._sph_buf = ctx.buffer(reserve=640 * 23 * 4, dynamic=True)
        self._inst_fmt = "4f 4f 4f 3f 4f 4f/i"
        inst_attrs = ("iM0", "iM1", "iM2", "iScale", "iColor", "iParams")
        self.vao_cap = ctx.vertex_array(self.prog_inst, [(self._cyl_vbo, "3f 3f", "in_pos", "in_normal"),
                                                         (self._cap_buf, self._inst_fmt, *inst_attrs)])
        self.vao_sph = ctx.vertex_array(self.prog_inst, [(self._sph_vbo, "3f 3f", "in_pos", "in_normal"),
                                                         (self._sph_buf, self._inst_fmt, *inst_attrs)])
        self.vao_cap_shadow = ctx.vertex_array(self.prog_shadow_inst, [(self._cyl_vbo, "3f 3f", "in_pos", "in_normal"),
                                                                       (self._cap_buf, self._inst_fmt, *inst_attrs)])
        self.vao_sph_shadow = ctx.vertex_array(self.prog_shadow_inst, [(self._sph_vbo, "3f 3f", "in_pos", "in_normal"),
                                                                        (self._sph_buf, self._inst_fmt, *inst_attrs)])
        # personnages squelettés (Phase 4) : peau GPU 17 os + maillage GLB/procédural
        self.use_skinned = False
        self._char_source = "instances"
        self._char_mesh = None
        self._char_vbo = None
        self._char_ibo = None
        self.vao_char = None
        self.vao_char_shadow = None
        self.prog_skin = None
        self.prog_skin_shadow = None
        try:
            self.prog_skin = ctx.program(vertex_shader=SH.SKIN_VERT, fragment_shader=SH.SKIN_FRAG)
            self.prog_skin_shadow = ctx.program(vertex_shader=SH.SKIN_SHADOW_VERT,
                                                fragment_shader=SH.SKIN_SHADOW_FRAG)
            self._char_mesh = get_character_mesh(prefer_gltf=True)
            self._char_vbo = ctx.buffer(self._char_mesh.interleaved())
            idx = np.ascontiguousarray(self._char_mesh.indices, dtype="u4")
            self._char_ibo = ctx.buffer(idx.tobytes())
            c_fmt = "3f 3f 1f 4f 4f"
            c_attrs = ("in_pos", "in_normal", "in_mat", "in_joints", "in_weights")
            self.vao_char = ctx.vertex_array(self.prog_skin, [(self._char_vbo, c_fmt, *c_attrs)],
                                             index_buffer=self._char_ibo, index_element_size=4)
            self.vao_char_shadow = ctx.vertex_array(self.prog_skin_shadow,
                                                    [(self._char_vbo, c_fmt, *c_attrs)],
                                                    index_buffer=self._char_ibo, index_element_size=4)
            self.use_skinned = True
            self._char_source = self._char_mesh.source
        except Exception:
            self.use_skinned = False
            self._char_source = "instances"
        self._char_color_cache = {}
        self._char_extra_cache = {}
        self._ball_phys = BallPhysics()
        # ballon
        self._ball_mesh = _unit_sphere_ball_mesh(28, 18)
        self._ball_vbo = ctx.buffer(self._ball_mesh.tobytes())
        self.vao_ball = ctx.vertex_array(self.prog_main, [(self._ball_vbo, MESH_FMT, "in_pos", "in_normal", "in_color", "in_uv")])
        self.vao_ball_shadow = ctx.vertex_array(self.prog_shadow_static, [(self._ball_vbo, MESH_FMT, "in_pos", "in_normal", "in_color", "in_uv")])
        ball_bytes, ball_size = make_ball_texture(1024, 512)
        self._ball_tex = ctx.texture(ball_size, 4, ball_bytes)
        self._ball_tex.build_mipmaps()
        self._ball_tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        self._ball_tex.repeat_x = False; self._ball_tex.repeat_y = False
        # atlas de chiffres pour les numéros de maillot (shader skinné)
        num_bytes, num_size = make_number_texture(640, 64)
        self._num_tex = ctx.texture(num_size, 4, num_bytes)
        self._num_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        self._num_tex.repeat_x = False; self._num_tex.repeat_y = False
        if self.use_skinned and self.prog_skin is not None:
            _u(self.prog_skin, "uMorph", (1.0, 1.0, 1.0))
            _u_tex(self.prog_skin, "uNumberTex", self._num_tex, 3)
        # fullscreen post
        quad = np.array([-1, -1, 1, -1, -1, 1, 1, 1], dtype="f4")
        self._post_vbo = ctx.buffer(quad.tobytes())
        self.vao_post = ctx.vertex_array(self.prog_post, [(self._post_vbo, "2f", "in_pos")])
        # post-traitement avancé (Phase 5) : bloom séparable + FXAA + grain
        self.prog_bright = None
        self.prog_blur = None
        self.vao_bright = None
        self.vao_blur = None
        try:
            self.prog_bright = ctx.program(vertex_shader=SH.POST_VERT, fragment_shader=SH.BRIGHT_FRAG)
            self.prog_blur = ctx.program(vertex_shader=SH.POST_VERT, fragment_shader=SH.BLUR_FRAG)
            self.vao_bright = ctx.vertex_array(self.prog_bright, [(self._post_vbo, "2f", "in_pos")])
            self.vao_blur = ctx.vertex_array(self.prog_blur, [(self._post_vbo, "2f", "in_pos")])
        except Exception:
            self.prog_bright = None
            self.prog_blur = None
            self.vao_bright = None
            self.vao_blur = None
        # fx dynamiques
        self._fx_buf = ctx.buffer(reserve=512 * 1024, dynamic=True)
        self._fx_vao = None
        # scène
        self._scene_key = None
        self._scene = None
        self._fw = 0; self._fh = 0; self._rw = 0; self._rh = 0
        self._bloom_w = 0; self._bloom_h = 0
        self._shadow_res = 0
        self._targets = None
        self._ball_rot = np.eye(3, dtype="f4")
        self._ball_last = None
        self._gpu_bytes = 0
        self._build_ms = 0.0
        self._scene_builds = 0
        self._last_vp = np.eye(4, dtype="f4")
        self._last_light_vp = self.camera.shadow_light_matrix()
        self._last_post = {"bloom": False, "bloom_strength": 0.0, "fxaa": False, "grain": 0.0,
                           "dof": 0.0, "focus": 0.0, "quality": 0}

    # ------------------------------------------------------------------ scène
    def _release_scene(self):
        sc = self._scene
        if not sc:
            return
        for key in ("buf_static", "buf_floor", "buf_crowd", "buf_net", "buf_led", "buf_beams"):
            try:
                sc.get(key) and sc[key].release()
            except Exception:
                pass
        for key in ("vao_static", "vao_floor", "vao_crowd", "vao_net", "vao_led", "vao_beams",
                    "vao_static_shadow", "vao_net_shadow", "vao_crowd_shadow"):
            try:
                sc.get(key) and sc[key].release()
            except Exception:
                pass
        for key in ("tex_floor", "tex_floor_n", "tex_floor_r", "tex_led"):
            try:
                sc.get(key) and sc[key].release()
            except Exception:
                pass
        self._scene = None

    def ensure_scene(self, frame):
        ar = frame.arena
        fill_bucket = int(round(ar.fill * 20.0))
        key = (ar.v1, ar.v2, ar.h_color, ar.a_color, ar.level, ar.lighting, ar.vip, ar.video,
               tuple(ar.sponsors), ar.club, ar.arena_name, ar.division, fill_bucket)
        if self._scene is not None and key == self._scene_key:
            return
        t0 = time.perf_counter()
        self._release_scene()
        meshes = build_arena_meshes(ar)
        ctx = self.ctx
        sc = {}
        for name in ("static", "floor", "crowd", "net", "led"):
            arr = meshes[name]
            sc["buf_" + name] = ctx.buffer(arr.tobytes()) if len(arr) else ctx.buffer(reserve=4)
            sc["vao_" + name] = ctx.vertex_array(
                self.prog_main, [(sc["buf_" + name], MESH_FMT, "in_pos", "in_normal", "in_color", "in_uv")])
        for name in ("static", "net", "crowd"):
            sc["vao_" + name + "_shadow"] = ctx.vertex_array(
                self.prog_shadow_static, [(sc["buf_" + name], MESH_FMT, "in_pos", "in_normal", "in_color", "in_uv")])
        beams = meshes.get("beams")
        sc["buf_beams"] = ctx.buffer(beams.tobytes()) if len(beams) else ctx.buffer(reserve=4)
        sc["vao_beams"] = ctx.vertex_array(
            self.prog_fx, [(sc["buf_beams"], FX_FMT, "in_pos", "in_normal", "in_color")])
        # textures
        albedo, normal, rough, size = make_floor_textures(ar, 2048, 1024)
        tex_floor = ctx.texture(size, 4, albedo); tex_floor.build_mipmaps()
        tex_floor.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        tex_floor.repeat_x = False; tex_floor.repeat_y = False
        try: tex_floor.anisotropy = 8.0
        except Exception: pass
        tex_fn = ctx.texture(size, 4, normal); tex_fn.build_mipmaps()
        tex_fn.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        tex_fn.repeat_x = False; tex_fn.repeat_y = False
        tex_fr = ctx.texture(size, 1, rough); tex_fr.build_mipmaps()
        tex_fr.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        tex_fr.repeat_x = False; tex_fr.repeat_y = False
        led_bytes, led_size = make_led_texture(ar, 2048, 128)
        tex_led = ctx.texture(led_size, 4, led_bytes); tex_led.build_mipmaps()
        tex_led.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        tex_led.repeat_x = True; tex_led.repeat_y = False
        sc.update({"tex_floor": tex_floor, "tex_floor_n": tex_fn, "tex_floor_r": tex_fr,
                   "tex_led": tex_led, "counts": meshes.get("counts", {})})
        self._scene = sc
        self._scene_key = key
        self._scene_builds += 1
        self._build_ms = (time.perf_counter() - t0) * 1000.0

    # ------------------------------------------------------------------ cibles
    def _release_targets(self):
        t = self._targets
        if not t:
            return
        for key in ("color", "depth", "fbo", "shadow_depth", "shadow_fbo",
                    "bloom_a", "bloom_b", "bloom_a_fbo", "bloom_b_fbo"):
            try:
                obj = t.get(key)
                if obj is not None:
                    obj.release()
            except Exception:
                pass
        self._targets = None
        self._rw = self._rh = self._shadow_res = 0
        self._bloom_w = self._bloom_h = 0

    def _ensure_targets(self, rw, rh, shadow_res):
        if (self._targets is not None and self._rw == rw and self._rh == rh
                and self._shadow_res == shadow_res):
            return
        self._release_targets()
        ctx = self.ctx
        color = ctx.texture((rw, rh), 4, dtype="f2")
        color.filter = (moderngl.LINEAR, moderngl.LINEAR)
        color.repeat_x = False; color.repeat_y = False
        # profondeur en texture : nécessaire à la profondeur de champ (post)
        depth = ctx.depth_texture((rw, rh))
        depth.filter = (moderngl.NEAREST, moderngl.NEAREST)
        depth.repeat_x = False; depth.repeat_y = False
        fbo = ctx.framebuffer(color_attachments=[color], depth_attachment=depth)
        shadow_depth = ctx.depth_texture((shadow_res, shadow_res))
        shadow_depth.filter = (moderngl.NEAREST, moderngl.NEAREST)
        shadow_depth.repeat_x = False; shadow_depth.repeat_y = False
        shadow_fbo = ctx.framebuffer(depth_attachment=shadow_depth)
        bw = max(1, rw // 4)
        bh = max(1, rh // 4)
        bloom_a = ctx.texture((bw, bh), 4, dtype="f2")
        bloom_a.filter = (moderngl.LINEAR, moderngl.LINEAR)
        bloom_a.repeat_x = False; bloom_a.repeat_y = False
        bloom_b = ctx.texture((bw, bh), 4, dtype="f2")
        bloom_b.filter = (moderngl.LINEAR, moderngl.LINEAR)
        bloom_b.repeat_x = False; bloom_b.repeat_y = False
        bloom_a_fbo = ctx.framebuffer(color_attachments=[bloom_a])
        bloom_b_fbo = ctx.framebuffer(color_attachments=[bloom_b])
        self._targets = {"color": color, "depth": depth, "fbo": fbo,
                         "shadow_depth": shadow_depth, "shadow_fbo": shadow_fbo,
                         "bloom_a": bloom_a, "bloom_b": bloom_b,
                         "bloom_a_fbo": bloom_a_fbo, "bloom_b_fbo": bloom_b_fbo}
        self._rw, self._rh, self._shadow_res = rw, rh, shadow_res
        self._bloom_w, self._bloom_h = bw, bh

    def _render_size(self, fw, fh, render_scale):
        fw = max(1, int(fw)); fh = max(1, int(fh))
        scale = max(0.45, min(1.25, float(render_scale or 1.0)))
        rw = max(1, int(round(fw * scale)))
        rh = max(1, int(round(fh * scale)))
        if rw * rh > MAX_PIXELS:
            factor = math.sqrt(MAX_PIXELS / float(rw * rh))
            rw = max(1, int(rw * factor)); rh = max(1, int(rh * factor))
        return rw, rh

    # ------------------------------------------------------------------ ballon / FX
    def _ball_model(self, frame, state=None):
        if state is not None:
            px, py, pz = state.x, state.y, state.z
            squash = float(state.squash or 0.0)
        else:
            b = frame.ball
            px, py, pz = b.x, b.y, b.z
            squash = 0.0
        now = frame.now
        target = np.array([px, py, pz], dtype="f4")
        if self._ball_last is not None:
            delta = target - self._ball_last["pos"]
            dist = float(np.linalg.norm(delta))
            if dist < 3.0 and dist > 1e-4:
                axis = np.cross(np.array([0.0, 0.0, 1.0], dtype="f4"), delta)
                ln = float(np.linalg.norm(axis))
                if ln > 1e-5:
                    self._ball_rot = rotation_axis(axis / ln, dist / 0.11)[:3, :3] @ self._ball_rot
        self._ball_last = {"pos": target.copy(), "time": now}
        m = translation(px, py, pz)
        rot = np.eye(4, dtype="f4"); rot[:3, :3] = self._ball_rot
        r = 0.112
        sx = r * (1.0 + 0.10 * squash)
        sz = r * (1.0 - 0.20 * squash)
        return m @ rot @ scaling(sx, sx, sz)

    _CHAR_COLOR_KEYS = (
        ("primary", "uColPrimary"), ("shorts", "uColShorts"), ("trim", "uColTrim"),
        ("socks", "uColSocks"), ("skin", "uColSkin"), ("hair", "uColHair"),
        ("shoe", "uColShoe"), ("glove", "uColGlove"), ("sole", "uColSole"),
        ("band", "uColBand"),
    )

    def _set_char_colors(self, prog, colors):
        """Téléverse seulement les couleurs de kit qui changent (cache par uniforme)."""
        cache = self._char_color_cache
        writes = 0
        for key, uname in self._CHAR_COLOR_KEYS:
            cval = colors.get(key, (0.5, 0.5, 0.5))
            t = (float(cval[0]), float(cval[1]), float(cval[2]))
            if cache.get(uname) != t:
                _u(prog, uname, t)
                cache[uname] = t
                writes += 1
        return writes

    def _set_char_extras(self, prog, colors, morph=(1.0, 1.0, 1.0), number=0.0):
        """Secondaire/pattern/morphologie/numéro : cache par uniforme (hors 10 couleurs de base)."""
        cache = self._char_extra_cache
        writes = 0
        sec = colors.get("secondary", (0.95, 0.78, 0.32))
        tsec = (float(sec[0]), float(sec[1]), float(sec[2]))
        if cache.get("uColSecondary") != tsec:
            _u(prog, "uColSecondary", tsec)
            cache["uColSecondary"] = tsec
            writes += 1
        pat = float(colors.get("pattern", 0.0) or 0.0)
        if cache.get("uPattern") != pat:
            _u(prog, "uPattern", pat)
            cache["uPattern"] = pat
            writes += 1
        try:
            m = (float(morph[0]), float(morph[1]), float(morph[2]))
        except Exception:
            m = (1.0, 1.0, 1.0)
        if cache.get("uMorph") != m:
            _u(prog, "uMorph", m)
            cache["uMorph"] = m
            writes += 1
        num = float(number or 0.0)
        if cache.get("uNumber") != num:
            _u(prog, "uNumber", num)
            cache["uNumber"] = num
            writes += 1
        return writes

    def _build_fx_mesh(self, frame, now, cap, sph, ball_state=None):
        rows = []
        def tri(p0, p1, p2, rgba):
            r, g, b, a = rgba
            rows.append((p0[0], p0[1], p0[2], 0.0, 0.0, 1.0, r, g, b, a))
            rows.append((p1[0], p1[1], p1[2], 0.0, 0.0, 1.0, r, g, b, a))
            rows.append((p2[0], p2[1], p2[2], 0.0, 0.0, 1.0, r, g, b, a))
        def quad(p0, p1, p2, p3, rgba):
            tri(p0, p1, p2, rgba); tri(p0, p2, p3, rgba)
        def ring(cx, cy, r0, r1, z, rgb, alpha, seg=36):
            for i in range(seg):
                a0 = 2 * math.pi * i / seg; a1 = 2 * math.pi * (i + 1) / seg
                c0, s0 = math.cos(a0), math.sin(a0); c1, s1 = math.cos(a1), math.sin(a1)
                quad((cx + c0 * r0, cy + s0 * r0, z), (cx + c1 * r0, cy + s1 * r0, z),
                     (cx + c1 * r1, cy + s1 * r1, z), (cx + c0 * r1, cy + s0 * r1, z),
                     (rgb[0], rgb[1], rgb[2], alpha))
        def disc(cx, cy, r, z, rgb, alpha, seg=24):
            for i in range(seg):
                a0 = 2 * math.pi * i / seg; a1 = 2 * math.pi * (i + 1) / seg
                tri((cx, cy, z), (cx + math.cos(a0) * r, cy + math.sin(a0) * r, z),
                    (cx + math.cos(a1) * r, cy + math.sin(a1) * r, z), (rgb[0], rgb[1], rgb[2], alpha))
        discs = []
        cols = {"h": frame.arena.h_color, "a": frame.arena.a_color}
        # occlusion de contact douce sous les personnages et le ballon (gabarit vectorisé)
        try:
            for p in frame.players:
                if p.shown:
                    discs.append((p.x, p.y, 0.40, 0.27, 0.019, 0.30))
            for rf in frame.referees:
                discs.append((rf.x, rf.y, 0.34, 0.24, 0.019, 0.24))
            if getattr(frame, "ball_visible", False):
                bh_off = float(getattr(ball_state, "bounce_h", 0.0) or 0.0) if ball_state is not None else 0.0
                bx_off = float(getattr(ball_state, "offset_x", 0.0) or 0.0) if ball_state is not None else 0.0
                discs.append((frame.ball.x + bx_off, frame.ball.y, 0.17, 0.17, 0.020,
                              max(0.08, 0.30 - bh_off * 0.35)))
        except Exception:
            pass
        # possession / acteur actif
        try:
            if frame.possession:
                best = None; bd = 1e9
                for p in frame.players:
                    if p.side == frame.possession and p.shown and not p.gk:
                        d = (p.x - frame.ball.x) ** 2 + (p.y - frame.ball.y) ** 2
                        if d < bd:
                            bd = d; best = p
                if best is not None:
                    ring(best.x, best.y, 0.42, 0.48, 0.030, cols[frame.possession], 0.42, 28)
            actor = next((p for p in frame.players if p.ent_id == frame.action_actor_id and p.shown), None)
            if actor is not None:
                ring(actor.x, actor.y, 0.52, 0.56, 0.032, (1.0, 0.86, 0.45), 0.55, 30)
            if frame.receive_fx:
                rf = frame.receive_fx
                age = max(0.0, min(1.0, (now - float(rf.get("at", now))) / 0.55))
                alpha = max(0.0, 0.62 * (1.0 - 0.75 * age))
                c = cols.get(rf.get("side"), (1, 1, 1))
                ring(rf["x"], rf["y"], 0.42 + age * 0.5, 0.48 + age * 0.5, 0.031, c, alpha, 30)
            if frame.duel:
                du = frame.duel
                prog = max(0.0, min(1.0, (now - float(du.get("started", now))) / max(0.1, float(du.get("duration", 0.55)))))
                rr = 0.55 + 0.42 * prog
                ring(du["x"], du["y"], rr, rr + 0.08, 0.034, (1.0, 0.90, 0.65), max(0.0, 0.58 * (1.0 - 0.65 * prog)), 32)
            if frame.pass_fx:
                pf = frame.pass_fx
                x0, y0, x1, y1 = pf["x0"], pf["y0"], pf["x1"], pf["y1"]
                dx, dy = x1 - x0, y1 - y0
                dist = math.hypot(dx, dy)
                if dist > 0.4:
                    ux, uy = dx / dist, dy / dist
                    px, py = -uy, ux
                    life = max(0.0, min(1.0, (float(pf["until"]) - now) / max(0.08, float(pf["until"]) - float(pf["started"]))))
                    col = cols.get(pf.get("side"), (1, 1, 1))
                    rgba = (col[0], col[1], col[2], 0.38 * life)
                    nseg = 7
                    for k in range(nseg):
                        t0 = (k + 0.15) / nseg; t1 = t0 + 0.55 / nseg
                        if t1 > 0.92:
                            break
                        ax, ay = x0 + dx * t0, y0 + dy * t0
                        bx, by = x0 + dx * t1, y0 + dy * t1
                        w = 0.055
                        quad((ax - px * w, ay - py * w, 0.036), (ax + px * w, ay + py * w, 0.036),
                             (bx + px * w, by + py * w, 0.036), (bx - px * w, by - py * w, 0.036), rgba)
                    tx_, ty_ = x0 + dx * 0.90, y0 + dy * 0.90
                    hx, hy = tx_ + ux * 0.42, ty_ + uy * 0.42
                    tri((hx, hy, 0.038), (tx_ - px * 0.20, ty_ - py * 0.20, 0.038),
                        (tx_ + px * 0.20, ty_ + py * 0.20, 0.038), (col[0], col[1], col[2], 0.46 * life))
            # confettis de but
            flash = frame.goal_flash
            if flash and now < float(flash.get("until", 0.0)):
                side = flash.get("side", "h")
                col_set = (cols.get(side, (1, 1, 1)), (1.0, 0.82, 0.35), (0.94, 0.97, 1.0),
                           (0.56, 0.85, 1.0), cols.get("a" if side == "h" else "h", (1, .5, .3)))
                for i in range(56):
                    t = (now * (0.55 + (i % 5) * 0.08) + i * 0.173) % 1.0
                    bx = -18.0 + 36.0 * ((i * 0.754877) % 1.0)
                    by = -9.0 + 20.0 * ((i * 0.569840) % 1.0)
                    z = max(0.12, 7.4 * (1.0 - t))
                    bx += math.sin(now * 2.5 + i) * 0.35
                    by += math.cos(now * 1.9 + i * 0.6) * 0.30
                    c = col_set[i % len(col_set)]
                    ang = now * 3.0 + i
                    dx = math.cos(ang) * 0.10; dy = math.sin(ang) * 0.06
                    tri((bx - dx, by - dy, z), (bx + dx, by + dy, z + 0.03), (bx - dy, by + dx, z - 0.06),
                        (c[0], c[1], c[2], 0.92))
            # flashs d'appareils photo dans les tribunes
            if getattr(frame, "players", None) or getattr(frame, "ball_visible", False):
                try:
                    for k in range(12):
                        h1 = (k * 0.6180339 + 0.13) % 1.0
                        h2 = (k * 0.381966 + 0.37) % 1.0
                        tflash = math.sin(now * (5.0 + (k % 4)) + k * 1.7)
                        if tflash > 0.86:
                            a = (tflash - 0.86) / 0.14
                            fx = -22.0 + 44.0 * h1
                            fy = (12.8 + 4.8 * h2) if k % 2 else -(12.8 + 4.8 * h2)
                            fz = 2.6 + 3.4 * ((k * 0.754877) % 1.0)
                            disc(fx, fy, 0.12 + 0.09 * a, fz, (1.0, 0.97, 0.86), 0.78 * a, 6)
                except Exception:
                    pass
            # ondulation du filet au moment du but (anneaux sur le plan du filet)
            try:
                flash = frame.goal_flash
                if flash and now < float(flash.get("until", 0.0)):
                    side = flash.get("side", "h")
                    col = cols.get(side, (1, 1, 1))
                    gx = 20.92 if frame.ball.x >= 0 else -20.92
                    age = max(0.0, min(1.0, 1.0 - (float(flash["until"]) - now) / max(0.1, FLASH_MS / 1000.0)))
                    cy = max(-1.25, min(1.25, frame.ball.y))
                    cz = max(0.35, min(1.7, frame.ball.z))
                    for k in range(2):
                        rr = 0.18 + 0.62 * age + k * 0.30
                        if rr > 1.55:
                            continue
                        alpha = max(0.0, 0.34 * (1.0 - age) * (1.0 - 0.35 * k))
                        rgb = (col[0] * 0.7 + 0.3, col[1] * 0.7 + 0.3, col[2] * 0.7 + 0.3)
                        for i in range(18):
                            a0 = 2 * math.pi * i / 18; a1 = 2 * math.pi * (i + 1) / 18
                            c0, s0 = math.cos(a0), math.sin(a0); c1, s1 = math.cos(a1), math.sin(a1)
                            quad((gx, cy + c0 * rr, cz + s0 * rr), (gx, cy + c1 * rr, cz + s1 * rr),
                                 (gx, cy + c1 * (rr + 0.05), cz + s1 * (rr + 0.05)),
                                 (gx, cy + c0 * (rr + 0.05), cz + s0 * (rr + 0.05)),
                                 (rgb[0], rgb[1], rgb[2], alpha))
            except Exception:
                pass
            # traînée de vitesse du ballon (physique visuelle)
            if ball_state is not None:
                trail = getattr(ball_state, "trail", None) or []
                spd = float(getattr(ball_state, "speed", 0.0) or 0.0)
                if spd > 8.0 and len(trail) >= 3:
                    strength = max(0.0, min(1.0, (spd - 8.0) / 10.0))
                    for k in range(len(trail) - 1, 0, -1):
                        x0, y0, z0 = trail[k - 1]
                        x1, y1, z1 = trail[k]
                        dxx, dyy = x1 - x0, y1 - y0
                        seg = math.hypot(dxx, dyy)
                        if seg < 1e-4:
                            continue
                        px, py = -dyy / seg * 0.032, dxx / seg * 0.032
                        tfrac = 1.0 - (len(trail) - k) / float(len(trail))
                        a = 0.20 * strength * tfrac
                        quad((x0 - px, y0 - py, z0 + 0.04), (x0 + px, y0 + py, z0 + 0.04),
                             (x1 + px, y1 + py, z1 + 0.04), (x1 - px, y1 - py, z1 + 0.04),
                             (0.86, 0.94, 1.0, a))
                bounce = float(getattr(ball_state, "bounce_h", 0.0) or 0.0)
                squash = float(getattr(ball_state, "squash", 0.0) or 0.0)
                if bounce > 0.01 or squash > 0.25:
                    ring(ball_state.x, ball_state.y, 0.13, 0.21, 0.026, (0.88, 0.95, 1.0),
                         min(0.34, max(bounce * 0.9, squash * 0.30)), 20)
        except Exception:
            pass
        arr = np.asarray(rows, dtype="f4") if rows else np.zeros((0, 10), dtype="f4")
        if discs:
            tx, ty, ta = _soft_disc_template()
            D = np.asarray(discs, dtype="f4")
            n = D.shape[0]
            V = tx.shape[0]
            da = np.zeros((n, V, 10), dtype="f4")
            da[:, :, 0] = D[:, 0:1] + tx[None, :] * D[:, 2:3]
            da[:, :, 1] = D[:, 1:2] + ty[None, :] * D[:, 3:4]
            da[:, :, 2] = D[:, 4:5]
            da[:, :, 5] = 1.0
            da[:, :, 6] = 0.010; da[:, :, 7] = 0.016; da[:, :, 8] = 0.026
            da[:, :, 9] = D[:, 5:6] * ta[None, :]
            flat = da.reshape(-1, 10)
            arr = np.concatenate((arr, flat), axis=0) if len(arr) else flat
        return arr

    # ------------------------------------------------------------------ rendu
    def render(self, frame, width, height, dpr, quality_level=0, render_scale=1.0,
               target_fbo=0, shadow_on=True):
        ctx = self.ctx
        now = frame.now
        aspect = max(0.2, float(width) / max(1.0, float(height)))
        self.camera.update(frame, now, aspect)
        self.ensure_scene(frame)
        fw = max(1, int(round(width * dpr))); fh = max(1, int(round(height * dpr)))
        rw, rh = self._render_size(fw, fh, render_scale)
        q = max(0, min(2, int(quality_level or 0)))
        shadow_res = (1536 if q == 0 else 1024 if q == 1 else 512) if shadow_on else 512
        self._ensure_targets(rw, rh, shadow_res)
        t = self._targets
        light_vp = self.camera.shadow_light_matrix()
        light_bytes = mat4_to_bytes(light_vp)
        self._last_vp = self.camera.vp
        # ambiance du public : calme, tension près du but, explosion au but
        crowd_excite = 0.10
        try:
            if frame.goal_flash and now < float(frame.goal_flash.get("until", 0.0) or 0.0):
                crowd_excite = 1.0
            elif frame.celebrate and now < float(frame.celebrate.get("until", 0.0) or 0.0):
                crowd_excite = 1.0
            elif frame.duel or abs(float(frame.ball.x)) > 14.0:
                crowd_excite = 0.45
            elif any(p.shown and p.action in ("shot", "dive") for p in frame.players):
                crowd_excite = 0.68
        except Exception:
            pass
        # personnages : squelettes skinnés (Phase 4) ou instances (repli)
        char_draws = []
        if self.use_skinned:
            try:
                char_draws = build_character_draws(frame, now)
                char_draws.extend(build_sideline_draws(frame, now))
            except Exception:
                char_draws = []
        if not self.use_skinned or not char_draws:
            self.cap.reset(); self.sph.reset()
            build_frame_instances(frame, now, self.cap, self.sph)
            if self.cap.count:
                self._cap_buf.write(self.cap.bytes())
            if self.sph.count:
                self._sph_buf.write(self.sph.bytes())
        replay_mode = bool((getattr(frame, "extra", None) or {}).get("replay"))
        if replay_mode:
            ball_state = None
            ball_model = self._ball_model(frame, None)
        else:
            ball_state = self._ball_phys.update(frame)
            ball_model = self._ball_model(frame, ball_state)
        sc = self._scene
        light_boost = 0.72 + 0.036 * max(1, min(8, frame.arena.lighting))
        # ---------------- passe ombres
        if shadow_on:
            t["shadow_fbo"].use()
            ctx.viewport = (0, 0, shadow_res, shadow_res)
            ctx.enable(moderngl.DEPTH_TEST)
            ctx.depth_func = "<"
            ctx.disable(moderngl.BLEND)
            ctx.depth_mask = True
            ctx.disable(moderngl.CULL_FACE)
            ctx.clear(0.0, 0.0, 0.0, 0.0, depth=1.0)
            ps = self.prog_shadow_static
            _u_mat(ps, "uLightVP", light_vp)
            _u_mat(ps, "uModel", identity())
            _u(ps, "uKeep", 0.0)
            if sc.get("counts", {}).get("static", 0) > 0:
                sc["vao_static_shadow"].render(moderngl.TRIANGLES)
            _u_mat(ps, "uModel", ball_model)
            self.vao_ball_shadow.render(moderngl.TRIANGLES)
            if self.use_skinned and char_draws:
                pss = self.prog_skin_shadow
                _u_mat(pss, "uLightVP", light_vp)
                _u(pss, "uKeep", 0.0)
                for ch in char_draws:
                    try:
                        pss["uBones"].write(ch.get("bone_bytes") or np.ascontiguousarray(
                            ch["bones"].transpose(0, 2, 1), dtype="f4").tobytes())
                    except Exception:
                        pass
                    self.vao_char_shadow.render(moderngl.TRIANGLES)
            else:
                psh = self.prog_shadow_inst
                _u_mat(psh, "uLightVP", light_vp)
                _u(psh, "uKeep", 0.0)
                if self.cap.count:
                    self.vao_cap_shadow.render(moderngl.TRIANGLES, instances=self.cap.count)
                if self.sph.count:
                    self.vao_sph_shadow.render(moderngl.TRIANGLES, instances=self.sph.count)
        # ---------------- passe scène
        t["fbo"].use()
        ctx.viewport = (0, 0, rw, rh)
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.depth_func = "<"
        ctx.disable(moderngl.BLEND)
        ctx.depth_mask = True
        ctx.disable(moderngl.CULL_FACE)
        ctx.clear(0.012, 0.022, 0.038, 1.0, depth=1.0)
        pm = self.prog_main
        _u_mat(pm, "uVP", self.camera.vp)
        _u_mat(pm, "uShadowVP", light_vp)
        _u_mat(pm, "uModel", identity())
        _u(pm, "uCameraPos", tuple(float(x) for x in self.camera._eye))
        _u(pm, "uLightBoost", float(light_boost))
        _u(pm, "uShadowOn", 1 if shadow_on else 0)
        _u_tex(pm, "uShadowMap", t["shadow_depth"], 4)
        _u(pm, "uShadowTexel", (1.0 / float(shadow_res), 1.0 / float(shadow_res)))
        _u(pm, "uUseAlbedo", 0); _u(pm, "uUseNormalMap", 0); _u(pm, "uUseRoughMap", 0)
        _u(pm, "uOpacity", 1.0)
        _u(pm, "uTime", float(now % 1000.0))
        _u(pm, "uCrowdExcite", float(crowd_excite))
        _u(pm, "uUvScroll", 0.0); _u(pm, "uScrollTex", 0)
        # static
        _u(pm, "uRoughness", 0.74); _u(pm, "uMetallic", 0.06); _u(pm, "uEmissive", 0.0)
        if sc.get("counts", {}).get("static", 0) > 0:
            sc["vao_static"].render(moderngl.TRIANGLES)
        # crowd
        _u(pm, "uRoughness", 0.86); _u(pm, "uMetallic", 0.0); _u(pm, "uEmissive", 0.0)
        if sc.get("counts", {}).get("crowd", 0) > 0:
            sc["vao_crowd"].render(moderngl.TRIANGLES)
        # sol PBR
        _u(pm, "uUseAlbedo", 1); _u(pm, "uUseNormalMap", 1); _u(pm, "uUseRoughMap", 1)
        _u(pm, "uRoughness", 1.0); _u(pm, "uMetallic", 0.0); _u(pm, "uEmissive", 0.0)
        _u_tex(pm, "uAlbedoMap", sc["tex_floor"], 0)
        _u_tex(pm, "uNormalMap", sc["tex_floor_n"], 1)
        _u_tex(pm, "uRoughMap", sc["tex_floor_r"], 2)
        sc["vao_floor"].render(moderngl.TRIANGLES)
        # LED
        _u(pm, "uUseAlbedo", 1); _u(pm, "uUseNormalMap", 0); _u(pm, "uUseRoughMap", 0)
        _u(pm, "uRoughness", 0.38); _u(pm, "uMetallic", 0.0); _u(pm, "uEmissive", 1.55)
        _u_tex(pm, "uAlbedoMap", sc["tex_led"], 0)
        _u(pm, "uScrollTex", 1); _u(pm, "uUvScroll", 0.028)
        if sc.get("counts", {}).get("led", 0) > 0:
            sc["vao_led"].render(moderngl.TRIANGLES)
        _u(pm, "uScrollTex", 0); _u(pm, "uUvScroll", 0.0)
        # joueurs : personnages squelettés skinnés (Phase 4)
        if self.use_skinned and char_draws:
            psk = self.prog_skin
            _u_mat(psk, "uVP", self.camera.vp)
            _u_mat(psk, "uShadowVP", light_vp)
            _u(psk, "uCameraPos", tuple(float(x) for x in self.camera._eye))
            _u(psk, "uLightBoost", float(light_boost))
            _u(psk, "uShadowOn", 1 if shadow_on else 0)
            _u_tex(psk, "uShadowMap", t["shadow_depth"], 4)
            _u(psk, "uShadowTexel", (1.0 / float(shadow_res), 1.0 / float(shadow_res)))
            _u_tex(psk, "uNumberTex", self._num_tex, 3)
            for ch in char_draws:
                try:
                    psk["uBones"].write(ch.get("bone_bytes") or np.ascontiguousarray(
                        ch["bones"].transpose(0, 2, 1), dtype="f4").tobytes())
                except Exception:
                    pass
                self._set_char_colors(psk, ch["colors"])
                self._set_char_extras(psk, ch["colors"], ch.get("morph", (1.0, 1.0, 1.0)),
                                      ch.get("number", 0.0))
                self.vao_char.render(moderngl.TRIANGLES)
        elif self.cap.count or self.sph.count:
            pi = self.prog_inst
            _u_mat(pi, "uVP", self.camera.vp)
            _u_mat(pi, "uShadowVP", light_vp)
            _u(pi, "uCameraPos", tuple(float(x) for x in self.camera._eye))
            _u(pi, "uLightBoost", float(light_boost))
            _u(pi, "uShadowOn", 1 if shadow_on else 0)
            _u_tex(pi, "uShadowMap", t["shadow_depth"], 4)
            _u(pi, "uShadowTexel", (1.0 / float(shadow_res), 1.0 / float(shadow_res)))
            if self.cap.count:
                self.vao_cap.render(moderngl.TRIANGLES, instances=self.cap.count)
            if self.sph.count:
                self.vao_sph.render(moderngl.TRIANGLES, instances=self.sph.count)
        # ballon
        _u_mat(pm, "uModel", ball_model)
        _u(pm, "uUseAlbedo", 1); _u(pm, "uUseNormalMap", 0); _u(pm, "uUseRoughMap", 0)
        _u(pm, "uRoughness", 0.36); _u(pm, "uMetallic", 0.04); _u(pm, "uEmissive", 0.0); _u(pm, "uOpacity", 1.0)
        _u_tex(pm, "uAlbedoMap", self._ball_tex, 0)
        self.vao_ball.render(moderngl.TRIANGLES)
        # filets translucides
        _u_mat(pm, "uModel", identity())
        _u(pm, "uUseAlbedo", 0); _u(pm, "uUseNormalMap", 0); _u(pm, "uUseRoughMap", 0)
        _u(pm, "uRoughness", 0.55); _u(pm, "uMetallic", 0.20); _u(pm, "uEmissive", 0.15); _u(pm, "uOpacity", 0.62)
        if sc.get("counts", {}).get("net", 0) > 0:
            ctx.enable(moderngl.BLEND)
            ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
            ctx.depth_mask = False
            sc["vao_net"].render(moderngl.TRIANGLES)
            ctx.depth_mask = True
            ctx.disable(moderngl.BLEND)
        # faisceaux additifs
        if sc.get("counts", {}).get("beams", 0) and sc["buf_beams"].size > 4:
            pf = self.prog_fx
            _u_mat(pf, "uVP", self.camera.vp)
            _u(pf, "uIntensity", 1.0)
            _u(pf, "uKeep", 0.0)
            ctx.enable(moderngl.BLEND)
            ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE)
            ctx.depth_mask = False
            sc["vao_beams"].render(moderngl.TRIANGLES)
            ctx.depth_mask = True
            ctx.disable(moderngl.BLEND)
        # effets dynamiques
        fx = self._build_fx_mesh(frame, now, self.cap, self.sph, ball_state)
        if len(fx):
            nbytes = len(fx) * 10 * 4
            if nbytes <= self._fx_buf.size:
                self._fx_buf.write(fx.tobytes())
                if self._fx_vao is None:
                    self._fx_vao = ctx.vertex_array(
                        self.prog_fx, [(self._fx_buf, FX_FMT, "in_pos", "in_normal", "in_color")])
                pf = self.prog_fx
                _u_mat(pf, "uVP", self.camera.vp)
                _u(pf, "uIntensity", 1.0)
                _u(pf, "uKeep", 0.0)
                ctx.enable(moderngl.BLEND)
                ctx.blend_func = (moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA)
                ctx.depth_mask = False
                self._fx_vao.render(moderngl.TRIANGLES)
                ctx.depth_mask = True
                ctx.disable(moderngl.BLEND)
        # ---------------- post-traitement avancé (bloom + FXAA + grain)
        ctx.disable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.BLEND)
        ctx.depth_mask = False
        bloom_strength = 0.50 if q == 0 else (0.34 if q == 1 else 0.0)
        use_bloom = 0
        if bloom_strength > 0.0 and self.prog_bright is not None and self.prog_blur is not None:
            bw, bh = max(1, self._bloom_w), max(1, self._bloom_h)
            try:
                t["bloom_a_fbo"].use()
                ctx.viewport = (0, 0, bw, bh)
                ctx.clear(0.0, 0.0, 0.0, 1.0)
                pb = self.prog_bright
                _u_tex(pb, "uScene", t["color"], 0)
                _u(pb, "uThreshold", 0.86)
                self.vao_bright.render(moderngl.TRIANGLE_STRIP)
                pbl = self.prog_blur
                iters = 2 if q == 0 else 1
                for _it in range(iters):
                    t["bloom_b_fbo"].use()
                    ctx.viewport = (0, 0, bw, bh)
                    _u_tex(pbl, "uTex", t["bloom_a"], 0)
                    _u(pbl, "uDir", (1.0 / float(bw), 0.0))
                    self.vao_blur.render(moderngl.TRIANGLE_STRIP)
                    t["bloom_a_fbo"].use()
                    ctx.viewport = (0, 0, bw, bh)
                    _u_tex(pbl, "uTex", t["bloom_b"], 0)
                    _u(pbl, "uDir", (0.0, 1.0 / float(bh)))
                    self.vao_blur.render(moderngl.TRIANGLE_STRIP)
                use_bloom = 1
            except Exception:
                use_bloom = 0
        qt_fb = ctx.detect_framebuffer(int(target_fbo))
        qt_fb.use()
        ctx.viewport = (0, 0, fw, fh)
        ctx.clear(0.0, 0.0, 0.0, 1.0)
        pp = self.prog_post
        _u_tex(pp, "uScene", t["color"], 0)
        _u(pp, "uExposure", 0.96)
        if use_bloom:
            _u_tex(pp, "uBloom", t["bloom_a"], 1)
        else:
            _u_tex(pp, "uBloom", t["color"], 1)
        _u(pp, "uUseBloom", use_bloom)
        _u(pp, "uBloomStrength", float(bloom_strength))
        # profondeur de champ cinématique selon le plan actif (désactivée en palier 2)
        dof_strength = 0.0
        try:
            shot_now = self.camera.active_shot()
            if q < 2:
                dof_strength = {"ballon": 0.55, "celebration": 0.50, "panoramique": 0.28,
                                "but": 0.30, "replay": 0.42}.get(shot_now, 0.0)
                if q == 1:
                    dof_strength *= 0.75
        except Exception:
            dof_strength = 0.0
        focus_dist = 12.0
        try:
            focus_dist = float(np.linalg.norm(
                np.asarray(self.camera._eye, dtype="f4") - np.asarray(self.camera._cam_center, dtype="f4")))
        except Exception:
            pass
        _u_tex(pp, "uDepth", t["depth"], 2)
        _u(pp, "uNear", 0.4)
        _u(pp, "uFar", 160.0)
        _u(pp, "uFocus", float(max(2.0, focus_dist)))
        _u(pp, "uDofStrength", float(dof_strength))
        use_fxaa = bool(q < 2 and dof_strength < 0.05)
        _u(pp, "uUseFxaa", 1 if use_fxaa else 0)
        _u(pp, "uGrain", 0.012 if q == 0 else (0.010 if q == 1 else 0.006))
        _u(pp, "uTime", float(now % 100.0))
        _u(pp, "uSaturation", 1.07)
        _u(pp, "uContrast", 1.045)
        self.vao_post.render(moderngl.TRIANGLE_STRIP)
        ctx.depth_mask = True
        self._last_post = {"bloom": bool(use_bloom), "bloom_strength": float(bloom_strength),
                           "fxaa": bool(use_fxaa), "grain": 0.012 if q == 0 else (0.010 if q == 1 else 0.006),
                           "dof": round(dof_strength, 3), "focus": round(focus_dist, 2),
                           "quality": int(q)}

    # ------------------------------------------------------------------ infos / libération
    def invalidate_scene(self):
        self._scene_key = None

    def release_render_targets(self):
        self._release_targets()

    def release_all(self):
        self._release_targets()
        self._release_scene()
        for attr in ("_cyl_vbo", "_sph_vbo", "_cap_buf", "_sph_buf", "_ball_vbo", "_post_vbo", "_fx_buf",
                     "_white", "_ball_tex", "_num_tex", "_fx_vao", "_char_vbo", "_char_ibo"):
            try:
                obj = getattr(self, attr, None)
                if obj is not None:
                    obj.release()
            except Exception:
                pass
        for attr in ("vao_cap", "vao_sph", "vao_cap_shadow", "vao_sph_shadow",
                     "vao_ball", "vao_ball_shadow", "vao_post", "vao_char", "vao_char_shadow",
                     "vao_bright", "vao_blur"):
            try:
                obj = getattr(self, attr, None)
                if obj is not None:
                    obj.release()
            except Exception:
                pass
        for attr in ("prog_main", "prog_shadow_static", "prog_inst", "prog_shadow_inst",
                     "prog_fx", "prog_post", "prog_skin", "prog_skin_shadow",
                     "prog_bright", "prog_blur"):
            try:
                obj = getattr(self, attr, None)
                if obj is not None:
                    obj.release()
            except Exception:
                pass

    def gpu_memory_bytes(self):
        total = 0
        for obj in (getattr(self, "_cyl_vbo", None), getattr(self, "_sph_vbo", None),
                    getattr(self, "_cap_buf", None), getattr(self, "_sph_buf", None),
                    getattr(self, "_ball_vbo", None), getattr(self, "_fx_buf", None),
                    getattr(self, "_char_vbo", None), getattr(self, "_char_ibo", None)):
            try:
                if obj is not None:
                    total += int(obj.size or 0)
            except Exception:
                pass
        if self._scene:
            for k, v in self._scene.items():
                if k.startswith("buf_"):
                    try: total += int(v.size or 0)
                    except Exception: pass
            for k in ("tex_floor", "tex_floor_n", "tex_floor_r", "tex_led"):
                try:
                    tex = self._scene.get(k)
                    if tex is not None:
                        total += int(tex.width) * int(tex.height) * 4
                except Exception:
                    pass
        try:
            total += int(self._ball_tex.width) * int(self._ball_tex.height) * 4
        except Exception:
            pass
        try:
            total += int(self._num_tex.width) * int(self._num_tex.height) * 4
        except Exception:
            pass
        t = self._targets
        if t:
            try:
                total += self._rw * self._rh * 10  # RGBA16F + profondeur
            except Exception:
                pass
            try:
                total += self._shadow_res * self._shadow_res * 4
            except Exception:
                pass
            try:
                total += 2 * int(self._bloom_w) * int(self._bloom_h) * 8
            except Exception:
                pass
        return int(total)
