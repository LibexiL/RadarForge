from __future__ import annotations

import hashlib
import os
import platform
import re
import shutil
import subprocess
import sys
import zipfile
import dataclasses
from dataclasses import dataclass, field
from pathlib import Path

from . import __version__

REPO = "LibexiL/RadarForge"
WEB = f"https://github.com/{REPO}"
RELEASES_PAGE = f"{WEB}/releases"
API_URL = f"https://api.github.com/repos/{REPO}/releases?per_page=20"
ENV_API = "RADARFORGE_UPDATE_API"
ENV_OFF = "RADARFORGE_NO_UPDATE_CHECK"
UA = {"User-Agent": f"RadarForge/{__version__} (update check; github.com/{REPO})"}
CHECK_EVERY_S = 20 * 3600                    # automatic checks: about once a day
RETRY_S = 3600


class UpdateError(Exception):
    """A failure to show the user as it is."""


class Cancelled(Exception):
    pass


# --------------------------------------------------------------------------- versions
def parse_version(text: str):
    m = re.fullmatch(r"[vV]?(\d+(?:\.\d+){0,3})", (text or "").strip())
    if not m:
        return None
    t = tuple(int(x) for x in m.group(1).split("."))
    return t + (0,) * (4 - len(t))


def is_newer(version: str, than: str = __version__) -> bool:
    a, b = parse_version(version), parse_version(than)
    return a is not None and b is not None and a > b


# --------------------------------------------------------------------------- releases
@dataclass
class Asset:
    name: str
    url: str
    size: int = 0
    digest: str = ""


@dataclass
class Release:
    version: str
    tag: str                  # "v1.11.0"
    title: str
    notes: str                # markdown
    page: str                 # the release's web page
    published: str = ""
    assets: list = field(default_factory=list)
    source_zip: str = ""      # GitHub's own archive of the tag

    def asset(self, pattern: str):
        for a in self.assets:
            if re.fullmatch(pattern, a.name, flags=re.IGNORECASE):
                return a
        return None


def parse_releases(data) -> list:
    out = []
    for r in data if isinstance(data, list) else []:
        if not isinstance(r, dict) or r.get("draft") or r.get("prerelease"):
            continue
        tag = str(r.get("tag_name") or "")
        v = parse_version(tag)
        if v is None:
            continue
        assets = [Asset(str(a.get("name") or ""), str(a.get("browser_download_url") or ""), int(a.get("size") or 0),
                        str(a.get("digest") or "")) for a in r.get("assets") or [] if isinstance(a, dict)]
        out.append(Release(version=tag.lstrip("vV"), tag=tag, title=str(r.get("name") or tag),
                           notes=str(r.get("body") or ""), page=str(r.get("html_url") or RELEASES_PAGE),
                           published=str(r.get("published_at") or ""), assets=assets,
                           source_zip=str(r.get("zipball_url") or "")))
    out.sort(key=lambda rel: parse_version(rel.version), reverse=True)
    return out


def newer_than(releases: list, current: str = __version__) -> list:
    return [r for r in releases if is_newer(r.version, current)]


def fetch_releases(timeout: float = 15) -> list:
    try:
        return _fetch_api(timeout)
    except UpdateError as exc:
        try:
            rels = _fetch_web(timeout)
        except Exception:
            raise exc from None
        print(f"update check: {exc} Read the release page instead.", file=sys.stderr, flush=True)
        return rels


def _fetch_api(timeout: float) -> list:
    import requests
    url = _test_api() or API_URL
    try:
        r = requests.get(url, timeout=timeout, headers={**UA, "Accept": "application/vnd.github+json",
                                                        "X-GitHub-Api-Version": "2022-11-28"})
    except requests.RequestException as exc:
        raise UpdateError(f"GitHub could not be reached ({type(exc).__name__}). Check the internet connection.")
    if r.status_code in (403, 429) and (r.headers.get("X-RateLimit-Remaining") == "0" or r.status_code == 429):
        raise UpdateError("GitHub's limit on update checks from this address was reached. Try again in an hour.")
    if r.status_code != 200:
        raise UpdateError(f"GitHub answered with an error (HTTP {r.status_code}).")
    try:
        return parse_releases(r.json())
    except ValueError:
        raise UpdateError("GitHub's answer could not be read.")


def _web_base() -> str:
    test = _test_api()
    return test.rsplit("/", 1)[0] if test else WEB


# github.com itself, which the API's hourly limit doesn't cover
def _fetch_web(timeout: float) -> list:
    import requests
    from urllib.parse import unquote
    web = _web_base()
    try:
        r = requests.get(f"{web}/releases/latest", headers=UA, timeout=timeout, allow_redirects=False)
    except requests.RequestException as exc:
        raise UpdateError(f"GitHub could not be reached ({type(exc).__name__}). Check the internet connection.")
    m = re.search(r"/releases/tag/([^/?#]+)$", r.headers.get("Location", ""))
    tag = unquote(m.group(1)) if m and r.status_code in (301, 302, 303, 307, 308) else ""
    if parse_version(tag) is None:
        raise UpdateError("GitHub's release page could not be read.")
    version = tag.lstrip("vV")
    assets = []
    for name in (f"RadarForge-Setup-{version}.exe", f"RadarForge-{version}-x86_64.AppImage"):
        url = f"{web}/releases/download/{tag}/{name}"
        try:
            h = requests.head(url, headers=UA, timeout=timeout, allow_redirects=False)
        except requests.RequestException:
            continue
        if h.status_code in (200, 301, 302, 303, 307, 308):
            assets.append(Asset(name, url))
    text = _changelog_text(timeout)
    out = [Release(version=version, tag=tag, title=f"RadarForge {version}", notes=changelog_section(text, version),
                   page=f"{WEB}/releases/tag/{tag}", assets=assets, source_zip=f"{web}/archive/refs/tags/{tag}.zip")]
    for v in changelog_versions(text):
        if is_newer(version, v):
            out.append(Release(version=v, tag=f"v{v}", title=f"RadarForge {v}", notes=changelog_section(text, v),
                               page=f"{WEB}/releases/tag/v{v}"))
    out.sort(key=lambda rel: parse_version(rel.version), reverse=True)
    return out


CHANGELOG_URL = "https://raw.githubusercontent.com/LibexiL/RadarForge/main/CHANGELOG.md"


def changelog_section(text: str, version: str) -> str:
    lines = text.replace("\r\n", "\n").split("\n")
    out, on = [], False
    for line in lines:
        if line.startswith("## "):
            if on:
                break
            head = line[3:].strip()
            on = head == version or head.startswith(version + " ") or head.startswith(version + " –")
            continue
        if on:
            out.append(line)
    return "\n".join(out).strip()


def changelog_versions(text: str) -> list:
    return [m.group(1) for m in re.finditer(r"^## +[vV]?(\d+(?:\.\d+){0,3})(?![.\d])", text or "", re.M)]


def _changelog_text(timeout: float = 10) -> str:
    test = _test_api()
    url = (test.rsplit("/", 1)[0] + "/CHANGELOG.md") if test else CHANGELOG_URL
    try:
        import requests
        r = requests.get(url, timeout=timeout, headers=UA)
        return r.text if r.status_code == 200 else ""
    except Exception:
        return ""


def fill_notes_from_changelog(releases: list, timeout: float = 10) -> list:
    if not any(not (r.notes or "").strip() for r in releases):
        return releases
    text = _changelog_text(timeout)
    if not text:
        return releases
    out = []
    for rel in releases:
        if not (rel.notes or "").strip():
            sec = changelog_section(text, rel.version)
            if sec:
                rel = dataclasses.replace(rel, notes=sec)
        out.append(rel)
    return out


def combined_notes(releases: list, limit: int = 6) -> str:
    releases = fill_notes_from_changelog(releases)
    parts = []
    for r in releases[:limit]:
        body = (r.notes or "").strip().replace("\r\n", "\n")
        if not body.startswith("#"):
            body = f"## {r.title or r.version}\n\n{body or '(no notes)'}"
        parts.append(body)
    if len(releases) > limit:
        parts.append(f"…and {len(releases) - limit} older releases: see the [release page]({RELEASES_PAGE}).")
    return "\n\n".join(parts)


# --------------------------------------------------------------------------- how this copy was installed
@dataclass
class Install:
    kind: str
    path: Path | None = None


def _same(a: Path, b: Path) -> bool:
    try:
        return os.path.normcase(str(Path(a).resolve())) == os.path.normcase(str(Path(b).resolve()))
    except OSError:
        return False


def _inside(path, folder) -> bool:
    try:
        return Path(folder).resolve() in Path(path).resolve().parents
    except OSError:
        return False


def detect_install(env=None, frozen=None, plat=None, executable=None, prefix=None, package_dir=None) -> Install:
    env = os.environ if env is None else env
    frozen = bool(getattr(sys, "frozen", False)) if frozen is None else frozen
    plat = sys.platform if plat is None else plat
    exe = Path(executable or sys.executable)
    pkg = Path(package_dir or Path(__file__).resolve().parent)
    prefix = Path(prefix or sys.prefix)
    appimage, appdir = env.get("APPIMAGE"), env.get("APPDIR")
    if (plat.startswith("linux") and frozen and appimage and appdir and Path(appimage).is_file()
            and _inside(exe, appdir)):
        return Install("appimage", Path(appimage))
    if frozen:
        if plat == "win32" and any(exe.parent.glob("unins*.exe")):
            return Install("windows-setup", exe.parent)
        return Install("manual", exe.parent)
    root = pkg.parent
    if (root / ".git").exists():
        return Install("git", root)
    home = Path(env.get("HOME") or env.get("USERPROFILE") or Path.home())
    if plat == "win32":
        local = Path(env.get("LOCALAPPDATA") or home / "AppData" / "Local")
        if _same(prefix, local / "RadarForge" / "venv"):
            return Install("windows-venv", prefix)
    elif plat.startswith("linux"):
        data = Path(env.get("XDG_DATA_HOME") or home / ".local" / "share")
        if _same(prefix, data / "radarforge" / "venv"):
            return Install("linux-venv", prefix)
    if (root / "Linux" / "run.sh").is_file() or (root / "Windows" / "run.bat").is_file():
        return Install("portable", root)
    return Install("manual", root)


SOURCE_KINDS = ("linux-venv", "windows-venv", "portable")


def pick_asset(release: Release, kind: str, machine: str | None = None):
    machine = (machine or platform.machine() or "").lower()
    v = re.escape(release.version)
    if kind == "windows-setup":
        return release.asset(rf"RadarForge-Setup-{v}\.exe")
    if kind == "appimage":
        return release.asset(rf"RadarForge-{v}-x86_64\.AppImage") if machine in ("x86_64", "amd64") else None
    if kind in SOURCE_KINDS:
        a = release.asset(rf"RadarForge-{v}\.zip")
        if a is None and release.source_zip:
            a = Asset(f"RadarForge-{release.version}-source.zip", release.source_zip)
        return a
    return None


def _mb(n: int) -> str:
    return f"{n / 1e6:.0f} MB" if n >= 1e6 else (f"{n / 1e3:.0f} kB" if n else "")


@dataclass
class Plan:
    asset: Asset | None
    text: str                 # what pressing the button does
    button: str = ""
    waiting: bool = False     # the file this needs isn't on the release yet


def plan(install: Install, release: Release, machine: str | None = None) -> Plan:
    kind = install.kind
    machine = (machine or platform.machine() or "").lower()
    if kind == "git":
        return Plan(None, f"This copy runs from a git checkout. Update it with <code>git pull</code> in "
                          f"{install.path}.")
    if kind == "manual" or (kind == "appimage" and machine not in ("x86_64", "amd64")):
        return Plan(None, "Download the new version from its release page.")
    a = pick_asset(release, kind, machine)
    if a is None:
        what = {"windows-setup": "Windows installer", "appimage": "AppImage"}.get(kind, "download")
        return Plan(None, f"The {what} for {release.version} isn't on the release page yet: GitHub builds it in the "
                          "first few minutes after a release. Try again shortly.", waiting=True)
    size = _mb(a.size)
    size = f" ({size})" if size else ""
    if kind == "windows-setup":
        return Plan(a, f"Downloads the installer{size}. RadarForge then closes, the update installs, and RadarForge "
                       "starts again. Settings are kept.", "Install and restart")
    if kind == "appimage":
        return Plan(a, f"Downloads the new AppImage{size} and puts it in place of <b>{install.path.name}</b>, so "
                       "shortcuts to it keep working. Restart RadarForge afterwards to use it.", "Download and install")
    if kind == "linux-venv":
        return Plan(a, f"Downloads the new version{size} and runs its installer (install.sh), showing its output "
                       "here. It updates the Python packages too, which can take a few minutes. Restart RadarForge "
                       "when it's done.", "Install update")
    if kind == "windows-venv":
        return Plan(a, f"Downloads the new version{size}. RadarForge then closes, a window shows the installer "
                       "(install.bat) updating it, which can take a few minutes, and RadarForge starts again.",
                    "Install and restart")
    return Plan(a, f"Saves the new version's ZIP{size} to your Downloads folder. Extract it and start RadarForge "
                   "from the new folder (run or install) as before.", "Download")


# --------------------------------------------------------------------------- downloading
def _test_api():
    return None if getattr(sys, "frozen", False) else (os.environ.get(ENV_API) or None)


def _allowed(url: str) -> bool:
    from urllib.parse import unquote, urlsplit
    try:
        u = urlsplit(url or "")
        host, port = u.hostname, u.port
    except ValueError:
        return False
    path = unquote(u.path)
    if "\\" in path or any(seg in (".", "..") for seg in path.split("/")) or u.username or u.password:
        return False
    test = _test_api()
    if test:
        t = urlsplit(test)
        if (u.scheme, u.netloc) == (t.scheme, t.netloc):
            return True
    if u.scheme != "https" or port not in (None, 443):
        return False
    low = path.lower()
    if host == "github.com":
        return (low.startswith(f"/{REPO}/releases/download/".lower())
                or low.startswith(f"/{REPO}/archive/refs/tags/".lower()))
    if host == "api.github.com":
        return low.startswith(f"/repos/{REPO}/zipball/".lower())
    return False


def download(asset: Asset, dest: Path, progress=None, cancelled=None, timeout: float = 30) -> Path:
    import requests
    if not _allowed(asset.url):
        raise UpdateError(f"unexpected download address: {asset.url}")
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if asset.size:
        free = shutil.disk_usage(dest.parent).free
        if free < asset.size + (20 << 20):
            raise UpdateError(f"not enough free disk space in {dest.parent} ({_mb(free)} free, "
                              f"{_mb(asset.size)} needed)")
    part = dest.with_name(dest.name + ".part")
    h = hashlib.sha256()
    done = 0
    try:
        with requests.get(asset.url, headers=UA, stream=True, timeout=timeout) as r:
            if r.status_code != 200:
                raise UpdateError(f"the download failed (HTTP {r.status_code})")
            total = asset.size or int(r.headers.get("Content-Length") or 0)
            with open(part, "wb") as fh:
                for chunk in r.iter_content(256 * 1024):
                    if cancelled is not None and cancelled():
                        raise Cancelled()
                    if not chunk:
                        continue
                    fh.write(chunk)
                    h.update(chunk)
                    done += len(chunk)
                    if progress is not None:
                        progress(done, total)
                fh.flush()
                os.fsync(fh.fileno())
        if asset.size and done != asset.size:
            raise UpdateError(f"the download stopped early ({_mb(done)} of {_mb(asset.size)})")
        if asset.digest.lower().startswith("sha256:") and h.hexdigest() != asset.digest[7:].strip().lower():
            raise UpdateError("the download is damaged (its checksum doesn't match GitHub's)")
        os.replace(part, dest)
    except requests.RequestException as exc:
        _unlink(part)
        raise UpdateError(f"the download failed ({type(exc).__name__})")
    except BaseException:
        _unlink(part)
        raise
    return dest


def _unlink(p: Path):
    try:
        Path(p).unlink()
    except OSError:
        pass


def updates_dir() -> Path:
    from .config import CACHE_DIR
    return CACHE_DIR / "updates"


def clear_old_downloads(min_age_s: float = 3600):
    import time
    d = updates_dir()
    if not d.is_dir():
        return
    for p in d.iterdir():
        try:
            if time.time() - p.stat().st_mtime < min_age_s:
                continue
            shutil.rmtree(p) if p.is_dir() else p.unlink()
        except OSError:
            pass


# --------------------------------------------------------------------------- source installs
def extract_zip(zip_path: Path, dest: Path) -> Path:
    dest = Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    dest.mkdir(parents=True)
    base = dest.resolve()
    try:
        with zipfile.ZipFile(zip_path) as z:
            for info in z.infolist():
                target = (base / info.filename).resolve()
                if target != base and base not in target.parents:
                    raise UpdateError(f"the download contains an unsafe path: {info.filename}")
            z.extractall(base)
    except zipfile.BadZipFile:
        raise UpdateError("the download is not a valid ZIP file")
    return base


def find_program(root: Path) -> Path | None:
    root = Path(root)
    for cand in [root] + sorted(p for p in root.iterdir() if p.is_dir()):
        if (cand / "radarforge" / "__init__.py").is_file() and (cand / "pyproject.toml").is_file():
            return cand
    return None


def program_version(program: Path) -> str:
    m = re.search(r'__version__\s*=\s*"([^"]+)"', (Path(program) / "radarforge" / "__init__.py").read_text("utf-8"))
    return m.group(1) if m else ""


def installer_env() -> dict:
    env = clean_env()
    for k in ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "VIRTUAL_ENV", "PYTHONNOUSERSITE"):
        env.pop(k, None)
    env["RF_UPDATE"] = "1"
    return env


WINDOWS_UPDATE_SCRIPT = "\r\n".join([
    "@echo off",
    "title Updating RadarForge",
    "echo Waiting for RadarForge to close...",
    'powershell -NoProfile -NonInteractive -Command "Wait-Process -Id $env:RF_PID -Timeout 300 '
    '-ErrorAction SilentlyContinue; if (Get-Process -Id $env:RF_PID -ErrorAction SilentlyContinue) { exit 3 }"',
    'set "RF_WAIT=%errorlevel%"',
    'if "%RF_WAIT%"=="3" goto busy',
    'if not "%RF_WAIT%"=="0" timeout /t 8 /nobreak >nul',
    'pushd "%RF_DIR%"',
    "call install.bat",
    "popd",
    'start "" "%RF_PYW%" -m radarforge',
    "exit /b 0",
    ":busy",
    "echo RadarForge did not close, so it was not updated. Close it and use Help - Check for updates again.",
    "pause",
    "exit /b 1",
    "",
])


def windows_update_env(install_bat: Path, pid: int, pythonw: Path) -> dict:
    return {"RF_DIR": str(Path(install_bat).parent), "RF_PID": str(int(pid)), "RF_PYW": str(pythonw),
            "RF_UPDATE": "1"}


def windows_script_command(script: Path) -> str:
    return f'cmd.exe /d /s /c ""{script}""'


def venv_pythonw() -> Path:
    exe = Path(sys.executable)
    w = exe.with_name("pythonw.exe")
    return w if w.exists() else exe


def start_install_sh(script: Path, log: Path, rc: Path) -> subprocess.Popen:
    for p in (log, rc):
        _unlink(p)
    Path(log).parent.mkdir(parents=True, exist_ok=True)
    return subprocess.Popen(["bash", "-c", 'bash "$1" > "$2" 2>&1; echo $? > "$3.tmp"; mv -f "$3.tmp" "$3"',
                             "radarforge-update", str(script), str(log), str(rc)],
                            cwd=str(Path(script).parent), env=installer_env(), start_new_session=True,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            close_fds=True)


# --------------------------------------------------------------------------- AppImage
def appimage_temp(target: Path) -> Path:
    return Path(target).with_name("." + Path(target).name + ".new")


def clear_appimage_temp(target: Path):
    new = appimage_temp(target)
    for p in (new, new.with_name(new.name + ".part")):
        _unlink(p)


def appimage_writable(target: Path) -> bool:
    return os.access(Path(target).parent, os.W_OK | os.X_OK)


def replace_appimage(new: Path, target: Path):
    new, target = Path(new), Path(target)
    os.chmod(new, new.stat().st_mode | 0o755)
    os.replace(new, target)


# --------------------------------------------------------------------------- Windows installer
def setup_command(setup: Path, log: Path | None = None, pid: int | None = None) -> list:
    cmd = [str(setup), "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS",
           f"/WAITPID={int(pid if pid is not None else os.getpid())}", "/RELAUNCH=1"]
    if log is not None:
        cmd.append(f"/LOG={log}")
    return cmd


# --------------------------------------------------------------------------- starting things after RadarForge closes
_PENDING: list = []
_START_ENV: dict | None = None


def remember_environment():
    global _START_ENV
    _START_ENV = dict(os.environ)


def clean_env() -> dict:
    env = dict(_START_ENV if _START_ENV is not None else os.environ)
    for k in ("APPIMAGE", "APPDIR", "ARGV0", "OWD", "RADARFORGE_GL_ATTEMPT"):
        env.pop(k, None)
    if _START_ENV is None:
        try:
            from .gl_setup import PLATFORMS
            for _k, _l, penv in PLATFORMS:
                for var in penv:
                    env.pop(var, None)
        except Exception:
            pass
        env.pop("PYOPENGL_PLATFORM", None)
    for k in [k for k in env if k.startswith("_PYI_") or k == "_MEIPASS2"]:
        env.pop(k)
    if getattr(sys, "frozen", False):
        env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
        own = [p for p in (getattr(sys, "_MEIPASS", ""), os.environ.get("APPDIR", "")) if p]
        for var in ("LD_LIBRARY_PATH",):
            orig = env.pop(var + "_ORIG", None)
            if orig is not None:
                env[var] = orig
            elif var in env:
                keep = [p for p in env[var].split(os.pathsep) if p and not any(p.startswith(o) for o in own)]
                if keep:
                    env[var] = os.pathsep.join(keep)
                else:
                    env.pop(var)
    return env


def relaunch_args(install: Install) -> list:
    flags = [a for a in sys.argv[1:] if a in ("--x11", "--software", "--safe-graphics", "--no-live")]
    if install.kind == "appimage" and install.path is not None:
        return [str(install.path)] + flags
    if getattr(sys, "frozen", False):
        return [sys.executable] + flags
    return [sys.executable, "-m", "radarforge"] + flags


def run_after_exit(args, console: bool = False, extra_env: dict | None = None):
    kw = {"env": clean_env() if not console else installer_env(), "close_fds": True}
    if extra_env:
        kw["env"].update(extra_env)
    if sys.platform == "win32":
        flags = 0x00000010 if console else (0x00000008 | 0x00000200)   # NEW_CONSOLE | DETACHED + NEW_GROUP
        kw["creationflags"] = flags
    else:
        kw["start_new_session"] = True
        kw["stdin"] = kw["stdout"] = kw["stderr"] = subprocess.DEVNULL
    _PENDING.append((args if isinstance(args, str) else list(args), kw))


def pending() -> list:
    return list(_PENDING)


def start_pending() -> list:
    failed = []
    if not _PENDING:
        return failed
    if sys.platform == "win32" and getattr(sys, "frozen", False):
        try:
            import ctypes
            ctypes.windll.kernel32.SetDllDirectoryW(None)
        except Exception:
            pass
    while _PENDING:
        args, kw = _PENDING.pop(0)
        try:
            subprocess.Popen(args, **kw)
            print("RadarForge: started", args if isinstance(args, str) else args[0], file=sys.stderr, flush=True)
        except OSError as exc:
            print("RadarForge: could not start", args, exc, file=sys.stderr, flush=True)
            failed.append((args, str(exc)))
    return failed
