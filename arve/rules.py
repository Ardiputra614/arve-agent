"""Aturan izin tetap dan batas keras.

Aturan tetap: pemilik bisa bilang "jangan pernah", "tanya dulu", atau "tidak usah tanya" untuk satu jenis tindakan.
Satu aturan berisi pola (glob) yang dicocokkan dengan KUNCI tindakan:
  - tool integrasi/MCP  : "<koneksi>:<tool>"   mis. github:create_branch, github:*
  - perintah shell      : "shell:<perintah>"   mis. shell:git status*, shell:npm test
  - tool bawaan lain    : nama tool            mis. write_file, generate_image
Bila beberapa aturan cocok, yang paling ketat menang: never > ask > allow.

Batas keras: tindakan berisiko (hapus repo/data, uang, keamanan akun) SELALU minta izin, apa pun aturan
atau mode izinnya. Aturan "jangan pernah" tetap boleh memblokirnya (lebih ketat). Daftar ini tidak bisa dimatikan.
"""
import fnmatch
import json
import os
import pathlib
import re
import secrets
import threading
import time

ACTIONS = ("never", "ask", "allow")
LABEL = {"never": "jangan pernah", "ask": "tanya dulu", "allow": "tidak usah tanya"}
_RANK = {"allow": 0, "ask": 1, "never": 2}
_LOCK = threading.Lock()
MAX_RULES = 200

# ---- batas keras: (kategori, pola pada nama tool/perintah). Dicocokkan tanpa membedakan huruf besar/kecil.
_W = r"(?:^|[^a-z0-9])"          # batas kata yang juga memisah snake_case / kebab-case / camelCase
_E = r"s?(?:$|[^a-z0-9])"
HARD_NAME = [
    ("hapus data", _W + r"(delete|destroy|drop|purge|wipe|truncate|erase|remove|hapus|musnahkan)" + _E),
    ("uang", _W + r"(pay|payment|payout|transfer|charge|refund|withdraw|purchase|buy|checkout|invoice|"
             r"subscribe|subscription|billing|wallet|bayar|tagih)" + _E),
    ("keamanan akun", _W + r"(password|passwd|2fa|mfa|two_factor|otp|ssh_key|gpg_key|deploy_key|secret|token|"
                      r"credential|api_key|oauth|permission|collaborator|member|role|access|branch_protection|"
                      r"security|sandi)" + _E),
]
HARD_SHELL = [
    ("hapus data", r"(^|[;&|]\s*|\s)rm\s+(-[a-z]*[rf][a-z]*\s+|--recursive|--force)"),
    ("hapus data", r"\bgit\s+push\b[^\n]*(\s--force\b|\s-f\b|\s--delete\b|\s:\S)"),
    ("hapus data", r"\bgit\s+(branch\s+-D|reset\s+--hard|clean\s+-[a-z]*f)"),
    ("hapus data", r"\bgh\s+repo\s+(delete|archive)\b|\bdrop\s+(table|database|schema)\b|\btruncate\s+table\b"),
    ("hapus data", r"\b(mkfs|dd\s+if=|shred)\b"),
    ("keamanan akun", r"\b(passwd|chpasswd|ssh-keygen|gpg\s+--(gen|delete)|usermod|visudo|chmod\s+[0-7]*7[0-7]*\s+/)"),
    ("keamanan akun", r"\bgh\s+(auth|secret|ssh-key|gpg-key)\b|\bgh\s+api\b[^\n]*(collaborators|keys|secrets|protection)"),
    ("uang", r"\b(stripe|midtrans|xendit|ipaymu)\b[^\n]*\b(charge|payout|transfer|refund)"),
]
# argumen tool yang mengubah keamanan meski namanya biasa (mis. update_repository visibility public)
HARD_ARGS = [
    ("keamanan akun", r'"(visibility|private)"\s*:\s*("public"|false)'),
    ("hapus data", r'"archived"\s*:\s*true'),
]


def _path(home):
    return pathlib.Path(home) / "rules.json"


def load(home):
    try:
        data = json.loads(_path(home).read_text(encoding="utf-8"))
        return [r for r in data if isinstance(r, dict) and r.get("action") in ACTIONS and r.get("pattern")]
    except (OSError, ValueError):
        return []


def _save(home, rules):
    p = _path(home)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(rules, ensure_ascii=False, indent=1), encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, p)


def clean_pattern(pattern):
    p = re.sub(r"\s+", " ", str(pattern or "")).strip()[:200]
    if p.startswith("shell:"):
        return "shell:" + p[6:].strip()
    return p.replace("__", ":", 1) if ":" not in p and "__" in p else p   # github__create_branch → github:create_branch


def add(home, action, pattern, note="", source="pengguna"):
    if action not in ACTIONS:
        raise ValueError("action harus never, ask, atau allow")
    pattern = clean_pattern(pattern)
    if not pattern or pattern in ("*", "shell:*", "*:*"):
        raise ValueError("pola terlalu luas; sebut jenis tindakannya, mis. github:create_branch atau shell:npm test")
    with _LOCK:
        rules = load(home)
        rules = [r for r in rules if r["pattern"] != pattern]          # satu pola satu aturan: yang baru menggantikan
        if len(rules) >= MAX_RULES:
            raise ValueError(f"maksimal {MAX_RULES} aturan")
        r = {"id": secrets.token_hex(4), "action": action, "pattern": pattern, "note": str(note or "")[:200],
             "source": source, "created": int(time.time())}
        rules.append(r)
        _save(home, rules)
    return r


def update(home, rid, **kw):
    with _LOCK:
        rules = load(home)
        r = next((x for x in rules if x["id"] == rid), None)
        if not r:
            return None
        if kw.get("action") is not None:
            if kw["action"] not in ACTIONS:
                raise ValueError("action harus never, ask, atau allow")
            r["action"] = kw["action"]
        if kw.get("note") is not None:
            r["note"] = str(kw["note"])[:200]
        _save(home, rules)
    return r


def remove(home, rid):
    with _LOCK:
        rules = load(home)
        left = [r for r in rules if r["id"] != rid and r["pattern"] != rid]
        if len(left) == len(rules):
            return False
        _save(home, left)
    return True


def key_of(name, args="", mcp=None):
    """Kunci tindakan untuk dicocokkan aturan. mcp = (koneksi, tool asli) untuk tool integrasi."""
    if mcp:
        return f"{mcp[0]}:{mcp[1]}"
    if name == "run_shell":
        try:
            cmd = json.loads(args or "{}").get("command", "")
        except ValueError:
            cmd = ""
        return "shell:" + re.sub(r"\s+", " ", str(cmd)).strip()
    return name


def split_command(cmd):
    """'a | b && c' → (['a', 'b', 'c'], ['|', '&&']). Operator di dalam tanda kutip adalah teks biasa.
    ValueError untuk operator lain (; > < & || `...` $( ${ dan baris baru): perintah tidak pernah diberikan ke shell."""
    parts, ops, buf, quote, i = [], [], "", None, 0
    while i < len(cmd):
        ch, two = cmd[i], cmd[i:i + 2]
        if ch == "\\" and quote != "'" and i + 1 < len(cmd) and cmd[i + 1] != "\n":
            buf, i = buf + two, i + 2
            continue
        if quote:
            quote = None if ch == quote else quote
        elif ch in "'\"":
            quote = ch
        elif two == "&&" or (ch == "|" and two not in ("||", "|&")):
            ops.append("&&" if ch == "&" else "|")
            parts.append(buf.strip())
            buf, i = "", i + len(ops[-1])
            continue
        elif cmd[i:i + 4] == "2>&1" and (not buf or buf[-1].isspace()):
            i += 4                                   # stderr sudah digabung ke output
            continue
        elif ch in ";&|<>`\n" or two in ("$(", "${"):
            raise ValueError(two if two in ("||", "|&", "$(", "${", ">>") else ch)
        buf, i = buf + ch, i + 1
    parts.append(buf.strip())
    if ops and not all(parts):
        raise ValueError("perintah kosong di antara operator")
    return parts, ops


def _match(pattern, key):
    if pattern.startswith("shell:") != key.startswith("shell:"):
        return False
    if pattern.startswith("shell:"):
        # shell cocok per kata: "shell:git push" juga cocok "shell:git push origin main"
        body = pattern[6:]
        if not any(c in body for c in "*?["):
            k = key[6:]
            return k == body or k.startswith(body + " ")
    return fnmatch.fnmatchcase(key.lower(), pattern.lower())


def matching(home, key):
    return [r for r in load(home) if _match(r["pattern"], key)]


def decide(home, key):
    """Aturan terketat yang cocok: (action, rule) atau (None, None).
    Perintah gabungan (| &&): larangan/"tanya dulu" berlaku bila SALAH SATU bagian cocok; "tidak usah tanya"
    hanya bila SEMUA bagian diizinkan (atau ada aturan yang persis sama dengan seluruh perintah)."""
    hits = matching(home, key)
    parts = []
    if key.startswith("shell:"):
        try:
            parts = split_command(key[6:])[0]
        except ValueError:
            parts = []
    if len(parts) > 1:
        per = [matching(home, "shell:" + part) for part in parts]
        strict = [r for found in [hits] + per for r in found if r["action"] != "allow"]
        exact = [r for r in hits if r["pattern"] == key]
        if strict:
            hits = strict
        elif exact:
            hits = exact
        else:
            hits = [per[0][0]] if all(per) else []
    if not hits:
        return None, None
    r = max(hits, key=lambda x: _RANK[x["action"]])
    return r["action"], r


def hard_limit(key, args=""):
    """Kategori batas keras untuk tindakan ini, atau None."""
    k = (key or "").lower()
    if k.startswith("shell:"):
        cmd = k[6:]
        for cat, pat in HARD_SHELL:
            if re.search(pat, cmd):
                return cat
        return None
    raw = (key or "").split(":", 1)[-1]
    name = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", raw).lower()       # deleteRepo → delete_repo
    for cat, pat in HARD_NAME:
        if re.search(pat, name):
            return cat
    for cat, pat in (HARD_ARGS if ":" in k else ()):      # hanya tool integrasi (bukan isi file yang ditulis)
        if re.search(pat, args or "", re.I):
            return cat
    return None


def describe(r):
    return f"{LABEL[r['action']]}: {r['pattern']}" + (f" ({r['note']})" if r.get("note") else "")


HARD_INFO = [
    {"category": "hapus data", "examples": "hapus repo/branch/file/database, rm -rf, git push --force, git reset --hard"},
    {"category": "uang", "examples": "bayar, transfer, refund, tagihan, langganan, pembelian"},
    {"category": "keamanan akun", "examples": "password, 2FA, token/secret, SSH key, izin kolaborator, ubah repo jadi publik"},
    {"category": "lainnya", "examples": "git push, sudo/systemctl, folder di luar home agent, folder di ARVE_ASK_PATHS"},
]


def suggest(key):
    """Pola untuk tombol "Selalu izinkan": tool integrasi/bawaan apa adanya, shell dipotong ke program + subperintah."""
    if not key or hard_limit(key):
        return None
    if key.startswith("shell:"):
        words = key[6:].split()
        if not words or any(c in key for c in "|;&><`$"):
            return None                      # perintah gabungan/pipe: tidak ditawarkan sebagai aturan
        keep = words[:2] if len(words) > 1 and not words[1].startswith("-") else words[:1]
        return "shell:" + " ".join(keep)
    return key


# ---- Mode bebas: semua tindakan "ubah" jalan tanpa tanya sampai waktunya habis atau dimatikan.
# Batas keras, aturan "jangan pernah" dan "tanya dulu" tetap berlaku. Disimpan agar bertahan saat server restart.
def _free_path(home):
    return pathlib.Path(home) / "free_mode.json"


def free_get(home):
    """{"on": bool, "until": ts atau None (sampai dimatikan), "since": ts}."""
    try:
        d = json.loads(_free_path(home).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"on": False, "until": None, "since": None}
    if not d.get("on") or (d.get("until") and d["until"] <= time.time()):
        return {"on": False, "until": None, "since": None}
    return {"on": True, "until": d.get("until"), "since": d.get("since")}


def free_set(home, minutes=None):
    """minutes None = sampai dimatikan; selain itu 1..1440 menit."""
    if minutes is not None:
        minutes = int(minutes)
        if not 1 <= minutes <= 1440:
            raise ValueError("durasi 1 sampai 1440 menit, atau kosong untuk sampai dimatikan")
    d = {"on": True, "since": int(time.time()), "until": int(time.time() + minutes * 60) if minutes else None}
    with _LOCK:
        p = _free_path(home)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(d), encoding="utf-8")
        os.chmod(p, 0o600)
    return free_get(home)


def free_off(home):
    with _LOCK:
        _free_path(home).unlink(missing_ok=True)
    return free_get(home)
