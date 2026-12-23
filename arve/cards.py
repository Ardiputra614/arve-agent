"""Kartu tugas untuk tugas latar belakang: daftar langkah, pertanyaan ke pemilik, dan obrolan per tugas.

Tabelnya dibuat bila belum ada, tanpa menaikkan versi skema (sama seperti lampiran), jadi 'arve rollback'
ke versi sebelumnya tetap bisa membuka database ini."""
import contextlib
import json
import re
import time

from . import db as DB

_SQL = """
    CREATE TABLE IF NOT EXISTS task_cards (
        task_id INTEGER PRIMARY KEY,
        steps TEXT NOT NULL DEFAULT '[]',
        question TEXT NOT NULL DEFAULT ''
    );
    CREATE TABLE IF NOT EXISTS task_messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        task_id INTEGER NOT NULL,
        role TEXT NOT NULL,
        content TEXT NOT NULL,
        meta TEXT NOT NULL DEFAULT '{}',
        ts REAL NOT NULL
    );
    CREATE INDEX IF NOT EXISTS task_messages_task ON task_messages(task_id);
"""
MAX_STEPS, MAX_OPTIONS = 12, 4


def _ready(path):
    with contextlib.closing(DB.connect(path)) as con:
        con.executescript(_SQL)


def reset(path, tid):
    """Kosongkan data kartu sebuah id. Dipanggil saat tugas dibuat: id tugas yang dihapus bisa terpakai lagi."""
    _ready(path)
    with DB.tx(path) as con:
        con.execute("DELETE FROM task_cards WHERE task_id = ?", (int(tid),))
        con.execute("DELETE FROM task_messages WHERE task_id = ?", (int(tid),))


def _set(path, tid, column, value):
    _ready(path)
    with DB.tx(path) as con:
        con.execute("INSERT OR IGNORE INTO task_cards(task_id) VALUES(?)", (int(tid),))
        con.execute(f"UPDATE task_cards SET {column} = ? WHERE task_id = ?", (value, int(tid)))


def set_steps(path, tid, steps):
    _set(path, tid, "steps", json.dumps(steps, ensure_ascii=False))


def set_question(path, tid, question=None, options=()):
    q = json.dumps({"text": question, "options": list(options)}, ensure_ascii=False) if question else ""
    _set(path, tid, "question", q)


def get_many(path, tids):
    """{id: {"steps": [...], "question": {...} | None}}"""
    _ready(path)
    tids = [int(t) for t in tids]
    out = {t: {"steps": [], "question": None} for t in tids}
    if tids:
        for r in DB.rows(path, f"SELECT * FROM task_cards WHERE task_id IN ({','.join('?' * len(tids))})", tids):
            out[r["task_id"]] = {"steps": json.loads(r["steps"] or "[]"),
                                 "question": json.loads(r["question"]) if r["question"] else None}
    return out


def get(path, tid):
    return get_many(path, [tid])[int(tid)]


def msg_add(path, tid, role, content, **meta):
    _ready(path)
    with DB.tx(path) as con:
        return con.execute("INSERT INTO task_messages(task_id, role, content, meta, ts) VALUES(?,?,?,?,?)",
                           (int(tid), role, content, json.dumps(meta, ensure_ascii=False), time.time())).lastrowid


def msgs(path, tid, after=0, limit=200):
    """Pesan obrolan tugas, lama → baru (yang terbaru bila lebih banyak dari limit)."""
    _ready(path)
    out = DB.rows(path, "SELECT * FROM task_messages WHERE task_id = ? AND id > ? ORDER BY id DESC LIMIT ?",
                  (int(tid), int(after), int(limit)))[::-1]
    for m in out:
        m["meta"] = json.loads(m["meta"] or "{}")
    return out


def parse_steps(text):
    """Satu langkah per baris: '[x] selesai', '[>] sedang dikerjakan', '[ ] belum'."""
    out = []
    for line in str(text or "").splitlines():
        m = re.match(r"\s*(?:[-*]\s*|\d+[.)]\s*)?(?:\[([ xX>~✓]?)\]\s*)?(.+)", line)
        if not m or not m.group(2).strip():
            continue
        mark = (m.group(1) or "").lower()
        state = "done" if mark in ("x", "✓") else "now" if mark in (">", "~") else "todo"
        out.append({"text": m.group(2).strip()[:120], "state": state})
    return out[:MAX_STEPS]


def parse_options(text):
    """Pilihan jawaban dipisah '|' atau baris baru."""
    items = text if isinstance(text, list) else re.split(r"[|\n]", str(text or ""))
    out = []
    for x in items:
        x = str(x).strip()[:40]
        if x and x not in out:
            out.append(x)
    return out[:MAX_OPTIONS]


def summary(text, limit=160):
    """Satu baris ringkas dari hasil tugas, tanpa tanda markdown."""
    for line in str(text or "").splitlines():
        line = re.sub(r"[*_`#>|]+", "", line).strip(" -•\t")
        if len(line) > 2:
            return line if len(line) <= limit else line[:limit - 1].rstrip() + "…"
    return ""
