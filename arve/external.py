"""API untuk aplikasi luar (format OpenAI): key per aplikasi dan batas pemakaian hariannya.

Mati secara bawaan (ARVE_EXTERNAL_API=1 untuk menyalakan). Yang disimpan hanya hash SHA-256 key, di
~/.arve/apikeys.json; key aslinya ditampilkan sekali saat dibuat. Permintaan diteruskan panel ke arve-router
dengan tanda "dari luar", jadi hanya combo dan hanya penyedia ber-API key yang melayaninya.
"""
import datetime as dt
import hashlib
import json
import os
import re
import secrets
import time

from . import chatgpt as C

PREFIX = "arve_"
NAME_RE = re.compile(r"[a-z0-9][a-z0-9_-]{0,30}")
MAX_KEYS = 20
DAILY_TOKENS, DAILY_REQUESTS = 200_000, 500        # bawaan per aplikasi
MAX_BODY = 8 * 1024 * 1024


def enabled():
    return os.environ.get("ARVE_EXTERNAL_API", "").strip() == "1"


def _hash(key):
    return hashlib.sha256(key.encode()).hexdigest()


def _today():
    return dt.date.today().isoformat()


def keys(path):
    """Daftar tanpa hash: nama, batas, dan pemakaian hari ini."""
    out = []
    for name, k in sorted(C.load(path).items()):
        used = k.get("used") or {}
        today = used.get("date") == _today()
        out.append({"name": name, "created": k.get("created", 0), "daily_tokens": k.get("daily_tokens", 0),
                    "daily_requests": k.get("daily_requests", 0),
                    "tokens_today": used.get("tokens", 0) if today else 0,
                    "requests_today": used.get("requests", 0) if today else 0})
    return out


def add(path, name, daily_tokens=DAILY_TOKENS, daily_requests=DAILY_REQUESTS):
    """Kembalikan key baru (hanya di sini terlihat)."""
    name = (name or "").strip().lower()
    if not NAME_RE.fullmatch(name):
        raise ValueError("nama aplikasi: huruf kecil, angka, '-' atau '_'")
    daily_tokens, daily_requests = int(daily_tokens), int(daily_requests)
    if daily_tokens < 1 or daily_requests < 1:
        raise ValueError("batas harus angka lebih dari 0")
    with C._locked(path):
        data = C.load(path)
        if name in data:
            raise ValueError(f"'{name}' sudah ada; cabut dulu bila ingin key baru")
        if len(data) >= MAX_KEYS:
            raise ValueError(f"paling banyak {MAX_KEYS} key")
        key = PREFIX + secrets.token_urlsafe(32)
        data[name] = {"hash": _hash(key), "created": int(time.time()), "daily_tokens": daily_tokens,
                      "daily_requests": daily_requests}
        C.save(path, data)
    return key


def revoke(path, name):
    with C._locked(path):
        data = C.load(path)
        if data.pop((name or "").strip().lower(), None) is None:
            return False
        C.save(path, data)
    return True


def find(path, key):
    """Nama aplikasi pemilik key, atau None."""
    if not key.startswith(PREFIX):
        return None
    wanted = _hash(key)
    return next((n for n, k in C.load(path).items() if secrets.compare_digest(k.get("hash", ""), wanted)), None)


def take(path, name):
    """Catat satu permintaan. Kembalikan alasan penolakan bila batas hari ini sudah habis."""
    with C._locked(path):
        data = C.load(path)
        k = data.get(name)
        if not k:
            return "key sudah dicabut"
        used = k.get("used") or {}
        if used.get("date") != _today():
            used = {"date": _today(), "tokens": 0, "requests": 0}
        if used["requests"] >= k.get("daily_requests", DAILY_REQUESTS):
            return "batas permintaan harian key ini sudah habis"
        if used["tokens"] >= k.get("daily_tokens", DAILY_TOKENS):
            return "batas token harian key ini sudah habis"
        used["requests"] += 1
        k["used"] = used
        C.save(path, data)
    return None


def spend(path, name, tokens):
    with C._locked(path):
        data = C.load(path)
        k = data.get(name)
        if not k:
            return
        used = k.get("used") or {}
        if used.get("date") != _today():
            used = {"date": _today(), "tokens": 0, "requests": 0}
        used["tokens"] += max(0, int(tokens))
        k["used"] = used
        C.save(path, data)


def usage_of(raw):
    """(token masuk, token keluar) dari jawaban JSON atau stream SSE; (0, 0) bila penyedia tidak mengirimnya."""
    text = raw.decode("utf-8", errors="replace")
    candidates = [l.strip()[5:] for l in text.splitlines() if l.strip().startswith("data:")] or [text]
    for line in reversed(candidates):
        try:
            u = json.loads(line).get("usage")
            if u:
                return int(u.get("prompt_tokens") or 0), int(u.get("completion_tokens") or 0)
        except (ValueError, AttributeError, TypeError):
            continue
    return 0, 0
