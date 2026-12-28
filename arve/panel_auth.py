"""Keamanan login panel dan API: kode autentikator (TOTP, RFC 6238), alamat asli pengunjung di belakang
reverse proxy, dan daftar setelan yang boleh diubah dari web. Hanya standard library."""
import base64
import hashlib
import hmac
import ipaddress
import re
import secrets
import struct
import time
import urllib.parse

MIN_PASSWORD = 16               # password panel baru; password lama (min. 8) tetap bisa masuk, tapi diperingatkan
STEP = 30


# ---------------------------------------------------------------- kode autentikator
def new_secret():
    return base64.b32encode(secrets.token_bytes(20)).decode()


def _key(secret):
    s = re.sub(r"[\s=-]", "", secret or "").upper()
    return base64.b32decode(s + "=" * (-len(s) % 8))


def valid_secret(secret):
    try:
        return len(_key(secret)) >= 10
    except ValueError:                       # binascii.Error juga ValueError
        return False


def totp(secret, counter=None):
    c = int(time.time() // STEP) if counter is None else counter
    d = hmac.new(_key(secret), struct.pack(">Q", c), hashlib.sha1).digest()
    o = d[-1] & 15
    return f"{(struct.unpack('>I', d[o:o + 4])[0] & 0x7FFFFFFF) % 10**6:06d}"


def totp_check(secret, code, last=0, now=None):
    """Nomor langkah bila kode benar (±30 detik) dan belum pernah dipakai, selain itu None."""
    code = re.sub(r"\s", "", str(code or ""))
    if not re.fullmatch(r"[0-9]{6}", code):
        return None
    c = int((time.time() if now is None else now) // STEP)
    hit = None
    for x in (c - 1, c, c + 1):
        if hmac.compare_digest(totp(secret, x), code) and x > last:
            hit = x
    return hit


def otpauth_uri(secret, label="panel"):
    return f"otpauth://totp/{urllib.parse.quote('ARVE Agent:' + label)}?secret={secret}&issuer=ARVE%20Agent"


# ---------------------------------------------------------------- alamat pengunjung
def _ip(text):
    try:
        ip = ipaddress.ip_address((text or "").strip().strip("[]").split("%")[0])
    except ValueError:
        return None
    return getattr(ip, "ipv4_mapped", None) or ip


def client_ip(peer, forwarded_for, real_ip, trusted=()):
    """Alamat asli pengunjung. Header proxy hanya dibaca bila koneksi datang dari proxy sendiri: localhost, atau
    alamat di ARVE_PANEL_TRUSTED_PROXIES. Dari X-Forwarded-For hanya entri TERAKHIR yang dipakai (ditambahkan
    proxy kita; entri sebelumnya bisa dikarang pengunjung). Bila X-Real-IP berbeda dengan entri itu, salah satunya
    karangan, jadi keduanya diabaikan dan alamat proxy yang dipakai."""
    p = _ip(peer)
    if p is None or not (p.is_loopback or str(p) in {str(_ip(t)) for t in trusted}):
        return peer
    fwd = _ip((forwarded_for or "").split(",")[-1])
    real = _ip(real_ip)
    if (forwarded_for or "").strip() and fwd is None or fwd and real and fwd != real:
        return peer
    got = fwd or real
    return str(got) if got else peer


def limit_key(ip):
    """Kunci batas percobaan. IPv6 dihitung per /64, karena satu pelanggan memegang seluruh blok itu."""
    a = _ip(ip)
    return str(ipaddress.ip_network(f"{a}/64", strict=False)) if a is not None and a.version == 6 else str(ip)


# ---------------------------------------------------------------- setelan yang boleh diubah dari web
APPROVAL_RANK = {"manual": 0, "auto": 1, "coding": 2, "smart": 3, "all": 4}

WEB_ENV = {
    "OPENROUTER_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GROQ_API_KEY", "DEEPSEEK_API_KEY",
    "ARVE_PROVIDER", "ARVE_MODEL", "ARVE_API_KEY", "ARVE_MODEL_ECONOMICAL", "ARVE_MODEL_STRONG",
    "BUFFER_API_KEY", "COMPOSIO_API_KEY", "TAVILY_API_KEY", "JINA_API_KEY", "GITHUB_TOKEN",
    "ARVE_IMAGE_API_KEY", "ARVE_IMAGE_MODEL", "ARVE_IMAGE_TIMEOUT",
    "ARVE_DAILY_TOKENS", "ARVE_MONTHLY_TOKENS", "ARVE_BACKGROUND", "ARVE_SIDE_WAIT", "ARVE_MAX_STEPS", "ARVE_MAX_OUT",
    "ARVE_CTX_CHARS", "ARVE_AUTO_CONTINUE", "ARVE_AUTO_HEMAT", "ARVE_CONCISE", "ARVE_LIGHT_CHAT", "ARVE_LLM_STREAM",
    "ARVE_LLM_RETRIES", "ARVE_LLM_TIMEOUT", "ARVE_COMPANY", "ARVE_MAIN", "TZ",
    "ARVE_TG_STEPS", "ARVE_TG_MAX_AGE", "ARVE_FILES_KEEP_DAYS", "ARVE_USAGE_KEEP_DAYS", "ARVE_UPLOAD_MAX_MB",
    "ARVE_REPORT_MAX_KB", "ARVE_REPORT_RATE", "ARVE_REPORT_KEEP_DAYS", "ARVE_UPDATE_CHECK",
    "ARVE_CLAUDE_MODEL", "ARVE_CLAUDE_TIMEOUT", "ARVE_GIT_NAME", "ARVE_GIT_EMAIL",
    "ARVEPOS_REPORT_TOKEN", "ARVEMART_REPORT_TOKEN", "OPENCODE_API_KEY", "ARVE_ROUTER_SLOW",
}


def web_env_ok(key):
    """Daftar izin, bukan daftar larangan: variabel yang tidak dikenal (LD_PRELOAD, PATH, setelan baru) ikut tertutup.
    Alamat (*_URL) juga tertutup, karena API key ikut terkirim ke alamat itu."""
    # key kedua dan seterusnya untuk penyedia yang sama (dipakai router saat key pertama kena limit)
    if re.fullmatch(r"(OPENROUTER|OPENAI|ANTHROPIC|GEMINI|GROQ|DEEPSEEK|OPENCODE)_API_KEY_[2-5]", key or ""):
        return True
    return key in WEB_ENV or bool(re.fullmatch(r"MCP_[A-Z0-9_]{1,40}_TOKEN", key or ""))
