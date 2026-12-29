# -*- coding: utf-8 -*-
"""Vue Qt QOpenGLWidget du moteur de rendu moderne (ModernGL)."""
import time
import numpy as np

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QSurfaceFormat
from PySide6.QtWidgets import QSizePolicy
from PySide6.QtOpenGLWidgets import QOpenGLWidget

from .camera import MatchCamera
from .frame import build_match_frame

MAX_PIXELS = 4_000_000


class ModernPitch3DView(QOpenGLWidget):
    """QOpenGLWidget moderne : ModernGL/PBR, ombres, caméras TV, repli 2D."""

    fallback_requested = Signal(str)
    frame_tick = Signal()
    camera_changed = Signal(str)
    quality_changed = Signal(int)

    CAMERAS = MatchCamera.CAMERAS
    EXTRA_CAMERAS = MatchCamera.EXTRA_CAMERAS
    CAMERA_LABELS = MatchCamera.CAMERA_LABELS
    CAMERA_ALIASES = MatchCamera.CAMERA_ALIASES
    CAMERA_TRANSITION_S = MatchCamera.CAMERA_TRANSITION_S
    MAX_SS_PIXELS = MAX_PIXELS
    IS_MODERN_RENDERER = True

    def __init__(self, model, parent=None):
        super().__init__(parent)
        self.model = model
        self.setObjectName("Pitch3D")
        self.setMinimumSize(420, 250)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        try:
            fmt = QSurfaceFormat()
            fmt.setSamples(0)
            fmt.setDepthBufferSize(0)
            fmt.setStencilBufferSize(0)
            fmt.setSwapBehavior(QSurfaceFormat.DoubleBuffer)
            self.setFormat(fmt)
        except Exception:
            pass
        self.setUpdateBehavior(QOpenGLWidget.NoPartialUpdate)
        self.gl_ok = False
        self.gl_failed = False
        self.fallback_reason = ""
        self._fallback_sent = False
        self._ctx = None
        self._renderer = None
        self._ctx_hooked = False
        self.camera = MatchCamera()
        self._camera_mode = self.camera._camera_mode
        self._mvp = np.eye(4, dtype="f4")
        self._timer = QTimer(self)
        self._timer.setInterval(16)
        try:
            self._timer.setTimerType(Qt.PreciseTimer)
        except Exception:
            pass
        self._timer.timeout.connect(self._on_frame)
        self._frame_serial = 0
        self._quality_level = 0
        self._perf_ema = 0.0
        self._perf_slow = 0
        self._perf_fast = 0
        self._last_frame_ms = 0.0
        self._detail = 1.0
        self._perf_scale = 1.0
        self._frames_drawn = 0
        self._gpu_upload_bytes = 0
        self._gpu_peak_bytes = 0
        self._last_ss_size = None
        self._render_now = 0.0
        self._last_error = ""
        self._last_paint_mono = 0.0
        self._cpu_ema = 0.0
        # état de compatibilité avec l'overlay / les tests
        self._eye = self.camera._eye
        self._cam_eye = None
        self._cam_center = None
        self._cam_fov = None

    # ------------------------------------------------------------------ cycle de vie
    def initializeGL(self):
        try:
            import moderngl
            from .renderer import ModernRenderer
            self._ctx = moderngl.create_context()
            self._renderer = ModernRenderer(self._ctx)
            self._renderer.camera = self.camera
            self.gl_ok = True
            self.gl_failed = False
            self._last_error = ""
            try:
                ctx = self.context()
                if ctx is not None and not self._ctx_hooked:
                    ctx.aboutToBeDestroyed.connect(self._on_context_destroyed)
                    self._ctx_hooked = True
            except Exception:
                pass
        except Exception as exc:
            self._fail("initialisation ModernGL : %s" % exc)

    def _on_context_destroyed(self):
        try:
            if self._renderer is not None:
                self._renderer.release_render_targets()
        except Exception:
            pass
        self._renderer = None
        self._ctx = None
        self.gl_ok = False

    def _fail(self, reason):
        self.gl_ok = False
        self.gl_failed = True
        self.fallback_reason = str(reason)
        self._last_error = self.fallback_reason
        try:
            self._timer.stop()
        except Exception:
            pass
        if not self._fallback_sent:
            self._fallback_sent = True
            try:
                QTimer.singleShot(0, lambda r=self.fallback_reason: self.fallback_requested.emit(r))
            except Exception:
                pass

    def start(self):
        if not self.gl_failed and not self._timer.isActive():
            self._timer.start()

    def stop(self):
        try:
            self._timer.stop()
        except Exception:
            pass

    def invalidate_scene(self):
        try:
            if self._renderer is not None:
                self._renderer.invalidate_scene()
            self.update()
        except Exception:
            pass

    def showEvent(self, event):
        super().showEvent(event)
        self.start()
        QTimer.singleShot(650, self._check_context)

    def hideEvent(self, event):
        self.stop()
        try:
            self._release_ss_fbo()
        except Exception:
            pass
        super().hideEvent(event)

    def closeEvent(self, event):
        self.stop()
        try:
            self.release_gpu_resources(full=True)
        except Exception:
            pass
        super().closeEvent(event)

    def _check_context(self):
        if self.gl_failed or self.gl_ok:
            return
        try:
            if not self.isValid():
                self._fail("contexte OpenGL indisponible")
        except Exception:
            pass

    def _release_ss_fbo(self):
        try:
            if self._renderer is not None:
                self._renderer.release_render_targets()
        except Exception:
            pass
        self._last_ss_size = None

    def release_gpu_resources(self, full=False):
        self._release_ss_fbo()
        if full and self._renderer is not None:
            try:
                self._renderer.release_all()
            except Exception:
                pass
            self._renderer = None
            self.gl_ok = False

    def gpu_memory_bytes(self):
        if self._renderer is not None:
            try:
                return int(self._renderer.gpu_memory_bytes())
            except Exception:
                return 0
        return 0

    def quality_report(self):
        try:
            perf = float(getattr(self, "_perf_ema", 0.0) or 0.0)
            fps = (1000.0 / perf) if perf > 0.01 else 0.0
            report = {
                "level": int(getattr(self, "_quality_level", 0) or 0),
                "detail": round(float(getattr(self, "_detail", 1.0) or 1.0), 3),
                "perf_scale": round(float(getattr(self, "_perf_scale", 1.0) or 1.0), 3),
                "perf_ms": round(perf, 2),
                "cpu_ms": round(float(getattr(self, "_cpu_ema", 0.0) or 0.0), 2),
                "fps_estimate": round(fps, 1),
                "frames": int(getattr(self, "_frames_drawn", 0) or 0),
                "gpu_memory_bytes": self.gpu_memory_bytes(),
                "gpu_peak_bytes": int(getattr(self, "_gpu_peak_bytes", 0) or 0),
                "ss_size": getattr(self, "_last_ss_size", None),
                "camera": self.camera._camera_mode,
                "renderer": "moderngl",
            }
            if self._renderer is not None:
                report["scene_builds"] = int(getattr(self._renderer, "_scene_builds", 0))
                report["scene_build_ms"] = round(float(getattr(self._renderer, "_build_ms", 0.0)), 2)
                report["skinned"] = bool(getattr(self._renderer, "use_skinned", False))
                report["character_source"] = str(getattr(self._renderer, "_char_source", ""))
                chars = getattr(self._renderer, "_char_mesh", None)
                if chars is not None:
                    report["character_vertices"] = int(chars.vertex_count)
                    report["character_triangles"] = int(chars.triangle_count)
            return report
        except Exception:
            return {"level": 0, "detail": 1.0, "perf_scale": 1.0, "perf_ms": 0.0,
                    "fps_estimate": 0.0, "frames": 0, "gpu_memory_bytes": 0,
                    "gpu_peak_bytes": 0, "ss_size": None, "camera": "tactique",
                    "renderer": "moderngl"}

    def quality_level(self):
        return int(getattr(self, "_quality_level", 0) or 0)

    def perf_ms(self):
        return float(getattr(self, "_perf_ema", 0.0) or 0.0)

    def _capped_render_size(self, fw, fh, ss):
        fw = max(1, int(fw)); fh = max(1, int(fh)); ss = max(1.0, float(ss))
        if fw * fh * ss * ss > MAX_PIXELS:
            ss = max(1.0, (MAX_PIXELS / float(fw * fh)) ** 0.5)
        return max(1, int(fw * ss)), max(1, int(fh * ss)), ss

    def _adapt_quality(self, elapsed_ms):
        try:
            ms = max(0.0, float(elapsed_ms))
        except Exception:
            return
        self._last_frame_ms = ms
        ema = float(getattr(self, "_perf_ema", 0.0) or 0.0)
        self._perf_ema = ms if ema <= 0.0 else (ema + (ms - ema) * 0.08)
        ema = self._perf_ema
        if ema > 20.0:
            self._perf_slow = int(getattr(self, "_perf_slow", 0)) + 1
            self._perf_fast = 0
        elif ema < 12.0:
            self._perf_fast = int(getattr(self, "_perf_fast", 0)) + 1
            self._perf_slow = 0
        else:
            self._perf_slow = 0
            self._perf_fast = 0
        level = int(getattr(self, "_quality_level", 0) or 0)
        if self._perf_slow >= 30 and level < 2:
            level = min(2, level + 1)
            self._perf_slow = 0
        elif self._perf_fast >= 240 and level > 0:
            level = max(0, level - 1)
            self._perf_fast = 0
        previous = int(getattr(self, "_quality_level", 0) or 0)
        self._quality_level = level
        if level <= 0:
            self._detail = 1.0; self._perf_scale = 1.0
        elif level == 1:
            self._detail = 0.80; self._perf_scale = 0.82
        else:
            self._detail = 0.62; self._perf_scale = 0.62
        if level != previous:
            try:
                self.quality_changed.emit(level)
            except Exception:
                pass

    def _on_frame(self):
        if not self.isVisible():
            return
        self._frame_serial += 1
        self.update()
        try:
            self.frame_tick.emit()
        except Exception:
            pass

    # ------------------------------------------------------------------ caméras / projection
    def camera_label(self):
        return self.camera.camera_label()

    def set_camera_mode(self, mode):
        label, changed = self.camera.set_camera_mode(mode)
        self._camera_mode = self.camera._camera_mode
        if changed:
            try:
                self.camera_changed.emit(label)
            except Exception:
                pass
        try:
            self.update()
        except Exception:
            pass
        return label

    def cycle_camera(self):
        label, changed = self.camera.cycle_camera(extended=False)
        self._camera_mode = self.camera._camera_mode
        if changed:
            try:
                self.camera_changed.emit(label)
            except Exception:
                pass
        try:
            self.update()
        except Exception:
            pass
        return label

    def camera_is_transitioning(self, now=None):
        return self.camera.camera_is_transitioning(now)

    def project(self, x, y, z):
        return self.camera.project(x, y, z, self.width(), self.height())

    def entity_world_pos(self, ent):
        now = float(getattr(self, "_render_now", 0.0) or time.monotonic())
        p = None
        sample = getattr(self.model, "sample_entity", None)
        if sample is not None:
            try:
                p = sample(ent, now)
            except Exception:
                p = None
        if p is None:
            try:
                p = (float(ent["pos"][0]), float(ent["pos"][1]))
            except Exception:
                return None
        return (float(p[0]) - 0.5) * 40.0, (float(p[1]) - 0.5) * 20.0

    # ------------------------------------------------------------------ rendu
    def paintGL(self):
        if not self.gl_ok or self._renderer is None:
            return
        try:
            t0 = time.perf_counter()
            now = time.monotonic()
            interval_ms = 0.0
            if self._last_paint_mono > 0.0:
                interval_ms = (now - self._last_paint_mono) * 1000.0
            self._last_paint_mono = now
            self._render_now = now
            frame = build_match_frame(self.model, now)
            dpr = float(self.devicePixelRatioF() or 1.0)
            builds_before = int(getattr(self._renderer, "_scene_builds", 0) or 0)
            self._renderer.render(
                frame, max(1, self.width()), max(1, self.height()), dpr,
                quality_level=self._quality_level, render_scale=self._perf_scale,
                target_fbo=int(self.defaultFramebufferObject()), shadow_on=True,
            )
            rebuilt = int(getattr(self._renderer, "_scene_builds", 0) or 0) != builds_before
            self._mvp = self._renderer.camera.vp
            self._eye = self._renderer.camera._eye
            self._cam_eye = self._renderer.camera._cam_eye
            self._cam_center = self._renderer.camera._cam_center
            self._cam_fov = self._renderer.camera._cam_fov
            self._last_ss_size = (self._renderer._rw, self._renderer._rh)
            self._frames_drawn += 1
            cpu_ms = (time.perf_counter() - t0) * 1000.0
            self._cpu_ema = cpu_ms if self._cpu_ema <= 0.0 else (self._cpu_ema + (cpu_ms - self._cpu_ema) * 0.08)
            mem = self.gpu_memory_bytes()
            if mem > self._gpu_peak_bytes:
                self._gpu_peak_bytes = mem
            if rebuilt or self._frames_drawn <= 2 or interval_ms <= 0.0 or interval_ms > 250.0:
                self._perf_ema = 0.0
                self._perf_slow = 0
            else:
                self._adapt_quality(interval_ms)
        except Exception as exc:
            self._fail("rendu OpenGL : %s" % exc)

    def resizeGL(self, w, h):
        pass
