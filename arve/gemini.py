"""Login Google untuk Gemini API, lewat OAuth client milik pemilik sendiri
(https://ai.google.dev/gemini-api/docs/oauth).

Ini memakai kuota Gemini API project Google Cloud pemilik, bukan langganan aplikasi Gemini. Pemilik membuat OAuth
client tipe "Desktop app" di project-nya, lalu masuk lewat browser. Token disimpan di ~/.arve/gemini.json (izin 600);
client secret dan token hanya dikirim ke accounts.google.com, oauth2.googleapis.com, dan (access token saja)
generativelanguage.googleapis.com. Alamat itu tetap, tidak bisa diganti lewat .env.
"""
import base64
import hashlib
import json
import pathlib
import secrets
import time
import urllib.parse

from . import chatgpt as C

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
REVOKE_URL = "https://oauth2.googleapis.com/revoke"
# scope yang dipakai panduan resmi Gemini API untuk OAuth
SCOPE = ("https://www.googleapis.com/auth/cloud-platform "
         "https://www.googleapis.com/auth/generative-language.retriever")
PORT = 1456
RENEW_EARLY = 120
LOGIN_HINT = "Belum login Google. Di server jalankan: arve gemini login"


def signed_in(path):
    return bool(C.load(path).get("refresh_token"))


def project(path):
    return C.load(path).get("project_id", "")


def client_from(text):
    """Isi client_secret.json (tipe Desktop app) → {client_id, client_secret, project_id}."""
    try:
        data = json.loads(text)["installed"]
        out = {k: str(data[k]).strip() for k in ("client_id", "client_secret", "project_id")}
    except (ValueError, KeyError, TypeError):
        raise ValueError("bukan client_secret.json tipe Desktop app (harus berisi installed.client_id, "
                         "client_secret, dan project_id)")
    if not all(out.values()):
        raise ValueError("client_secret.json tidak lengkap")
    return out


def start(client, port=PORT):
    state, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(48)
    redirect = f"http://127.0.0.1:{port}/auth/callback"
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    params = {"client_id": client["client_id"], "response_type": "code", "redirect_uri": redirect, "scope": SCOPE,
              "state": state, "access_type": "offline", "prompt": "consent",
              "code_challenge_method": "S256", "code_challenge": challenge}
    return {"url": AUTH_URL + "?" + urllib.parse.urlencode(params), "state": state, "verifier": verifier,
            "redirect": redirect}


def read_callback(url, attempt):
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url.strip()).query))
    if q.get("state") != attempt["state"]:
        raise ValueError("alamat itu bukan hasil login yang sedang berjalan (state tidak cocok)")
    if q.get("error"):
        raise RuntimeError(f"login ditolak: {q['error'][:100]}")
    if not q.get("code"):
        raise ValueError("alamat itu tidak lengkap (code tidak ada); salin seluruhnya")
    return (q["code"],)


def finish(path, client, attempt, code):
    tok = C._request(TOKEN_URL, {"grant_type": "authorization_code", "code": code, "client_id": client["client_id"],
                                 "client_secret": client["client_secret"], "code_verifier": attempt["verifier"],
                                 "redirect_uri": attempt["redirect"]})
    if not tok.get("refresh_token"):
        raise RuntimeError("balasan token tidak berisi refresh_token")
    if "scope" in tok and "cloud-platform" not in str(tok["scope"]):
        raise RuntimeError("izin akses belum dicentang; ulangi login dan setujui semua izin")
    with C._locked(path):
        C._store(path, dict(client), tok)


def login(path, client_text, out=print, port=PORT, timeout=600):
    client = client_from(client_text)
    attempt = start(client, port)
    server = C._server(attempt, port, read=read_callback)
    try:
        out("Buka alamat ini di browser, lalu masuk dengan akun Google yang jadi test user:\n")
        out(attempt["url"])
        out(f"\nBrowser lalu diarahkan ke http://127.0.0.1:{port}/… . Bila halaman itu gagal dibuka (wajar kalau "
            "browser-nya bukan di server ini), salin seluruh alamat dari kolom alamat browser, tempel di sini, "
            "lalu Enter.")
        finish(path, client, attempt, *C._wait(attempt, server, out, timeout, read=read_callback,
                                               retry="arve gemini login"))
    finally:
        if server:
            server.server_close()


def access_token(path):
    """Token yang masih berlaku, diperbarui bila perlu (disimpan supaya router juga bisa memakainya)."""
    with C._locked(path):
        data = C.load(path)
        if not data.get("refresh_token"):
            raise RuntimeError(LOGIN_HINT)
        if data.get("access_token") and time.time() < data.get("expires_at", 0) - RENEW_EARLY:
            return data["access_token"]
        try:
            tok = C._request(TOKEN_URL, {"grant_type": "refresh_token", "client_id": data.get("client_id", ""),
                                         "client_secret": data.get("client_secret", ""),
                                         "refresh_token": data["refresh_token"]})
        except RuntimeError as e:
            hint = (" Masuk lagi: arve gemini login (app berstatus Testing: login habis tiap 7 hari)"
                    if "invalid_grant" in str(e) else "")
            raise RuntimeError(f"Gagal memperbarui login Google: {e}.{hint}")
        return C._store(path, data, tok)


def headers(path):
    return {"Authorization": f"Bearer {access_token(path)}", "x-goog-user-project": project(path)}


def logout(path):
    with C._locked(path):
        token = C.load(path).get("refresh_token")
        if not token:
            return "Belum login Google."
        note = ""
        try:
            C._request(REVOKE_URL, {"token": token})
        except RuntimeError as e:
            note = f" Izin di Google belum tercabut ({e}); cabut di myaccount.google.com/permissions."
        pathlib.Path(path).unlink(missing_ok=True)
    return "Keluar dari Google; token di server ini sudah dihapus." + note
