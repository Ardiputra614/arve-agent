"""Notifikasi HP lewat Firebase Cloud Messaging (FCM HTTP v1).

Hanya standard library, ditambah perintah `openssl` untuk tanda tangan RS256 ke Google.
Kunci service account disimpan di ~/.arve/push (folder 700, file 600). Folder data agent tidak bisa dibaca
tool agent, dan API tidak pernah mengembalikan kuncinya.
"""
import base64
import contextlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

from arve import db as DB

# Alamat Google dikunci di sini: isi file yang diunggah tidak boleh menentukan ke mana tanda tangan dikirim.
TOKEN_URL = "https://oauth2.googleapis.com/token"
SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
SEND_URL = "https://fcm.googleapis.com/v1/projects/{}/messages:send"
APP_PACKAGE = "id.arve.arve_agent_app"      # applicationId aplikasi Android
CHANNEL = "arve"                            # saluran notifikasi di aplikasi
MAX_DEVICES = 10
MAX_JSON = 64 * 1024

_SQL = """
    CREATE TABLE IF NOT EXISTS push_devices (
        token TEXT PRIMARY KEY,
        api_token_id INTEGER NOT NULL,
        label TEXT NOT NULL DEFAULT '',
        created_ts REAL NOT NULL
    );
"""
_ACCESS = {"key": None, "token": "", "until": 0.0}
_LOCK = threading.Lock()


class PushError(Exception):
    """Pesan yang aman ditampilkan ke pemilik (tidak memuat isi kunci)."""


def _folder(home):
    return pathlib.Path(home) / "push"


def openssl_ok():
    return bool(shutil.which("openssl"))


# ---------------------------------------------------------------- isi file dari Firebase
def _json(text, what):
    if len(text or "") > MAX_JSON:
        raise PushError(f"{what}: file terlalu besar")
    try:
        obj = json.loads(text or "")
    except (ValueError, RecursionError):
        raise PushError(f"{what}: bukan file JSON yang valid")
    if not isinstance(obj, dict):
        raise PushError(f"{what}: bukan file JSON yang valid")
    return obj


def _match(value, pattern, what):
    if not isinstance(value, str) or not re.fullmatch(pattern, value):
        raise PushError(f"{what} tidak ada atau bentuknya salah")
    return value


def parse_service_account(text):
    """(info tanpa kunci, kunci PEM) dari file 'service account key'."""
    o = _json(text, "Kunci service account")
    if o.get("type") != "service_account":
        raise PushError("Ini bukan kunci service account. Unduh dari Project settings → Service accounts → "
                        "Generate new private key.")
    info = {"project_id": _match(o.get("project_id"), r"[a-z0-9][a-z0-9-]{3,62}", "project_id"),
            "client_email": _match(o.get("client_email"), r"[A-Za-z0-9._-]+@[A-Za-z0-9.-]+\.gserviceaccount\.com",
                                   "client_email")}
    key = o.get("private_key")
    if not isinstance(key, str) or not key.startswith("-----BEGIN PRIVATE KEY-----"):
        raise PushError("private_key tidak ada di file kunci")
    return info, key


def parse_app_config(text, project_id):
    """Setelan aplikasi Android dari google-services.json (bukan rahasia; dikirim ke aplikasimu)."""
    o = _json(text, "google-services.json")
    info = o.get("project_info")
    clients = o.get("client")
    if not isinstance(info, dict) or not isinstance(clients, list):
        raise PushError("Ini bukan google-services.json. Unduh dari Project settings → General → aplikasi Android.")
    if info.get("project_id") != project_id:
        raise PushError("google-services.json dan kunci service account berasal dari project Firebase yang berbeda")
    for c in clients:
        try:
            if c["client_info"]["android_client_info"]["package_name"] != APP_PACKAGE:
                continue
            app_id = c["client_info"]["mobilesdk_app_id"]
            api_key = c["api_key"][0]["current_key"]
        except (KeyError, IndexError, TypeError):
            continue
        return {"project_id": project_id,
                "app_id": _match(app_id, r"[0-9]+:[0-9]+:android:[0-9a-f]+", "mobilesdk_app_id"),
                "api_key": _match(api_key, r"[A-Za-z0-9_-]{20,100}", "api_key"),
                "sender_id": _match(str(info.get("project_number") or ""), r"[0-9]{5,20}", "project_number")}
    raise PushError(f"google-services.json tidak memuat aplikasi {APP_PACKAGE}. Di Firebase, daftarkan aplikasi "
                    f"Android dengan nama paket persis {APP_PACKAGE}, lalu unduh ulang filenya.")


def split_documents(text):
    """Dua file JSON yang digabung (dari `arve push setup`) → (kunci service account, google-services)."""
    dec, i, docs = json.JSONDecoder(), 0, []
    text = text.strip()
    while i < len(text) and len(docs) < 3:
        try:
            obj, end = dec.raw_decode(text, i)
        except (ValueError, RecursionError):
            raise PushError("Salah satu file bukan JSON yang valid")
        docs.append((obj, text[i:end]))
        i = end
        while i < len(text) and text[i].isspace():
            i += 1
    if len(docs) != 2:
        raise PushError("Butuh dua file: kunci service account dan google-services.json")
    service = [t for o, t in docs if isinstance(o, dict) and o.get("type") == "service_account"]
    app = [t for o, t in docs if isinstance(o, dict) and "project_info" in o]
    if len(service) != 1 or len(app) != 1:
        raise PushError("Butuh satu kunci service account dan satu google-services.json")
    return service[0], app[0]


# ---------------------------------------------------------------- simpan
def _write(path, data):
    tmp = path.with_name(path.name + ".tmp")
    tmp.unlink(missing_ok=True)
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(data)
    os.replace(tmp, path)


def load(home):
    """Setelan tersimpan (tanpa kunci) atau None."""
    d = _folder(home)
    try:
        cfg = json.loads((d / "config.json").read_text())
        return cfg if (d / "key.pem").is_file() and cfg.get("app") else None
    except (OSError, ValueError):
        return None


def setup(home, db, service_text, app_text):
    """Periksa kedua file, coba kuncinya ke Google, lalu simpan. Hasil: (project_id, peringatan atau "")."""
    if not openssl_ok():
        raise PushError("Perintah openssl belum terpasang di server (sudo apt install openssl)")
    info, key = parse_service_account(service_text)
    app = parse_app_config(app_text, info["project_id"])
    d = _folder(home)
    d.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    trial = d / "key.pem.baru"
    _write(trial, key)
    warning = ""
    try:
        try:
            _request_access(info["client_email"], trial)
        except OSError as e:
            warning = f"Kunci disimpan, tapi belum bisa diuji ke Google ({type(e).__name__}). Coba kirim notifikasi uji."
        old = load(home)
        if old and old["app"]["project_id"] != app["project_id"]:
            forget_devices(db)          # token perangkat milik project lama tidak berlaku
        os.replace(trial, d / "key.pem")
        _write(d / "config.json", json.dumps({**info, "app": app}))
    finally:
        trial.unlink(missing_ok=True)
    _ACCESS.update(key=None, token="", until=0.0)
    return info["project_id"], warning


def remove(home, db):
    d = _folder(home)
    had = (d / "config.json").exists() or (d / "key.pem").exists()
    for name in ("config.json", "key.pem"):
        (d / name).unlink(missing_ok=True)
    forget_devices(db)
    _ACCESS.update(key=None, token="", until=0.0)
    return had


# ---------------------------------------------------------------- perangkat
@contextlib.contextmanager
def _devices_tx(db):
    with contextlib.closing(DB.connect(db)) as con:
        con.executescript(_SQL)
    with DB.tx(db) as con:
        # sesi aplikasi yang dicabut atau kedaluwarsa tidak boleh menerima notifikasi lagi
        con.execute("DELETE FROM push_devices WHERE api_token_id NOT IN "
                    "(SELECT id FROM api_tokens WHERE expires_ts > ?)", (time.time(),))
        yield con


def register(db, token, api_token_id, label=""):
    if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_:\-]{20,4096}", token):
        raise PushError("token perangkat tidak valid")
    with _devices_tx(db) as con:
        con.execute("DELETE FROM push_devices WHERE token = ? OR api_token_id = ?", (token, int(api_token_id)))
        con.execute("INSERT INTO push_devices(token, api_token_id, label, created_ts) VALUES(?,?,?,?)",
                    (token, int(api_token_id), str(label)[:80], time.time()))
        con.execute("DELETE FROM push_devices WHERE token NOT IN "
                    "(SELECT token FROM push_devices ORDER BY created_ts DESC LIMIT ?)", (MAX_DEVICES,))


def rebind(db, old_id, new_id):
    """Token sesi diperbarui (/auth/refresh): perangkatnya ikut pindah."""
    with contextlib.closing(DB.connect(db)) as con:
        con.executescript(_SQL)
    with DB.tx(db) as con:
        con.execute("UPDATE push_devices SET api_token_id = ? WHERE api_token_id = ?", (int(new_id), int(old_id)))


def devices(db):
    with _devices_tx(db) as con:
        return [r[0] for r in con.execute("SELECT token FROM push_devices ORDER BY created_ts")]


def forget_devices(db, token=None):
    with _devices_tx(db) as con:
        if token is None:
            con.execute("DELETE FROM push_devices")
        else:
            con.execute("DELETE FROM push_devices WHERE token = ?", (token,))


def status(home, db):
    cfg = load(home)
    return {"enabled": bool(cfg), "project_id": cfg["app"]["project_id"] if cfg else None,
            "app": cfg["app"] if cfg else None, "devices": len(devices(db)) if cfg else 0,
            "openssl": openssl_ok()}


# ---------------------------------------------------------------- kirim
class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def _http(url, data, headers, timeout=15):
    """(kode, objek JSON). Gangguan jaringan → OSError."""
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.build_opener(_NoRedirect).open(req, timeout=timeout) as r:
            code, raw = r.status, r.read(65536)
    except urllib.error.HTTPError as e:
        code, raw = e.code, e.read(65536)
    try:
        obj = json.loads(raw or b"{}")
    except ValueError:
        obj = {}
    return code, obj if isinstance(obj, dict) else {}


def _b64(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=")


def _sign(key_file, data):
    r = subprocess.run(["openssl", "dgst", "-sha256", "-sign", str(key_file)], input=data, capture_output=True,
                       timeout=15, env={"PATH": os.environ.get("PATH", "/usr/bin:/bin")})
    if r.returncode != 0 or not r.stdout:
        raise PushError("Kunci privat di file service account tidak bisa dipakai")
    return r.stdout


def _request_access(email, key_file):
    now = int(time.time())
    head = _b64(json.dumps({"alg": "RS256", "typ": "JWT"}).encode())
    claim = _b64(json.dumps({"iss": email, "scope": SCOPE, "aud": TOKEN_URL, "iat": now, "exp": now + 3600}).encode())
    unsigned = head + b"." + claim
    jwt = unsigned + b"." + _b64(_sign(key_file, unsigned))
    code, obj = _http(TOKEN_URL, urllib.parse.urlencode(
        {"grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": jwt.decode()}).encode(),
        {"Content-Type": "application/x-www-form-urlencoded"})
    if code >= 500:
        raise OSError(f"Google sedang bermasalah ({code})")
    if code != 200 or not obj.get("access_token"):
        raise PushError(f"Google menolak kunci service account ({obj.get('error') or code}). Buat kunci baru di "
                        "Firebase, dan pastikan jam server benar.")
    return obj["access_token"], now + int(obj.get("expires_in") or 3600)


def _access_token(home, cfg):
    key_file = _folder(home) / "key.pem"
    cache_key = (cfg["client_email"], key_file.stat().st_mtime_ns)
    with _LOCK:
        if _ACCESS["key"] != cache_key or time.time() > _ACCESS["until"] - 60:
            token, until = _request_access(cfg["client_email"], key_file)
            _ACCESS.update(key=cache_key, token=token, until=until)
        return _ACCESS["token"]


def send(home, db, title, body, data=None):
    """Kirim ke semua perangkat. Hasil: {"sent", "failed", "error"}."""
    out = {"sent": 0, "failed": 0, "error": ""}
    cfg = load(home)
    if not cfg:
        return {**out, "error": "Firebase belum dipasang"}
    targets = devices(db)
    if not targets:
        return {**out, "error": "Belum ada HP terdaftar. Buka aplikasi dan izinkan notifikasi."}
    try:
        access = _access_token(home, cfg)
    except (PushError, OSError, subprocess.SubprocessError) as e:
        return {**out, "failed": len(targets), "error": str(e)}
    url = SEND_URL.format(cfg["app"]["project_id"])
    for token in targets:
        msg = {"message": {"token": token, "notification": {"title": title, "body": body},
                           "data": {k: str(v) for k, v in (data or {}).items()},
                           "android": {"priority": "high", "notification": {"channel_id": CHANNEL}}}}
        try:
            code, obj = _http(url, json.dumps(msg).encode(),
                              {"Authorization": f"Bearer {access}", "Content-Type": "application/json"})
        except OSError as e:
            out["failed"] += 1
            out["error"] = f"tidak bisa menghubungi Google ({type(e).__name__})"
            continue
        if code == 200:
            out["sent"] += 1
            continue
        out["failed"] += 1
        err = obj.get("error") if isinstance(obj.get("error"), dict) else {}
        codes = {d.get("errorCode") for d in err.get("details") or [] if isinstance(d, dict)}
        if codes & {"UNREGISTERED", "SENDER_ID_MISMATCH"}:
            forget_devices(db, token)          # aplikasi sudah dihapus atau token lama
        out["error"] = f"FCM menolak ({code} {err.get('status') or ''})".strip()
        if code in (401, 403):
            _ACCESS.update(key=None, token="", until=0.0)
    return out


def notify(home, db, title, body, data=None):
    """Kirim di belakang layar; kerja agent tidak menunggu dan tidak gagal karena notifikasi."""
    if not load(home):
        return None

    def run():
        try:
            r = send(home, db, title, body, data)
            if r["failed"]:
                print(f"  notifikasi HP gagal: {r['error']}", file=sys.stderr)
        except Exception as e:
            print(f"  notifikasi HP gagal: {type(e).__name__}", file=sys.stderr)

    t = threading.Thread(target=run, daemon=False, name="arve-push")
    t.start()
    return t
