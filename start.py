"""Run the whole app on this computer: python start.py   (Windows: py start.py)

The first run installs what is needed, which takes a few minutes. Later runs start in seconds. Stop with Ctrl+C.
--check starts everything, makes sure it answers, and stops again. --apis says which outside services are connected."""
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import venv
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND, FRONTEND = ROOT / "backend", ROOT / "frontend"
VENV = BACKEND / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
API, WEB = "http://127.0.0.1:8000", "http://localhost:5173"


def stop(message: str) -> None:
    raise SystemExit(f"\n{message}")


def check_tools() -> tuple[str, str]:
    if sys.version_info < (3, 12):  # noqa: UP036 - this runs before anything is installed
        stop(f"Python 3.12 or newer is needed. This is {sys.version.split()[0]}. Get it from https://www.python.org/downloads/")
    node, npm = shutil.which("node"), shutil.which("npm")
    if not node or not npm:
        stop("Node.js 22 or newer is needed. Get it from https://nodejs.org/ and open a new terminal.")
    version = subprocess.run([node, "--version"], capture_output=True, text=True, check=True).stdout.strip()
    if int(version.lstrip("v").split(".")[0]) < 22:
        stop(f"Node.js 22 or newer is needed. This is {version}. Get it from https://nodejs.org/")
    return node, npm


def install(name: str, folder: Path, source: Path, command: list[str]) -> None:
    """Run the installer only when the list of packages changed since the last time it worked."""
    stamp = folder / ".installed-from"
    wanted = source.read_text(encoding="utf-8")
    if stamp.exists() and stamp.read_text(encoding="utf-8") == wanted:
        return
    print(f"Installing the {name} packages. This can take a few minutes the first time.", flush=True)
    if subprocess.run(command, cwd=source.parent).returncode:
        stop(f"Installing the {name} packages failed. Check your internet connection and the messages above.")
    stamp.write_text(wanted, encoding="utf-8")


def port_free(port: int) -> bool:
    for family, host in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
        try:
            with socket.socket(family) as s:
                s.settimeout(1)
                if s.connect_ex((host, port)) == 0:
                    return False
        except OSError:
            pass  # this computer has no IPv6
    return True


def wait_for(url: str, process: subprocess.Popen, what: str) -> None:
    for _ in range(120):
        if process.poll() is not None:
            stop(f"The {what} stopped. The messages above say why.")
        try:
            with urllib.request.urlopen(url, timeout=2):
                return
        except (urllib.error.URLError, OSError):
            time.sleep(0.5)
    stop(f"The {what} did not start within a minute.")


def main() -> None:
    node, npm = check_tools()
    for port in () if "--apis" in sys.argv else (8000, 5173):
        if not port_free(port):
            stop(f"Port {port} is already in use. Is the app already running in another window? Close it and try again.")
    if not PYTHON.exists():
        print("Preparing Python.", flush=True)
        venv.create(VENV, with_pip=True)
    pip = [str(PYTHON), "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", "requirements.txt"]
    install("Python", VENV, BACKEND / "requirements.txt", pip)
    if "--apis" in sys.argv:
        raise SystemExit(subprocess.run([str(PYTHON), "-m", "scripts.check_apis"], cwd=BACKEND).returncode)
    install("web", FRONTEND / "node_modules", FRONTEND / "package-lock.json", [npm, "ci", "--no-audit", "--no-fund"])

    running: list[subprocess.Popen] = []
    try:
        print("Starting.", flush=True)
        api = subprocess.Popen([str(PYTHON), "-m", "uvicorn", "app.main:app", "--port", "8000", "--log-level", "warning"],
                               cwd=BACKEND)
        running.append(api)
        wait_for(f"{API}/api/health", api, "server")
        web = subprocess.Popen([node, "node_modules/vite/bin/vite.js", "--port", "5173", "--strictPort"], cwd=FRONTEND,
                               env=os.environ | {"API_URL": API})
        running.append(web)
        wait_for(WEB, web, "website")
        wait_for(f"{WEB}/api/meta", web, "website")
        print(f"\nReady: {WEB}\nAPI list: {API}/docs\nStop with Ctrl+C.", flush=True)
        if "--check" in sys.argv:
            return
        webbrowser.open(WEB)
        while all(p.poll() is None for p in running):
            time.sleep(1)
        stop("Part of the app stopped. The messages above say why.")
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        for p in running:
            p.terminate()
        for p in running:
            p.wait(10)


if __name__ == "__main__":
    main()
