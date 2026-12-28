"""Sign in with ChatGPT resmi untuk aplikasi open source yang dipasang sendiri
(https://developers.openai.com/siwc/token-sharing-open-source).

Pemilik masuk lewat browser. Token disimpan di ~/.arve/chatgpt.json (izin 600), dan permintaan memakai kuota
paket ChatGPT lewat Responses API. Token hanya dikirim ke auth.openai.com dan api.openai.com: alamat itu tetap,
tidak bisa diganti lewat .env, dan token tidak pernah masuk log atau URL.
"""
import base64
import contextlib
import hashlib
import http.server
import json
import os
import pathlib
import secrets
import select
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

AUTH_URL = "https://auth.openai.com/api/accounts/authorize"
TOKEN_URL = "https://auth.openai.com/api/accounts/oauth/token"
DISCOVERY_URL = "https://auth.openai.com/.well-known/openid-configuration"
API = "https://api.openai.com/v1"
SCOPE = "openid profile email offline_access resource.invoke chatgpt.tokens.use.direct"
NEEDED_SCOPE = "chatgpt.tokens.use.direct"
APP_NAME = "ARVE Agent"
FIRST_CLIENT = "dynamic_agent_client"       # hanya untuk pendaftaran pertama; sesudahnya pakai id yang diterbitkan
NAMESPACE = "arve"                          # rute ini hanya menerima tool yang dikelompokkan dalam namespace
PORT = 1455
RENEW_EARLY = 120                           # detik sebelum kedaluwarsa
LOGIN_HINT = "Belum masuk ChatGPT. Di server jalankan: arve chatgpt login"
_LOCK = threading.Lock()


# ---------------------------------------------------------------- file token
def load(path):
    try:
        data = json.loads(pathlib.Path(path).read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save(path, data):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f)
    os.replace(tmp, path)


def signed_in(path):
    return bool(load(path).get("refresh_token"))


@contextlib.contextmanager
def _locked(path):
    """Refresh token berganti tiap dipakai: service dan perintah CLI tidak boleh memperbaruinya bersamaan."""
    with _LOCK:
        try:
            import fcntl
        except ImportError:                  # Windows: cukup kunci dalam satu proses
            yield
            return
        pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(f"{path}.lock", os.O_WRONLY | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            yield
        finally:
            os.close(fd)


# ---------------------------------------------------------------- OAuth
def _request(url, form=None, token=None):
    """GET, atau POST form. Galat menjadi RuntimeError berisi kode/pesan server saja, tanpa isi permintaan."""
    headers = {"Accept": "application/json", "User-Agent": "arve-agent"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = urllib.parse.urlencode(form).encode() if form is not None else None
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=headers), timeout=30) as r:
            raw = r.read()
    except urllib.error.HTTPError as e:
        try:
            body = json.loads(e.read())
            err = body.get("error")
            code = err.get("code") or err.get("message") if isinstance(err, dict) else err
            code = f"{code}: {body['error_description']}" if body.get("error_description") else code
        except (ValueError, AttributeError):
            code = ""
        raise RuntimeError(f"HTTP {e.code} {str(code or '')[:200]}".strip())
    except (urllib.error.URLError, OSError) as e:
        raise RuntimeError(f"tidak bisa konek ke {urllib.parse.urlparse(url).netloc}: {getattr(e, 'reason', e)}")
    try:
        return json.loads(raw) if raw.strip() else {}
    except ValueError:
        raise RuntimeError(f"balasan bukan JSON dari {urllib.parse.urlparse(url).netloc}")


def _store(path, data, tok):
    if not tok.get("access_token"):
        raise RuntimeError("balasan token tidak berisi access_token")
    data.update(access_token=tok["access_token"],
                refresh_token=tok.get("refresh_token") or data.get("refresh_token"),
                expires_at=int(time.time()) + int(tok.get("expires_in") or 3600))
    save(path, data)
    return data["access_token"]


def access_token(path, stale=None):
    """Token yang masih berlaku, diperbarui bila perlu. stale: token yang baru saja ditolak (401)."""
    with _locked(path):
        data = load(path)
        if not data.get("refresh_token"):
            raise RuntimeError(LOGIN_HINT)
        token = data.get("access_token")
        if token and token != stale and time.time() < data.get("expires_at", 0) - RENEW_EARLY:
            return token
        try:
            tok = _request(TOKEN_URL, {"grant_type": "refresh_token", "client_id": data.get("client_id", ""),
                                       "refresh_token": data["refresh_token"], "resource": API})
        except RuntimeError as e:
            hint = " Masuk lagi: arve chatgpt login" if "invalid_grant" in str(e) else ""
            raise RuntimeError(f"Gagal memperbarui sesi ChatGPT: {e}.{hint}")
        return _store(path, data, tok)


def start(path, port=PORT):
    """Siapkan satu percobaan login: URL untuk dibuka, dan bahan untuk menukar jawabannya."""
    data = load(path)
    if not data.get("host_id"):              # tetap per server, dipakai lagi di login berikutnya
        data["host_id"] = f"urn:uuid:{uuid.uuid4()}"
        save(path, data)
    client = data.get("client_id") or FIRST_CLIENT
    state, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(48)
    redirect = f"http://127.0.0.1:{port}/auth/callback"
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    params = {"client_id": client, "ext_agent_host_id": data["host_id"], "response_type": "code",
              "redirect_uri": redirect, "scope": SCOPE, "resource": API, "state": state,
              "nonce": secrets.token_urlsafe(24), "code_challenge_method": "S256", "code_challenge": challenge}
    if client == FIRST_CLIENT:
        params["agent_name_hint"] = APP_NAME
    return {"url": AUTH_URL + "?" + urllib.parse.urlencode(params), "state": state, "verifier": verifier,
            "redirect": redirect, "client": client}


def read_callback(url, attempt):
    """(code, client_id) dari alamat balik. ValueError bila bukan jawaban untuk percobaan ini."""
    q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url.strip()).query))
    if q.get("state") != attempt["state"]:
        raise ValueError("alamat itu bukan hasil login yang sedang berjalan (state tidak cocok)")
    if q.get("error"):
        raise RuntimeError(f"login ditolak: {q['error'][:100]} {q.get('error_description', '')[:200]}".strip())
    client = q.get("client_id") or attempt["client"]
    if not q.get("code") or client == FIRST_CLIENT:
        raise ValueError("alamat itu tidak lengkap (code atau client_id tidak ada); salin seluruhnya")
    return q["code"], client


def finish(path, attempt, code, client):
    tok = _request(TOKEN_URL, {"grant_type": "authorization_code", "client_id": client, "code": code,
                               "code_verifier": attempt["verifier"], "redirect_uri": attempt["redirect"],
                               "resource": API})
    if "scope" in tok and NEEDED_SCOPE not in str(tok["scope"]).split():
        raise RuntimeError("akun ini tidak memberi izin memakai kuota paket (perlu ChatGPT Plus atau Pro)")
    if not tok.get("refresh_token"):
        raise RuntimeError("balasan token tidak berisi refresh_token")
    with _locked(path):
        data = load(path)
        data["client_id"] = client
        _store(path, data, tok)


def _wait(attempt, server, out, timeout, read=None, retry="arve chatgpt login"):
    """Tunggu jawaban: dari browser di komputer ini (atau tunnel SSH), atau alamat yang ditempel di terminal."""
    read = read or read_callback
    if os.name == "nt":                      # select tidak bisa membaca terminal Windows: cukup tempel
        return read(input("Tempel alamat di sini: "), attempt)
    watch = [sys.stdin] + ([server] if server else [])
    end = time.time() + timeout
    while time.time() < end:
        ready = select.select(watch, [], [], max(0, end - time.time()))[0]
        if server and server in ready:
            server.handle_request()
            if server.got:
                return server.got
        if sys.stdin in ready:
            line = sys.stdin.readline()
            if not line:                     # tidak ada terminal: tinggal menunggu browser
                watch.remove(sys.stdin)
                if not watch:
                    break
            elif line.strip():
                try:
                    return read(line, attempt)
                except ValueError as e:
                    out(f"  {e}")
    raise RuntimeError(f"waktu login habis, ulangi: {retry}")


def _server(attempt, port, read=None):
    read = read or read_callback
    class Handler(http.server.BaseHTTPRequestHandler):
        timeout = 10

        def log_message(self, *args):        # alamat berisi code: jangan dicetak
            pass

        def do_GET(self):
            text = "Alamat tidak dikenal."
            if urllib.parse.urlparse(self.path).path == "/auth/callback":
                try:
                    self.server.got = read(self.path, attempt)
                    text = "Berhasil. Tutup halaman ini dan kembali ke terminal."
                except (ValueError, RuntimeError) as e:
                    text = str(e)
            body = text.encode()
            self.send_response(200 if self.server.got else 400)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    try:
        server = http.server.HTTPServer(("127.0.0.1", port), Handler)
    except OSError:                          # port dipakai program lain: tempel manual tetap jalan
        return None
    server.got = None
    return server


def login(path, out=print, port=PORT, timeout=600):
    attempt = start(path, port)
    server = _server(attempt, port)
    try:
        out("Buka alamat ini di browser, lalu masuk dengan akun ChatGPT-mu (Plus atau Pro):\n")
        out(attempt["url"])
        out(f"\nBrowser lalu diarahkan ke http://127.0.0.1:{port}/… . Bila halaman itu gagal dibuka (wajar kalau "
            "browser-nya bukan di server ini), salin seluruh alamat dari kolom alamat browser, tempel di sini, "
            "lalu Enter.")
        finish(path, attempt, *_wait(attempt, server, out, timeout))
    finally:
        if server:
            server.server_close()


def logout(path):
    """Cabut sesi di OpenAI lalu hapus token. client_id dan id server disimpan untuk login berikutnya."""
    with _locked(path):
        data = load(path)
        token = data.pop("refresh_token", None)
        data.pop("access_token", None)
        data.pop("expires_at", None)
        if not token:
            return "Belum masuk ChatGPT."
        note = ""
        try:
            url = _request(DISCOVERY_URL)["revocation_endpoint"]
            if urllib.parse.urlparse(url).netloc != urllib.parse.urlparse(DISCOVERY_URL).netloc:
                raise RuntimeError("alamat pencabutan tidak dikenal")
            _request(url, {"token": token, "token_type_hint": "refresh_token", "client_id": data.get("client_id", "")})
        except (RuntimeError, KeyError) as e:
            note = f" Sesi di OpenAI belum tercabut ({e}); cabut dari pengaturan akun ChatGPT."
        save(path, data)
    return "Keluar dari ChatGPT; token di server ini sudah dihapus." + note


# ---------------------------------------------------------------- Responses API
def models(path):
    """Model yang boleh dipakai akun ini, sesuai urutan dari OpenAI (yang pertama jadi bawaan)."""
    try:
        data = _request(API + "/models", token=access_token(path))
    except RuntimeError as e:
        raise RuntimeError(f"Gagal ambil daftar model: {e}")
    items = data.get("models") or data.get("data") or []
    return [m.get("slug") or m.get("id") for m in items
            if isinstance(m, dict) and (m.get("slug") or m.get("id")) and m.get("visibility", "list") == "list"]


def _text(content):
    if isinstance(content, list):
        return "\n".join(p.get("text", "") for p in content if isinstance(p, dict))
    return str(content or "")


def _content(content, role):
    if not isinstance(content, list):
        return str(content)
    out = []
    for p in content:
        if p.get("type") == "image_url":
            url = p.get("image_url")
            out.append({"type": "input_image", "image_url": url.get("url") if isinstance(url, dict) else url})
        elif p.get("text"):
            out.append({"type": "output_text" if role == "assistant" else "input_text", "text": p["text"]})
    return out


def _call_id(value):
    value = str(value or "")
    return value if len(value) <= 64 else "call_" + hashlib.sha256(value.encode()).hexdigest()[:40]


def request_body(model, messages, tools):
    """Riwayat gaya chat/completions → permintaan Responses (tanpa state di server: riwayat dikirim utuh)."""
    instructions, items = [], []
    for m in messages:
        role, content = m.get("role"), m.get("content")
        if role == "system" and not items:
            instructions.append(_text(content))
            continue
        if role == "tool":
            items.append({"type": "function_call_output", "call_id": _call_id(m.get("tool_call_id")),
                          "output": _text(content)})
            continue
        if content:
            items.append({"role": "developer" if role == "system" else role, "content": _content(content, role)})
        for call in m.get("tool_calls") or []:
            fn = call.get("function") or {}
            items.append({"type": "function_call", "call_id": _call_id(call.get("id")), "namespace": NAMESPACE,
                          "name": fn.get("name", ""), "arguments": fn.get("arguments") or "{}"})
    body = {"model": model, "input": items, "store": False, "stream": True}
    if instructions:
        body["instructions"] = "\n\n".join(instructions)
    if tools:
        functions = [{"type": "function", "name": f["name"], "description": f.get("description", ""),
                      "parameters": f.get("parameters") or {"type": "object", "properties": {}}, "strict": False}
                     for f in (t["function"] for t in tools)]
        body["tools"] = [{"type": "namespace", "name": NAMESPACE, "description": "Alat ARVE Agent.",
                          "tools": functions}]
        body["tool_choice"] = "auto"
    return body


def _failure(error):
    error = error if isinstance(error, dict) else {}
    code, message = str(error.get("code") or ""), str(error.get("message") or "")
    if code == "subscription_sharing_usage_limit_exceeded":
        return "Kuota paket ChatGPT sedang habis. Tunggu kuota pulih, atau pindah model (/models, /combo)."
    return f"{code} {message}".strip()[:300] or "permintaan gagal"


def parse_response(raw):
    """Stream Responses → bentuk jawaban chat/completions. ValueError bila terputus sebelum selesai."""
    text = raw.decode("utf-8", errors="replace").strip()
    content, message_text, calls = "", "", []
    for line in text.splitlines():
        if not line.startswith("data:"):
            continue
        try:
            event = json.loads(line[5:])
            kind = event.get("type")
        except (ValueError, AttributeError):
            continue
        if kind in ("response.output_text.delta", "response.refusal.delta"):
            content += event.get("delta") or ""
        elif kind == "response.output_item.done":
            item = event.get("item") or {}
            if item.get("type") == "function_call":
                name = str(item.get("name") or "")
                calls.append({"id": item.get("call_id"), "type": "function",
                              "function": {"name": name[len(NAMESPACE) + 1:] if name.startswith(NAMESPACE + ".") else name,
                                           "arguments": item.get("arguments") or "{}"}})
            elif item.get("type") == "message":
                message_text += "".join(p.get("text") or p.get("refusal") or "" for p in item.get("content") or [])
        elif kind == "response.failed":
            return {"error": _failure((event.get("response") or {}).get("error"))}
        elif kind == "response.incomplete":
            why = ((event.get("response") or {}).get("incomplete_details") or {}).get("reason") or "tidak diketahui"
            return {"error": f"jawaban terpotong ({why})"}
        elif kind == "error":
            return {"error": _failure(event.get("error") or event)}
        elif kind == "response.completed":
            usage = (event.get("response") or {}).get("usage") or {}
            msg = {"role": "assistant", "content": content or message_text}
            if calls:
                msg["tool_calls"] = calls
            return {"choices": [{"message": msg}],
                    "usage": {"prompt_tokens": usage.get("input_tokens") or 0,
                              "completion_tokens": usage.get("output_tokens") or 0,
                              "prompt_tokens_details": usage.get("input_tokens_details") or {}}}
    if text.startswith("{"):                 # galat dikirim sebagai JSON biasa
        try:
            return {"error": _failure(json.loads(text).get("error"))}
        except (ValueError, AttributeError):
            pass
    raise ValueError("stream ChatGPT terputus sebelum selesai")
