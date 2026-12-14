"""Penerima laporan dari projek (ARVEPoS, toko, aplikasi apa pun), arah DORONG.

Projek mengirim ringkasan ke agent lewat POST /api/v1/reports/ingest. Agent tidak masuk ke projek,
dan pengirim tidak bisa membaca apa pun dari agent: jawabannya hanya "diterima" atau kode galat.

- Satu token per projek ("arvr_..."), hanya hash-nya yang disimpan, bisa diganti atau dicabut.
- Token ini tidak berlaku untuk API lain, dan token API ("arve_...") tidak berlaku di sini.
- Tanda tangan HMAC opsional (wajib bila ARVE_REPORT_REQUIRE_SIGNATURE=1).
- Batas ukuran dan batas kiriman per jam per projek.
- Laporan untuk projek + jenis + periode yang sama menimpa yang lama (kirim ulang aman).

Tabel dibuat di luar MIGRATIONS (seperti tabel lampiran): versi skema tidak naik, jadi
'arve rollback' ke versi lama tetap bisa membuka arve.db dan cukup mengabaikan tabel ini.
Panduan pemasangan di projek: docs/REPORT_INGEST.md.
"""
import collections
import contextlib
import datetime as dt
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
import time

from arve import db as DB

PREFIX = "arvr_"
NAME_RE = r"[a-z0-9][a-z0-9-]{1,31}"
KIND_RE = r"[a-z0-9][a-z0-9_.-]{0,39}"
SIG_WINDOW = 300                    # detik: selisih maksimal X-Arve-Timestamp dengan jam server
# Kunci yang menandakan data pribadi pelanggan. Laporan berisi angka agregat saja.
PERSONAL_KEYS = {"email", "e_mail", "phone", "phone_number", "telepon", "no_telp", "no_hp", "nomor_hp", "hp",
                 "whatsapp", "wa", "address", "alamat", "nik", "ktp", "customer_name", "nama_pelanggan",
                 "nama_customer", "password", "card_number", "nomor_kartu", "birth_date", "tanggal_lahir"}

_SQL = """
    CREATE TABLE IF NOT EXISTS report_sources (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        title TEXT NOT NULL DEFAULT '',
        token_hash TEXT UNIQUE,
        token_hint TEXT NOT NULL DEFAULT '',
        created_ts REAL NOT NULL,
        rotated_ts REAL,
        revoked_ts REAL,
        last_ts REAL,
        last_ip TEXT NOT NULL DEFAULT '',
        received INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source_id INTEGER NOT NULL,
        kind TEXT NOT NULL,
        period_start TEXT NOT NULL,
        period_end TEXT NOT NULL,
        received_ts REAL NOT NULL,
        size INTEGER NOT NULL DEFAULT 0,
        data TEXT NOT NULL,
        UNIQUE(source_id, kind, period_start, period_end)
    );
    CREATE INDEX IF NOT EXISTS reports_src ON reports(source_id, period_end);
"""
_ready = set()


class IngestError(Exception):
    def __init__(self, code, msg, retry_after=None):
        super().__init__(msg)
        self.code, self.retry_after = code, retry_after


def _env_int(name, default):
    try:
        return max(1, int(os.environ.get(name, default)))
    except ValueError:
        return default


def max_bytes():
    return _env_int("ARVE_REPORT_MAX_KB", 256) * 1024


def rate_per_hour():
    return _env_int("ARVE_REPORT_RATE", 60)


def keep_days():
    return _env_int("ARVE_REPORT_KEEP_DAYS", 400)


def ready(path):
    if str(path) in _ready:
        return
    with contextlib.closing(DB.connect(path)) as con:
        con.executescript(_SQL)
    _ready.add(str(path))


def _h(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


def _public(r):
    r = dict(r)
    r.pop("token_hash", None)
    r["active"] = r.get("revoked_ts") is None
    return r


# ---------------------------------------------------------------- token projek
def sources(path, include_revoked=True):
    ready(path)
    sql = "SELECT * FROM report_sources" + ("" if include_revoked else " WHERE revoked_ts IS NULL") + " ORDER BY name"
    return [_public(r) for r in DB.rows(path, sql)]


def source_get(path, name):
    ready(path)
    r = DB.rows(path, "SELECT * FROM report_sources WHERE name = ?", (str(name or "").lower(),))
    return _public(r[0]) if r else None


def any_active(path):
    ready(path)
    return bool(DB.rows(path, "SELECT 1 FROM report_sources WHERE revoked_ts IS NULL LIMIT 1"))


def _new_token():
    raw = PREFIX + secrets.token_urlsafe(32)
    return raw, _h(raw), raw[-4:]


def source_create(path, name, title=""):
    """Projek baru. Hasil: (baris projek, token asli). Token asli hanya terlihat sekali ini."""
    name = str(name or "").strip().lower()
    if not re.fullmatch(NAME_RE, name):
        raise ValueError("nama projek: 2-32 huruf kecil, angka, atau '-' (mis. arvepos)")
    ready(path)
    raw, th, hint = _new_token()
    with DB.tx(path) as con:
        old = con.execute("SELECT id, revoked_ts FROM report_sources WHERE name = ?", (name,)).fetchone()
        if old and old["revoked_ts"] is None:
            raise ValueError(f"projek {name} sudah ada; pakai 'ganti token' untuk token baru")
        if old:          # projek yang dicabut dipakai lagi: laporan lamanya tetap ada
            con.execute("UPDATE report_sources SET token_hash = ?, token_hint = ?, revoked_ts = NULL, rotated_ts = ?, "
                        "title = COALESCE(NULLIF(?, ''), title) WHERE id = ?",
                        (th, hint, time.time(), str(title)[:80], old["id"]))
        else:
            con.execute("INSERT INTO report_sources(name, title, token_hash, token_hint, created_ts) VALUES(?,?,?,?,?)",
                        (name, str(title or name)[:80], th, hint, time.time()))
    return source_get(path, name), raw


def source_rotate(path, name):
    """Token baru; token lama langsung tidak berlaku."""
    ready(path)
    raw, th, hint = _new_token()
    with DB.tx(path) as con:
        n = con.execute("UPDATE report_sources SET token_hash = ?, token_hint = ?, rotated_ts = ?, revoked_ts = NULL "
                        "WHERE name = ?", (th, hint, time.time(), str(name or "").lower())).rowcount
    if not n:
        raise KeyError(name)
    return source_get(path, name), raw


def source_revoke(path, name):
    """Cabut token. Laporan yang sudah masuk tetap tersimpan."""
    ready(path)
    with DB.tx(path) as con:
        return con.execute("UPDATE report_sources SET token_hash = NULL, revoked_ts = ? WHERE name = ?",
                           (time.time(), str(name or "").lower())).rowcount > 0


def source_delete(path, name):
    """Hapus projek beserta semua laporannya."""
    ready(path)
    with DB.tx(path) as con:
        r = con.execute("SELECT id FROM report_sources WHERE name = ?", (str(name or "").lower(),)).fetchone()
        if not r:
            return False
        con.execute("DELETE FROM reports WHERE source_id = ?", (r["id"],))
        con.execute("DELETE FROM report_sources WHERE id = ?", (r["id"],))
        return True


def check_token(path, raw):
    """Baris projek bila token sah dan belum dicabut, selain itu None."""
    if not raw or not raw.startswith(PREFIX) or len(raw) > 200:
        return None
    ready(path)
    r = DB.rows(path, "SELECT * FROM report_sources WHERE token_hash = ? AND revoked_ts IS NULL", (_h(raw),))
    return r[0] if r else None


# ---------------------------------------------------------------- tanda tangan dan batas kiriman
def signature(token, ts, body):
    """Nilai header X-Arve-Signature: 'sha256=' + HMAC-SHA256(kunci=token, pesan='<ts>.<body>')."""
    mac = hmac.new(token.encode(), str(ts).encode() + b"." + body, hashlib.sha256).hexdigest()
    return "sha256=" + mac


def check_signature(token, body, ts_header, sig_header, now=None):
    required = os.environ.get("ARVE_REPORT_REQUIRE_SIGNATURE") == "1"
    if not sig_header:
        if required:
            raise IngestError(401, "tanda tangan wajib: kirim X-Arve-Timestamp dan X-Arve-Signature")
        return False
    try:
        ts = int(str(ts_header or "").strip())
    except ValueError:
        raise IngestError(401, "X-Arve-Timestamp harus detik unix")
    if abs((now or time.time()) - ts) > SIG_WINDOW:
        raise IngestError(401, "X-Arve-Timestamp terlalu jauh dari jam server (maks 5 menit); cek jam server pengirim")
    if not hmac.compare_digest(signature(token, ts, body), str(sig_header).strip().lower()):
        raise IngestError(401, "tanda tangan tidak cocok")
    return True


_hits = collections.defaultdict(collections.deque)
_hits_lock = threading.Lock()


def take_slot(source_id, now=None):
    """Batas kiriman per projek per jam (ARVE_REPORT_RATE, default 60)."""
    now = now or time.time()
    with _hits_lock:
        q = _hits[source_id]
        while q and now - q[0] > 3600:
            q.popleft()
        if len(q) >= rate_per_hour():
            raise IngestError(429, "terlalu banyak kiriman; coba lagi nanti", retry_after=int(3600 - (now - q[0])) + 1)
        q.append(now)


# ---------------------------------------------------------------- isi laporan
def _date(v, name):
    if not isinstance(v, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
        raise IngestError(422, f"{name} harus tanggal YYYY-MM-DD")
    try:
        return dt.date.fromisoformat(v)
    except ValueError:
        raise IngestError(422, f"{name} bukan tanggal yang benar")


def _personal(obj, depth=0):
    """Kunci data pribadi pertama yang ditemukan, atau None."""
    if depth > 12:
        return None
    if isinstance(obj, dict):
        for k, v in obj.items():
            if str(k).strip().lower().replace("-", "_") in PERSONAL_KEYS:
                return k
            hit = _personal(v, depth + 1)
            if hit:
                return hit
    elif isinstance(obj, list):
        for v in obj[:1000]:
            hit = _personal(v, depth + 1)
            if hit:
                return hit
    return None


def parse(body):
    """Validasi badan kiriman. Hasil: (kind, start, end, isi yang disimpan)."""
    if len(body) > max_bytes():
        raise IngestError(413, f"laporan lebih dari {max_bytes() // 1024} KB; kirim ringkasan, bukan data mentah")
    try:
        p = json.loads(body or b"{}")
    except (ValueError, RecursionError):
        raise IngestError(400, "badan harus JSON")
    if not isinstance(p, dict):
        raise IngestError(400, "badan harus objek JSON")
    kind = str(p.get("kind") or "").strip().lower()
    if not re.fullmatch(KIND_RE, kind):
        raise IngestError(422, "kind wajib: huruf kecil, angka, '_', '.', '-' (mis. daily_summary)")
    per = p.get("period") if isinstance(p.get("period"), dict) else {}
    d0 = _date(per.get("start") or p.get("date"), "period.start")
    d1 = _date(per.get("end") or per.get("start") or p.get("date"), "period.end")
    if d0 > d1:
        raise IngestError(422, "period.start harus sebelum period.end")
    if (d1 - d0).days > 366:
        raise IngestError(422, "periode maksimal 366 hari")
    if d1 > dt.date.today() + dt.timedelta(days=2):
        raise IngestError(422, "periode di masa depan")
    if not isinstance(p.get("data"), dict):
        raise IngestError(422, "data wajib berupa objek JSON")
    hit = _personal(p)
    if hit:
        raise IngestError(422, f"ditolak: kunci '{hit}' terlihat seperti data pribadi pelanggan; kirim angka agregat saja")
    keep = {k: p[k] for k in ("schema", "currency", "timezone", "generated_at", "data") if k in p}
    return kind, d0.isoformat(), d1.isoformat(), keep


def store(path, src, kind, start, end, payload, ip=""):
    """Simpan (menimpa projek + jenis + periode yang sama). Hasil: (id, ditimpa?)."""
    ready(path)
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    now = time.time()
    with DB.tx(path) as con:
        old = con.execute("SELECT id FROM reports WHERE source_id = ? AND kind = ? AND period_start = ? AND period_end = ?",
                          (src["id"], kind, start, end)).fetchone()
        if old:
            con.execute("UPDATE reports SET received_ts = ?, size = ?, data = ? WHERE id = ?",
                        (now, len(text), text, old["id"]))
            rid = old["id"]
        else:
            rid = con.execute("INSERT INTO reports(source_id, kind, period_start, period_end, received_ts, size, data) "
                              "VALUES(?,?,?,?,?,?,?)", (src["id"], kind, start, end, now, len(text), text)).lastrowid
        con.execute("UPDATE report_sources SET last_ts = ?, last_ip = ?, received = received + 1 WHERE id = ?",
                    (now, str(ip)[:64], src["id"]))
        cut = (dt.date.today() - dt.timedelta(days=keep_days())).isoformat()
        con.execute("DELETE FROM reports WHERE period_end < ?", (cut,))
    return rid, bool(old)


def ingest(path, raw_token, body, ts_header="", sig_header="", ip=""):
    """Satu kiriman lengkap: token, tanda tangan, batas, validasi, simpan. Hasil objek jawaban (tanpa data)."""
    src = check_token(path, raw_token)
    if not src:
        raise IngestError(401, "token laporan tidak sah atau sudah dicabut")
    signed = check_signature(raw_token, body, ts_header, sig_header)
    take_slot(src["id"])
    kind, start, end, payload = parse(body)
    rid, replaced = store(path, src, kind, start, end, payload, ip)
    return {"ok": True, "id": rid, "replaced": replaced, "signed": signed}


# ---------------------------------------------------------------- membaca (agent, dashboard, CLI)
def _meta(r):
    return {k: r[k] for k in ("id", "source", "title", "kind", "period_start", "period_end", "received_ts", "size")}


def query(path, source=None, kind=None, start=None, end=None, limit=30, with_data=False):
    ready(path)
    sql = ("SELECT r.*, s.name source, s.title title FROM reports r JOIN report_sources s ON s.id = r.source_id "
           "WHERE 1=1")
    args = []
    if source:
        sql += " AND s.name = ?"
        args.append(str(source).lower())
    if kind:
        sql += " AND r.kind = ?"
        args.append(str(kind).lower())
    if start:
        sql += " AND r.period_end >= ?"
        args.append(_date(start, "start").isoformat())
    if end:
        sql += " AND r.period_start <= ?"
        args.append(_date(end, "end").isoformat())
    sql += " ORDER BY r.period_end DESC, r.id DESC LIMIT ?"
    args.append(max(1, min(int(limit or 30), 500)))
    out = []
    for r in DB.rows(path, sql, tuple(args)):
        m = _meta(r)
        if with_data:
            m["report"] = json.loads(r["data"])
        out.append(m)
    return out


def report_get(path, rid):
    ready(path)
    r = DB.rows(path, "SELECT r.*, s.name source, s.title title FROM reports r JOIN report_sources s "
                      "ON s.id = r.source_id WHERE r.id = ?", (int(rid),))
    if not r:
        return None
    return {**_meta(r[0]), "report": json.loads(r[0]["data"])}


def kinds(path):
    ready(path)
    return DB.rows(path, "SELECT s.name source, r.kind kind, COUNT(*) n, MIN(r.period_start) first, "
                         "MAX(r.period_end) last FROM reports r JOIN report_sources s ON s.id = r.source_id "
                         "GROUP BY s.name, r.kind ORDER BY s.name, r.kind")


def ingest_url(env):
    """Alamat penerima untuk ditampilkan: domain publik (ARVE_PANEL_HOSTNAMES) atau localhost."""
    for h in (x.strip() for x in env.get("ARVE_PANEL_HOSTNAMES", "").split(",")):
        if h and h not in ("localhost", "127.0.0.1", "::1", "[::1]"):
            return f"https://{h}/api/v1/reports/ingest"
    return f"http://127.0.0.1:{env.get('ARVE_PANEL_PORT', '8090')}/api/v1/reports/ingest"
