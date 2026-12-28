"""Menjalankan arve-router (router/, Rust) sebagai proses anak agent.

Agent hanya mengirim permintaan ke router yang ia nyalakan sendiri dan masih hidup, supaya kunci dan isi chat
tidak pernah terkirim ke program lain yang kebetulan memakai port yang sama. Tanpa binary (mis. belum terunduh)
atau bila port terpakai, combo dan pembaca web tetap jalan lewat cara bawaan di arve_agent.py.
"""
import atexit
import json
import os
import pathlib
import subprocess
import time
import urllib.error
import urllib.request

PROC = None
URL = ""


def binary():
    return os.environ.get("ARVE_ROUTER_BIN") or str(pathlib.Path(__file__).resolve().parent.parent / "arve-router")


def port():
    try:
        return int(os.environ.get("ARVE_ROUTER_PORT") or 20129)
    except ValueError:
        return 20129


def alive():
    return PROC is not None and PROC.poll() is None


def start(home, say=print, wait=3.0):
    """True bila router berjalan. ARVE_ROUTER=0 mematikannya."""
    global PROC, URL
    if os.environ.get("ARVE_ROUTER", "1").strip() == "0" or not os.access(binary(), os.X_OK):
        return False
    if alive():
        return True
    env = {**os.environ, "ARVE_ROUTER_DIR": str(home)}
    try:
        PROC = subprocess.Popen([binary()], env=env, stdin=subprocess.DEVNULL)
    except OSError as e:
        say(f"  ⚠ router tidak bisa dijalankan: {e}")
        return False
    atexit.register(stop)
    URL = f"http://127.0.0.1:{port()}/v1"
    end = time.time() + wait
    while time.time() < end and alive():
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port()}/health", timeout=0.5):
                time.sleep(0.2)          # port dipegang program lain → proses kita sudah keluar di jeda ini
                if alive():
                    return True
        except OSError:
            time.sleep(0.1)
    stop()
    say(f"  ⚠ router tidak menyala (port {port()} terpakai?); combo memakai cara bawaan")
    return False


def stop():
    global PROC
    if alive():
        PROC.terminate()
        try:
            PROC.wait(timeout=2)
        except subprocess.TimeoutExpired:
            PROC.kill()
    PROC = None


class ReadError(Exception):
    """Pembaca web menjawab, tetapi halamannya tidak bisa dibaca (alasannya untuk pengguna)."""


def read(url, part=1, full=False, max_chars=8000, timeout=35):
    """Halaman web sebagai Markdown ringkas lewat POST /v1/read. None bila router tidak jalan atau sibuk."""
    if not alive():
        return None
    body = json.dumps({"url": url, "part": part, "full": full, "max_chars": max_chars}).encode()
    req = urllib.request.Request(URL + "/read", data=body, headers={
        "Content-Type": "application/json", "Authorization": "Bearer " + os.environ.get("ARVE_ROUTER_KEY", "")})
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read())["error"]
            if "code" in err and err["code"] != "busy":
                raise ReadError(err["message"]) from None
        except (ValueError, KeyError, TypeError, OSError):
            pass
        return None
    except (OSError, ValueError):
        return None
