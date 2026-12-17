import os
import sys

PLATFORMS = [
    ("native", "native display server", {}),
    ("x11", "X11 / XWayland (GLX)", {"QT_QPA_PLATFORM": "xcb", "QT_XCB_GL_INTEGRATION": "xcb_glx",
                                     "PYOPENGL_PLATFORM": "glx"}),
    ("x11-software", "X11 with software rendering", {"QT_QPA_PLATFORM": "xcb", "QT_XCB_GL_INTEGRATION": "xcb_glx",
                                                     "PYOPENGL_PLATFORM": "glx", "LIBGL_ALWAYS_SOFTWARE": "1",
                                                     "__GLX_VENDOR_LIBRARY_NAME": "mesa",
                                                     "GALLIUM_DRIVER": "llvmpipe"}),
    ("native-software", "native display server with software rendering",
     {"LIBGL_ALWAYS_SOFTWARE": "1", "__GLX_VENDOR_LIBRARY_NAME": "mesa", "GALLIUM_DRIVER": "llvmpipe",
      "__EGL_VENDOR_LIBRARY_FILENAMES": "/usr/share/glvnd/egl_vendor.d/50_mesa.json"}),
]
FORMATS = ["core-msaa", "core", "compat"]

ENV_ATTEMPT = "RADARFORGE_GL_ATTEMPT"
ENV_FORCE = "RADARFORGE_GL"                # user override, e.g. RADARFORGE_GL=x11
ENV_SIMULATE_FAIL = "RADARFORGE_GL_SIMULATE_FAIL"


IS_LINUX = sys.platform.startswith("linux")


def _wayland_session() -> bool:
    if not IS_LINUX:
        return False
    return bool(os.environ.get("WAYLAND_DISPLAY")) or os.environ.get("XDG_SESSION_TYPE") == "wayland"


def platform_order(saved: str | None, forced: str | None) -> list:
    keys = [p[0] for p in PLATFORMS]
    if not IS_LINUX:
        keys = ["native"]
        forced = None if forced not in keys else forced
        saved = None if saved not in keys else saved
    elif not _wayland_session():
        keys = [k for k in keys if k != "native-software"]
    order = []
    for k in ([forced] if forced else []) + ([saved] if saved else []) + keys:
        if k in keys and k not in order:
            order.append(k)
    return order


def apply_platform_env(key: str):
    if not IS_LINUX:
        return
    env = dict(next(p[2] for p in PLATFORMS if p[0] == key))
    if key.startswith("native"):
        qpa = os.environ.get("QT_QPA_PLATFORM", "")
        if _wayland_session() and not qpa.startswith("xcb"):
            env.setdefault("PYOPENGL_PLATFORM", "egl")
    for k, v in env.items():
        os.environ[k] = v
    if key.endswith("software") and not os.path.exists(os.environ.get("__EGL_VENDOR_LIBRARY_FILENAMES", "/")):
        os.environ.pop("__EGL_VENDOR_LIBRARY_FILENAMES", None)


def label(key: str) -> str:
    return next((p[1] for p in PLATFORMS if p[0] == key), key)


def make_format(kind: str):
    from PySide6.QtGui import QSurfaceFormat
    f = QSurfaceFormat()
    f.setVersion(3, 3)
    f.setProfile(QSurfaceFormat.CompatibilityProfile if kind == "compat" else QSurfaceFormat.CoreProfile)
    f.setSamples(4 if kind == "core-msaa" else 0)
    f.setSwapInterval(1)
    return f


def probe_format(kind: str) -> tuple:
    from PySide6.QtGui import QOffscreenSurface, QOpenGLContext
    if kind == "core-msaa" and "msaa" in os.environ.get(ENV_SIMULATE_FAIL, "").split(","):
        return False, "simulated failure"
    ctx = QOpenGLContext()
    ctx.setFormat(make_format(kind))
    if not ctx.create():
        return False, "context creation failed"
    surf = QOffscreenSurface()
    surf.setFormat(ctx.format())
    surf.create()
    if not ctx.makeCurrent(surf):
        return False, "could not make context current"
    try:
        f = ctx.format()
        if (f.majorVersion(), f.minorVersion()) < (3, 3):
            return False, f"only OpenGL {f.majorVersion()}.{f.minorVersion()}"
        from OpenGL import GL
        ver = GL.glGetString(GL.GL_VERSION)
        ren = GL.glGetString(GL.GL_RENDERER)
        if not ver:
            return False, "PyOpenGL could not query the context"
        return True, f"{ver.decode(errors='replace')} / {(ren or b'?').decode(errors='replace')}"
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"
    finally:
        ctx.doneCurrent()


def attempt_order(saved_platform, saved_format, forced=None) -> list:
    fmts = []
    for k in ([saved_format] if saved_format else []) + FORMATS:
        if k in FORMATS and k not in fmts:
            fmts.append(k)
    out = []
    for p in platform_order(saved_platform, forced):
        for f in fmts:
            out.append((p, f))
    return out


def describe(attempt) -> str:
    p, f = attempt
    return f"{label(p)}, {FORMAT_LABELS.get(f, f)}"


FORMAT_LABELS = {"core-msaa": "OpenGL 3.3 core + antialiasing", "core": "OpenGL 3.3 core",
                 "compat": "OpenGL 3.3 compatibility"}

FAILURE_MARKERS = ("Failed to make context current", "Failed to create wrapper texture",
                   "Failed to create context", "QOpenGLWidget: Failed", "Could not create EGL",
                   "failed to create drawable", "GLXBadDrawable", "BadMatch")


BEFORE_EXEC: list = []


def restart_with_next(order: list, attempt: int, reason: str) -> bool:
    nxt = attempt + 1
    if nxt >= len(order):
        return False
    for fn in BEFORE_EXEC:
        try:
            fn()
        except Exception:
            pass
    env = dict(os.environ)
    for _k, _l, penv in PLATFORMS:
        for var in penv:
            env.pop(var, None)
    env.pop("PYOPENGL_PLATFORM", None)
    env[ENV_ATTEMPT] = str(nxt)
    print(f"RadarForge: {describe(order[attempt])} failed ({reason}); trying {describe(order[nxt])}…",
          file=sys.stderr, flush=True)
    if getattr(sys, "frozen", False):
        args = [sys.executable] + sys.argv[1:]
    else:
        args = [sys.executable, "-m", "radarforge"] + sys.argv[1:]
    for stream in (sys.stderr, sys.stdout):
        try:
            stream.flush()
        except Exception:
            pass
    try:
        if IS_LINUX or sys.platform == "darwin":
            os.execve(sys.executable, args, env)          # replaces this process
        else:
            import subprocess
            subprocess.Popen(args, env=env, close_fds=True)
            os._exit(0)
    except OSError as exc:
        print("RadarForge: could not restart:", exc, file=sys.stderr)
        return False
    return True


def is_software(info: str) -> bool:
    """True if a GL renderer string looks like CPU rendering."""
    low = (info or "").lower()
    return any(k in low for k in ("llvmpipe", "softpipe", "swrast", "software rasterizer", "lavapipe"))
