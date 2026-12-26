"""Penyimpanan SQLite (stdlib). Satu file ~/.arve/arve.db, mode WAL.

Koneksi dibuka per operasi: murah, aman dipakai banyak thread (panel, daemon, Telegram)
dan banyak proses (perintah `arve` di terminal) sekaligus.
"""
import contextlib
import hashlib
import secrets
import json
import os
import sqlite3
import threading
import time

# Setiap elemen = satu versi skema. Jangan ubah yang lama; tambahkan di akhir.
MIGRATIONS = [
    """
    CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT);
    CREATE TABLE tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        owner TEXT NOT NULL,
        status TEXT NOT NULL,
        detail TEXT NOT NULL DEFAULT '',
        notes TEXT NOT NULL DEFAULT '[]',
        created_by TEXT NOT NULL DEFAULT '',
        created_ts REAL NOT NULL,
        updated_ts REAL NOT NULL,
        updated TEXT NOT NULL DEFAULT ''
    );
    CREATE INDEX tasks_status ON tasks(status);
    CREATE TABLE approvals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        role TEXT NOT NULL,
        tool TEXT NOT NULL,
        args TEXT NOT NULL DEFAULT '{}',
        cwd TEXT NOT NULL DEFAULT '',
        why TEXT NOT NULL DEFAULT '',
        preview TEXT NOT NULL DEFAULT '',
        status TEXT NOT NULL,
        created TEXT NOT NULL DEFAULT '',
        ts REAL NOT NULL,
        decided TEXT,
        result TEXT
    );
    CREATE INDEX approvals_status ON approvals(status);
    CREATE TABLE usage_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts REAL NOT NULL,
        day TEXT NOT NULL,
        provider TEXT NOT NULL DEFAULT '',
        model TEXT NOT NULL DEFAULT '',
        task_id INTEGER,
        tokens_in INTEGER NOT NULL DEFAULT 0,
        tokens_out INTEGER NOT NULL DEFAULT 0,
        tokens_cached INTEGER NOT NULL DEFAULT 0,
        calls INTEGER NOT NULL DEFAULT 1
    );
    CREATE INDEX usage_day ON usage_records(day);
    """,
    # v2: siklus status tugas sesuai spesifikasi, riwayat per tugas, log audit
    """
    UPDATE tasks SET status = CASE status
        WHEN 'todo' THEN 'pending' WHEN 'doing' THEN 'running' WHEN 'done' THEN 'completed'
        WHEN 'blocked' THEN 'approval_required' ELSE status END;
    ALTER TABLE tasks ADD COLUMN result TEXT NOT NULL DEFAULT '';
    ALTER TABLE tasks ADD COLUMN started_ts REAL;
    ALTER TABLE tasks ADD COLUMN finished_ts REAL;
    CREATE TABLE task_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        task_id INTEGER NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
        ts REAL NOT NULL,
        kind TEXT NOT NULL,
        actor TEXT NOT NULL DEFAULT '',
        data TEXT NOT NULL DEFAULT '{}'
    );
    CREATE INDEX task_events_task ON task_events(task_id, id);
    CREATE TABLE audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ts REAL NOT NULL,
        actor TEXT NOT NULL DEFAULT '',
        action TEXT NOT NULL,
        target TEXT NOT NULL DEFAULT '',
        detail TEXT NOT NULL DEFAULT '{}'
    );
    CREATE INDEX audit_ts ON audit_logs(ts);
    """,
    # v3: token API (aplikasi Flutter, skrip). Hanya hash yang disimpan.
    """
    CREATE TABLE api_tokens (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        token_hash TEXT NOT NULL UNIQUE,
        label TEXT NOT NULL DEFAULT '',
        created_ts REAL NOT NULL,
        expires_ts REAL NOT NULL,
        last_used_ts REAL
    );
    """,
    # v4: percakapan aplikasi/dashboard. Tugas bisa terkait satu percakapan.
    """
    CREATE TABLE conversations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL DEFAULT '',
        mode TEXT NOT NULL DEFAULT 'agent',
        created_ts REAL NOT NULL,
        updated_ts REAL NOT NULL
    );
    CREATE TABLE messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
        role TEXT NOT NULL,
        content TEXT NOT NULL,
        meta TEXT NOT NULL DEFAULT '{}',
        task_id INTEGER,
        ts REAL NOT NULL
    );
    CREATE INDEX messages_conv ON messages(conversation_id, id);
    ALTER TABLE tasks ADD COLUMN conversation_id INTEGER;
    """,
    # v5: persetujuan terikat hash isi aksi (alat + argumen + folder), dicek ulang tepat sebelum dijalankan
    """
    ALTER TABLE approvals ADD COLUMN payload_hash TEXT;
    """,
]

# ---------------------------------------------------------------- siklus status tugas
PENDING, PLANNING, RUNNING, REVIEW = "pending", "planning", "running", "review"
COMPLETED, APPROVAL_REQUIRED, FAILED, CANCELLED = "completed", "approval_required", "failed", "cancelled"
STATUSES = (PENDING, PLANNING, RUNNING, REVIEW, COMPLETED, APPROVAL_REQUIRED, FAILED, CANCELLED)
FINAL = (COMPLETED, FAILED, CANCELLED)
ALIASES = {"todo": PENDING, "doing": RUNNING, "done": COMPLETED, "blocked": APPROVAL_REQUIRED,
           "canceled": CANCELLED, "approval": APPROVAL_REQUIRED}
TRANSITIONS = {
    PENDING: (PLANNING, RUNNING, APPROVAL_REQUIRED, CANCELLED),
    PLANNING: (RUNNING, APPROVAL_REQUIRED, FAILED, CANCELLED, PENDING),
    RUNNING: (REVIEW, COMPLETED, APPROVAL_REQUIRED, FAILED, CANCELLED),
    APPROVAL_REQUIRED: (PLANNING, RUNNING, FAILED, CANCELLED, PENDING),
    REVIEW: (COMPLETED, RUNNING, FAILED, CANCELLED),
    COMPLETED: (PENDING,), FAILED: (PENDING,), CANCELLED: (PENDING,),       # dibuka lagi
}


def norm_status(s):
    s = (s or "").strip().lower()
    return ALIASES.get(s, s)


class TransitionError(ValueError):
    pass

_migrate_lock = threading.Lock()


def connect(path):
    """Koneksi baru. Skema dibuat/diperbarui otomatis bila versinya tertinggal."""
    path = str(path)
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path) or ".", mode=0o700, exist_ok=True)
        os.close(os.open(path, os.O_WRONLY | os.O_CREAT, 0o600))     # data agent: hanya pemilik
    con = sqlite3.connect(path, timeout=15, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA busy_timeout = 15000")
    con.execute("PRAGMA foreign_keys = ON")
    ver = con.execute("PRAGMA user_version").fetchone()[0]
    if ver != len(MIGRATIONS):
        try:
            with _migrate_lock:
                _migrate(con)
        except BaseException:
            con.close()
            raise
    return con


def _snapshot_before(con, ver):
    """Salinan database sebelum skema dinaikkan, agar 'arve rollback' ke versi lama tetap bisa membuka data."""
    main = next((r[2] for r in con.execute("PRAGMA database_list") if r[1] == "main"), "")
    if not main or not 0 < ver < len(MIGRATIONS):
        return
    dest = f"{main}.sebelum-v{len(MIGRATIONS)}"
    if os.path.exists(dest):
        return
    os.close(os.open(dest, os.O_WRONLY | os.O_CREAT, 0o600))
    with contextlib.closing(sqlite3.connect(dest)) as out:
        con.backup(out)


def _migrate(con):
    con.execute("PRAGMA journal_mode = WAL")
    _snapshot_before(con, con.execute("PRAGMA user_version").fetchone()[0])
    con.execute("BEGIN IMMEDIATE")
    try:
        ver = con.execute("PRAGMA user_version").fetchone()[0]     # dibaca ulang setelah kunci didapat
        if ver > len(MIGRATIONS):
            raise RuntimeError(f"arve.db versi skema {ver} lebih baru dari program ini ({len(MIGRATIONS)}). Perbarui ARVE, "
                               f"atau setelah rollback pulihkan salinan arve.db.sebelum-v{ver} di folder yang sama.")
        for i, sql in enumerate(MIGRATIONS[ver:], start=ver + 1):
            for stmt in sql.split(";"):
                if stmt.strip():
                    con.execute(stmt)
            con.execute(f"PRAGMA user_version = {i}")
        con.execute("COMMIT")
    except BaseException:
        con.execute("ROLLBACK")
        raise


def version(path):
    with contextlib.closing(connect(path)) as con:
        return con.execute("PRAGMA user_version").fetchone()[0]


@contextlib.contextmanager
def tx(path):
    """Transaksi tulis (BEGIN IMMEDIATE): commit bila sukses, rollback bila error."""
    con = connect(path)
    try:
        con.execute("BEGIN IMMEDIATE")
        try:
            yield con
            con.execute("COMMIT")
        except BaseException:
            con.execute("ROLLBACK")
            raise
    finally:
        con.close()


def rows(path, sql, params=()):
    with contextlib.closing(connect(path)) as con:
        return [dict(r) for r in con.execute(sql, params)]


def meta_get(con, key, default=None):
    r = con.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return r[0] if r else default


def meta_set(con, key, value):
    con.execute("INSERT INTO meta(key, value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, str(value)))


def snapshot(path, dest):
    """Salinan konsisten (backup API SQLite), aman saat agent sedang menulis."""
    with contextlib.closing(connect(path)) as src, contextlib.closing(sqlite3.connect(str(dest))) as dst:
        src.backup(dst)


# ---------------------------------------------------------------- papan tugas
def _task(r):
    d = dict(r)
    return {"id": d["id"], "title": d["title"], "owner": d["owner"], "status": d["status"], "detail": d["detail"],
            "notes": json.loads(d["notes"] or "[]"), "by": d["created_by"], "updated": d["updated"],
            "created_ts": d["created_ts"], "updated_ts": d["updated_ts"], "result": d.get("result") or "",
            "started_ts": d.get("started_ts"), "finished_ts": d.get("finished_ts"),
            "conversation_id": d.get("conversation_id")}


def _event(con, tid, kind, actor="", **data):
    con.execute("INSERT INTO task_events(task_id, ts, kind, actor, data) VALUES(?,?,?,?,?)",
                (int(tid), time.time(), kind, actor or "", json.dumps(data, ensure_ascii=False)))


def tasks(path):
    with contextlib.closing(connect(path)) as con:
        return [_task(r) for r in con.execute("SELECT * FROM tasks ORDER BY id")]


def tasks_mark_chat(path, owner):
    """Sampai 2.18.0 tiap pesan chat tercatat sebagai tugas milik 'agent'/'ceo'. Tandai sebagai catatan chat.
    Giliran chat dikenali dari pembuatnya (sesi API/panel); tugas papan dibuat 'pemilik' atau nama divisi."""
    with tx(path) as con:
        return con.execute("UPDATE tasks SET owner = ? WHERE owner IN ('agent', 'ceo') AND (created_by = 'api' "
                           "OR created_by LIKE 'token:%' OR created_by LIKE 'panel:%')", (owner,)).rowcount


def task_get(path, tid):
    with contextlib.closing(connect(path)) as con:
        r = con.execute("SELECT * FROM tasks WHERE id = ?", (int(tid),)).fetchone()
        return _task(r) if r else None


def task_add(path, title, owner, status, detail, by, updated, tid=None, notes=None, ts=None):
    ts = ts or time.time()
    status = norm_status(status) or PENDING
    if status not in STATUSES:
        raise TransitionError(f"status '{status}' tidak dikenal")
    with tx(path) as con:
        cur = con.execute("INSERT INTO tasks(id, title, owner, status, detail, notes, created_by, created_ts, "
                          "updated_ts, updated) VALUES(?,?,?,?,?,?,?,?,?,?)",
                          (tid, title, owner, status, detail, json.dumps(notes or [], ensure_ascii=False),
                           by, ts, ts, updated))
        _event(con, cur.lastrowid, "task.created", by, title=title, owner=owner, status=status)
        return cur.lastrowid


def task_update(path, tid, updated, status=None, note=None, keep_notes=10, actor="", result=None, force=False):
    """Ubah status dan/atau tambah catatan. Hasil: tugas terbaru, atau None bila tidak ada.
    Perpindahan status yang tidak sah memunculkan TransitionError (kecuali force, untuk pemilik di panel)."""
    with tx(path) as con:
        r = con.execute("SELECT * FROM tasks WHERE id = ?", (int(tid),)).fetchone()
        if not r:
            return None
        t = _task(r)
        now = time.time()
        status = norm_status(status)
        if status and status != t["status"]:
            if status not in STATUSES:
                raise TransitionError(f"status '{status}' tidak dikenal. Pilihan: {', '.join(STATUSES)}")
            if not force and status not in TRANSITIONS[t["status"]]:
                raise TransitionError(f"{t['status']} tidak bisa langsung ke {status}. "
                                      f"Pilihan: {', '.join(TRANSITIONS[t['status']])}")
            _event(con, tid, "task.status", actor, **{"from": t["status"], "to": status})
            if status in (PLANNING, RUNNING) and not t["started_ts"]:
                t["started_ts"] = now
            t["finished_ts"] = now if status in FINAL else None
            t["status"] = status
        if note:
            t["notes"] = (t["notes"] + [note])[-keep_notes:]
            _event(con, tid, "task.note", actor, note=note)
        if result is not None:
            t["result"] = result
        con.execute("UPDATE tasks SET status = ?, notes = ?, updated_ts = ?, updated = ?, result = ?, started_ts = ?, "
                    "finished_ts = ? WHERE id = ?",
                    (t["status"], json.dumps(t["notes"], ensure_ascii=False), now, updated, t["result"],
                     t["started_ts"], t["finished_ts"], int(tid)))
        t["updated"], t["updated_ts"] = updated, now
        return t


def task_events(path, tid, after_id=0, limit=200):
    out = rows(path, "SELECT * FROM task_events WHERE task_id = ? AND id > ? ORDER BY id LIMIT ?",
               (int(tid), int(after_id), int(limit)))
    for e in out:
        e["data"] = json.loads(e["data"] or "{}")
    return out


# ---------------------------------------------------------------- log audit
def audit(path, action, target="", actor="", **detail):
    with tx(path) as con:
        con.execute("INSERT INTO audit_logs(ts, actor, action, target, detail) VALUES(?,?,?,?,?)",
                    (time.time(), actor or "", action, str(target or ""), json.dumps(detail, ensure_ascii=False)))


def audit_list(path, limit=100, before_id=None):
    sql = "SELECT * FROM audit_logs" + (" WHERE id < ?" if before_id else "") + " ORDER BY id DESC LIMIT ?"
    out = rows(path, sql, ((int(before_id),) if before_id else ()) + (int(limit),))
    for e in out:
        e["detail"] = json.loads(e["detail"] or "{}")
    return out


def task_delete(path, tid):
    with tx(path) as con:
        return con.execute("DELETE FROM tasks WHERE id = ?", (int(tid),)).rowcount > 0


def tasks_clear(path):
    """Hapus semua tugas yang sudah selesai/gagal/dibatalkan. Yang masih berjalan dibiarkan."""
    with tx(path) as con:
        return con.execute(f"DELETE FROM tasks WHERE status IN ({','.join('?' * len(FINAL))})", FINAL).rowcount


def approval_delete(path, aid):
    with tx(path) as con:
        return con.execute("DELETE FROM approvals WHERE id = ? AND status != 'pending'", (int(aid),)).rowcount > 0


def approvals_clear(path):
    """Hapus riwayat persetujuan. Yang masih menunggu dibiarkan."""
    with tx(path) as con:
        return con.execute("DELETE FROM approvals WHERE status != 'pending'").rowcount


def convs_clear(path):
    _topics_ready(path)
    with tx(path) as con:
        con.execute("DELETE FROM topics")
        con.execute("UPDATE tasks SET conversation_id = NULL WHERE conversation_id IS NOT NULL")
        return con.execute("DELETE FROM conversations").rowcount


def usage_clear(path):
    with tx(path) as con:
        return con.execute("DELETE FROM usage_records").rowcount


def audit_clear(path, actor=""):
    """Kosongkan log audit, lalu sisakan satu catatan bahwa log dikosongkan dan kapan."""
    with tx(path) as con:
        n = con.execute("DELETE FROM audit_logs").rowcount
        con.execute("INSERT INTO audit_logs(ts, actor, action, target, detail) VALUES(?,?,?,?,?)",
                    (time.time(), actor or "", "audit.cleared", "", json.dumps({"deleted": n})))
        return n


# ---------------------------------------------------------------- persetujuan
_AP_COLS = ("role", "tool", "args", "cwd", "why", "preview", "status", "created", "ts", "decided", "result",
            "payload_hash")


def payload_hash(tool, args, cwd):
    """Sidik isi aksi. Bila argumen di database diubah setelah diminta, hash tidak cocok dan aksi ditolak."""
    raw = json.dumps({"tool": tool, "args": args or {}, "cwd": cwd or ""}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()


def _approval(r):
    d = dict(r)
    d["args"] = json.loads(d["args"] or "{}")
    for k in ("decided", "result", "payload_hash"):
        if d.get(k) is None:
            d.pop(k, None)
    return d


def approvals(path):
    with contextlib.closing(connect(path)) as con:
        return [_approval(r) for r in con.execute("SELECT * FROM approvals ORDER BY id")]


def approval_get(path, aid):
    with contextlib.closing(connect(path)) as con:
        r = con.execute("SELECT * FROM approvals WHERE id = ?", (int(aid),)).fetchone()
        return _approval(r) if r else None


def approval_add(path, aid=None, **f):
    if not f.get("payload_hash"):
        f["payload_hash"] = payload_hash(f.get("tool"), f.get("args"), f.get("cwd"))
    vals = [json.dumps(f.get("args") or {}, ensure_ascii=False) if k == "args" else f.get(k) for k in _AP_COLS]
    vals = ["" if v is None and k not in ("decided", "result", "payload_hash") else v for k, v in zip(_AP_COLS, vals)]
    if not f.get("ts"):
        vals[_AP_COLS.index("ts")] = time.time()
    with tx(path) as con:
        cur = con.execute(f"INSERT INTO approvals(id, {', '.join(_AP_COLS)}) VALUES(?{', ?' * len(_AP_COLS)})",
                          [aid] + vals)
        return cur.lastrowid


def approval_set(path, aid, only_if_status=None, **f):
    """Ubah kolom persetujuan. only_if_status mencegah keputusan ganda (mis. dua klik bersamaan)."""
    sets = ", ".join(f"{k} = ?" for k in f)
    vals = [json.dumps(v, ensure_ascii=False) if k == "args" else v for k, v in f.items()]
    sql = f"UPDATE approvals SET {sets} WHERE id = ?"
    if only_if_status:
        sql += " AND status = ?"
        vals += [int(aid), only_if_status]
    else:
        vals += [int(aid)]
    with tx(path) as con:
        return con.execute(sql, vals).rowcount > 0


# ---------------------------------------------------------------- pemakaian token
def usage_add(path, day, tokens_in, tokens_out, cached=0, provider="", model="", task_id=None, calls=1, ts=None,
              keep_days=400):
    with tx(path) as con:
        con.execute("INSERT INTO usage_records(ts, day, provider, model, task_id, tokens_in, tokens_out, "
                    "tokens_cached, calls) VALUES(?,?,?,?,?,?,?,?,?)",
                    (ts or time.time(), day, provider or "", model or "", task_id, int(tokens_in or 0),
                     int(tokens_out or 0), int(cached or 0), int(calls)))
        if keep_days:
            con.execute("DELETE FROM usage_records WHERE ts < ?", (time.time() - keep_days * 86400,))


def usage_by_day(path, since_day=None):
    """{hari: {in, out, cached, calls}} urut hari."""
    sql = ("SELECT day, SUM(tokens_in) i, SUM(tokens_out) o, SUM(tokens_cached) c, SUM(calls) n "
           "FROM usage_records" + (" WHERE day >= ?" if since_day else "") + " GROUP BY day ORDER BY day")
    return {r["day"]: {"in": r["i"], "out": r["o"], "cached": r["c"], "calls": r["n"]}
            for r in rows(path, sql, (since_day,) if since_day else ())}


# ---------------------------------------------------------------- pindah dari JSON (sekali)
def import_json(path, board=None, approvals_list=None, usage=None):
    """Masukkan data versi lama. Dipanggil sekali; tiap sumber ditandai di tabel meta agar tidak terulang."""
    done = []
    with tx(path) as con:
        if board is not None and not meta_get(con, "import.board"):
            for t in board:
                con.execute("INSERT OR IGNORE INTO tasks(id, title, owner, status, detail, notes, created_by, "
                            "created_ts, updated_ts, updated) VALUES(?,?,?,?,?,?,?,?,?,?)",
                            (int(t["id"]), t.get("title") or "", t.get("owner") or "",
                             norm_status(t.get("status")) if norm_status(t.get("status")) in STATUSES else PENDING,
                             t.get("detail") or "", json.dumps(t.get("notes") or [], ensure_ascii=False),
                             t.get("by") or "", time.time(), time.time(), t.get("updated") or ""))
            meta_set(con, "import.board", time.time())
            done.append("board")
        if approvals_list is not None and not meta_get(con, "import.approvals"):
            for a in approvals_list:
                con.execute(f"INSERT OR IGNORE INTO approvals(id, {', '.join(_AP_COLS)}) "
                            f"VALUES(?{', ?' * len(_AP_COLS)})",
                            (int(a["id"]), a.get("role") or "", a.get("tool") or "",
                             json.dumps(a.get("args") or {}, ensure_ascii=False), a.get("cwd") or "",
                             a.get("why") or "", a.get("preview") or "", a.get("status") or "pending",
                             a.get("created") or "", float(a.get("ts") or 0), a.get("decided"), a.get("result"),
                             payload_hash(a.get("tool"), a.get("args"), a.get("cwd"))))
            meta_set(con, "import.approvals", time.time())
            done.append("approvals")
        if usage is not None and not meta_get(con, "import.usage"):
            for day, v in usage.items():
                con.execute("INSERT INTO usage_records(ts, day, tokens_in, tokens_out, tokens_cached, calls) "
                            "VALUES(?,?,?,?,?,?)",
                            (time.time(), day, int(v.get("in") or 0), int(v.get("out") or 0),
                             int(v.get("cached") or 0), int(v.get("calls") or 0)))
            meta_set(con, "import.usage", time.time())
            done.append("usage")
    return done


# ---------------------------------------------------------------- ringkasan pemakaian
def usage_by_model(path, since_day):
    return rows(path, "SELECT provider, model, SUM(tokens_in) tokens_in, SUM(tokens_out) tokens_out, "
                      "SUM(tokens_cached) tokens_cached, SUM(calls) calls FROM usage_records WHERE day >= ? "
                      "GROUP BY provider, model ORDER BY SUM(tokens_in) + SUM(tokens_out) DESC", (since_day,))


def usage_by_task(path, tid):
    return rows(path, "SELECT COALESCE(SUM(tokens_in),0) tokens_in, COALESCE(SUM(tokens_out),0) tokens_out, "
                      "COALESCE(SUM(calls),0) calls FROM usage_records WHERE task_id = ?", (int(tid),))[0]


def task_counts(path):
    return {r["status"]: r["n"] for r in rows(path, "SELECT status, COUNT(*) n FROM tasks GROUP BY status")}


# ---------------------------------------------------------------- token API
def _h(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


def token_create(path, label="", ttl=30 * 86400):
    raw = "arve_" + secrets.token_urlsafe(32)
    now = time.time()
    with tx(path) as con:
        con.execute("DELETE FROM api_tokens WHERE expires_ts < ?", (now,))
        con.execute("INSERT INTO api_tokens(token_hash, label, created_ts, expires_ts) VALUES(?,?,?,?)",
                    (_h(raw), label[:80], now, now + ttl))
    return raw, now + ttl


def token_check(path, raw):
    """Baris token bila sah dan belum kedaluwarsa, selain itu None."""
    if not raw or not raw.startswith("arve_") or len(raw) > 200:
        return None
    now = time.time()
    with tx(path) as con:
        r = con.execute("SELECT * FROM api_tokens WHERE token_hash = ? AND expires_ts > ?", (_h(raw), now)).fetchone()
        if not r:
            return None
        if not r["last_used_ts"] or now - r["last_used_ts"] > 60:
            con.execute("UPDATE api_tokens SET last_used_ts = ? WHERE id = ?", (now, r["id"]))
        return dict(r)


def token_revoke(path, raw=None, token_id=None):
    with tx(path) as con:
        if token_id is not None:
            return con.execute("DELETE FROM api_tokens WHERE id = ?", (int(token_id),)).rowcount > 0
        return con.execute("DELETE FROM api_tokens WHERE token_hash = ?", (_h(raw or ""),)).rowcount > 0


def token_revoke_all(path):
    with tx(path) as con:
        return con.execute("DELETE FROM api_tokens").rowcount


def tokens(path):
    return rows(path, "SELECT id, label, created_ts, expires_ts, last_used_ts FROM api_tokens WHERE expires_ts > ? "
                      "ORDER BY id", (time.time(),))


# ---------------------------------------------------------------- percakapan
def conv_create(path, title, mode="agent"):
    now = time.time()
    with tx(path) as con:
        return con.execute("INSERT INTO conversations(title, mode, created_ts, updated_ts) VALUES(?,?,?,?)",
                           (title[:120], mode, now, now)).lastrowid


def conv_get(path, cid):
    r = rows(path, "SELECT * FROM conversations WHERE id = ?", (int(cid),))
    return r[0] if r else None


def convs(path, limit=50):
    return rows(path, "SELECT c.*, (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.id) AS messages "
                      "FROM conversations c ORDER BY updated_ts DESC LIMIT ?", (int(limit),))


# ---------------------------------------------------------------- topik
# Topik = percakapan yang diberi nama dan catatan pendek. Tabel terpisah, dibuat bila belum ada, tanpa menaikkan
# versi skema (sama seperti lampiran), jadi 'arve rollback' tetap bisa membuka database ini.
_TOPICS_SQL = """
    CREATE TABLE IF NOT EXISTS topics (
        conversation_id INTEGER PRIMARY KEY,
        name TEXT NOT NULL,
        note TEXT NOT NULL DEFAULT '',
        created_ts REAL NOT NULL
    );
"""


def _topics_ready(path):
    with contextlib.closing(connect(path)) as con:
        con.executescript(_TOPICS_SQL)


def topics(path):
    """Urut dibuat: letaknya di deretan topik tidak pindah-pindah."""
    _topics_ready(path)
    return rows(path, "SELECT t.conversation_id, t.name, t.note, c.updated_ts FROM topics t "
                      "JOIN conversations c ON c.id = t.conversation_id ORDER BY t.created_ts, t.conversation_id")


def topic_get(path, cid):
    _topics_ready(path)
    r = rows(path, "SELECT conversation_id, name, note FROM topics WHERE conversation_id = ?", (int(cid),))
    return r[0] if r else None


def topic_set(path, cid, name, note):
    _topics_ready(path)
    with tx(path) as con:
        con.execute("INSERT OR IGNORE INTO topics(conversation_id, name, created_ts) VALUES(?,?,?)",
                    (int(cid), name, time.time()))
        con.execute("UPDATE topics SET name = ?, note = ? WHERE conversation_id = ?", (name, note, int(cid)))
        con.execute("UPDATE conversations SET title = ? WHERE id = ?", (name, int(cid)))


def topic_remove(path, cid):
    """Lepas label topik. Percakapannya tetap ada di riwayat."""
    _topics_ready(path)
    with tx(path) as con:
        return con.execute("DELETE FROM topics WHERE conversation_id = ?", (int(cid),)).rowcount > 0


def conv_delete(path, cid):
    topic_remove(path, cid)
    with tx(path) as con:
        con.execute("UPDATE tasks SET conversation_id = NULL WHERE conversation_id = ?", (int(cid),))
        return con.execute("DELETE FROM conversations WHERE id = ?", (int(cid),)).rowcount


def msg_add(path, cid, role, content, task_id=None, **meta):
    now = time.time()
    with tx(path) as con:
        mid = con.execute("INSERT INTO messages(conversation_id, role, content, meta, task_id, ts) VALUES(?,?,?,?,?,?)",
                          (int(cid), role, content, json.dumps(meta, ensure_ascii=False), task_id, now)).lastrowid
        con.execute("UPDATE conversations SET updated_ts = ? WHERE id = ?", (now, int(cid)))
        return mid


def msgs(path, cid, after_id=0, limit=200):
    out = rows(path, "SELECT * FROM messages WHERE conversation_id = ? AND id > ? ORDER BY id LIMIT ?",
               (int(cid), int(after_id), int(limit)))
    for m in out:
        m["meta"] = json.loads(m["meta"] or "{}")
    return out


def msgs_recent(path, cid, n=20):
    """n pesan terakhir (lama → baru), untuk menyusun ulang konteks setelah restart."""
    out = rows(path, "SELECT role, content FROM messages WHERE conversation_id = ? ORDER BY id DESC LIMIT ?",
               (int(cid), int(n)))
    return out[::-1]


def msgs_search(path, words, skip_task=None, limit=500):
    """Pesan pengguna/agent terbaru yang memuat salah satu kata. Percakapan yang dihapus tidak ikut (cascade)."""
    like = ["%" + w.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%" for w in words]
    any_word = " OR ".join(["m.content LIKE ? ESCAPE '\\'"] * len(like))
    return rows(path, "SELECT m.id, m.conversation_id, m.role, m.content, m.ts, c.title FROM messages m "
                      "JOIN conversations c ON c.id = m.conversation_id WHERE m.role IN ('user', 'assistant') "
                      f"AND ({any_word}) AND (m.task_id IS NULL OR m.task_id != ?) ORDER BY m.id DESC LIMIT ?",
                (*like, skip_task or -1, int(limit)))


def task_link(path, tid, cid):
    with tx(path) as con:
        con.execute("UPDATE tasks SET conversation_id = ? WHERE id = ?", (int(cid), int(tid)))


# ---------------------------------------------------------------- lampiran
# Tabel lampiran dibuat bila belum ada, tanpa menaikkan versi skema: versi ARVE sebelumnya
# (mis. setelah 'arve rollback') tetap bisa membuka database ini dan cukup mengabaikan tabelnya.
_FILES_SQL = """
    CREATE TABLE IF NOT EXISTS files (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        mime TEXT NOT NULL DEFAULT '',
        kind TEXT NOT NULL DEFAULT '',
        size INTEGER NOT NULL DEFAULT 0,
        sha256 TEXT NOT NULL DEFAULT '',
        origin TEXT NOT NULL DEFAULT 'user',
        conversation_id INTEGER,
        task_id INTEGER,
        saved INTEGER NOT NULL DEFAULT 0,
        summary TEXT NOT NULL DEFAULT '',
        created_ts REAL NOT NULL,
        saved_ts REAL
    );
    CREATE INDEX IF NOT EXISTS files_conv ON files(conversation_id);
"""


def _files_ready(path):
    # Dibuat di luar MIGRATIONS agar versi skema tetap sama dan rollback ke versi lama tetap aman.
    with contextlib.closing(connect(path)) as con:
        con.executescript(_FILES_SQL)


_FILE_PUBLIC = ("id", "name", "mime", "kind", "size", "origin", "conversation_id", "task_id", "saved", "created_ts", "saved_ts")


def file_add(path, **f):
    _files_ready(path)
    f.setdefault("created_ts", time.time())
    cols = list(f)
    with tx(path) as con:
        return con.execute(f"INSERT INTO files({', '.join(cols)}) VALUES({', '.join('?' * len(cols))})",
                           [f[c] for c in cols]).lastrowid


def file_get(path, fid):
    _files_ready(path)
    r = rows(path, "SELECT * FROM files WHERE id = ?", (int(fid),))
    return r[0] if r else None


def files_list(path, saved=None, conversation_id=None, limit=500):
    _files_ready(path)
    sql, args = "SELECT * FROM files WHERE 1=1", []
    if saved is not None:
        sql += " AND saved = ?"
        args.append(1 if saved else 0)
    if conversation_id is not None:
        sql += " AND conversation_id = ?"
        args.append(int(conversation_id))
    return rows(path, sql + " ORDER BY id DESC LIMIT ?", tuple(args) + (int(limit),))


def file_set(path, fid, **f):
    _files_ready(path)
    with tx(path) as con:
        return con.execute(f"UPDATE files SET {', '.join(k + ' = ?' for k in f)} WHERE id = ?",
                           list(f.values()) + [int(fid)]).rowcount > 0


def file_delete(path, fid):
    _files_ready(path)
    with tx(path) as con:
        return con.execute("DELETE FROM files WHERE id = ?", (int(fid),)).rowcount > 0


def files_unsaved(path, before_ts=None, conversation_id=None, any_conversation=False):
    """Lampiran yang tidak disimpan ke Dokumen: yang lebih tua dari before_ts, atau milik percakapan tertentu."""
    _files_ready(path)
    sql, args = "SELECT id FROM files WHERE saved = 0", []
    if before_ts is not None:
        sql += " AND created_ts < ?"
        args.append(before_ts)
    if conversation_id is not None:
        sql += " AND conversation_id = ?"
        args.append(int(conversation_id))
    if any_conversation:
        sql += " AND conversation_id IS NOT NULL"
    return [r["id"] for r in rows(path, sql, tuple(args))]
